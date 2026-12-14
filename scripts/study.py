"""V0.2.1 learning state. One SQLite file per course, seven tables, no service."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import unicodedata
import uuid
from coach_adapter import ROOT, bounded, normalize_course_id
from onboarding import ensure_schedule, schedule_status
from blueprint import validate as validate_blueprint
from course_context import context as course_history, existing_attempt_count
from course_plan import SOURCE_TYPES, align as align_course, load_plan, save_plan
from grade import consent_token, freeze_test, run_public
from output_quality import check_output
from fsrs import Card, Rating, Scheduler

KINDS = {"professional","programming"}
ROLES = {"basic","variant","transfer","delayed"}
ASSISTANCE = {"solo","hinted","assisted"}
ERRORS = {"concept","procedure","strategy","representation","recall","syntax","algorithm","debugging","careless","unknown"}
BASE_SCHEMA = """
CREATE TABLE IF NOT EXISTS concepts(id TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS questions(id TEXT PRIMARY KEY, concept TEXT NOT NULL REFERENCES concepts(id), body TEXT NOT NULL, created TEXT NOT NULL, invalid_reason TEXT);
CREATE TABLE IF NOT EXISTS attempts(id TEXT PRIMARY KEY, question TEXT NOT NULL REFERENCES questions(id), body TEXT NOT NULL, submitted TEXT NOT NULL, grade TEXT, graded TEXT, remedy TEXT);
CREATE INDEX IF NOT EXISTS attempt_question ON attempts(question, graded);
"""
LESSON_SCHEMA = """
CREATE TABLE study_sessions(
    id TEXT PRIMARY KEY,
    started TEXT NOT NULL,
    completed TEXT,
    lesson_number INTEGER NOT NULL UNIQUE CHECK(lesson_number > 0)
);
CREATE TABLE lesson_review_state(
    item TEXT PRIMARY KEY REFERENCES questions(id),
    due_lesson INTEGER NOT NULL CHECK(due_lesson > 0),
    interval INTEGER NOT NULL CHECK(interval IN (1,2,4,8)),
    repetitions INTEGER NOT NULL DEFAULT 0 CHECK(repetitions >= 0),
    last_review_lesson INTEGER,
    updated TEXT NOT NULL
);
CREATE TABLE lesson_review_attempts(
    attempt_id TEXT PRIMARY KEY REFERENCES attempts(id),
    item TEXT NOT NULL REFERENCES questions(id),
    session_id TEXT NOT NULL REFERENCES study_sessions(id),
    passed INTEGER NOT NULL CHECK(passed IN (0,1)),
    at TEXT NOT NULL
);
CREATE INDEX lesson_review_session_item ON lesson_review_attempts(session_id, item, at);
CREATE TABLE review_schedule_events(
    attempt_id TEXT PRIMARY KEY REFERENCES attempts(id),
    mode TEXT NOT NULL CHECK(mode IN ('day','lesson')),
    at TEXT NOT NULL
);
CREATE INDEX review_schedule_mode_at ON review_schedule_events(mode, at);
"""
SCHEMA = BASE_SCHEMA + LESSON_SCHEMA + "PRAGMA user_version=2;"
def pack(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",",":"), allow_nan=False)
def unpack(s):
    return json.loads(s) if s is not None else None
def digest(obj):
    return hashlib.sha256(pack(obj).encode("utf-8")).hexdigest()
def ident(x):
    if not isinstance(x,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}",x):
        raise ValueError("invalid ID")
    return x
def words(x, name="text", max_len=30000):
    if not isinstance(x,str) or not x.strip() or len(x)>max_len:
        raise ValueError("invalid "+name)
    return x.strip()
def keys(obj, required, optional=()):
    if not isinstance(obj,dict) or not set(required)<=set(obj) or set(obj)-set(required)-set(optional):
        raise ValueError("unexpected or missing fields")
def norm(x):
    return " ".join(unicodedata.normalize("NFKC",x).casefold().split())
def iso(t):
    if t.tzinfo is None:
        raise ValueError("timezone required")
    return t.astimezone(timezone.utc).isoformat(timespec="microseconds")
def dt(s):
    return datetime.fromisoformat(s)
def source_check(src):
    if not isinstance(src,dict):
        raise ValueError("unexpected or missing fields")
    if src.get("kind")=="external":
        keys(src,["kind","reference","verification"],["url","locator","page","source_type","retrieved_at","source_id"])
        words(src["reference"],"source reference")
        if src["verification"] not in {"verified","cross-checked"}:
            raise ValueError("external assessment source must be verified or cross-checked")
        if not any(src.get(k) is not None for k in ("url","locator","page")):
            raise ValueError("external source requires url, locator, or page")
        if "url" in src and src["url"] is not None:
            u=words(src["url"],"source url",1000)
            if not (u.startswith("http://") or u.startswith("https://")) or any(ch.isspace() for ch in u):
                raise ValueError("invalid source url")
        if "locator" in src and src["locator"] is not None:
            words(src["locator"],"source locator",500)
        if "page" in src and (type(src["page"]) is not int or src["page"]<1):
            raise ValueError("invalid page")
        if "source_type" in src and src["source_type"] not in SOURCE_TYPES:
            raise ValueError("invalid external source_type")
        if "retrieved_at" in src and src["retrieved_at"] is not None:
            from datetime import date
            date.fromisoformat(words(src["retrieved_at"],"retrieved_at",32))
        if "source_id" in src and src["source_id"] is not None:
            ident(src["source_id"])
        return src
    keys(src,["kind","reference"],["page"])
    if src["kind"] not in {"material","ai-generated","ai-adapted","upstream","user"}:
        raise ValueError("source kind")
    words(src["reference"],"source reference")
    if src["kind"]=="material" and (type(src.get("page")) is not int or src["page"]<1):
        raise ValueError("material source needs positive page")
    if "page" in src and (type(src["page"]) is not int or src["page"]<1):
        raise ValueError("invalid page")
    return src

class Study:
    def __init__(self, root, kind, course, clock=None, *, persist_schedule=True):
        self.root = Path(root).resolve(strict=True)
        if kind not in KINDS:
            raise ValueError("invalid course kind")
        course = normalize_course_id(course)  # stable identity on case-insensitive Windows
        self.kind,self.course = kind,course
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.schedule = (ensure_schedule(self.root, kind, course) if persist_schedule
                         else schedule_status(self.root, kind, course))
        self.schedule_mode = self.schedule["mode"]
        folder = bounded(self.root,self.root/"data"/kind/course)
        folder.mkdir(parents=True,exist_ok=True)
        db = bounded(self.root,folder/"study.sqlite3")
        self.conn = sqlite3.connect(db,timeout=15,isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.execute("PRAGMA busy_timeout=15000")
        try:
            version = self.conn.execute("PRAGMA user_version").fetchone()[0]
        except sqlite3.DatabaseError as exc:
            self.conn.close()
            raise ValueError(f"database is not a readable SQLite file: {exc}") from exc
        if version == 0:
            self.conn.executescript("BEGIN IMMEDIATE;"+SCHEMA+"COMMIT;")
            self._assert_schema(2)
        elif version == 1:
            self._assert_schema(1)
            self.conn.executescript(
                "BEGIN IMMEDIATE;"+LESSON_SCHEMA+"PRAGMA user_version=2;COMMIT;")
            self._assert_schema(2)
            self._backfill_day_schedule_events()
        elif version == 2:
            self._assert_schema(2)
        else:
            self.conn.close()
            raise ValueError("unsupported schema version; refusing to modify the database")

    REQUIRED_TABLES = ("attempts","concepts","questions")
    REQUIRED_TABLES_V2 = REQUIRED_TABLES + (
        "study_sessions","lesson_review_state","lesson_review_attempts",
        "review_schedule_events")

    def _assert_schema(self, version=2):
        """A versioned database must already contain its required tables; never repair silently."""
        try:
            rows = self.conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        except sqlite3.DatabaseError as exc:
            self.conn.close()
            raise ValueError(f"database is unreadable: {exc}") from exc
        present = {row[0] for row in rows}
        required = self.REQUIRED_TABLES if version == 1 else self.REQUIRED_TABLES_V2
        missing = [name for name in required if name not in present]
        if missing:
            self.conn.close()
            raise ValueError("database is missing required tables: " + ", ".join(missing))
    def _backfill_day_schedule_events(self):
        rows = self.conn.execute(
            "SELECT a.id,a.body,a.grade,a.graded,q.body AS question_body "
            "FROM attempts a JOIN questions q ON q.id=a.question "
            "WHERE a.grade IS NOT NULL AND q.invalid_reason IS NULL"
        ).fetchall()
        with self.tx():
            for row in rows:
                attempt = unpack(row["body"])
                question = unpack(row["question_body"])
                grade = unpack(row["grade"])
                if (grade.get("valid") and question["recall"]
                        and self.independent({"a": attempt, "q": question})):
                    self.conn.execute(
                        "INSERT OR IGNORE INTO review_schedule_events(attempt_id,mode,at) "
                        "VALUES(?, 'day', ?)", (row["id"], row["graded"])
                    )

    def lesson_status(self):
        completed = self.conn.execute(
            "SELECT COUNT(*) FROM study_sessions WHERE completed IS NOT NULL"
        ).fetchone()[0]
        active = self.conn.execute(
            "SELECT id,started,lesson_number FROM study_sessions "
            "WHERE completed IS NULL ORDER BY started,id LIMIT 1"
        ).fetchone()
        maximum = self.conn.execute(
            "SELECT COALESCE(MAX(lesson_number),0) FROM study_sessions"
        ).fetchone()[0]
        current = active["lesson_number"] if active else maximum + 1
        return {
            "mode": self.schedule_mode,
            "completed_lessons": completed,
            "current_lesson": current if self.schedule_mode == "lesson" else None,
            "active_session": ({
                "id": active["id"], "started": active["started"],
                "lesson_number": active["lesson_number"],
            } if active else None),
        }

    def _ensure_lesson_review_state(self, due_lesson):
        anchors = self.conn.execute(
            "SELECT id,body FROM questions WHERE invalid_reason IS NULL"
        ).fetchall()
        for row in anchors:
            body = unpack(row["body"])
            if body["recall"] and body["review_item"] == row["id"]:
                self.conn.execute(
                    "INSERT OR IGNORE INTO lesson_review_state"
                    "(item,due_lesson,interval,repetitions,last_review_lesson,updated) "
                    "VALUES(?,?,1,0,NULL,?)",
                    (row["id"], due_lesson, self.now()),
                )

    def start_lesson(self, session_id=None):
        if self.schedule_mode != "lesson":
            raise ValueError("lesson sessions are available only in Lesson schedule mode")
        requested = ident(session_id) if session_id is not None else None
        with self.tx():
            active = self.conn.execute(
                "SELECT * FROM study_sessions WHERE completed IS NULL ORDER BY started,id LIMIT 1"
            ).fetchone()
            if active:
                if requested is not None and requested != active["id"]:
                    raise ValueError("another lesson is already active; resume or complete it first")
                self._ensure_lesson_review_state(active["lesson_number"])
                return {
                    "id": active["id"], "lesson_number": active["lesson_number"],
                    "started": active["started"], "resumed": True,
                    "completed_lessons": self.lesson_status()["completed_lessons"],
                }
            maximum = self.conn.execute(
                "SELECT COALESCE(MAX(lesson_number),0) FROM study_sessions"
            ).fetchone()[0]
            lesson_number = maximum + 1
            sid = requested or uuid.uuid4().hex
            started = self.now()
            self.conn.execute(
                "INSERT INTO study_sessions(id,started,completed,lesson_number) VALUES(?,?,NULL,?)",
                (sid, started, lesson_number),
            )
            self._ensure_lesson_review_state(lesson_number)
            return {
                "id": sid, "lesson_number": lesson_number, "started": started,
                "resumed": False, "completed_lessons": lesson_number - 1,
            }

    def complete_lesson(self, session_id=None):
        if self.schedule_mode != "lesson":
            raise ValueError("lesson sessions are available only in Lesson schedule mode")
        requested = ident(session_id) if session_id is not None else None
        with self.tx():
            if requested is not None:
                prior = self.conn.execute(
                    "SELECT * FROM study_sessions WHERE id=?", (requested,)
                ).fetchone()
                if prior and prior["completed"] is not None:
                    applied = self.conn.execute(
                        "SELECT COUNT(DISTINCT item) FROM lesson_review_attempts WHERE session_id=?",
                        (requested,),
                    ).fetchone()[0]
                    return {
                        "id": prior["id"], "lesson_number": prior["lesson_number"],
                        "completed": prior["completed"], "reviews_applied": applied,
                        "already_completed": True,
                    }
            active = self.conn.execute(
                "SELECT * FROM study_sessions WHERE completed IS NULL ORDER BY started,id LIMIT 1"
            ).fetchone()
            if active is None:
                raise ValueError("there is no active lesson to complete")
            if requested is not None and requested != active["id"]:
                raise ValueError("session ID does not match the active lesson")
            lesson_number = active["lesson_number"]
            rows = self.conn.execute(
                "SELECT item,passed,at FROM lesson_review_attempts "
                "WHERE session_id=? ORDER BY at,attempt_id",
                (active["id"],),
            ).fetchall()
            latest = {}
            for row in rows:
                latest[row["item"]] = row
            applied = 0
            for item, event in latest.items():
                anchor = self.conn.execute(
                    "SELECT invalid_reason FROM questions WHERE id=?", (item,)
                ).fetchone()
                if anchor is None or anchor["invalid_reason"] is not None:
                    continue
                state = self.conn.execute(
                    "SELECT interval,repetitions FROM lesson_review_state WHERE item=?",
                    (item,),
                ).fetchone()
                if state is None:
                    raise ValueError("lesson review state is missing; refusing to advance its interval")
                passed = bool(event["passed"])
                interval = min(8, state["interval"] * 2) if passed else 1
                repetitions = state["repetitions"] + 1 if passed else 0
                self.conn.execute(
                    "UPDATE lesson_review_state SET due_lesson=?,interval=?,repetitions=?,"
                    "last_review_lesson=?,updated=? WHERE item=?",
                    (lesson_number + interval, interval, repetitions, lesson_number,
                     self.now(), item),
                )
                applied += 1
            completed = self.now()
            self.conn.execute(
                "UPDATE study_sessions SET completed=? WHERE id=? AND completed IS NULL",
                (completed, active["id"]),
            )
            return {
                "id": active["id"], "lesson_number": lesson_number,
                "completed": completed, "reviews_applied": applied,
                "already_completed": False,
            }

    def close(self):
        self.conn.close()
    def now(self):
        return iso(self.clock())
    @contextmanager
    def tx(self):
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.conn.execute("COMMIT")
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise
    def row(self, table, key):
        if table not in {"concepts","questions","attempts"}:
            raise ValueError("table")
        r = self.conn.execute("SELECT * FROM "+table+" WHERE id=?",(ident(key),)).fetchone()
        if r is None:
            raise ValueError("unknown "+table+" ID")
        return r
    def existing(self, table, key, body):
        r = self.conn.execute("SELECT body FROM "+table+" WHERE id=?",(key,)).fetchone()
        if r:
            if unpack(r["body"]) != body:
                raise ValueError("ID already exists with different content")
            return True
        return False
    def concept(self,obj):
        keys(obj,["id","title"],["prerequisites"])
        cid=ident(obj["id"])
        body={"id":cid,"title":words(obj["title"],"title",300),"prerequisites":obj.get("prerequisites",[])}
        if not isinstance(body["prerequisites"],list) or len(set(body["prerequisites"]))!=len(body["prerequisites"]):
            raise ValueError("invalid prerequisites")
        with self.tx():
            if not self.existing("concepts",cid,body):
                for pre in body["prerequisites"]:
                    self.row("concepts",pre)
                self.conn.execute("INSERT INTO concepts VALUES(?,?)",(cid,pack(body)))
        return body
    def freeze(self,obj):
        keys(obj,["id","concept","prompt","source","type","role"],["answers","rubric","reference_answer","options","recall","review_item","variant_of","test_ref","pass_percent","purpose"])
        qid,cid=ident(obj["id"]),ident(obj["concept"])
        kind,role=obj["type"],obj["role"]
        if kind not in {"choice","multiple","boolean","fill","rubric","diagram","code"} or role not in ROLES:
            raise ValueError("invalid question type or role")
        purpose=obj.get("purpose","practice")
        if purpose not in {"practice","formal"}:
            raise ValueError("invalid purpose")
        if kind=="code" and (self.kind!="programming" or purpose=="formal"):
            raise ValueError("formal isolated coding judge unavailable; fail closed")
        recall=obj.get("recall",False)
        if type(recall) is not bool or (kind=="code" and recall):
            raise ValueError("invalid recall flag")
        threshold=obj.get("pass_percent",80)
        if type(threshold) is not int or not 1<=threshold<=100:
            raise ValueError("pass percent")
        body={"id":qid,"concept":cid,"prompt":words(obj["prompt"],"prompt"),"source":source_check(obj["source"]),
              "type":kind,"role":role,"purpose":purpose,"recall":recall,"pass_percent":threshold,
              "review_item":obj.get("review_item",qid) if recall else None,"variant_of":obj.get("variant_of")}
        if not recall and "review_item" in obj:
            raise ValueError("review_item requires recall")
        if role!="basic" and not body["variant_of"]:
            raise ValueError("variant, transfer or delayed question needs a parent question")
        if kind in {"choice","multiple","boolean","fill"}:
            if kind=="multiple":
                ans=obj.get("answers")
                if not isinstance(ans,list) or not ans:
                    raise ValueError("invalid multiple answers")
                body["answers"]=sorted(set(norm(words(x,"answer")) for x in ans))
            elif kind=="boolean":
                if type(obj.get("answers")) is not bool:
                    raise ValueError("boolean answer required")
                body["answers"]=obj["answers"]
            else:
                ans=obj.get("answers")
                if not isinstance(ans,list) or not ans:
                    raise ValueError("answers required")
                body["answers"]=sorted(set(norm(words(x,"answer")) for x in ans))
            if kind in {"choice","multiple"}:
                options=obj.get("options")
                if not isinstance(options,list) or len(options)<2 or len({norm(words(x,"option")) for x in options})!=len(options):
                    raise ValueError("invalid options")
                if not set(body["answers"])<={norm(x) for x in options} or (kind=="choice" and len(body["answers"])!=1):
                    raise ValueError("answer not in options")
                body["options"]=options
        elif kind in {"rubric","diagram"}:
            rubric=obj.get("rubric")
            if not isinstance(rubric,list) or not rubric:
                raise ValueError("rubric required")
            seen=set()
            for p in rubric:
                keys(p,["id","description","max"])
                pid=ident(p["id"])
                if pid in seen or type(p["max"]) is not int or not 1<=p["max"]<=100:
                    raise ValueError("invalid rubric point")
                seen.add(pid)
                words(p["description"],"criterion")
            body["rubric"]=rubric
            body["reference_answer"]=words(obj.get("reference_answer"),"reference answer")
        else:
            body["test_ref"]=freeze_test(self.root,self.course,obj.get("test_ref"))
        with self.tx():
            self.row("concepts",cid)
            if body["variant_of"]:
                parent=self.row("questions",body["variant_of"])
                parent_body=unpack(parent["body"])
                if parent["concept"]!=cid or parent["invalid_reason"] or norm(parent_body["prompt"])==norm(body["prompt"]):
                    raise ValueError("invalid variant parent")
                if kind=="code" and (parent_body["type"]!="code" or body["test_ref"]["sha256"]==parent_body["test_ref"]["sha256"]):
                    raise ValueError("code variant requires distinct frozen tests")
            if recall and body["review_item"]!=qid:
                anchor=self.row("questions",body["review_item"])
                anchor_body=unpack(anchor["body"])
                if anchor["concept"]!=cid or anchor["invalid_reason"] or not anchor_body["recall"] or anchor_body["review_item"]!=anchor["id"]:
                    raise ValueError("invalid review anchor")
            if not self.existing("questions",qid,body):
                for existing in self.conn.execute("SELECT body FROM questions WHERE concept=? AND invalid_reason IS NULL",(cid,)):
                    if norm(unpack(existing["body"])["prompt"])==norm(body["prompt"]):
                        raise ValueError("duplicate question prompt within concept")
                self.conn.execute("INSERT INTO questions VALUES(?,?,?,?,NULL)",(qid,cid,pack(body),self.now()))
            if self.schedule_mode == "lesson" and recall and body["review_item"] == qid:
                active = self.conn.execute(
                    "SELECT lesson_number FROM study_sessions WHERE completed IS NULL "
                    "ORDER BY started,id LIMIT 1"
                ).fetchone()
                maximum = self.conn.execute(
                    "SELECT COALESCE(MAX(lesson_number),0) FROM study_sessions"
                ).fetchone()[0]
                due_lesson = active["lesson_number"] + 1 if active else maximum + 1
                self.conn.execute(
                    "INSERT OR IGNORE INTO lesson_review_state"
                    "(item,due_lesson,interval,repetitions,last_review_lesson,updated) "
                    "VALUES(?,?,1,0,NULL,?)",
                    (qid, due_lesson, self.now()),
                )
        return self.question(qid)
    def question(self,qid):
        r=self.row("questions",qid)
        body=unpack(r["body"])
        public={k:body[k] for k in ("id","concept","prompt","source","type","role","purpose","recall")}
        if "options" in body:
            public["options"]=body["options"]
        public["fingerprint"]=digest(body)
        public["invalid"]=bool(r["invalid_reason"])
        return public
    def submit(self,obj):
        keys(obj,["id","question","answer","assistance","confirmed"],["artifact"])
        aid=ident(obj["id"])
        if obj["assistance"] not in ASSISTANCE or obj["confirmed"] is not True:
            raise ValueError("explicit assistance confirmation required")
        if len(pack(obj["answer"]).encode("utf-8"))>250000:
            raise ValueError("answer too large")
        body=dict(obj)
        with self.tx():
            q=self.row("questions",obj["question"])
            if q["invalid_reason"]:
                raise ValueError("invalid question")
            qb=unpack(q["body"])
            if qb["type"] in {"choice","fill","rubric","diagram","code"} and not isinstance(obj["answer"],str):
                raise ValueError("text answer required")
            if qb["type"]=="boolean" and type(obj["answer"]) is not bool:
                raise ValueError("boolean answer required")
            if qb["type"]=="multiple" and (not isinstance(obj["answer"],list) or any(not isinstance(x,str) for x in obj["answer"])):
                raise ValueError("multiple answer list required")
            if "artifact" in obj:
                if qb["type"]!="diagram":
                    raise ValueError("artifact only for diagram")
                p=bounded(self.root,self.root/obj["artifact"])
                base=self.root/"data"/self.kind/self.course/"submissions"
                if not p.is_relative_to(base) or p.suffix.lower() not in {".png",".jpg",".jpeg",".webp"} or not p.is_file() or p.stat().st_size>20_000_000:
                    raise ValueError("invalid drawing artifact")
                raw=p.read_bytes()
                h=hashlib.sha256(raw).hexdigest()
                dest=bounded(self.root,self.root/"data"/self.kind/self.course/"artifacts"/(h+p.suffix.lower()))
                dest.parent.mkdir(parents=True,exist_ok=True)
                if dest.exists():
                    if hashlib.sha256(dest.read_bytes()).hexdigest()!=h:
                        raise ValueError("artifact snapshot hash mismatch")
                else:
                    import tempfile, os
                    with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as tmp:
                        tmp.write(raw); tmp.flush(); os.fsync(tmp.fileno()); temp=Path(tmp.name)
                    try:
                        os.replace(temp,dest)
                    finally:
                        if temp.exists(): temp.unlink()
                body["artifact"]={"path":dest.relative_to(self.root).as_posix(),"sha256":h}
            if not self.existing("attempts",aid,body):
                self.conn.execute("INSERT INTO attempts VALUES(?,?,?,?,NULL,NULL,NULL)",(aid,q["id"],pack(body),self.now()))
        return {"id":aid,"question":q["id"],"submitted":True}
    def invalidate(self,qid,reason):
        reason=words(reason,"invalidation reason")
        with self.tx():
            q=self.row("questions",qid)
            if q["invalid_reason"] not in (None,reason):
                raise ValueError("invalidation immutable")
            self.conn.execute("UPDATE questions SET invalid_reason=? WHERE id=?",(reason,qid))
        return {"id":qid,"invalid":True}
    def consent_required(self,aid):
        """The token a learner must be shown before this attempt's code may run."""
        ar=self.row("attempts",aid)
        answer=unpack(ar["body"])["answer"]
        if not isinstance(answer,str):
            raise ValueError("only text submissions can be executed")
        return consent_token(answer)
    def grade(self,aid,detail=None,*,trusted=False,consent=None):
        detail={} if detail is None else detail
        ar=self.row("attempts",aid)
        if ar["grade"]:
            old=unpack(ar["grade"])
            if old["input"]!=detail:
                raise ValueError("grade already committed")
            return self.feedback(aid)
        q=self.row("questions",ar["question"])
        if q["invalid_reason"]:
            raise ValueError("invalid question")
        qb,ab=unpack(q["body"]),unpack(ar["body"])
        kind,answer=qb["type"],ab["answer"]
        keys(detail,[],["points","feedback","error_tags","uncertain"])
        tags=detail.get("error_tags",[])
        if not isinstance(tags,list) or any(t not in ERRORS for t in tags):
            raise ValueError("invalid error tags")
        feedback=detail.get("feedback","")
        if feedback:
            words(feedback,"feedback")
        uncertain=detail.get("uncertain",False)
        if type(uncertain) is not bool:
            raise ValueError("invalid uncertainty")
        evidence={}
        if kind in {"rubric","diagram"}:
            if kind=="diagram" and "artifact" in ab:
                p=bounded(self.root,self.root/ab["artifact"]["path"])
                if hashlib.sha256(p.read_bytes()).hexdigest()!=ab["artifact"]["sha256"]:
                    raise ValueError("drawing artifact changed")
            if uncertain:
                score,total=0,sum(p["max"] for p in qb["rubric"])
            else:
                points=detail.get("points")
                if not isinstance(points,dict) or set(points)!={p["id"] for p in qb["rubric"]}:
                    raise ValueError("one grade per frozen criterion required")
                score,total=0,0
                for p in qb["rubric"]:
                    g=points[p["id"]]
                    keys(g,["score","evidence"])
                    if type(g["score"]) is not int or not 0<=g["score"]<=p["max"]:
                        raise ValueError("criterion score out of range")
                    words(g["evidence"],"criterion evidence")
                    score+=g["score"]
                    total+=p["max"]
                evidence={"criteria":points,"method":"model-rubric-judgment"}
        elif kind=="code":
            if uncertain or "points" in detail:
                raise ValueError("code grade must come from test runner")
            if trusted is not True:
                raise ValueError("explicit trusted-code intent required; pytest is not a sandbox")
            safe_consent=self.consent_required(aid)
            if consent is None or str(consent).strip().lower()!=safe_consent:
                raise ValueError("learner authorisation required; after the learner approves running "
                                 f"this exact submission, re-run with --consent {safe_consent}")
            evidence=run_public(self.root,self.course,qb["test_ref"],answer,consent=safe_consent)
            score,total=evidence["passed"],evidence["total"]
        else:
            if uncertain or "points" in detail:
                raise ValueError("objective grade cannot be overridden")
            if kind=="boolean":
                right=answer is qb["answers"]
            elif kind=="multiple":
                right=sorted(set(norm(x) for x in answer))==qb["answers"]
            else:
                right=norm(answer) in qb["answers"]
            score,total=int(right),1
            evidence={"method":"deterministic"}
        passed=(not uncertain and score*100>=total*qb["pass_percent"] and (kind!="code" or score==total))
        result={"score":score,"total":total,"passed":passed,"valid":not uncertain,"input":detail,
                "error_tags":tags or ([] if passed or uncertain else [evidence.get("error_kind","unknown")]),
                "feedback":feedback,"evidence":evidence}
        if kind=="code":
            result["consent"]={"token":consent_token(answer),"bound_to":"submission-sha256",
                               "note":"a caller-supplied approval for these exact bytes, not a human signature"}
        with self.tx():
            ar2=self.row("attempts",aid)
            if self.row("questions",ar2["question"])["invalid_reason"]:
                raise ValueError("invalid question")
            if ar2["grade"]:
                if unpack(ar2["grade"])!=result:
                    raise ValueError("concurrent grade conflict")
            else:
                graded_at = self.now()
                self.conn.execute("UPDATE attempts SET grade=?,graded=? WHERE id=?",(pack(result),graded_at,aid))
                if (result["valid"] and qb["recall"]
                        and self.independent({"a": ab, "q": qb})):
                    self.conn.execute(
                        "INSERT OR IGNORE INTO review_schedule_events(attempt_id,mode,at) "
                        "VALUES(?,?,?)", (aid, self.schedule_mode, graded_at)
                    )
                if (self.schedule_mode == "lesson" and result["valid"]
                        and qb["recall"] and self.independent({"a": ab, "q": qb})):
                    active = self.conn.execute(
                        "SELECT id,lesson_number FROM study_sessions WHERE completed IS NULL "
                        "ORDER BY started,id LIMIT 1"
                    ).fetchone()
                    if active:
                        item = qb["review_item"]
                        state = self.conn.execute(
                            "SELECT due_lesson FROM lesson_review_state WHERE item=?", (item,)
                        ).fetchone()
                        if state is None:
                            raise ValueError("lesson review state is missing; start the lesson again to initialise it")
                        if state["due_lesson"] <= active["lesson_number"]:
                            self.conn.execute(
                                "INSERT OR IGNORE INTO lesson_review_attempts"
                                "(attempt_id,item,session_id,passed,at) VALUES(?,?,?,?,?)",
                                (aid, item, active["id"], int(result["passed"]), graded_at),
                            )
        return self.feedback(aid)
    def marking(self,aid):
        a=self.row("attempts",aid)
        q=self.row("questions",a["question"])
        if q["invalid_reason"]:
            raise ValueError("invalid question")
        qb=unpack(q["body"])
        ab=unpack(a["body"])
        return {"id":aid,"question":self.question(q["id"]),"submission":ab,
                "rubric":qb.get("rubric"),"reference":qb.get("reference_answer",qb.get("answers")),
                "public_test_ref":qb.get("test_ref"),"graded":bool(a["grade"])}
    def feedback(self,aid):
        a=self.row("attempts",aid)
        if not a["grade"]:
            raise ValueError("submit and grade first")
        q=self.row("questions",a["question"])
        qb=unpack(q["body"])
        g=unpack(a["grade"])
        if q["invalid_reason"]:
            g["valid"]=False
            g["invalid_reason"]=q["invalid_reason"]
        return {"id":aid,"question":q["id"],"assistance":unpack(a["body"])["assistance"],"grade":g,
                "reference":qb.get("reference_answer",qb.get("answers")),"remedy":unpack(a["remedy"])}
    def remedy(self,aid,obj):
        keys(obj,["diagnosis","plan"],["tags"])
        words(obj["diagnosis"],"diagnosis")
        words(obj["plan"],"plan")
        if not isinstance(obj.get("tags",[]),list) or any(t not in ERRORS for t in obj.get("tags",[])):
            raise ValueError("invalid remedy tags")
        with self.tx():
            a=self.row("attempts",aid)
            q=self.row("questions",a["question"])
            g=unpack(a["grade"])
            if not g or not g["valid"] or g["passed"] or q["invalid_reason"]:
                raise ValueError("remedy requires a valid failed attempt")
            if a["remedy"] and unpack(a["remedy"])["body"]!=obj:
                raise ValueError("remedy already recorded")
            if not a["remedy"]:
                self.conn.execute("UPDATE attempts SET remedy=? WHERE id=?",(pack({"body":obj,"at":self.now()}),aid))
        return {"id":aid,"remedy_recorded":True}
    def evidence(self):
        first={}
        for r in self.conn.execute("SELECT id,question FROM attempts ORDER BY submitted,id"):
            first.setdefault(r["question"],r["id"])
        rows=self.conn.execute("SELECT a.*,q.concept,q.body AS qb,q.invalid_reason FROM attempts a JOIN questions q ON q.id=a.question WHERE a.grade IS NOT NULL ORDER BY a.graded,a.id")
        return [{"id":r["id"],"question":r["question"],"concept":r["concept"],"q":unpack(r["qb"]),"a":unpack(r["body"]),
                 "g":unpack(r["grade"]),"at":r["graded"],"submitted":r["submitted"],"remedy":unpack(r["remedy"]),"first_attempt":first[r["question"]]==r["id"]} for r in rows
                 if not r["invalid_reason"] and unpack(r["grade"])["valid"]]
    @staticmethod
    def independent(e):
        return e["a"]["assistance"]=="solo" and e["q"]["type"]!="code"
    def report(self):
        now=dt(self.now())
        with self.tx():
            events=self.evidence()
            questions=list(self.conn.execute("SELECT * FROM questions WHERE invalid_reason IS NULL ORDER BY id"))
            concepts=list(self.conn.execute("SELECT * FROM concepts ORDER BY id"))
            pending=[r["id"] for r in self.conn.execute("SELECT a.id FROM attempts a JOIN questions q ON q.id=a.question WHERE a.grade IS NULL AND q.invalid_reason IS NULL ORDER BY a.submitted")]
            attempt_rows=list(self.conn.execute("SELECT question FROM attempts"))
            attempted={r["question"] for r in attempt_rows}
        report=[]
        mistakes=[]
        cards={}
        for c in concepts:
            ev=[e for e in events if e["concept"]==c["id"]]
            level=0
            basic=set()
            variants=set()
            transfers=set()
            l4_at=None
            for e in ev:
                role=e["q"]["role"]
                if not e["g"]["passed"]:
                    if self.independent(e):
                        level=min(level,2)
                        basic.clear(); variants.clear(); transfers.clear(); l4_at=None
                elif not self.independent(e):
                    level=max(level,2)
                else:
                    level=max(level,1)
                    if not e["first_attempt"]:
                        continue  # repeated answers can be review evidence, never fresh mastery evidence
                    if role=="basic":
                        basic.add(e["question"])
                        if len(basic)>=2:
                            level=max(level,3)
                    elif role=="variant" and level>=3 and e["question"] not in basic:
                        variants.add(e["question"])
                        if level<4:
                            level=4
                            l4_at=dt(e["at"])
                    elif role=="transfer" and level>=4:
                        transfers.add(e["question"])
                    elif role=="delayed" and level>=4 and transfers and l4_at and dt(e["submitted"])-l4_at>=timedelta(days=1):
                        level=5
                if not e["g"]["passed"] and e["g"]["score"]>0:
                    level=max(level,1)
            for i,e in enumerate(ev):
                if e["g"]["passed"]:
                    continue
                later=ev[i+1:]
                remedied=e["remedy"]
                def solo_check(x):
                    same_mode=(x["q"]["type"]=="code")== (e["q"]["type"]=="code")
                    distinct_test = (e["q"]["type"] != "code" or
                        (x["q"]["type"] == "code" and x["q"]["test_ref"]["sha256"] != e["q"]["test_ref"]["sha256"]))
                    return same_mode and distinct_test and x["first_attempt"] and x["a"]["assistance"]=="solo" and x["g"]["passed"] and x["question"]!=e["question"]
                def after_remedy(x):
                    return remedied is not None and dt(x["submitted"])>=dt(remedied["at"])
                # Closure evidence must belong to the same question family, not a random topic neighbor.
                qmap={r["id"]:unpack(r["body"]) for r in questions}
                def family(qid):
                    seen=set()
                    while qid in qmap and qmap[qid]["variant_of"] and qid not in seen:
                        seen.add(qid); qid=qmap[qid]["variant_of"]
                    return qid
                later=[x for x in later if family(x["question"])==family(e["question"])]
                last_failure=max((j for j,x in enumerate(later) if not x["g"]["passed"] and x["a"]["assistance"]=="solo"),default=-1)
                later=later[last_failure+1:]
                v=next((x for x in later if x["q"]["role"]=="variant" and solo_check(x) and after_remedy(x)),None)
                d=next((x for x in later if v and x["q"]["role"]=="delayed" and solo_check(x) and x["question"]!=v["question"]
                        and (e["q"]["type"]!="code" or x["q"]["test_ref"]["sha256"]!=v["q"]["test_ref"]["sha256"])
                        and dt(x["submitted"])-dt(v["at"])>=timedelta(days=1)),None)
                status="closed" if d else ("await-delayed" if v else ("await-variant" if remedied else "await-remedy"))
                # Coding practice is explicitly non-certifying, but can close a practice mistake using unaided practice evidence.
                if e["q"]["type"]=="code":
                    status="practice-"+status
                mistakes.append({"attempt":e["id"],"concept":c["id"],"question":e["question"],"status":status,
                                 "due":iso(dt(v["at"])+timedelta(days=1)) if v and not d else None,
                                 "tags":e["g"]["error_tags"],"remedy":remedied})
            code_scope=any(unpack(q["body"])["type"]=="code" for q in questions if q["concept"]==c["id"])
            practice=None
            check_due=None
            if code_scope:
                level=min(level,2)
                # Public practice readiness is for planning only, never mastery certification.
                practice=0; bases=set(); seen_tests=set(); variant_at=None; transfer=False; last_pass=None
                for e in ev:
                    if e["q"]["type"]!="code":
                        continue
                    test_id=e["q"]["test_ref"]["sha256"]
                    fresh_test=test_id not in seen_tests
                    seen_tests.add(test_id)
                    if not e["g"]["passed"]:
                        if e["a"]["assistance"]=="solo":
                            practice=min(practice,2); bases.clear(); variant_at=None; transfer=False
                        continue
                    practice=max(practice,2); last_pass=dt(e["at"])
                    if e["a"]["assistance"]!="solo" or not e["first_attempt"] or not fresh_test:
                        continue
                    role=e["q"]["role"]
                    if role=="basic":
                        bases.add(test_id)
                        if len(bases)>=2: practice=max(practice,3)
                    elif role=="variant" and practice>=3 and practice<4:
                        practice=4; variant_at=dt(e["at"])
                    elif role=="transfer" and practice>=4:
                        transfer=True
                    elif role=="delayed" and practice>=4 and transfer and variant_at and dt(e["submitted"])-variant_at>=timedelta(days=1):
                        practice=5
                if last_pass:
                    check_due=iso(last_pass+timedelta(days=7))
            report.append({**unpack(c["body"]),"mastery":level,"attempts":len(ev),"mastery_basis":"public-practice-only" if code_scope else "evidence-and-self-reported-assistance",
                           "practice_progress":practice,"practice_check_due":check_due,
                           "last_evidence":ev[-1]["at"] if ev else None,
                           "stale":bool(ev and now-dt(ev[-1]["at"])>=timedelta(days=30))})
        anchors={r["id"]:r for r in questions if unpack(r["body"])["recall"] and unpack(r["body"])["review_item"]==r["id"]}
        schedule = self.lesson_status()
        if self.schedule_mode == "day":
            scheduler=Scheduler(desired_retention=0.9,enable_fuzzing=False)
            day_review_ids={row["attempt_id"] for row in self.conn.execute(
                "SELECT attempt_id FROM review_schedule_events WHERE mode='day'")}
            for item,r in anchors.items():
                card_id=int(hashlib.sha256((self.kind+"/"+self.course+"/"+item).encode()).hexdigest()[:12],16)
                card=Card(card_id=card_id,due=dt(r["created"]))
                logs=[]
                for e in events:
                    if (e["id"] not in day_review_ids or e["q"]["review_item"]!=item
                            or not self.independent(e)):
                        continue
                    when=dt(e["at"])
                    rating=Rating.Good if e["g"]["passed"] else Rating.Again
                    card,log=scheduler.review_card(card,rating,when)
                    logs.append(log.to_dict())
                cards[item]={"card":card.to_dict(),"reviews":logs,"due":iso(card.due),"is_due":card.due<=now}
        else:
            states={row["item"]:row for row in self.conn.execute("SELECT * FROM lesson_review_state")}
            lesson_event_ids={row["attempt_id"] for row in self.conn.execute(
                "SELECT attempt_id FROM review_schedule_events WHERE mode='lesson'")}
            applied_rows={row["attempt_id"]:row for row in self.conn.execute(
                "SELECT a.attempt_id,s.lesson_number,s.completed FROM lesson_review_attempts a "
                "JOIN study_sessions s ON s.id=a.session_id")}
            for item in anchors:
                state=states.get(item)
                due_lesson=state["due_lesson"] if state else schedule["current_lesson"]
                interval=state["interval"] if state else 1
                repetitions=state["repetitions"] if state else 0
                last_review=state["last_review_lesson"] if state else None
                logs=[]
                for event in events:
                    if (event["id"] not in lesson_event_ids
                            or event["q"]["review_item"] != item
                            or not self.independent(event)):
                        continue
                    applied=applied_rows.get(event["id"])
                    logs.append({
                        "lesson_number": applied["lesson_number"] if applied else None,
                        "passed": bool(event["g"]["passed"]),
                        "at": event["at"],
                        "scheduled": applied is not None,
                        "applied": bool(applied and applied["completed"] is not None),
                    })
                cards[item]={"due_lesson":due_lesson,"interval":interval,
                             "repetitions":repetitions,"last_review_lesson":last_review,
                             "reviews":logs,"is_due":due_lesson<=schedule["current_lesson"]}
        return {"kind":self.kind,"course":self.course,"schedule":schedule,
                "concepts":report,"mistakes":mistakes,
                "review_items":cards,"pending_grades":pending,
                "questions":[{"id":r["id"],"concept":r["concept"],"role":unpack(r["body"])["role"],"attempted":r["id"] in attempted} for r in questions],
                "due":[k for k,v in cards.items() if v["is_due"]],
                "formal_coding_isolation":False,
                "next":"grade pending submissions, review due items, repair open mistakes, then learn new concepts"}

    def plan(self,obj):
        keys(obj,[],["mode","minutes","exam_date","priority_concepts"])
        mode=obj.get("mode","normal")
        minutes=obj.get("minutes",60)
        if mode not in {"normal","exam"} or type(minutes) is not int or not 5<=minutes<=480:
            raise ValueError("invalid plan mode or minutes")
        priorities=obj.get("priority_concepts",[])
        if not isinstance(priorities,list) or any(not isinstance(x,str) for x in priorities):
            raise ValueError("invalid priority concepts")
        r=self.report()
        known={c["id"] for c in r["concepts"]}
        if not set(priorities)<=known:
            raise ValueError("unknown priority concept")
        days=None
        if "exam_date" in obj:
            from datetime import date
            days=(date.fromisoformat(obj["exam_date"])-self.clock().date()).days
            if days<0:
                raise ValueError("exam date is in the past")
        course_plan=load_plan(self.root,self.kind,self.course)
        order_index={}
        core_priorities=set()
        in_scope={}
        if course_plan:
            for unit in sorted(course_plan["knowledge_map"],key=lambda u:(u["order"],u["unit"])):
                for idx,cid in enumerate(unit["concepts"]):
                    order_index[cid]=(unit["order"],idx)
                    in_scope[cid]=unit["in_exam_scope"]
                    if unit["in_exam_scope"] and unit["priority"]=="core":
                        core_priorities.add(cid)
        now=dt(self.now())
        queue=[]
        def add(kind,ref,concept=None,cost=5,due=None,due_lesson=None):
            task={"action":kind,"ref":ref,"concept":concept,"minutes":cost,"due":due}
            if due_lesson is not None:
                task["due_lesson"]=due_lesson
            queue.append(task)
        for aid in r["pending_grades"]:
            add("grade",aid,cost=3)
        qmap={x["id"]:x for x in r["questions"]}
        for item in sorted(r["due"],key=lambda k:(r["review_items"][k].get("due") or "",
                                                   r["review_items"][k].get("due_lesson") or 0)):
            review=r["review_items"][item]
            if self.schedule_mode == "lesson":
                add("recall",item,qmap[item]["concept"],3,due_lesson=review["due_lesson"])
            else:
                add("recall",item,qmap[item]["concept"],3,review["due"])
        for m in r["mistakes"]:
            status=m["status"].removeprefix("practice-")
            if status=="closed": continue
            if status=="await-delayed" and (not m["due"] or dt(m["due"])>now):
                continue
            add({"await-remedy":"diagnose-and-remedy","await-variant":"new-variant",
                 "await-delayed":"delayed-retest"}[status],m["attempt"],m["concept"],8,m["due"])
        concepts_ordered=sorted(r["concepts"],key=lambda c:order_index.get(c["id"],(10**9,0))) if course_plan else r["concepts"]
        for c in concepts_ordered:
            practice=c["practice_progress"]
            progression=c["mastery"] if practice is None else practice
            if progression==0:
                add("explain",c["id"],c["id"],10)
            elif progression<3:
                add("independent-basic-practice",c["id"],c["id"],8)
            elif progression==3:
                add("new-variant",c["id"],c["id"],8)
            elif progression==4:
                add("transfer-and-delayed-check",c["id"],c["id"],10)
            elif practice is not None and c["practice_check_due"] and dt(c["practice_check_due"])<=now:
                add("periodic-code-practice",c["id"],c["id"],15,c["practice_check_due"])
            elif c["stale"]:
                add("fresh-verification",c["id"],c["id"],8)
        # Keep pending grading and overdue recall first. Exam mode changes priority,
        # never mutates FSRS ratings or due dates.
        if mode=="exam":
            rank={"grade":0,"recall":1}
            effective_priorities=set(priorities) if "priority_concepts" in obj else (core_priorities if course_plan else set(priorities))
            queue.sort(key=lambda x:(rank.get(x["action"],2),x["concept"] not in effective_priorities,not in_scope.get(x["concept"],True)))
        selected=[]; remaining=minutes
        for item in queue:
            if item["minutes"]<=remaining:
                selected.append(item); remaining-=item["minutes"]
        result={"kind":self.kind,"course":self.course,"mode":mode,"minutes":minutes,
                "schedule":r["schedule"],"days_to_exam":days,"tasks":selected,"estimated_remaining_minutes":remaining,
                "deferred_count":len(queue)-len(selected),
                "future_delayed":[{"attempt":m["attempt"],"due":m["due"]} for m in r["mistakes"] if m["due"] and dt(m["due"])>now],
                "receipt":{"concepts":len(r["concepts"]),"valid_attempts":sum(c["attempts"] for c in r["concepts"]),
                           "pending_grades":len(r["pending_grades"]),"open_mistakes":sum(not m["status"].endswith("closed") for m in r["mistakes"]),
                           "recall_due":len(r["due"]),"mastery":{c["id"]:c["mastery"] for c in r["concepts"]}},
                "formal_coding_isolation":False}
        if course_plan:
            result["master_plan"]={"revision":course_plan["revision"],"material_mode":course_plan["material_mode"],"goals":course_plan["goals"]}
        return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("kind",choices=sorted(KINDS))
    p.add_argument("course")
    p.add_argument("command",choices=["concept","freeze","question","submit","marking","grade","feedback","remedy","invalidate","report","plan","resume","check-lesson","master-plan","align","check-output","lesson-start","lesson-complete","lesson-status"])
    p.add_argument("id",nargs="?")
    p.add_argument("--input",help="JSON file within project; '-' for stdin")
    p.add_argument("--trusted-code",action="store_true",help="explicit intent to execute trusted local practice only")
    p.add_argument("--consent",help="token printed for this exact submission; required in addition to --trusted-code")
    p.add_argument("--allow-scope-change",action="store_true",help="explicit confirmation to modify protected master-plan goals or scope")
    a=p.parse_args()
    obj=None
    if a.input:
        obj=json.load(sys.stdin) if a.input=="-" else json.loads(bounded(ROOT,ROOT/a.input).read_text(encoding="utf-8-sig"))
    if a.command=="check-lesson":
        result=validate_blueprint(obj)
        print(pack(result))
        raise SystemExit(0 if result["ok"] else 2)
    if a.command=="check-output":
        result=check_output(ROOT,obj,kind=a.kind,course=a.course)
        print(pack(result))
        raise SystemExit(0 if result["ok"] else 2)
    if a.command=="master-plan":
        if obj is not None:
            result=save_plan(ROOT,a.kind,a.course,obj,allow_scope_change=a.allow_scope_change)
        else:
            loaded=load_plan(ROOT,a.kind,a.course)
            result=loaded if loaded is not None else {"exists":False,"kind":a.kind,"course":normalize_course_id(a.course)}
        print(pack(result))
        return
    if a.command=="align":
        result=align_course(ROOT,a.kind,a.course,request_overrides=obj)
        print(pack(result))
        return
    if a.command=="resume":
        result=course_history(ROOT,a.kind,a.course,datetime.now(timezone.utc).date().isoformat(),
                              new_attempts=existing_attempt_count(ROOT,a.kind,a.course))
        if result is None: raise ValueError("no imported course context")
        print(pack(result))
        return
    st=Study(ROOT,a.kind,a.course)
    try:
        if a.command in {"concept","freeze","submit"}:
            result=getattr(st,a.command)(obj)
        elif a.command in {"question","feedback","marking"}:
            result=getattr(st,a.command)(a.id)
        elif a.command=="grade":
            result=st.grade(a.id,obj,trusted=a.trusted_code,consent=a.consent)
        elif a.command=="remedy":
            result=st.remedy(a.id,obj)
        elif a.command=="invalidate":
            result=st.invalidate(a.id,obj["reason"])
        elif a.command=="plan":
            result=st.plan(obj or {})
        elif a.command=="lesson-start":
            result=st.start_lesson(a.id)
        elif a.command=="lesson-complete":
            result=st.complete_lesson(a.id)
        elif a.command=="lesson-status":
            result=st.lesson_status()
        else:
            result=st.report()
        print(pack(result))
    finally:
        st.close()
if __name__=="__main__":
    try:
        main()
    except (ValueError, OSError, sqlite3.Error, KeyError, TypeError) as e:
        print("ERROR: "+str(e),file=sys.stderr)
        raise SystemExit(2)

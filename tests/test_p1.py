from datetime import datetime, timezone, timedelta
from pathlib import Path
import json, sys, shutil, sqlite3
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from study import Study
from grade import run_public
from onboarding import save_schedule

class Clock:
    def __init__(self):
        self.t=datetime(2026,12,4,tzinfo=timezone.utc)
    def __call__(self):
        return self.t
    def advance(self,**kw):
        self.t+=timedelta(**kw)

@pytest.fixture
def env(tmp_path):
    clock=Clock()
    save_schedule(tmp_path,"professional","bio","day",confirmed=True)
    st=Study(tmp_path,"professional","bio",clock)
    st.concept({"id":"membrane","title":"Membrane transport"})
    yield st,clock,tmp_path
    st.close()

def q(st,qid,role="basic",parent=None,**kw):
    body={"id":qid,"concept":"membrane","prompt":"Fixture question "+qid,
          "source":{"kind":"ai-generated","reference":"synthetic acceptance fixture"},
          "type":"fill","answers":["ATP"],"role":role}
    if parent: body["variant_of"]=parent
    body.update(kw)
    return st.freeze(body)

def answer(st,aid,qid,value="ATP",assistance="solo",**kw):
    st.submit({"id":aid,"question":qid,"answer":value,"assistance":assistance,"confirmed":True})
    if kw.get("trusted"):
        kw["consent"]=st.consent_required(aid)
    return st.grade(aid,**kw)

def level(st):
    return st.report()["concepts"][0]["mastery"]

def test_professional_full_cycle(env):
    st,c,root=env
    assert level(st)==0
    public=q(st,"q1",recall=True)
    assert "answers" not in public and "reference_answer" not in public
    assert "q1" in st.report()["due"]
    assert not answer(st,"a1","q1","GTP")["grade"]["passed"]
    assert st.report()["mistakes"][0]["status"]=="await-remedy"
    st.remedy("a1",{"diagnosis":"confused energy source","plan":"contrast ATP and GTP","tags":["concept"]})
    c.advance(seconds=1)
    assert answer(st,"a2","q1",assistance="hinted")["grade"]["passed"]
    assert level(st)==2
    assert len(st.report()["review_items"]["q1"]["reviews"])==1
    q(st,"q2"); q(st,"q3"); c.advance(seconds=1)
    answer(st,"a3","q2"); assert level(st)==2
    answer(st,"a4","q3"); assert level(st)==3
    q(st,"v1","variant","q1"); c.advance(seconds=1)
    answer(st,"a5","v1"); assert level(st)==4
    assert st.report()["mistakes"][0]["status"]=="await-delayed"
    q(st,"t1","transfer","q1"); c.advance(seconds=1); answer(st,"a6","t1")
    q(st,"d1","delayed","q1",recall=True,review_item="q1")
    c.advance(hours=1); answer(st,"a7","d1")
    assert level(st)==4 and st.report()["mistakes"][0]["status"]=="await-delayed"
    c.advance(days=1)
    q(st,"d2","delayed","q1",recall=True,review_item="q1")
    answer(st,"a8","d2")
    assert level(st)==5 and st.report()["mistakes"][0]["status"]=="closed"
    snap=st.report()
    other=Study(root,"professional","bio",c)
    try:
        assert other.report()==snap
    finally: other.close()
    c.advance(days=3)
    q(st,"d3","delayed","q1",recall=True,review_item="q1")
    answer(st,"a9","d3","wrong")
    assert level(st)<=2
    assert st.report()["mistakes"][0]["status"]!="closed"
    assert st.feedback("a1")["grade"]["passed"] is False

def test_idempotent_and_immutable(env):
    st,c,_=env
    pub=q(st,"q1",recall=True)
    assert q(st,"q1",recall=True)==pub
    with pytest.raises(ValueError): q(st,"q1",answers=["GTP"],recall=True)
    with pytest.raises(ValueError): q(st,"q2",prompt="Fixture question q1")
    one=answer(st,"a1","q1")
    assert answer(st,"a1","q1")==one
    assert len(st.report()["review_items"]["q1"]["reviews"])==1
    with pytest.raises(ValueError): answer(st,"a1","q1","wrong")
    with pytest.raises(ValueError): st.grade("a1",{"feedback":"changed"})
    assert st.report()["concepts"][0]["attempts"]==1

def test_invalidations_and_replay(env):
    st,c,_=env
    q(st,"q1",recall=True)
    q(st,"q2",recall=True,review_item="q1")
    answer(st,"a1","q1")
    c.advance(minutes=5); answer(st,"a2","q2")
    assert level(st)==3
    assert len(st.report()["review_items"]["q1"]["reviews"])==2
    st.invalidate("q2","ambiguous prompt")
    assert level(st)==1
    assert not st.feedback("a2")["grade"]["valid"]
    assert len(st.report()["review_items"]["q1"]["reviews"])==1
    with pytest.raises(ValueError): answer(st,"a3","q2")

def test_assistance_and_pending(env):
    st,_,_=env
    q(st,"q1")
    with pytest.raises(ValueError): st.feedback("x")
    with pytest.raises(ValueError): st.submit({"id":"x","question":"q1","answer":"ATP","assistance":"solo","confirmed":False})
    st.submit({"id":"a1","question":"q1","answer":"ATP","assistance":"solo","confirmed":True})
    assert st.report()["pending_grades"]==["a1"]
    with pytest.raises(ValueError): st.feedback("a1")
    with pytest.raises(ValueError): st.grade("a1",{"points":{"x":99}})
    assert st.report()["pending_grades"]==["a1"]
    st.grade("a1")
    assert st.report()["pending_grades"]==[]
    q(st,"q2"); answer(st,"a2","q2",assistance="assisted")
    assert level(st)==2

@pytest.mark.parametrize("typ,expected,submitted,opts",[
    ("boolean",True,True,None),("multiple",["A","B"],["b","a"],["A","B","C"]),
    ("choice",["A"],"a",["A","B"]),("fill",["ATP","三磷酸腺苷"],"ＡＴＰ",None)])
def test_objective_types(env,typ,expected,submitted,opts):
    st,_,_=env
    kw={"type":typ,"answers":expected}
    if opts: kw["options"]=opts
    q(st,"q1",**kw)
    assert answer(st,"a1","q1",submitted)["grade"]["passed"]

def test_rubric_and_uncertainty(env):
    st,_,_=env
    # Rubric questions have no objective answer field.
    base={"id":"r1","concept":"membrane","prompt":"Explain the fixture mechanism",
          "type":"rubric","role":"basic","source":{"kind":"material","reference":"fixture.pdf","page":1},
          "rubric":[{"id":"a","description":"Mechanism","max":2},{"id":"b","description":"Direction","max":3}],
          "reference_answer":"Fixture reference"}
    public=st.freeze(base)
    assert "rubric" not in public
    st.submit({"id":"a1","question":"r1","answer":"partial","assistance":"solo","confirmed":True})
    with pytest.raises(ValueError): st.grade("a1",{"points":{"a":{"score":5,"evidence":"x"},"b":{"score":2,"evidence":"x"}}})
    g=st.grade("a1",{"points":{"a":{"score":2,"evidence":"mechanism present"},"b":{"score":2,"evidence":"direction partial"}},"feedback":"one point missing"})
    assert g["grade"]["score"]==4 and g["grade"]["total"]==5 and g["grade"]["passed"]
    st.freeze({**base,"id":"r2","prompt":"Different rubric fixture"})
    st.submit({"id":"a2","question":"r2","answer":"unclear","assistance":"solo","confirmed":True})
    assert not st.grade("a2",{"uncertain":True,"feedback":"cannot verify"})["grade"]["valid"]
    assert st.report()["concepts"][0]["attempts"]==1

def test_diagram_snapshot(env):
    st,_,root=env
    import base64
    raw=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=")
    p=root/"data/professional/bio/submissions/drawing.png"
    p.parent.mkdir(parents=True); p.write_bytes(raw)
    st.freeze({"id":"d","concept":"membrane","prompt":"Draw fixture","source":{"kind":"ai-generated","reference":"fixture"},"type":"diagram","role":"basic",
      "rubric":[{"id":"arrow","description":"Arrow direction","max":2}],"reference_answer":"Direction"})
    st.submit({"id":"a","question":"d","answer":"caption","assistance":"solo","confirmed":True,"artifact":p.relative_to(root).as_posix()})
    stored=json.loads(st.row("attempts","a")["body"])["artifact"]
    p.write_bytes(b"changed original")
    assert (root/stored["path"]).read_bytes()==raw
    assert st.grade("a",{"uncertain":True,"feedback":"unreadable synthetic drawing"})["grade"]["valid"] is False

def test_scope_and_transactions(env):
    st,c,root=env
    q(st,"q1")
    other=Study(root,"programming","bio",c)
    try:
        assert other.report()["concepts"]==[]
        with pytest.raises(ValueError): other.question("q1")
        with pytest.raises(ValueError): other.concept({"id":"x","title":"x","prerequisites":["missing"]})
        assert other.report()["concepts"]==[]
    finally: other.close()
    with pytest.raises(ValueError): Study(root,"professional","../escape",c)

def test_programming_full_practice(tmp_path):
    c=Clock()
    st=Study(tmp_path,"programming","python",c)
    st.concept({"id":"membrane","title":"Leap-year function"})
    src=ROOT/"resources/exercism/exercises/practice/leap"
    folder=tmp_path/"resources/exercism/exercises/practice/leap"; folder.mkdir(parents=True)
    shutil.copy2(src/"leap_test.py",folder/"leap_test.py")
    ref={"path":(folder/"leap_test.py").relative_to(tmp_path).as_posix(),"module":"leap"}
    body={"concept":"membrane","type":"code","source":{"kind":"upstream","reference":"Exercism leap"},"test_ref":ref}
    def codeq(id,role="basic",parent=None):
        obj={**body,"id":id,"prompt":"Code fixture "+id,"role":role}
        if parent:
            obj["variant_of"]=parent
            p=tmp_path/"data/programming/python/public-tests"/id/"leap_test.py"
            p.parent.mkdir(parents=True)
            value=2404 if role=="variant" else 2500
            expected="True" if role=="variant" else "False"
            p.write_text(f"from leap import leap_year\ndef test_new_boundary():\n    assert leap_year({value}) is {expected}\n")
            obj["test_ref"]={"path":p.relative_to(tmp_path).as_posix(),"module":"leap"}
        return st.freeze(obj)
    def codeanswer(id,qid,text,assistance="solo"):
        st.submit({"id":id,"question":qid,"answer":text,"assistance":assistance,"confirmed":True})
        return st.grade(id,trusted=True,consent=st.consent_required(id))
    try:
        codeq("q1")
        with pytest.raises(ValueError): st.freeze({**body,"id":"formal","prompt":"formal","role":"basic","purpose":"formal"})
        wrong=(src/"leap.py").read_text()
        right=(src/".meta/example.py").read_text()
        st.submit({"id":"a1","question":"q1","answer":wrong,"assistance":"solo","confirmed":True})
        with pytest.raises(ValueError): st.grade("a1")
        assert st.report()["pending_grades"]==["a1"]
        g=st.grade("a1",trusted=True,consent=st.consent_required("a1"))["grade"]
        assert g["score"]==0 and g["total"]==9 and not g["passed"]
        st.remedy("a1",{"diagnosis":"stub unfinished","plan":"derive leap-year rule","tags":["procedure"]})
        c.advance(seconds=1)
        assert codeanswer("a2","q1",right,"assisted")["grade"]["passed"]
        codeq("v1","variant","q1"); c.advance(seconds=1)
        assert codeanswer("a3","v1",right)["grade"]["passed"]
        assert st.report()["mistakes"][0]["status"]=="practice-await-delayed"
        codeq("d1","delayed","q1"); c.advance(days=1)
        assert codeanswer("a4","d1",right)["grade"]["passed"]
        assert st.report()["mistakes"][0]["status"]=="practice-closed"
        assert level(st)<=2 and st.report()["formal_coding_isolation"] is False
        codeq("x")
        st.submit({"id":"a5","question":"x","answer":right,"assistance":"solo","confirmed":True})
        (folder/"leap_test.py").write_text("# changed")
        with pytest.raises(ValueError): st.grade("a5",trusted=True,consent=st.consent_required("a5"))
        assert "a5" in st.report()["pending_grades"]
    finally: st.close()


def test_marking_and_plan(env):
    st,c,_=env
    q(st,"q1",recall=True)
    with pytest.raises(ValueError): st.marking("a1")
    st.submit({"id":"a1","question":"q1","answer":"GTP","assistance":"solo","confirmed":True})
    assert st.marking("a1")["reference"]==["atp"]
    p=st.plan({"mode":"exam","minutes":20,"exam_date":"2026-12-10","priority_concepts":["membrane"]})
    assert p["days_to_exam"]==6 and p["tasks"][0]["action"]=="grade"
    st.grade("a1")
    before=st.report()["review_items"]
    p=st.plan({"mode":"exam","minutes":20,"priority_concepts":["membrane"]})
    assert any(t["action"]=="diagnose-and-remedy" for t in p["tasks"])
    assert st.report()["review_items"]==before
    assert sum(t["minutes"] for t in p["tasks"])<=20

def test_concurrent_idempotency(env):
    from concurrent.futures import ThreadPoolExecutor
    st,c,root=env
    q(st,"q1",recall=True)
    def job():
        s=Study(root,"professional","bio",c)
        try: return answer(s,"a1","q1")
        finally: s.close()
    with ThreadPoolExecutor(max_workers=4) as pool:
        result=list(pool.map(lambda _:job(),range(4)))
    assert all(x==result[0] for x in result)
    assert len(st.report()["review_items"]["q1"]["reviews"])==1

def test_numpy_public_runner(tmp_path):
    s=Study(tmp_path,"programming","numpy",Clock())
    s.concept({"id":"membrane","title":"Numerical mean"})
    p=tmp_path/"data/programming/numpy/public-tests/mean_test.py"
    p.parent.mkdir(parents=True)
    p.write_text("import numpy as np\nfrom mean import mean\n\ndef test_mean():\n    np.testing.assert_allclose(mean(np.array([1.,2.,3.])),2.)\n")
    try:
        q(s,"q",type="code",test_ref={"path":p.relative_to(tmp_path).as_posix(),"module":"mean"})
        g=answer(s,"a","q","import numpy as np\ndef mean(a):\n    return np.mean(a)\n",trusted=True)
        assert g["grade"]["passed"] and g["grade"]["total"]==1
        assert level(s)<=2
    finally: s.close()

def test_wrong_family_does_not_close(env):
    st,c,_=env
    q(st,"q1"); q(st,"other")
    answer(st,"a1","q1","wrong")
    st.remedy("a1",{"diagnosis":"wrong","plan":"repair"})
    c.advance(seconds=1)
    q(st,"v","variant","other")
    answer(st,"a2","v")
    c.advance(days=2)
    q(st,"d","delayed","other")
    answer(st,"a3","d")
    assert st.report()["mistakes"][0]["status"]=="await-variant"




def test_repeated_exposed_answer_not_mastery(env):
    st,c,_=env
    q(st,"q1")
    answer(st,"a1","q1","wrong")
    c.advance(seconds=1)
    answer(st,"a2","q1")
    q(st,"q2"); c.advance(seconds=1); answer(st,"a3","q2")
    assert level(st)<3
    q(st,"q3"); c.advance(seconds=1); answer(st,"a4","q3")
    assert level(st)==3

def test_syntax_failure_is_not_fake_test_count(tmp_path):
    s=Study(tmp_path,"programming","syntax",Clock())
    s.concept({"id":"membrane","title":"Syntax"})
    p=tmp_path/"data/programming/syntax/public-tests/example_test.py"
    p.parent.mkdir(parents=True)
    p.write_text("def test_example():\n    assert True\n")
    try:
        q(s,"q",type="code",test_ref={"path":p.relative_to(tmp_path).as_posix(),"module":"example"})
        g=answer(s,"a","q","def invalid(",trusted=True)["grade"]
        assert g["valid"] and not g["passed"]
        assert g["error_tags"]==["syntax"]
        assert g["evidence"]["tests_executed"] is False
    finally: s.close()

def test_cli_persist_and_resume(tmp_path):
    import subprocess,os
    def cli(*args, obj=None):
        boot="import sys; from pathlib import Path; sys.path.insert(0,sys.argv.pop(1)); import study; study.ROOT=Path(sys.argv.pop(1)); study.main()"
        command=[sys.executable,"-B","-c",boot,str(ROOT/"scripts"),str(tmp_path),"professional","cli",*args]
        if obj is not None: command+=["--input","-"]
        p=subprocess.run(command,input=json.dumps(obj) if obj is not None else None,encoding="utf-8",capture_output=True,timeout=20,env=dict(os.environ,PYTHONIOENCODING="utf-8",PYTHONDONTWRITEBYTECODE="1"))
        assert p.returncode==0,p.stderr
        return json.loads(p.stdout)
    cli("concept",obj={"id":"c","title":"真实命令入口"})
    cli("freeze",obj={"id":"q","concept":"c","prompt":"What is two plus two?","source":{"kind":"ai-generated","reference":"CLI fixture"},"type":"fill","role":"basic","answers":["4"],"recall":True})
    assert "answers" not in cli("question","q")
    cli("submit",obj={"id":"a","question":"q","answer":"4","assistance":"solo","confirmed":True})
    assert cli("plan")["receipt"]["pending_grades"]==1
    assert cli("grade","a")["grade"]["passed"]
    assert cli("report")["concepts"][0]["attempts"]==1


def test_code_practice_progress_not_formal_mastery(tmp_path):
    c=Clock(); st=Study(tmp_path,"programming","practice-progress",c)
    st.concept({"id":"membrane","title":"Function practice"})
    def solve(qid,role,num,parent=None):
        folder=tmp_path/"data/programming/practice-progress/public-tests"/qid
        folder.mkdir(parents=True)
        test=folder/"double_test.py"
        test.write_text(f"from double import double\ndef test_value():\n    assert double({num}) == {num*2}\n")
        args={"type":"code","test_ref":{"path":test.relative_to(tmp_path).as_posix(),"module":"double"}}
        q(st,qid,role,parent,**args)
        c.advance(seconds=1)
        answer(st,"a"+qid,qid,"def double(x):\n    return x*2\n",trusted=True)
    try:
        solve("b1","basic",2)
        solve("b2","basic",3)
        assert st.report()["concepts"][0]["practice_progress"]==3
        assert any(t["action"]=="new-variant" for t in st.plan({})["tasks"])
        solve("v1","variant",4,"b1")
        solve("t1","transfer",5,"b1")
        c.advance(days=1)
        solve("d1","delayed",6,"b1")
        row=st.report()["concepts"][0]
        assert row["practice_progress"]==5 and row["mastery"]<=2
        c.advance(days=8)
        assert any(t["action"]=="periodic-code-practice" for t in st.plan({})["tasks"])
    finally: st.close()


def test_course_identity_casefold(tmp_path):
    c=Clock()
    from coach_adapter import paths
    assert paths(tmp_path,"Bio-101")==paths(tmp_path,"bio-101")
    st=Study(tmp_path,"professional","Bio-101",c)
    st.concept({"id":"membrane","title":"Same course"})
    q(st,"q1",recall=True)
    answer(st,"a1","q1")
    snapshot=st.report()
    st.close()
    other=Study(tmp_path,"professional","BIO-101",c)
    try:
        assert snapshot==other.report()
        assert other.course=="bio-101"
    finally: other.close()

def test_public_test_duplicate_hash_not_new_progress(tmp_path):
    c=Clock(); st=Study(tmp_path,"programming","dedup",c)
    st.concept({"id":"membrane","title":"Double"})
    folder=tmp_path/"data/programming/dedup/public-tests"
    folder.mkdir(parents=True)
    p=folder/"double_test.py"
    p.write_text("from double import double\ndef test_value():\n    assert double(2)==4\n")
    ref={"path":p.relative_to(tmp_path).as_posix(),"module":"double"}
    code="def double(x):\n    return x*2\n"
    try:
        for qid,assistance in [("b1","assisted"),("b2","solo"),("b3","solo")]:
            q(st,qid,type="code",test_ref=ref)
            c.advance(seconds=1)
            answer(st,"a"+qid,qid,code,assistance=assistance,trusted=True)
        assert st.report()["concepts"][0]["practice_progress"]==2
    finally: st.close()

"""Deterministic public practice judge. NOT a security sandbox or formal exam."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from coach_adapter import bounded

def sha(data):
    return hashlib.sha256(data).hexdigest()

def freeze_test(root, course, spec):
    if not isinstance(spec, dict) or set(spec) != {"path", "module"}:
        raise ValueError("test_ref requires path and module")
    module = spec["module"]
    if not isinstance(module,str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,50}",module):
        raise ValueError("invalid module")
    p = bounded(root, root/spec["path"])
    roots = [root/"resources/exercism/exercises/practice",
             root/"data/programming"/course/"public-tests"]
    if not any(p.is_relative_to(x) for x in roots) or p.name != module+"_test.py" or not p.is_file():
        raise ValueError("test must be an approved public test file")
    raw = p.read_bytes()
    if len(raw) > 200_000:
        raise ValueError("test too large")
    return {"path":p.relative_to(root).as_posix(),"module":module,"sha256":sha(raw)}

def consent_token(answer: str) -> str:
    """Token that binds an authorisation to the exact submitted bytes."""
    return sha(answer.encode("utf-8"))[:16]


def run_public(root, course, test_ref, answer, *, consent=None):
    """Run a frozen public test. Execution requires a token for these exact bytes.

    The token is not a cryptographic proof that a human approved it: a caller can
    compute it. It does make the approval explicit, tied to one submission, and
    impossible to reuse for different code.
    """
    if not isinstance(answer,str) or len(answer.encode("utf-8"))>200_000:
        raise ValueError("expected bounded source text")
    expected = consent_token(answer)
    if not isinstance(consent,str) or consent.strip().lower() != expected:
        raise ValueError(
            "learner authorisation required; after the learner approves running this exact "
            f"submission, re-run with --consent {expected}"
        )
    current = freeze_test(root,course,{k:test_ref[k] for k in ("path","module")})
    if current != test_ref:
        raise ValueError("frozen tests changed")
    try:
        compile(answer, "<submission>", "exec")
    except (SyntaxError, ValueError):
        return {"passed":0,"total":1,"test_sha256":test_ref["sha256"],
                "submission_sha256":sha(answer.encode("utf-8")),
                "mode":"trusted-public-practice","formal_isolation":False,
                "check":"syntax-compile","tests_executed":False,"error_kind":"syntax"}
    raw = (root/test_ref["path"]).read_bytes()
    if sha(raw)!=test_ref["sha256"]:
        raise ValueError("test changed while reading")
    scratch = bounded(root,root/"data/programming"/course/"judge-runs")
    scratch.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="public-",dir=scratch) as temp:
        work = Path(temp)
        module = test_ref["module"]
        (work/(module+".py")).write_text(answer,encoding="utf-8")
        (work/(module+"_test.py")).write_bytes(raw)
        (work/"pytest.ini").write_text("[pytest]\n",encoding="ascii")
        env = {k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","WINDIR","PATH","COMSPEC","SYSTEMDRIVE","PATHEXT"}}
        env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",TEMP=temp,TMP=temp)
        try:
            p = subprocess.run([sys.executable,"-B","-m","pytest","-c","pytest.ini","-q","-p","no:cacheprovider",
                                "--junitxml=report.xml",module+"_test.py"],cwd=work,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20)
        except subprocess.TimeoutExpired:
            raise ValueError("practice judge timed out; no grade committed")
        if p.returncode not in (0,1) or not (work/"report.xml").is_file():
            raise ValueError("practice judge infrastructure error; no grade committed")
        suites = ET.parse(work/"report.xml").getroot()
        if suites.tag=="testsuite":
            suites=[suites]
        else:
            suites=suites.findall("testsuite")
        counts = {k:sum(int(s.get(k,"0")) for s in suites) for k in ("tests","failures","errors","skipped")}
        if counts["tests"]<=0 or counts["errors"] or counts["skipped"] or counts["failures"]>counts["tests"]:
            raise ValueError("incomplete public test execution")
        if (p.returncode==0)!=(counts["failures"]==0):
            raise ValueError("inconsistent public test outcome")
        return {"passed":counts["tests"]-counts["failures"],"total":counts["tests"],
                "test_sha256":test_ref["sha256"],"submission_sha256":sha(answer.encode("utf-8")),
                "mode":"trusted-public-practice","formal_isolation":False}

"""Tiny local release pointer to demonstrate approve, block, rollback and recovery."""
import json
from pathlib import Path
from .evaluate import gate
from .engine import BASELINE_VERSION, CANDIDATE_VERSION, BROKEN_VERSION
ROOT=Path(__file__).resolve().parents[1]
STATE=ROOT/"reports"/"release_state.json"

def current():
    if STATE.exists(): return json.loads(STATE.read_text())["active_version"]
    return BASELINE_VERSION

def deploy(version):
    result=gate(version)
    if not result["passed"]:
        return {"deployed":False,"active_version":current(),"blocked_version":version,"reason":"Release gate failed"}
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps({"active_version":version,"previous_version":current()},indent=2))
    return {"deployed":True,"active_version":version}

def rollback():
    state=json.loads(STATE.read_text()) if STATE.exists() else {"active_version":BASELINE_VERSION}
    previous=state.get("previous_version",BASELINE_VERSION)
    STATE.write_text(json.dumps({"active_version":previous,"previous_version":state["active_version"]},indent=2))
    return {"active_version":previous,"rolled_back":True}

if __name__=="__main__":
    print("baseline:",deploy(BASELINE_VERSION))
    print("candidate:",deploy(CANDIDATE_VERSION))
    print("bad candidate:",deploy(BROKEN_VERSION))
    print("rollback:",rollback())
    print("recovery:",gate(current())["decision"])

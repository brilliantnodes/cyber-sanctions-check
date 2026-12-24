"""Ask Studio's models about real and made-up pairs of records, each case once, with the question of the contract.
usage: LIVE_KEY_DIR=<keys> python run.py <real, near, made_up, namesakes, companies, spellings, first_names or first_names_2> <output.json> [words of the case names]"""
import json
import os
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.setdefault("LIVE_KEY_DIR", str(Path.home() / "keys"))
sys.path.insert(0, str(HERE.parent))
import studio  # noqa: E402

LANES = int(os.environ.get("LANES", 3))
engine = (HERE.parents[1] / "contracts" / "cyber_sanctions_check.py").read_text()
code = (HERE / "probe_contract.py").read_text().replace("#ENGINE#", engine[engine.index("# ==== engine: begin"):engine.index("RULES = {")])
cases = [c for c in json.loads((HERE / "cases.json").read_text())[sys.argv[1]] if len(sys.argv) < 4 or any(w in c[0] for w in sys.argv[3:])]
cases = [[name, want, one, same_kind] for name, want, one, others in cases if (same_kind := [o for o in others if o["type"] == one["type"]])]     # the contract never asks about a person beside a company
roles, out, lock = [f"p{i}" for i in range(LANES)], [], threading.Lock()
studio.make_accounts("csc-prompt", roles, fund=50)


def lane(i):                                   # one probe contract for each sender: Studio runs the transactions of one contract one after the other
    _tx, where, _res = studio.deploy(roles[i], code, [])
    for name, want, one, others in cases[i::LANES]:
        t0, failed = time.time(), []
        while True:
            try:
                tx, r = studio.send(roles[i], where, "ask", [json.dumps(one), json.dumps(others)])
            except Exception as e:
                tx, r = None, {"status": "SEND_ERROR", "result": str(e)[:200], "votes": {}}
                if len(failed) < 3:                                                              # Studio did not give the answer of the models: the only case that is sent again
                    failed.append(str(e)[:120])
                    time.sleep(10)
                    continue
            break
        got = json.loads(r["result"]["answers"]) if isinstance(r["result"], dict) else {}
        want = {o["number"]: want.get(o["number"], "OPEN") for o in others}                  # '?': nobody can tell, the answer is only recorded
        bad = {k: [got.get(k), v] for k, v in want.items() if got.get(k) != v and v != "?"}
        with lock:
            out.append({"case": name, "tx": tx, "want": want, **r, "answers": got, "bad": bad, **({"studio_failed_before": failed} if failed else {})})
            Path(sys.argv[2]).write_text(json.dumps(out, indent=1, default=str))
            print("BAD" if bad else "ok ", name, r["status"], sorted((r.get("votes") or {}).values()), bad or got, round(time.time() - t0), "s", flush=True)


threads = [threading.Thread(target=lane, args=(i,)) for i in range(LANES)]
[t.start() for t in threads]
[t.join() for t in threads]
print(len(out), "cases,", sum(bool(o["bad"]) for o in out), "not as expected")

"""Deploy to Studio (studionet) with fresh throwaway accounts, then run the easy cases: readings on the real build, and whole releases on the
rehearsal build (60 seconds in place of 24 hours). Every transaction is sent once, with consensus_max_rotations=0. Only when Studio itself failed (rate limit,
time-out, a crash of its engine), or a file could not be loaded (FETCH), a step is sent again, at most twice, and every send is recorded.
Keys stay in LIVE_KEY_DIR, outside this repository. usage: python tools/deploy.py <tag>"""
import json
import os
import sys
import threading
import time
from pathlib import Path

os.environ.setdefault("LIVE_KEY_DIR", str(Path.home() / "keys"))
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rehearsal  # noqa: E402
import studio  # noqa: E402
from studio import ACCTS, _backoff, _fees, log, result, wait  # noqa: E402

CHECKS = [("31212", "LISTED_CYBER"), ("36216", "LISTED_CYBER"), ("49247", "LISTED"), ("999999", "refused: NOT_ON_LIST"), ("15084", "refused: OTHER_TYPE"), ("6863", "refused: NOT_ON_LIST")]
# (entry number, change file, expected, the blocks that must be there)
REMOVALS = [("36397", "929", "REMOVED", {"24143": ["SAME_NAME_AND_DATE", "SAME_BIRTH_DATE"]}), ("6863", "929", "REMOVED", {}), ("49463", "929", "REMOVED", {"49247": ["SAME_NUMBER"]}), ("19175", "1123", "REMOVED", {}), ("48640", "789", "REMOVED", {}),
            ("54707", "872", "REMOVED", {"57795": ["SAME_NUMBER", "SAME_NAME_AND_DATE", "SAME_BIRTH_DATE"]}), ("24143", "929", "refused: NOT_IN_FILE", {}), ("31212", "930", "refused: NO_FILE", {}), ("9639", "929", "refused: NOT_SDN", {}),
            ("52327", "929", "refused: OTHER_TYPE", {}), ("8397", "929", "REMOVED", {}), ("12751", "1116", "REMOVED", {})]          # the last two: see TWICE
TWICE = ("8397", "12751")                 # the texts of these facts are so long that an earlier build could not ask about them (runs/README.md)
# Whole releases: (entry number, change file, name, what the model must say SAME about)
GONE = [("6863", "929", "HIGUERA GUERRERO, Ismael", ""), ("12487", "1116", "RODRIGUEZ OLIVERA, Miguel", ""), ("34558", "884", "SECHIN, Ivan Igorevich", ""), ("40205", "1123", "KIM, Myong Chol", ""),
        ("52293", "929", "SECOND ACADEMY OF NATURAL SCIENCES FOREIGN AFFAIRS BUREAU", "11599"), ("8378", "1046", "JASIM, Latif Nusayyif", "7860")]


def send(role, addr, fn, args):
    c, a = ACCTS[role]
    fees = _backoff(lambda: _fees(c, a, addr, fn, args, 0), "fee estimate", False)
    tx = _backoff(lambda: c.write_contract(address=addr, function_name=fn, args=args, fees=fees, consensus_max_rotations=0), fn)
    return tx, result(wait(c, tx))


def put(code):
    c, a = ACCTS["owner"]
    fees = _backoff(lambda: _fees(c, a), "fee estimate", False)
    tx = _backoff(lambda: c.deploy_contract(code=code, args=[], fees=fees, consensus_max_rotations=0), "deploy")
    r = wait(c, tx)
    addr = (r.get("data") or {}).get("contract_address") or r.get("to_address") or r.get("recipient")
    log(f"deployed {addr} {result(r)['status']} {result(r)['execution']}")
    return addr, tx


def main():
    tag = sys.argv[1]
    accts = studio.make_accounts(f"csc-{tag}", ["owner", "payer", "person", "payer2", "person2"], fund=100)
    addr, tx = put((ROOT / "contracts" / "cyber_sanctions_check.py").read_text())
    addr2, tx2 = put(rehearsal.build())
    out = {"tag": tag, "address": addr, "deploy_tx": tx, "rehearsal_address": addr2, "rehearsal_tx": tx2, "accounts": accts, "started": studio.utc(), "cases": [], "views": []}
    lock = threading.Lock()

    def save():
        (ROOT / "runs" / f"easy-{tag}.json").write_text(json.dumps(out, indent=1, default=str))

    def step(role, where, fn, args, want, extra=None, left=2):
        """One transaction. want: the outcome, or 'refused: ' and the words of the refusal. extra: a check of the whole answer."""
        t0 = time.time()
        try:
            t, res = send(role, where, fn, args)
        except Exception as e:
            t, res = None, {"status": "SEND_ERROR", "result": str(e)[:300], "votes": {}}
        got = res.get("result")
        text = str(got.get("outcome") or got.get("status") or got.get("answers")) if isinstance(got, dict) else str(got)[:400]
        good = res["status"] == "ACCEPTED" and (text == want if not want.startswith("refused") else not isinstance(got, dict) and want[9:] in text) and (extra is None or bool(isinstance(got, dict) and extra(got)))
        broken = res["status"] in ("SEND_ERROR", "LEADER_TIMEOUT", "VALIDATORS_TIMEOUT", "CANCELED") or "enVM crashed" in text or "FETCH:" in text
        with lock:
            out["cases"].append({"contract": where, "call": fn, "args": args, "want": want, "ok": good, "failed_outside": broken, "tx": t, "at": studio.utc(), "seconds": round(time.time() - t0), **res})
            save()
            log(f"{'ok ' if good else 'OUTSIDE' if broken else 'BAD'} {fn} {str(args)[:70]} -> {res['status']} {text[:110]} {sorted((res.get('votes') or {}).values())} {round(time.time() - t0)} s")
        if broken and left:
            time.sleep(45)
            return step(role, where, fn, args, want, extra, left - 1)
        return got if isinstance(got, dict) and res["status"] == "ACCEPTED" else {}

    def look(where, fn, args, want, pick):
        got = studio.view(where, fn, args)
        with lock:
            out["views"].append({"contract": where, "view": fn, "args": args, "want": want, "ok": pick(got) == want, "result": got})
            save()
            log(f"{'ok ' if pick(got) == want else 'BAD'} view {fn} {str(args)[:60]} -> {pick(got)}")
        return got

    def real():
        """The README's example and other readings."""
        first = [step("payer", addr, "check", [n], want).get("fact_id", 0) for n, want in CHECKS][0]
        step("payer", addr, "open_hold", [first, "SOUTHFRONT", "invoice 1", accts["person"]], "OPEN")
        look(addr, "payment", [accts["payer"], "invoice 1"], "HOLD", lambda r: r["answer"])
        look(addr, "hold_file", [1], ["NOT_READ_AS_REMOVED"], lambda r: r["missing"])
        facts = {n: step("payer", addr, "read_removal", [n, p], want, None if want != "REMOVED" else lambda g, b=blocks: {x["number"]: x["blocks"] for x in g["neighbours"] if x["blocks"]} == b).get("fact_id", 0) for n, p, want, blocks in REMOVALS}
        for n in ("6863",) + TWICE:
            step("person", addr, "ask_model", [n, ""], "MODEL_OPEN")
        for n in TWICE:
            size = len(json.dumps(studio.view(addr, "get_fact", [facts[n]]), sort_keys=True))
            log(f"stored text of fact {facts[n]}: {size} characters, {size % 32} more than a multiple of 32")
        step("payer", addr, "open_hold", [facts["6863"], "HIGUERA GUERRERO, Ismael", "invoice 2", accts["person"]], "OPEN")
        h = look(addr, "hold_file", [2], ["NOT_READ_TWICE_24_HOURS_APART", "NOT_READ_SINCE_THE_HOLD"], lambda r: r["missing"])
        step("person", addr, "release", [2, ", ".join(n["number"] for n in h["neighbours"]), "easy case"], "refused: not released: NOT_READ_TWICE_24_HOURS_APART")
        step("payer", addr, "open_hold", [facts["36397"], "USTINOV, Vladimir Vasilyevich", "invoice 3", accts["person"]], "OPEN")
        look(addr, "hold_file", [3], True, lambda r: "SAME_NAME_AND_DATE:24143" in r["missing"])
        step("person", addr, "keep", [1, "easy case"], "KEPT")
        look(addr, "payment", [accts["payer"], "invoice 1"], "KEPT", lambda r: r["why"])

    def releases():
        """On the rehearsal build: removed, held, asked, read again, compared, released. The last two are duplicates that only the model can see."""
        holds = {}
        for n, p, name, same in GONE:
            f = step("payer2", addr2, "read_removal", [n, p], "REMOVED")
            holds[n] = step("payer2", addr2, "open_hold", [f.get("fact_id", 0), name, "payment " + n, accts["person2"]], "OPEN").get("hold_id", 0)
            step("person2", addr2, "ask_model", [n, ""], "MODEL_SAME" if same else "MODEL_OPEN", lambda g, s=same: [k for k, v in g["answers"].items() if v == "SAME"] == ([s] if s else []))
        for n, p, name, same in GONE:
            step("payer2", addr2, "read_removal", [n, p], "REMOVED")
            still = ["MODEL_SAYS_SAME:" + same] if same else []
            h = look(addr2, "hold_file", [holds[n]], still, lambda x: x["missing"])
            if n == "12487":                                                               # a person with a company among the neighbours, which the model is not asked about
                look(addr2, "hold_file", [holds[n]], {"LOS GUEROS": "OTHER_KIND"}, lambda x: {k["name"]: k["model"] for k in x["neighbours"] if k["model"] != "OPEN"})
            numbers = ", ".join(x["number"] for x in h["neighbours"])
            if n == GONE[0][0]:
                step("person2", addr2, "release", [holds[n], numbers.rsplit(", ", 1)[0], "one is missing"], "refused: compare the payee with every neighbour")
            step("person2", addr2, "release", [holds[n], numbers, "rehearsal: compared all of them"], "refused: not released: " + still[0] if still else "RELEASED")
            look(addr2, "payment", [accts["payer2"], "payment " + n], "HOLD" if still else "RELEASED", lambda x: x["answer"])

    th = [threading.Thread(target=f) for f in (real, releases)]
    [t.start() for t in th]
    [t.join() for t in th]
    out["totals"], out["rehearsal_totals"] = studio.view(addr, "totals", []), studio.view(addr2, "totals", [])
    save()
    sent = [c for c in out["cases"] if not c["failed_outside"]]
    log(f"{len(out['cases']) - len(sent)} sends failed outside the contract. {sum(c['ok'] for c in sent)} of {len(sent)} steps and {sum(v['ok'] for v in out['views'])} of {len(out['views'])} views as expected")


if __name__ == "__main__":
    main()

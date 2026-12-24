"""What do the contract's rules say about real removals? This runs the contract's own code on your computer: no network and no Studio.

python tools/removals.py <SDN.XML> <folder with change files, each named <publication number>.xml> <output.json>
    every person or company that a change file removes from the SDN List, against the whole list, as read_removal() does it
python tools/removals.py <SDN.XML> <output.json>
    every person and company on the list, one after the other, as if the Treasury had removed it now: how often does a rule about names, dates and places block it because of another entry?"""
import copy
import json
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
E, FILES, LIST = {}, {}, []


def load(whole, folder=None):
    """The contract's engine, with the whole list read only once."""
    src = (ROOT / "contracts" / "cyber_sanctions_check.py").read_text()
    exec(compile(src[src.index("# ==== engine: begin"):src.index("# ==== engine: end")], "engine", "exec"), E)
    date, entries = E["read_list"](Path(whole).read_text(encoding="utf-8"))
    LIST.extend([date, entries, E["Nearness"]({n: e for n, e in entries.items() if e[0] in E["PARTIES"]})])
    E.update(read_list=lambda text: (date, entries), Nearness=lambda parties: LIST[2])
    if folder:
        FILES.update({p.stem: p.read_text(encoding="utf-8") for p in Path(folder).glob("*.xml")})


def removal(todo):
    publication, number = todo
    r = E["look_at_removal"](lambda url: (200, "" if url == E["LIST_FILE"] else FILES[publication]), number, publication)
    if r["state"] != "REMOVED":
        return publication, number, r["state"], None
    near = [{"number": n["number"], "name": n["record"]["names"][0], "score": n["score"], "blocks": n["blocks"], "fits": n["fits"], "shared": n["shared"]} for n in r["neighbours"]]
    return publication, number, "REMOVED", {"change_file": publication, "published": r["published"], "name": r["removed"]["names"][0], "type": r["removed"]["type"], "neighbours": near}


def without(near, number):
    """The same Nearness as for a list that never had this entry: its words count for one entry less, and the words that only this entry has are gone."""
    mine = {w for name in near.names[number] for w in name}
    gone = {w for w in mine if len(near.having[w]) == 1}
    less = copy.copy(near)
    less.names = {n: names for n, names in near.names.items() if n != number}
    less.having = {w: [n for n in numbers if n != number] if w in mine else numbers for w, numbers in near.having.items() if w not in gone}
    less.total = len(less.names)
    less.rarest = less.total.bit_length()
    less.weights = {w: (less.total // len(numbers)).bit_length() for w, numbers in less.having.items()}
    less.known = {w: {v: x for v, x in near.alike(w).items() if v not in gone} for w in mine}
    return less


def as_if_removed(number):
    """The five nearest names and every entry with the same name, as neighbours() chooses them. Numbers are left out: a row of the whole list does not say whether it is a paper."""
    entries, near = LIST[1], without(LIST[2], number)
    record, scores = E["list_record"](entries[number][2]), near.scores(set(entries[number][1]))
    chosen = set(sorted(scores, key=lambda n: (-scores[n], int(n)))[:E["NEAREST"]])
    chosen |= {n for name in entries[number][1] if len(name) >= 2 for n in SAME[name]} - {number}
    found = {n: E["blocks_between"](record, E["list_record"](entries[n][2]), False) for n in sorted(chosen, key=int)}
    return number, record["type"], {n: b for n, b in found.items() if b}


SAME = {}


def main():
    whole, *folder, out = sys.argv[1:]
    load(whole, *folder)
    if folder:
        found = sorted({(int(p), int(n)) for p, text in FILES.items() for n in re.findall(r'<entity id="([0-9]+)" action="remove">', text)})
        with ProcessPoolExecutor(4, mp_context=get_context("fork")) as pool:
            rows = list(pool.map(removal, [(str(p), str(n)) for p, n in found], chunksize=8))
        states = Counter(r[2] for r in rows)
        last = {n: r for _p, n, _s, r in rows if r}                              # of several removals of one entry the newest
        blocked = [n for n, r in last.items() if any(x["blocks"] for x in r["neighbours"])]
        result = {"list": LIST[0], "change_files": len(FILES), "answers": dict(states), "entries": len(last), "with_a_block": len(blocked), "blocked": {n: last[n] for n in blocked},
                  "all": {n: [r["change_file"], r["name"], {x["number"]: [x["score"], x["blocks"]] for x in r["neighbours"]}] for n, r in last.items()}}
    else:
        parties = sorted((n for n, e in LIST[1].items() if e[0] in E["PARTIES"]), key=int)
        for n in parties:
            for name in LIST[1][n][1]:
                SAME.setdefault(name, []).append(n)
        with ProcessPoolExecutor(4, mp_context=get_context("fork")) as pool:
            rows = list(pool.map(as_if_removed, parties, chunksize=16))
        names = lambda n: E["list_record"](LIST[1][n][2])["names"][0]
        result = {"list": LIST[0], "entries": dict(Counter(t for _n, t, _b in rows)), "with_a_block": dict(Counter(t for _n, t, b in rows if b)),
                  "pairs_by_blocks": dict(Counter({frozenset((n, m)): " ".join(b) for n, _t, found in rows for m, b in found.items()}.values())),
                  "pairs": [[n, names(n), m, names(m), b] for n, _t, found in rows for m, b in found.items()]}
    Path(out).write_text(re.sub(r"\n {3,}", " ", json.dumps(result, indent=1, ensure_ascii=False)))          # one line for each entry
    print({k: v for k, v in result.items() if k not in ("blocked", "all", "pairs")})


if __name__ == "__main__":
    main()

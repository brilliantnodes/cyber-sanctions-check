"""How often is a name that is very alike among the five nearest? The list itself has the test: many entries have several names. One name of an entry stays on the list, alone,
and the entry with all its other names is taken as the removed one. usage: python tools/spellings.py <SDN.XML, the whole list of the Treasury> <output.json>"""
import difflib
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED, PAIRS, ALIKE = 2612, 600, 0.85
E, ENTRIES = {}, {}


def load(path):
    src = (ROOT / "contracts" / "cyber_sanctions_check.py").read_text()
    exec(compile(src[src.index("# ==== engine: begin"):src.index("# ==== engine: end")], "engine", "exec"), E)
    ENTRIES.update({n: e for n, e in E["read_list"](Path(path).read_text(encoding="utf-8"))[1].items() if e[0] in E["PARTIES"]})


def pairs():
    """(entry number, the name that stays, the other names): the closest of the others is at least 0.85 alike, but not equal (difflib, words in alphabetical order)."""
    rnd, out = random.Random(SEED), []
    text = lambda name: " ".join(sorted(name))
    for number in rnd.sample(sorted(ENTRIES), len(ENTRIES)):
        names = [n for n in ENTRIES[number][1] if n]
        if len(names) > 1:
            stays = rnd.choice(names)
            others = [n for n in names if n != stays]
            if len(stays) > 1 and any(text(n) != text(stays) and difflib.SequenceMatcher(None, text(n), text(stays)).ratio() >= ALIKE for n in others) and all(text(n) != text(stays) for n in others):
                out.append((number, stays, others))
                if len(out) == PAIRS:
                    break
    return out


def one(pair):
    number, stays, others = pair
    xml = f"<sdnEntry><uid>{number}</uid><lastName>{' '.join(stays)}</lastName><sdnType>{ENTRIES[number][0]}</sdnType></sdnEntry>"
    removed = {"number": number, "type": ENTRIES[number][0], "names": [" ".join(n) for n in others], "rows": [], "papers": []}
    found = E["neighbours"](removed, [], {**ENTRIES, number: (ENTRIES[number][0], [stays], xml)}, [])
    return number, " ".join(stays), [" ".join(n) for n in others], next((i + 1 for i, n in enumerate(found) if n["number"] == number), 0)


if __name__ == "__main__":
    load(sys.argv[1])
    with ProcessPoolExecutor(4, initializer=load, initargs=(sys.argv[1],)) as pool:
        done = list(pool.map(one, pairs(), chunksize=5))
    missed = [d for d in done if not d[3]]
    Path(sys.argv[2]).write_text(json.dumps({"pairs": len(done), "among the five": len(done) - len(missed), "first of the five": sum(d[3] == 1 for d in done), "missed": [d[:3] for d in missed],
                                             "all": [[d[0], d[1], d[3]] for d in done]}, ensure_ascii=False, indent=0))
    print(len(done), "pairs,", len(done) - len(missed), "among the five,", sum(d[3] == 1 for d in done), "first. Missed:", *(d[:3] for d in missed), sep="\n")

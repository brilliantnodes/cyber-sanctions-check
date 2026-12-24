"""The measure of get_rules() (words, likeness, score, nearest), written a second time from its text and not from the contract's code."""
import re
import unicodedata

from .common import *  # noqa

FAMILY = {"q": "k", "c": "k", "x": "s", "z": "s", "b": "f", "p": "f", "v": "f", "d": "t", "j": "g"}


def split(name):
    s = "".join(c for c in unicodedata.normalize("NFD", name.translate(str.maketrans("\u0141\u0142\u00d8\u00f8\u0110\u0111\u0131", "LlOoDdi"))) if not unicodedata.combining(c)).lower()
    s = re.sub("['`\u2018\u2019\u02bc]", "", s)
    out = "".join(c if c.isalnum() or c == "." else " " for c in s)
    while re.search(r"(^| |\.|\0)([^\W\d_])\.(?=[^\W\d_](\.| |$))", out):
        out = re.sub(r"(^| |\.|\0)([^\W\d_])\.(?=[^\W\d_](\.| |$))", lambda m: m[1] + m[2] + "\0", out, count=1)
    return out.replace("\0", "").replace(".", " ").split()


def bigrams(w):
    w = "<" + w + ">"
    return {w[i] + w[i + 1] for i in range(len(w) - 1)}


def sounds(w):
    out = ""
    for c in w:
        c = "" if c in "aeiouhwy" else FAMILY.get(c, c)
        out += c if out[-1:] != c else ""
    return out


def likeness(a, b):
    if a == b:
        return 100
    if min(len(a), len(b)) < 3:
        return 0
    dice = lambda x, y: 200 * len(bigrams(x) & bigrams(y)) // (len(bigrams(x)) + len(bigrams(y)))
    x = dice(a, b) if min(len(sounds(a)), len(sounds(b))) < 2 else (dice(a, b) + dice(sounds(a), sounds(b))) // 2
    return x if x >= 40 else 0


def ranking(whole, names):
    """[(entry number, score)] of all entries with a score above 0, the nearest first. whole: {entry number: names as printed}."""
    listed, having = {n: [set(split(x)) for x in xs] for n, xs in whole.items()}, {}
    for n, xs in listed.items():
        for w in set().union(*xs):
            having.setdefault(w, set()).add(n)
    top, heavy, best = len(listed).bit_length(), {w: (len(listed) // len(h)).bit_length() for w, h in having.items()}, {}
    for name in names:
        like = {a: {b: v for b in having for v in [likeness(a, b)] if v} for a in set(split(name))}
        weight = {a: heavy[a] if a in having else max([heavy[b] for b in like[a]], default=top) for a in like}
        for n, xs in listed.items():
            for x in xs:
                total, used = 0, set()
                for v, a, b in sorted(((like[a][b] * min(weight[a], heavy[b]), a, b) for a in like for b in x if b in like[a]), reverse=True):
                    if ("1", a) not in used and ("2", b) not in used:
                        total, used = total + v, used | {("1", a), ("2", b)}
                best[n] = max(best.get(n, 0), 2 * total // (sum(weight.values()) + sum(heavy[b] for b in x) + top))
    return sorted(((n, v) for n, v in best.items() if v), key=lambda f: (-f[1], int(f[0])))


def test_the_published_measure_gives_every_stored_score(E):
    whole = {n: E.list_record(e[2])["names"] for n, e in E.read_list(REAL)[1].items() if e[0] in E.PARTIES}
    seen = more = 0
    for publication in ("789", "872", "884", "929", "1039", "1046", "1116", "1123"):
        for number in re.findall(r'<entity id="(\d+)" action="remove"', change(publication)):
            r = E.look_at_removal(lambda url: (200, change(publication) if "changes" in url else the_list(date="12/18/2026")), number, publication)
            if r["state"] == "REMOVED":
                got, want = [(n["number"], n["score"]) for n in r["neighbours"]], ranking(whole, r["removed"]["names"])
                extra = [g for g in got if g not in want[:5]]
                assert want[:5] == [g for g in got if g in want[:5]] and got == sorted(got, key=lambda g: (-g[1], int(g[0]))), (publication, number)
                assert all(g[1] == dict(want).get(g[0], 0) for g in extra) and all(n["shared"] or {frozenset(split(x)) for x in n["record"]["names"]} & {frozenset(split(x)) for x in r["removed"]["names"]} for n in r["neighbours"] if (n["number"], n["score"]) in extra), (publication, number)
                seen, more = seen + 1, more + len(extra)
    assert seen >= 20
    for name in ("NUTRISHOP, S.A.", "TDPMOLDS", "SMILE WALLET LTD", "ZVEZDO CHKA", "J.P. O'Neil-Smith", "LTD LTD Company", "AHMED, Ahmed", "K. K. LIMITED", "3D.RU/ZD.RU", "\u041e\u041e\u041e \u0410\u041b\u042c\u0424\u0410", "LI, Yi", "\u0141ODZ S.A."):
        got = E.neighbours({"names": [name], "rows": [], "papers": [], "type": "Entity"}, [], E.read_list(REAL)[1])
        want = ranking(whole, [name])
        assert [(n["number"], n["score"]) for n in got] == (want[:5] if len(want) >= 5 else []), name

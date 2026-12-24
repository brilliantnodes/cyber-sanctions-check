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


def likeness(a, b, least):
    if a == b:
        return 100
    if min(len(a), len(b)) < 3:
        return 0
    dice = lambda x, y: 200 * len(bigrams(x) & bigrams(y)) // (len(bigrams(x)) + len(bigrams(y)))
    x = dice(a, b) if min(len(sounds(a)), len(sounds(b))) < 2 else (dice(a, b) + dice(sounds(a), sounds(b))) // 2
    return x if x >= least else 0


def five(whole, names):
    """[(entry number, score)] of the five nearest. whole: {entry number: names as printed}."""
    listed = {n: [split(x) for x in xs] for n, xs in whole.items()}
    having = {}
    for n, xs in listed.items():
        for w in {w for x in xs for w in x}:
            having.setdefault(w, set()).add(n)
    top = len(listed).bit_length()
    heavy = lambda w: (len(listed) // len(having[w])).bit_length()

    def ranking(least, everything):
        found = {}
        for name in names:
            w = split(name)
            tries = [w] + [w[:i] + [w[i] + w[i + 1]] + w[i + 2:] for i in range(len(w) - 1) if w[i] + w[i + 1] in having]
            tries += [w[:i] + [x[:k], x[k:]] + w[i + 1:] for i, x in enumerate(w) if x not in having for k in range(3, len(x) - 2) if x[:k] in having and x[k:] in having]
            for t in tries:
                like = {a: {b: v for b in having for v in [likeness(a, b, least)] if v} for a in set(t)}
                weight = {a: heavy(a) if a in having else max([heavy(b) for b in like[a]], default=top) for a in like}
                known = sorted(a for a in like if like[a])
                first = next((a for a in known if weight[a] == max(weight[b] for b in known)), None)
                look = {n for a in like for b in like[a] if everything or a == first or 40 * len(having[b]) < len(listed) for n in having[b]}
                for n in look:
                    for x in listed[n]:
                        products = sorted(((like[a][b] * min(weight[a], heavy(b)), a, b) for a in like for b in set(x) if b in like[a]), reverse=True)
                        total, used = 0, set()
                        for v, a, b in products:
                            if ("1", a) not in used and ("2", b) not in used:
                                total, used = total + v, used | {("1", a), ("2", b)}
                        found[n] = max(found.get(n, 0), 2 * total // (sum(weight.values()) + sum(heavy(b) for b in set(x)) + top))
        return sorted(found.items(), key=lambda f: (-f[1], int(f[0])))

    first = ranking(50, False)
    if len(first) < 5:
        first += [f for f in ranking(1, True) if f[0] not in dict(first)]
    return first[:5]


def test_the_published_measure_gives_the_stored_five(E):
    whole = {n: E.list_record(e[2])["names"] for n, e in E.read_list(REAL)[1].items() if e[0] in E.PARTIES}
    seen = 0
    for publication in ("789", "872", "884", "929", "1039", "1046", "1116", "1123"):
        for number in re.findall(r'<entity id="(\d+)" action="remove"', change(publication)):
            r = E.look_at_removal(lambda url: (200, change(publication) if "changes" in url else the_list(date="12/18/2026")), number, publication, [])
            if r["state"] == "REMOVED":
                seen += 1
                got = [(n["number"], n["score"]) for n in r["neighbours"]]
                want = five(whole, r["removed"]["names"])
                assert [g for g in got if g in want] == want and all(n["shared"] or n["blocks"] for n in r["neighbours"] if n["number"] not in dict(want)), (publication, number)
    assert seen >= 20
    for name in ("NUTRISHOP, S.A.", "TDPMOLDS", "SMILE WALLET LTD", "ZVEZDO CHKA", "J.P. O'Neil-Smith"):
        got = E.neighbours({"names": [name], "rows": [], "papers": [], "type": "Entity"}, [], E.read_list(REAL)[1], [])
        assert [(n["number"], n["score"]) for n in got] == five(whole, [name]), name

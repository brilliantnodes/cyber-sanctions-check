# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

"""Cyber Sanctions Check: hold a payment until a removal from the US Treasury's sanctions list has been compared with the whole list.

Brilliant Nodes, December 2026. Research only: not legal advice and not a full sanctions check. Test GEN only.

The Treasury sometimes removes an entry although the party stays on the list under another entry number. So a removal alone does
not end a hold here. The contract reads two data files of the Treasury: the change file that removes the entry, and the whole
SDN List. Code compares the removed entry with every person and company that is still listed, stores the nearest ones with what fits,
and blocks a release when one of them can be the same party by a fixed rule. No model is asked: every validator loads both files itself
and works out everything again. A named person must type the entry number of every neighbour before the payment is released. The rules
are in get_rules().
"""

from genlayer import *

# ==== engine: begin (pure Python, no GenLayer imports; the tests execute this block directly) ====
import hashlib
import html
import json
import re
import unicodedata

HOST = "https://sanctionslistservice.ofac.treas.gov/"
LIST_FILE = HOST + "api/PublicationPreview/exports/SDN.XML"
CHANGE_FILE = HOST + "changes/"
WAIT = 86400                # seconds between the first and the last reading of a removal
FRESH = 86400               # how old the last reading may be, and how long a release lasts
NEAREST = 5
LIKE = 40                   # below this likeness two words have nothing in common
MAX_NEIGHBOURS = 40
MAX_NAME = 350
MAX_NOTE = 300
MAX_REF = 80
TYPES = ("Individual", "Entity", "Vessel", "Aircraft")
PARTIES = ("Individual", "Entity")          # a payee is a person or a company; ships and aircraft are not compared
WALLET = "Digital Currency Address"
CONTACTS = ("Website", "Email Address", "Phone Number")
FOUNDED = "Organization Established Date"
MIN_NUMBER = 5              # letters and digits that a number must have to be compared
FEATURE_ROWS = {"Birthdate": "born", "Place of Birth": "place of birth", "Nationality Country": "nationality", "Citizenship Country": "citizenship"}
WHY_NOT = {
    "FETCH": "a file of the Treasury could not be loaded just now",
    "LAYOUT": "a file of the Treasury does not have the form that this contract knows",
    "NOT_ON_LIST": "the SDN List has no entry with this number now; that says nothing about any party",
    "OTHER_TYPE": "this entry is a ship or an aircraft; this contract is about persons and companies",
    "NO_FILE": "the Treasury has no change file with this publication number",
    "NOT_IN_FILE": "this change file does not remove this entry number, or has it more than once",
    "NOT_SDN": "this change file removes the entry from another list, not from the SDN List",
    "OLD_LIST": "the whole list that was loaded is older than this change file",
    "TOO_FEW": "fewer than five persons and companies on the list have a score above 0, so there are no five nearest names to compare",
    "TOO_MANY": "there would be more than 40 neighbours: the nearest names, and all entries that share a number or a name with this one"}


# ---- text


def tidy(text: str) -> str:
    return " ".join(html.unescape(text).split())


def letters(text: str) -> str:
    """Only the letters and digits of a number, in small letters: 77-123456 and 77123456 are the same."""
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())


APOSTROPHES = str.maketrans("", "", "'`\u00b4\u2018\u2019\u201b\u2032\u2035\uff07" + "".join(map(chr, range(0x02B9, 0x02D0))))
STROKES = str.maketrans("\u0141\u0142\u00d8\u00f8\u0110\u0111\u0131", "LlOoDdi")
INITIALS = re.compile(r"(?<![^\W_])([^\W\d_])\.(?=[^\W\d_](?![^\W_]))")


def words(name: str) -> tuple:
    """The words of a name, in order, without capitals and accents. Apostrophes, and a point between two single letters, are left out: S.A. is SA. Every other sign divides words."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", name.translate(APOSTROPHES)) if unicodedata.category(c) != "Mn").translate(STROKES).casefold()
    return tuple("".join(c if c.isalnum() else " " for c in INITIALS.sub(r"\1", plain)).split())


def form(name: str) -> tuple:
    """A name as this contract compares it, everywhere: its different words, in the order of the alphabet. The order in the name does not count, and a word that stands in it twice counts once."""
    return tuple(sorted(set(words(name))))


def number_ok(text, most: int) -> bool:
    return isinstance(text, str) and text.isascii() and text.isdigit() and 1 <= len(text) <= most and text[0] != "0"


def numbers_in(text) -> list:
    """Entry numbers separated by commas. [] when anything else stands there or a number stands there twice."""
    found = [x.strip() for x in text.split(",")] if isinstance(text, str) else []
    return found if all(number_ok(x, 7) for x in found) and len(set(found)) == len(found) else []


# ---- the Treasury's files

TOKEN = re.compile(r"<(/?)([A-Za-z0-9_]+)((?: [A-Za-z:]+=\"[^\"<>]*\")*) ?(/?)>|([^<>]+)")


def tree(xml: str) -> list:
    """One XML element as [tag, attributes, text, children]. Anything that does not fit exactly raises ValueError."""
    root = ["", {}, "", []]
    stack, at = [root], 0
    for m in TOKEN.finditer(xml):
        if m.start() != at:
            raise ValueError("xml")
        at = m.end()
        end, tag, attributes, alone, text = m.groups()
        if text is not None:
            stack[-1][2] += text
        elif end:
            if stack[-1][0] != tag:
                raise ValueError("xml")
            stack.pop()
        else:
            node = [tag, dict(re.findall(r'([A-Za-z:]+)="([^"]*)"', attributes)), "", []]
            stack[-1][3].append(node)
            if not alone:
                stack.append(node)
    if at != len(xml) or len(stack) != 1 or len(root[3]) != 1 or root[2].strip():
        raise ValueError("xml")
    return root[3][0]


def inner(node: list, *path) -> list:
    """All elements at the end of this path."""
    found = [node]
    for tag in path:
        found = [child for n in found for child in n[3] if child[0] == tag]
    return found


def value(node: list, *path) -> str:
    found = inner(node, *path)
    return tidy(found[0][2]) if found else ""


def full_name(last: str, first: str) -> str:
    return ", ".join(x for x in (last, first) if x)


def label(text: str) -> str:
    return text.rstrip(" :-")


def list_record(xml: str) -> dict:
    """One entry of the whole list. Left out are the inner numbers of its fields, the kind of an alias, the marks of a main entry, and the dates of issue and expiry."""
    e = tree(xml)
    name = lambda n: full_name(value(n, "lastName"), value(n, "firstName"))
    rows = [[kind, value(x, field)] for kind, path, field in (
        ("born", ("dateOfBirthList", "dateOfBirthItem"), "dateOfBirth"), ("place of birth", ("placeOfBirthList", "placeOfBirthItem"), "placeOfBirth"),
        ("nationality", ("nationalityList", "nationality"), "country"), ("citizenship", ("citizenshipList", "citizenship"), "country")) for x in inner(e, *path)]
    parts = ("address1", "address2", "address3", "city", "stateOrProvince", "postalCode", "country")
    rows += [["address", ", ".join(x for x in (value(a, p) for p in parts) if x)] for a in inner(e, "addressList", "address")]
    rows += [[kind, value(e, field)] for kind, field in (("title", "title"), ("remark", "remarks")) if value(e, field)]
    return {"number": value(e, "uid"), "type": value(e, "sdnType"), "names": [name(e)] + [name(a) for a in inner(e, "akaList", "aka")],
            "programs": [tidy(p[2]) for p in inner(e, "programList", "program")], "rows": rows,
            "papers": [[label(value(x, "idType")), value(x, "idNumber"), value(x, "idCountry")] for x in inner(e, "idList", "id")]}


def change_record(xml: str) -> tuple:
    """(one entry of a change file, in the same form, with what it is linked to; the numbers that code looks for as [type, number, country, is it a paper?])"""
    e = tree(xml)
    names = []
    for n in inner(e, "names", "name"):
        for t in inner(n, "translations", "translation"):
            other = value(n, "isPrimary") != "true" or value(t, "isPrimary") != "true"
            names.append((other, full_name(value(t, "formattedLastName"), value(t, "formattedFirstName"))))
    features = [[label(value(f, "type")), value(f, "value"), ""] for f in inner(e, "features", "feature")]
    papers = [[label(value(d, "type")), value(d, "documentNumber"), value(d, "issuingCountry")] for d in inner(e, "identityDocuments", "identityDocument")]
    rows = [[FEATURE_ROWS[f[0]], f[1]] for f in features if f[0] in FEATURE_ROWS]
    features = [f for f in features if f[0] not in FEATURE_ROWS]
    for a in inner(e, "addresses", "address"):
        for t in inner(a, "translations", "translation") or [a]:
            rows.append(["address", ", ".join([value(p, "value") for p in inner(t, "addressParts", "addressPart")] + [x for x in [value(a, "country")] if x])])
    rows += [["title", value(e, "generalInfo", "title")], ["remark", value(e, "generalInfo", "remarks")]]
    rows += [["linked to", value(r, "relatedEntity") + " (" + value(r, "type") + ")"] for r in inner(e, "relationships", "relationship")]
    record = {"number": e[1].get("id", ""), "type": value(e, "generalInfo", "entityType"), "names": [x for _other, x in sorted(names, key=lambda n: n[0])],
              "programs": [tidy(p[2]) for p in inner(e, "sanctionsPrograms", "sanctionsProgram")], "rows": [r for r in rows if r[1]], "papers": papers + features}
    wanted = [p + [True] for p in papers] + [f + [False] for f in features if f[0].startswith(WALLET) or f[0] in CONTACTS]
    return record, [w for w in wanted if len(letters(w[1])) >= MIN_NUMBER]


ENTRY = re.compile(r"\s*<uid>([1-9][0-9]*)</uid>\s*(?:<firstName>([^<>]*)</firstName>\s*)?<lastName>([^<>]*)</lastName>\s*(?:<title>[^<>]*</title>\s*)?<sdnType>([A-Za-z]+)</sdnType>")
AKA = re.compile(r"\s*<uid>[0-9]+</uid>\s*<type>[^<>]*</type>\s*<category>[^<>]*</category>\s*<lastName>([^<>]*)</lastName>\s*(?:<firstName>([^<>]*)</firstName>\s*)?</aka>\s*")


def read_list(text: str) -> tuple:
    """(date of the whole list as YYYY-MM-DD, {entry number: (type, forms of its names, its XML)}). Raises ValueError unless the file is complete: its own count of the entries must be right, and it must end as it should."""
    head, *parts = text.split("<sdnEntry>")
    date = re.search(r"<Publish_Date>([0-9]{2})/([0-9]{2})/([0-9]{4})</Publish_Date>\s*<Record_Count>([0-9]+)</Record_Count>", head)
    if not date or not text.rstrip().endswith("</sdnList>") or int(date[4]) != len(parts):
        raise ValueError("list")
    entries = {}
    for part in parts:
        body, end, rest = part.partition("</sdnEntry>")
        m = ENTRY.match(body)
        if not m or not end or rest.strip() not in ("", "</sdnList>") or m[4] not in TYPES or m[1] in entries:
            raise ValueError("list")
        names = [full_name(tidy(m[3]), tidy(m[2] or ""))]
        if "<akaList>" in body:
            for aka in body.partition("<akaList>")[2].partition("</akaList>")[0].split("<aka>")[1:]:
                a = AKA.fullmatch(aka)
                if not a:
                    raise ValueError("list")
                names.append(full_name(tidy(a[1]), tidy(a[2] or "")))
        entries[m[1]] = (m[4], sorted({form(n) for n in names} - {()}), "<sdnEntry>" + body + "</sdnEntry>")
    return f"{date[3]}-{date[1]}-{date[2]}", entries


def read_change(text: str, number: str) -> tuple:
    """(state, date of the change file, the XML of the removed entry)"""
    date = re.search(r"<publicationInfo>\s*<datePublished>([0-9]{4}-[0-9]{2}-[0-9]{2})T[^<>]*</datePublished>", text)
    if not date or "<sanctionsData" not in text[:400] or not text.rstrip().endswith("</sanctionsData>"):
        raise ValueError("change file")
    here = [m for m in re.finditer(r'<entity id="([0-9]+)"([^<>]*)>', text) if m[1] == number]
    if len(here) != 1 or here[0][2] != ' action="remove"':
        return "NOT_IN_FILE", date[1], ""
    return "REMOVED", date[1], text[here[0].start():text.index("</entity>", here[0].start())] + "</entity>"


# ---- how near is a name

SOUNDS = str.maketrans({**dict.fromkeys("aeiouhwy", ""), "c": "k", "q": "k", "x": "s", "z": "s", "b": "f", "p": "f", "v": "f", "d": "t", "j": "g"})


def pairs(word: str) -> frozenset:
    """The pairs of neighbouring letters of a word, with its start and its end."""
    return frozenset(("^" + word + "$")[i:i + 2] for i in range(len(word) + 1))


def sound(word: str) -> str:
    """The consonants of a word, letters that sound alike written alike, none twice in a row."""
    once = lambda w: re.sub(r"(.)\1+", r"\1", w)
    return once(once(word).translate(SOUNDS))


def common(a: frozenset, b: frozenset) -> int:
    return 200 * len(a & b) // (len(a) + len(b))


class Nearness:
    """Compares every name of a removed entry with every name on the list. A word that few entries have counts much, a word that many have counts little: these weights come from the list itself."""

    def __init__(self, entries: dict):
        self.names = {number: e[1] for number, e in entries.items()}
        self.having = {}
        for number, names in self.names.items():
            for w in {w for name in names for w in name}:
                self.having.setdefault(w, []).append(number)
        self.total, self.known = len(self.names), {}
        self.rarest = self.total.bit_length()                       # the weight of a word that one entry has
        self.weights = {w: (self.total // len(numbers)).bit_length() for w, numbers in self.having.items()}
        self.shapes = {w: (pairs(w), pairs(sound(w)), len(sound(w))) for w in self.having if len(w) >= 3}

    def weight(self, word: str) -> int:
        return self.weights.get(word, self.rarest)

    def alike(self, word: str) -> dict:
        """{word of the list: likeness from LIKE to 100}. The same word is 100; words of 3 letters or more are compared by their letter pairs and by their sound."""
        if word not in self.known:
            found = {}
            if len(word) >= 3:
                a, b, n = pairs(word), pairs(sound(word)), len(sound(word))
                for other, (c, d, m) in self.shapes.items():
                    x = (common(a, c) + common(b, d)) // 2 if min(n, m) >= 2 else common(a, c)
                    if x >= LIKE:
                        found[other] = x
            if word in self.having:
                found[word] = 100
            self.known[word] = found
        return self.known[word]

    def score(self, mine: dict, other: tuple) -> int:
        """0 to 99. mine: the words of one name, each with its weight. other: the form of another name. Every word is matched once, the pair that counts most first."""
        left, todo, both = set(other), set(mine), 0
        whole = sum(mine.values()) + sum(self.weights[v] for v in other) + self.rarest       # so that one word in common proves less than a whole name
        for gain, w, v in sorted([(like[v] * min(mine[w], self.weights[v]), w, v) for w in mine for like in [self.alike(w)] for v in other if v in like], reverse=True):
            if w in todo and v in left:
                both += 2 * gain
                todo.discard(w)
                left.discard(v)
        return both // whole

    def own(self, word: str) -> int:
        """The weight of a word of the removed entry. A word that is not on the list weighs as much as the rarest word that is like it."""
        return self.weight(word) if word in self.having else max([self.weight(v) for v in self.alike(word)] or [self.rarest])

    def scores(self, forms: set) -> dict:
        """{entry number: its best score, over every one of these names and every name of the entry}. Entries that are not in it have the score 0: they have no word like one in these names."""
        out = {}
        for name in sorted(forms):
            mine = {w: self.own(w) for w in name}
            for number in {n for w in mine for v in self.alike(w) for n in self.having[v]}:
                out[number] = max([out.get(number, 0)] + [self.score(mine, other) for other in self.names[number]])
        return {n: x for n, x in out.items() if x}


# ---- the removed entry next to the whole list


def names_of(record: dict) -> set:
    return {form(n) for n in record["names"]} - {()}


def born(record: dict) -> list:
    """The dates of birth of a person, as printed."""
    return [t for k, t in record["rows"] if k == "born"]


def years(dates: list) -> set:
    """The years in these dates. A span of dates, printed with 'to', has every year from its first to its last one; 'circa' does not count."""
    out = set()
    for date in dates:
        found = [int(y) for y in re.findall(r"(?<![0-9])[0-9]{4}(?![0-9])", date)]
        out |= set(range(min(found), max(found) + 1)) if found and "to" in words(date) else set(found)
    return out


def begun(record: dict) -> set:
    """The years of birth of a person, or the years of the founding of a company."""
    return years(born(record) if record["type"] == "Individual" else [n for k, n, _c in record["papers"] if k == FOUNDED])


def birthdays(record: dict) -> set:
    """Dates of birth that have a day, a month and a year. 'circa' does not count, and a span of dates is none."""
    return {m[1] for m in [re.fullmatch(r"(?:circa )?([0-9]{2} [A-Z][a-z]{2} [0-9]{4})", t) for t in born(record)] if m}


def birthplaces(record: dict) -> set:
    """Places of birth that are printed with a comma, as in 'Oslo, Norway': a country alone does not count, except one that the Treasury prints with a comma, such as 'Korea, North'."""
    return {form(t) for k, t in record["rows"] if k == "place of birth" and "," in t} - {()}


def shared_numbers(wanted: list, record: dict, kind: str) -> tuple:
    """(numbers of the removed entry that this entry has too, as text; does one of them forbid a release? A wallet address does. A paper does when both are
    persons or both are companies (kind: the type of the removed entry), and the Treasury does not print two different countries)"""
    found, same = [], False
    for k1, number, country, paper in wanted:
        for k, n, c in record["papers"]:
            if letters(n) == letters(number):
                found.append(f"{k} {n}" + (f" ({c})" if c else ""))
                same = same or k1.startswith(WALLET) or (paper and record["type"] == kind and (form(c) == form(country) or not form(c) or not form(country)))
    return sorted(set(found)), same


def blocks_between(removed: dict, record: dict, same_number: bool) -> list:
    """The fixed rules by which two records can be one party. Each of them forbids a release."""
    out = ["SAME_NUMBER"] if same_number else []
    if record["type"] != removed["type"]:                               # a person and a company
        return out
    a, b, one, two = names_of(removed), names_of(record), begun(removed), begun(record)
    if any(len(x) >= 2 for x in a & b) and (one & two or not one or not two):
        out.append("SAME_NAME")
    if record["type"] == "Individual":
        if birthdays(removed) & birthdays(record):
            out.append("SAME_BIRTH_DATE")
        if one & two and birthplaces(removed) & birthplaces(record):
            out.append("SAME_BIRTH_YEAR_AND_PLACE")
        if one & two and any(len(set(x) & set(y)) == min(len(x), len(y)) >= 3 for x in a for y in b):
            out.append("SAME_BIRTH_YEAR_AND_NAME_WITHIN_NAME")
    return out


def what_fits(removed: dict, record: dict) -> list:
    """The dates of birth of the neighbour that have a year in common with the removed entry, and its other rows that have the same words as a row of the same kind of the removed entry."""
    known, mine = {(k, form(t)) for k, t in removed["rows"]}, years(born(removed))
    return [f"{k}: {t}" for k, t in record["rows"] if (years([t]) & mine if k == "born" else form(t) and (k, form(t)) in known)]


def neighbours(removed: dict, wanted: list, entries: dict) -> list:
    """The entries that a person has to compare with the removed one: the five nearest names, every entry that shares a number, and every entry with the same name. The nearest first."""
    parties = {number: e for number, e in entries.items() if e[0] in PARTIES}
    names = names_of(removed)
    scores = Nearness(parties).scores(names)
    chosen = set(sorted(scores, key=lambda n: (-scores[n], int(n)))[:NEAREST])
    if len(chosen) < NEAREST:
        return []
    keys = {letters(w[1]) for w in wanted}
    chosen |= {n for n, e in parties.items() if keys and any(letters(html.unescape(x)) in keys for x in re.findall(r"<idNumber>([^<>]*)</idNumber>", e[2]))}
    chosen |= {n for n, e in parties.items() if any(len(x) >= 2 and x in names for x in e[1])}
    out = []
    for number in sorted(chosen, key=lambda n: (-scores.get(n, 0), int(n))):
        record = list_record(parties[number][2])
        shared, same_number = shared_numbers(wanted, record, removed["type"])
        out.append({"number": number, "score": scores.get(number, 0), "shared": shared, "fits": what_fits(removed, record), "blocks": blocks_between(removed, record, same_number), "record": record})
    return out


def listed(number: str, date: str, entries: dict) -> dict:
    """What a reading says about an entry number that the whole list has."""
    if entries[number][0] not in PARTIES:
        return {"state": "OTHER_TYPE", "list_date": date}
    return {"state": "LISTED", "list_date": date, "entries": len(entries), "record": list_record(entries[number][2])}


def look_up(load, number: str) -> dict:
    """One node's whole reading for check(). load(url) gives (status, text)."""
    status, text = load(LIST_FILE)
    if status != 200:
        return {"state": "FETCH"}
    try:
        date, entries = read_list(text)
        return listed(number, date, entries) if number in entries else {"state": "NOT_ON_LIST", "list_date": date}
    except ValueError:
        return {"state": "LAYOUT"}


def look_at_removal(load, number: str, publication: str) -> dict:
    """One node's whole reading for read_removal(): REMOVED, or LISTED when the whole list still has the entry or has it again."""
    status, text = load(CHANGE_FILE + publication)
    if status != 200:
        return {"state": "NO_FILE" if status == 400 else "FETCH"}
    try:
        state, published, xml = read_change(text, number)
        if state != "REMOVED":
            return {"state": state}
        removed, wanted = change_record(xml)
        if removed["type"] not in PARTIES:
            return {"state": "OTHER_TYPE"}
        if "SDN List" not in [tidy(x[2]) for x in inner(tree(xml), "sanctionsLists", "sanctionsList")]:
            return {"state": "NOT_SDN"}
        status, text = load(LIST_FILE)
        if status != 200:
            return {"state": "FETCH"}
        date, entries = read_list(text)
        if date < published:
            return {"state": "OLD_LIST"}
        if number in entries:
            return listed(number, date, entries)
        near = neighbours(removed, wanted, entries)
    except ValueError:
        return {"state": "LAYOUT"}
    if not near or len(near) > MAX_NEIGHBOURS:
        return {"state": "TOO_MANY" if near else "TOO_FEW"}
    return {"state": "REMOVED", "published": published, "list_date": date, "entries": len(entries), "removed": removed,
            "searched": sorted({f"{k} {n}" + (f" ({c})" if c else "") for k, n, c, _paper in wanted}), "neighbours": near}


def pair_key(one: dict, two: dict) -> str:
    """Two entry numbers and exactly these two records."""
    text = json.dumps([one, two], sort_keys=True)
    return f"{one['number']}|{two['number']}|{hashlib.sha256(text.encode()).hexdigest()[:24]}"


# ---- time


def day_number(y: int, m: int, d: int) -> int:
    """Days since 1970-01-01."""
    y2 = y - (1 if m <= 2 else 0)
    era = y2 // 400
    yoe = y2 - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    return era * 146097 + yoe * 365 + yoe // 4 - yoe // 100 + doy - 719468


def clean_stamp(raw) -> str:
    """The transaction time as YYYY-MM-DDTHH:MM:SSZ. It is always UTC on GenLayer."""
    m = re.match(r"([0-9]{4}-[0-9]{2}-[0-9]{2})[T ]([0-9]{2}:[0-9]{2}:[0-9]{2})", str(raw).strip())
    if not m:
        raise ValueError("time")
    return m[1] + "T" + m[2] + "Z"


def seconds_of(stamp: str) -> int:
    return day_number(int(stamp[0:4]), int(stamp[5:7]), int(stamp[8:10])) * 86400 + int(stamp[11:13]) * 3600 + int(stamp[14:16]) * 60 + int(stamp[17:19])


def stamp_after(stamp: str, seconds: int) -> str:
    """The same form, seconds later (at most a few days)."""
    t = seconds_of(stamp) + seconds
    y, m, d = int(stamp[0:4]), int(stamp[5:7]), int(stamp[8:10])
    while day_number(y, m, d) < t // 86400:
        d += 1
        if day_number(y, m, d) == (day_number(y, m + 1, 1) if m < 12 else day_number(y + 1, 1, 1)):
            y, m, d = (y, m + 1, 1) if m < 12 else (y + 1, 1, 1)
    s = t % 86400
    return f"{y:04d}-{m:02d}-{d:02d}T{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}Z"


# ---- when may a hold be released


def release_gaps(hold: dict, state: dict, near: list, now: int) -> list:
    """Every condition that is not met; [] when the named person may release. near: the neighbours of the last reading."""
    out = ["HOLD_IS_KEPT"] if hold["status"] == "KEPT" else []
    first, last = state["first"], state["last"]
    if not last:
        return out + ["NOT_READ_AS_REMOVED"]
    if last["seconds"] - first["seconds"] < WAIT:
        out.append("NOT_READ_TWICE_24_HOURS_APART")
    if last["fact"] <= hold["after"]:
        out.append("NOT_READ_SINCE_THE_HOLD")
    if now - last["seconds"] > FRESH:
        out.append("LAST_READING_TOO_OLD")
    for n in near:
        out += [f"{b}:{n['number']}" for b in n["blocks"]]
    return out


RULES = {
    "idea": "The Treasury sometimes removes an entry although the party stays on the list under another entry number. So a removal ends a hold only after code has compared the removed "
            "entry with the whole list and found no block, and a named person has typed the entry number of every neighbour. No model is asked anything. No fact says that a party is "
            "free.",
    "files": "Both files come from " + HOST + ": the change file changes/<publication number>, and the whole SDN List api/PublicationPreview/exports/SDN.XML. The whole list is used only when it is complete: "
             "its own count of the entries must be right.",
    "listed": "check stores LISTED, or LISTED_CYBER when a program of the entry begins with CYBER, with the number, type, names (as last name, comma, first name), programs, dates and places of birth, nationalities, citizenships, addresses, titles, "
              "remarks and identification rows (type, number, country) of the entry, as the Treasury prints them, only with single spaces and without a colon or hyphen at the end of the name of a field. Nothing else of the entry is stored: for example not the kind of an alias, such as weak or former; which of several dates, places or "
              "countries is the main one; and the dates of issue and expiry of a paper. Only persons and companies (the types Individual and Entity).",
    "removed": "read_removal stores REMOVED when the change file has this entry number once, with the action remove, from the SDN List, and the whole list, dated on that day or later, no longer has the number. "
               "When the change file has the removal, and the whole list, dated on that day or later, still has the number or has it again, it stores LISTED or LISTED_CYBER instead. Then all readings of a removal before it no longer count. When the "
               "list no longer has the number, a change file is refused that is older than the newest one of a REMOVED fact for this entry number, or of the same day with a lower number, or older than the list of its last LISTED fact. "
               "A list is refused that is older than the change file (OLD_LIST), older than the list of any fact stored here, or dated later than tomorrow. The removed record is stored in the same form, with its names and addresses in all alphabets and spellings, the parts of an address in the order of "
               "the change file and then the country, and its links to other parties. Nothing else of it is stored: for example not whether the Treasury calls a detail confirmed or a "
               "paper valid, the authority and the town that issued a paper, and comments.",
    "neighbours": "Each reading of a removal stores the five persons or companies on the list with the nearest names, and also every one that shares a number or has a name in common, of two "
                  "words or more. There is no answer 'nobody'. Nothing is stored when fewer than five entries have a score above 0 (TOO_FEW), or when there would be more than 40 neighbours "
                  "(TOO_MANY). The fact has for each one its number, record, score, blocks, shared (the identification rows of the neighbour that have a number of the removed entry) and "
                  "fits (the dates of birth of the neighbour that have a year in common with one of the removed record, and its places of birth, nationalities, citizenships, addresses, title "
                  "and remarks that have the same words as one of the same kind in the removed record).",
    "name": "In all these rules a name is the set of its words. Their order does not count, and a word that stands in it twice counts once. Capitals and accents do not count, and full width, joined and raised "
            "letters and digits are the plain ones. The crossed letters \u0141, \u00d8 and \u0110 are L, O and D, an i without a dot is an i, and a sharp s is ss; all other letters stay what they are. Left out are apostrophes "
            "(' ` \u00b4 \u2018 \u2019 \u201b \u2032 \u2035 \uff07 and the signs U+02B9 to U+02CF) and a point between two single letters (S.A. is SA). Every other sign that is no letter and no digit divides words. Two names are the same when they have the same words, and so are two places of birth, two countries and two other rows of a record.",
    "likeness": "Digits count as letters here. The same word: 100. Two other words of three letters or more: compare their pairs of neighbouring letters, with the start and the end of a word as a letter of its own, each different pair once. "
                "200 x common pairs / (pairs of the one + pairs of the other), rounded down. Do the same with their sounds: the word without a, e, i, o, u, h, w, y, with q and c as k, x and z as s, b, p and v as f, d as t, "
                "j as g, and no letter twice in a row. The likeness is the half of both together, rounded down, or only the first when one of the sounds has fewer than two letters. Below 40 it is 0.",
    "score": "A word weighs the number of binary digits of (persons and companies on the list) / (those that have the word), rounded down. A word of the removed entry that is not on the list weighs as much as the heaviest "
             "listed word that is like it, or, without one, as much as a word that one entry has. Score of two names = 2 x the sum of (likeness x the smaller weight) of the matched words / (all weights of both names + the weight "
             "of a word that one entry has), rounded down. Every word is matched once, the pair with the largest product first; of equal products, the pair whose word in the removed name, and then in the other name, is later in the "
             "alphabet.",
    "nearest": "Every name of the removed entry is compared with every name of every person and company on the list. The score of an entry is the best one of all its comparisons. The five entries with the highest scores are the "
               "nearest. With equal scores the lower entry number comes first. The other neighbours have their score in the same way, and all stand in this order.",
    "numbers": "Code looks for the numbers of the identity documents of the removed entry, its digital currency addresses, websites, email addresses and phone numbers, when they have five letters and digits or more, "
               "in all identification fields of the list, of every kind. Only letters and digits count, capitals do not, and full width ones are the plain ones.",
    "blocks": "A neighbour that can be the same party by one of the five fixed rules below has a block. Every block forbids a release as long as it is in the last reading. Nobody can "
              "lift a block, also when it is wrong: the payment then stays on hold here. A neighbour without a block can still be the same party: only the named person can find that.",
    "SAME_NUMBER": "The neighbour has a digital currency address of the removed entry; or it has the number of an identity document of it in any identification field, both are persons or "
                   "both are companies, and the two fields do not print two different countries. When a number is printed more than once, one such pair of fields is enough.",
    "SAME_NAME": "Both are persons or both are companies, and they have a name in common, of two words or more. The only exception: both records have years of birth or of founding, and not "
                 "one year in common.",
    "years": "The years of birth of a person are all the years in the dates of birth, and the years of founding of a company are those in the rows Organization Established Date. A year is "
             "a number of four digits in the date. A span of dates, printed with 'to', has every year from its first to its last one. 'circa' does not count: circa 1960 is 1960.",
    "SAME_BIRTH_DATE": "Both are persons, and a date of birth with a day, a month and a year, printed as in 04 May 1961, is the same in both. 'circa' in front of it does not count, and a span of "
                       "dates is no such date.",
    "SAME_BIRTH_YEAR_AND_PLACE": "Both are persons, and they have a year of birth in common and also a place of birth that has the same words in both. The place must be printed with a comma in both, as in "
                                 "Oslo, Norway: a country alone does not count, except one that the Treasury prints with a comma, such as Korea, North.",
    "SAME_BIRTH_YEAR_AND_NAME_WITHIN_NAME": "Both are persons, they have a year of birth in common, and all words of a name of the one, three or more, stand in one name of the other.",
    "release": "Only the person named in the hold can release, and only when: the entry was read as removed twice, 24 hours or more apart, and not read as listed after the first of "
               "these; the last reading was made after the hold was opened and at most 24 hours ago; no neighbour in it has a block; and the person types the entry numbers of all of "
               "them, each once, and no other.",
    "payment": "RELEASED only while the release is valid: less than 24 hours after it, and until a later fact shows the entry as listed, or a neighbour or a record that the reading "
               "before it did not have, or until the person keeps the payment on hold.",
    "limits": "One country's list, and only the SDN List. A party that comes back under a name that is not alike, with other numbers, is not found. The five nearest names are not a "
              "finding, and what fits is not a proof. The person who releases decides whether a neighbour without a block is the same party; code only checks that the numbers of all "
              "neighbours were typed. A removal can only be read when the Treasury has a change file for it. This is not legal advice."}
# ==== engine: end ====


# ------------------------------------------------------------------ what every node does itself


def load(url: str) -> tuple:
    """(status, text) of one plain request; (0, '') when it fails."""
    try:
        r = gl.nondet.web.get(url)
        return int(r.status), (r.body or b"").decode("utf-8")
    except Exception:
        return 0, ""


def agreed(read) -> dict:
    """The leader's result, stored only if a majority of validators, each with its own copies of the files, get exactly the same."""

    def leader_fn() -> str:
        return json.dumps(read(), sort_keys=True)

    def validator_fn(leader_result) -> bool:
        return isinstance(leader_result, gl.vm.Return) and leader_result.calldata == leader_fn()

    return json.loads(gl.vm.run_nondet_unsafe(leader_fn, validator_fn))


def refuse(why: str):
    raise gl.vm.UserError(why)


# ------------------------------------------------------------------ the contract


class CyberSanctionsCheck(gl.Contract):
    facts: DynArray[str]
    holds: DynArray[str]
    entries: TreeMap[str, str]
    entry_count: TreeMap[str, u32]
    entry_item: TreeMap[str, u32]
    payments: TreeMap[str, u32]
    counts: TreeMap[str, u32]
    newest_list: str

    def __init__(self):
        self.newest_list = ""

    # ---- plumbing

    def _me(self) -> str:
        return gl.message.sender_address.as_hex.lower()

    def _now(self) -> str:
        return clean_stamp(gl.message_raw["datetime"])

    def _address(self, a) -> str:
        r = str(a).strip().lower()
        if len(r) != 42 or not r.startswith("0x") or any(c not in "0123456789abcdef" for c in r[2:]) or r == "0x" + "0" * 40:
            refuse("that is not a 0x address")
        return r

    def _get(self, m, k: str) -> int:
        return int(m[k]) if k in m else 0

    def _fact(self, n) -> dict:
        return json.loads(self.facts[n - 1]) if type(n) is int and 1 <= n <= len(self.facts) else refuse("there is no fact with this number")

    def _hold(self, n) -> dict:
        return json.loads(self.holds[n - 1]) if type(n) is int and 1 <= n <= len(self.holds) else refuse("there is no hold with this number")

    def _mine(self, hold_id) -> dict:
        h = self._hold(hold_id)
        if self._me() != h["person"]:
            refuse("only the person named in this hold can do this")
        return h

    def _text(self, text, least: int, most: int, what: str) -> str:
        if not isinstance(text, str) or not least <= len(text) <= most or text != text.strip() or any(not " " <= c <= "~" for c in text):
            refuse(f"{what} is {least} to {most} plain keyboard characters (ASCII), with no space at either end")
        return text

    def _state(self, number: str) -> dict:
        """What the facts say about one entry number: listed is the newest LISTED fact, first and last are the first and the last REMOVED fact
        since then, newest_file is the newest change file of all its REMOVED facts (its date and its number), changed is the number of the last one that has a neighbour or a record which the reading before it did not have."""
        return json.loads(self.entries[number]) if number in self.entries else {"listed": None, "first": None, "last": None, "newest_file": None, "changed": 0}

    def _add(self, number: str, outcome: str, fields: dict) -> int:
        """Append one fact. Facts are numbered from 1 in the order they were stored, and nothing ever changes them."""
        n, i = len(self.facts) + 1, self._get(self.entry_count, number)
        self.newest_list = max(self.newest_list, fields.get("list_date", ""))
        self.facts.append(json.dumps(dict(fields, id=n, outcome=outcome, entry_number=number, by=self._me(), at=self._now()), sort_keys=True))
        self.entry_item[f"{number}|{i}"] = u32(n)
        self.entry_count[number] = u32(i + 1)
        self.counts[outcome] = u32(self._get(self.counts, outcome) + 1)
        return n

    def _read(self, read) -> dict:
        """What the validators agreed on. A file that could not be used, a list that is older than the one of a stored fact, and a list of a later day than tomorrow store nothing."""
        f = agreed(read)
        if f["state"] in WHY_NOT:
            refuse(f"{f['state']}: {WHY_NOT[f['state']]}" + (f" (list of {f['list_date']})" if "list_date" in f else "") + "; nothing was stored")
        if f["list_date"] > stamp_after(self._now(), 86400)[:10]:
            refuse(f"FUTURE_LIST: this list is dated {f['list_date']}, which is not yet; nothing was stored")
        if f["list_date"] < self.newest_list:
            refuse(f"NOT_THE_NEWEST_LIST: this list is of {f['list_date']}, and a fact here is from one of {self.newest_list}; nothing was stored")
        return f

    def _listed(self, number: str, f: dict) -> dict:
        """Store that the list has this entry. Every reading of a removal before it no longer counts."""
        outcome = "LISTED_CYBER" if any(p.startswith("CYBER") for p in f["record"]["programs"]) else "LISTED"
        n = self._add(number, outcome, {"list_date": f["list_date"], "entries": f["entries"], "record": f["record"]})
        before = self._state(number)
        self.entries[number] = json.dumps(dict(before, listed={"fact": n, "at": self._now(), "list_date": f["list_date"]}, first=None, last=None, changed=0))
        return {"fact_id": n, "outcome": outcome, "name": f["record"]["names"][0], "programs": f["record"]["programs"], "list_date": f["list_date"]}

    def _compared(self, state: dict, fact=None) -> list:
        """The neighbours of the last reading, without their records: key stands for exactly these two records.
        fact: that reading, when the caller has it already. No call may read the same stored fact twice: Studio's engine gave back a damaged text for the
        second reading of some long texts (24 December 2026)."""
        if not state["last"]:
            return []
        f = fact or self._fact(state["last"]["fact"])
        return [{"number": n["number"], "name": n["record"]["names"][0], "score": n["score"], "shared": n["shared"], "fits": n["fits"], "blocks": n["blocks"], "key": pair_key(f["removed"], n["record"])}
                for n in f["neighbours"]]

    # ---- facts: anyone can add one

    @gl.public.write
    def check(self, entry_number: str) -> dict:
        """Store the entry with this number, if the whole SDN List has it now."""
        if not number_ok(entry_number, 7):
            refuse("entry_number is 1 to 7 digits, as text, with no leading zero")
        return self._listed(entry_number, self._read(lambda: look_up(load, entry_number)))

    @gl.public.write
    def read_removal(self, entry_number: str, publication: str) -> dict:
        """Store that this change file removed the entry and that the whole list no longer has it, with the entries that are nearest to it now.
        When the whole list still has the entry, or has it again, that is stored instead, as check() does."""
        if not number_ok(entry_number, 7) or not number_ok(publication, 6):
            refuse("entry_number is 1 to 7 digits and publication 1 to 6 digits, as text, with no leading zero")
        state = self._state(entry_number)
        f = self._read(lambda: look_at_removal(load, entry_number, publication))
        if f["state"] == "LISTED":
            return self._listed(entry_number, f)
        if state["listed"] and f["published"] < state["listed"]["list_date"]:
            refuse(f"this change file is of {f['published']}, but the list of {state['listed']['list_date']} still had the entry: look for a later change file; nothing was stored")
        file, newest = [f["published"], int(publication)], state["newest_file"]
        if newest and file < newest:
            refuse(f"change file {newest[1]} removed this entry later than this one, and it was already read here; nothing was stored")
        before = {x["number"]: x["key"] for x in self._compared(state)}
        n = self._add(entry_number, "REMOVED", {"publication": publication, "published": f["published"], "list_date": f["list_date"], "entries": f["entries"],
                                                "removed": f["removed"], "searched": f["searched"], "neighbours": f["neighbours"]})
        state["last"] = {"fact": n, "at": self._now(), "seconds": seconds_of(self._now()), "publication": publication, "published": f["published"]}
        state["first"], state["newest_file"] = state["first"] or state["last"], file
        if any(before.get(x["number"]) != x["key"] for x in self._compared(state, f)):
            state["changed"] = n
        self.entries[entry_number] = json.dumps(state)
        return {"fact_id": n, "outcome": "REMOVED", "name": f["removed"]["names"][0], "published": f["published"], "list_date": f["list_date"],
                "neighbours": [{"number": x["number"], "name": x["record"]["names"][0], "score": x["score"], "shared": x["shared"], "fits": x["fits"], "blocks": x["blocks"]} for x in f["neighbours"]]}

    # ---- holds

    @gl.public.write
    def open_hold(self, fact_id: int, name: str, payment_ref: str, person: str) -> dict:
        """Hold one payment. fact_id: a LISTED, LISTED_CYBER or REMOVED fact about the payee. name: one of the names in that fact. person: the only account that can end the hold."""
        f = self._fact(fact_id)
        record = f.get("record") or f["removed"]
        typed = form(name) if isinstance(name, str) and len(name) <= MAX_NAME else ()
        known = next((x for x in record["names"] if typed and form(x) == typed), "") or refuse("this is not one of the names in that fact")
        me, who = self._me(), self._address(person)
        if who == me:
            refuse("the person who decides must be another account than the one that opens the hold")
        key = me + "|" + self._text(payment_ref, 1, MAX_REF, "payment_ref")
        if key in self.payments:
            refuse("this account has used this payment_ref before")
        n = len(self.holds) + 1
        self.holds.append(json.dumps({"id": n, "status": "OPEN", "entry_number": f["entry_number"], "name": known, "fact": fact_id, "opener": me, "payment_ref": payment_ref, "person": who,
                                      "at": self._now(), "after": len(self.facts), "releases": [], "kept": None}, sort_keys=True))
        self.payments[key] = u32(n)
        return {"hold_id": n, "status": "OPEN", "name": known}

    @gl.public.write
    def release(self, hold_id: int, neighbours: str, note: str) -> dict:
        """The person releases one payment, for 24 hours. neighbours: the entry numbers of all neighbours of the last reading, which the person has
        compared with the payee, separated by commas. A release can be given again, before or after its end: every condition is checked again."""
        h, now = self._mine(hold_id), self._now()
        state = self._state(h["entry_number"])
        near = self._compared(state)
        gaps = release_gaps(h, state, near, seconds_of(now))
        if gaps:
            refuse("not released: " + ", ".join(gaps))
        if sorted(numbers_in(neighbours)) != sorted(n["number"] for n in near):
            refuse("compare the payee with every neighbour that hold_file shows, and type all their entry numbers, separated by commas")
        h["status"] = "RELEASED"
        h["releases"].append({"at": now, "valid_until": stamp_after(now, FRESH), "after": len(self.facts), "removal_fact": state["last"]["fact"],
                              "compared": {n["number"]: n["key"] for n in near}, "note": self._text(note, 3, MAX_NOTE, "note")})
        self.holds[hold_id - 1] = json.dumps(h, sort_keys=True)
        return {"hold_id": hold_id, "status": "RELEASED", "valid_until": h["releases"][-1]["valid_until"]}

    @gl.public.write
    def keep(self, hold_id: int, note: str) -> dict:
        """The person ends the hold without a release, or takes a release back. Final."""
        h = self._mine(hold_id)
        if h["status"] == "KEPT":
            refuse("this hold is kept already")
        h["kept"] = {"at": self._now(), "note": self._text(note, 3, MAX_NOTE, "note")}
        h["status"] = "KEPT"
        self.holds[hold_id - 1] = json.dumps(h, sort_keys=True)
        return {"hold_id": hold_id, "status": "KEPT"}

    # ---- views

    @gl.public.view
    def payment(self, opener: str, payment_ref: str) -> dict:
        """For a payment contract: NO_HOLD, HOLD or RELEASED, at the moment of asking. Pay only on RELEASED."""
        n = self._get(self.payments, self._address(opener) + "|" + str(payment_ref))
        if not n:
            return {"answer": "NO_HOLD", "why": "NO_HOLD", "hold_id": 0, "valid_until": ""}
        h = self._hold(n)
        if h["status"] != "RELEASED":
            return {"answer": "HOLD", "why": h["status"], "hold_id": n, "valid_until": ""}
        last, state, why = h["releases"][-1], self._state(h["entry_number"]), "RELEASED"
        if state["listed"] and state["listed"]["fact"] > last["after"]:
            why = "LISTED_AGAIN"
        elif state["changed"] > last["after"]:
            why = "NEW_NEIGHBOUR"
        elif seconds_of(self._now()) >= seconds_of(last["valid_until"]):
            why = "EXPIRED"
        return {"answer": "RELEASED" if why == "RELEASED" else "HOLD", "why": why, "hold_id": n, "valid_until": last["valid_until"]}

    @gl.public.view
    def hold_file(self, hold_id: int) -> dict:
        """The hold, what is missing for a release at this moment, and the neighbours that the person has to compare with the payee."""
        h = self._hold(hold_id)
        state = self._state(h["entry_number"])
        near = self._compared(state)
        return {"hold": h, "missing": release_gaps(h, state, near, seconds_of(self._now())), "listed": state["listed"], "first_reading": state["first"], "last_reading": state["last"],
                "neighbours": [{k: n[k] for k in ("number", "name", "score", "shared", "fits", "blocks")} for n in near]}

    @gl.public.view
    def entry(self, entry_number: str) -> dict:
        """The newest LISTED fact of an entry number, the first and the last REMOVED fact since then, the newest change file of all its REMOVED facts (its date and its number), and changed: the last REMOVED fact with a neighbour or a record that the reading before it did not have."""
        return self._state(entry_number)

    @gl.public.view
    def get_fact(self, fact_id: int) -> dict:
        return self._fact(fact_id)

    @gl.public.view
    def get_hold(self, hold_id: int) -> dict:
        return self._hold(hold_id)

    @gl.public.view
    def history(self, entry_number: str, start: int, count: int) -> list:
        """The facts of one entry number, oldest first, at most 50 at a time, in short: get_fact shows one in full."""
        n = self._get(self.entry_count, entry_number)
        found = [self._fact(int(self.entry_item[f"{entry_number}|{i}"])) for i in range(max(0, start), min(n, max(0, start) + min(max(0, count), 50)))]
        return [{k: f[k] for k in ("id", "at", "outcome", "list_date", "publication") if k in f} for f in found]

    @gl.public.view
    def totals(self) -> dict:
        return {"facts": len(self.facts), "holds": len(self.holds), "newest_list": self.newest_list, "by_outcome": {k: int(v) for k, v in self.counts.items()}}

    @gl.public.view
    def get_rules(self) -> dict:
        return dict(RULES)

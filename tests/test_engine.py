import itertools
import random
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

from .common import *  # noqa

NS = "{https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/XML}"
WHOLE = the_list(date="12/18/2026")
CHANGES = ("929", "872", "789", "1046", "884", "1116", "1123", "1039")


def texts(node, path, ns=NS):
    return [" ".join((x.text or "").split()) for x in node.findall("/".join(ns + p for p in path.split("/")))]


def test_every_real_entry_is_read_as_another_parser_reads_it(E):
    """The contract has its own small XML reader. Here Python's own one reads the same files."""
    date, entries = E.read_list(WHOLE)
    root = ET.fromstring(WHOLE.encode())
    assert date == "2026-12-18" and len(entries) == 409 == len(root.findall(NS + "sdnEntry"))
    for e in root.findall(NS + "sdnEntry"):
        kind, names, xml = entries[texts(e, "uid")[0]]
        r = E.list_record(xml)
        name = lambda n: ", ".join(texts(n, "lastName") + texts(n, "firstName"))
        assert r["names"] == [name(e)] + [name(a) for a in e.findall(f"{NS}akaList/{NS}aka")] and names == sorted({E.form(n) for n in r["names"]})
        assert (kind, r["type"], r["programs"]) == (texts(e, "sdnType")[0], kind, texts(e, "programList/program"))
        assert [p[1] for p in r["papers"]] == texts(e, "idList/id/idNumber") and [p[2] for p in r["papers"] if p[2]] == texts(e, "idList/id/idCountry")
        assert [t for k, t in r["rows"] if k == "born"] == texts(e, "dateOfBirthList/dateOfBirthItem/dateOfBirth")
        for a in e.findall(f"{NS}addressList/{NS}address"):
            assert any(k == "address" and all(x in t for x in texts(a, "city") + texts(a, "country") + texts(a, "address1") + texts(a, "postalCode")) for k, t in r["rows"])


def test_every_real_removal_is_read_as_another_parser_reads_it(E):
    ns = "{https://www.treasury.gov/ofac/DeltaFile/1.0}"
    seen = 0
    for publication in CHANGES:
        text = change(publication)
        for e in ET.fromstring(text.encode()).findall(f"{ns}entities/{ns}entity"):
            state, day, xml = E.read_change(text, e.get("id"))
            assert (state == "REMOVED") == (e.get("action") == "remove")
            if state != "REMOVED":
                continue
            r, wanted = E.change_record(xml)
            seen += 1
            assert day == texts(ET.fromstring(text.encode()), "publicationInfo/datePublished", ns)[0][:10] and r["number"] == e.get("id") and r["type"] == texts(e, "generalInfo/entityType", ns)[0]
            assert sorted(r["names"]) == sorted(", ".join(texts(t, "formattedLastName", ns) + texts(t, "formattedFirstName", ns)) for t in e.findall(f"{ns}names/{ns}name/{ns}translations/{ns}translation"))
            main = [n for n in e.findall(f"{ns}names/{ns}name") if texts(n, "isPrimary", ns) == ["true"]][0]
            assert r["names"][0] == ", ".join(texts(main, "translations/translation/formattedLastName", ns)[:1] + texts(main, "translations/translation/formattedFirstName", ns)[:1])
            papers = texts(e, "identityDocuments/identityDocument/documentNumber", ns)
            assert [p[1] for p in r["papers"]][:len(papers)] == papers and {w[1] for w in wanted if w[0] != "Website"} >= {p for p in papers if len(E.letters(p)) >= 5}
            assert [t for k, t in r["rows"] if k == "born"] == [texts(f, "value", ns)[0] for f in e.findall(f"{ns}features/{ns}feature") if texts(f, "type", ns) == ["Birthdate"]]
    assert seen == 24


def test_the_main_name_comes_first(E):
    text = ORBITAL.removed().replace("<isPrimary>true</isPrimary>\n<translations>", "<isPrimary>false</isPrimary>\n<translations>", 1)
    at = text.index("KVARTS ORBITA")
    at = text.rindex("<isPrimary>false</isPrimary>\n<translations>", 0, at)
    text = text[:at] + text[at:].replace("<isPrimary>false", "<isPrimary>true", 1)
    assert E.change_record(text)[0]["names"] == ["KVARTS ORBITA", "ORBITAL QUARTZ TRADING", "ORBITAL QUARTZ LTD"]


def test_the_xml_reader_takes_only_what_it_knows(E):
    assert E.tree('<a x="1" y:z="2"> <b>1 &amp; 2</b><c/></a>') == ["a", {"x": "1", "y:z": "2"}, " ", [["b", {}, "1 &amp; 2", []], ["c", {}, "", []]]]
    for bad in ("", "a", "<a>", "<a></b>", "</a>", "<a></a><b></b>", "<a><!-- x --></a>", "<a x='1'></a>", "<a><b></a></b>", "x<a></a>", "<a></a></a>", "<a></a><", "<a <b></b></a>", "<a><![CDATA[x]]></a>"):
        with pytest.raises(ValueError):
            E.tree(bad)


def test_a_damaged_list_is_never_used(E):
    whole = the_list(ORBITAL)
    E.read_list(whole)
    one = ORBITAL.listed()
    for bad in ("", "x", whole[:-12], whole[:len(whole) // 2], whole.replace(one, ""), whole.replace(one, one + one), whole.replace("<uid>70001</uid>", "<uid>x</uid>"), whole.replace("<uid>70001</uid>", ""), whole + "x",
                whole.replace("<uid>70001</uid>", "<uid>070001</uid>"), whole.replace("12/23/2026", "23 Dec 2026"), re.sub("<Record_Count>.*</Record_Count>", "", whole), whole.replace("ORBITAL QUARTZ TRADING", "ORBITAL <b>QUARTZ"),
                whole.replace("<lastName>ORBITAL QUARTZ LTD</lastName>", ""), whole.replace("<sdnType>Entity</sdnType>", "<sdnType>Party</sdnType>", 1), whole.replace("</sdnEntry>", "", 1), whole.replace("</sdnEntry>", "</sdnEntry>x", 1)):
        with pytest.raises(ValueError):
            E.read_list(bad)


def test_words_and_numbers(E):
    for name, want in (("AL-ZAWAHIRI, Dr. Ayman", ("al", "zawahiri", "dr", "ayman")), ("KIM, Myo'ng-Ch\u2019o'l", ("kim", "myong", "chol")), ("O'NEIL", ("oneil",)), ("J.P. Morgan & Co.,Ltd", ("jp", "morgan", "co", "ltd")),
                       ("K.Kim", ("k", "kim")), ("S. A.", ("s", "a")), ("CO.LTD", ("co", "ltd")), ("UNIVISA S.A", ("univisa", "sa")), ("NO. 3.5", ("no", "3", "5")), ("P.J.S.C.", ("pjsc",)), ("Sm\u00f8rg\u00e5s \u0141\u00f3d\u017a", ("smorgas", "lodz")), ("'ABD AL-RAHMAN", ("abd", "al", "rahman")), ("S.A. DE C.V.", ("sa", "de", "cv")), ("...", ())):
        assert E.words(name) == want
    assert E.letters("77-123456 / B") == E.letters("77123456b") == "77123456b" and E.letters("IMO 9313149") == "imo9313149"
    assert E.numbers_in("7006, 11743,9") == ["7006", "11743", "9"] and E.numbers_in("7006") == ["7006"]
    for bad in ("", "7006,", "7006 11743", "07006", "7006, 7006", "a", None, 7006, "7006;1", "\u0661"):
        assert E.numbers_in(bad) == []


def near(E, whole, removed):
    _record, wanted = E.change_record(removed.removed())
    return E.neighbours(_record, wanted, E.read_list(whole)[1])


def test_the_nearest_names(E):
    """An invented party is on the list under another number and in another form of its name: it is the first of the five."""
    here = Party("80001", "ZVEZDOCHKA OPTICAL WORKS", aka=())
    man = Party("80002", "TUFAIL", "Mohammed Hassan", "Individual")
    entries = {n: e for n, e in E.read_list(the_list(here, man))[1].items() if e[0] in E.PARTIES}
    N = E.Nearness(entries)

    def first(name):
        s = N.scores({E.form(name)})
        return max(s, key=lambda n: (s[n], -int(n))), max(s.values())

    for name in ("ZVEZDOCHKA OPTICAL WORKS", "WORKS OPTICAL ZVEZDOCHKA", "OAO ZVEZDOCHKA OPTICAL WORKS", "ZVIOZDOCHKA OPTICAL WORK", "ZVEZDO CHKA OPTICAL WORKS", "ZVEZDOCHKAOPTICAL WORKS", "Zvezdotchka Optikal Works Ltd"):
        assert first(name)[0] == "80001" and first(name)[1] >= 40, name
    for name in ("TUFAIL, Mohammed Hassan", "TOUFEYL, Muhamad Hasan", "HASSAN, Mohammed Tufail", "TUFAIL, M. H."):
        assert first(name)[0] == "80002", name
    ship = Party("80003", "ZVEZDOCHKA OPTICAL WORKS", kind="Vessel")
    assert "80003" not in [n["number"] for n in near(E, the_list(here, ship), ORBITAL.but(name="ZVEZDOCHKA OPTICAL WORKS"))]


def test_scores(E):
    entries = {n: e for n, e in E.read_list(WHOLE)[1].items() if e[0] in E.PARTIES}
    N = E.Nearness(entries)
    rnd = random.Random(1)
    for number in rnd.sample(sorted(entries), 60):
        names = entries[number][1]
        s = N.scores(names)
        assert all(0 <= v <= 100 for v in s.values())
        rare = any(40 * len(N.having[w]) < N.total for n in names for w in n)
        assert not rare or s[number] == max(s.values()) or s[number] > 60
        for n in names:                                                                          # the order of the words does not matter, and the two names can change places
            m = tuple(rnd.sample(n, len(n)))
            weights = {w: N.own(w) for w in m}
            assert N.score({w: weights[w] for w in n}, m) == N.score(weights, n)


def test_every_word_is_matched_once(E):
    N = E.Nearness({str(i): ("Entity", [n], "") for i, n in enumerate((("zvezda", "nord"), ("zvezda", "zvezda", "oslo"), ("harbour",), ("lantern",), ("zvezdana",)))})
    mine = lambda *name: {w: N.own(w) for w in name}
    assert N.score(mine("zvezda", "zvezdna"), ("zvezda", "nord")) < N.score(mine("nord", "zvezda"), ("zvezda", "nord")) and N.score(mine("zvezda", "zvezdna"), ("zvezda",)) < N.score(mine("zvezda"), ("zvezda",))
    assert N.score({"zvezda": 9}, ("zvezda",)) == 200 * N.weight("zvezda") // (9 + N.weight("zvezda") + N.rarest)                                 # the smaller weight counts
    assert 50 <= N.alike("zvezda")["zvezdana"] < 100 and N.score(mine("zvezda"), ("zvezda", "zvezdana")) == 200 * N.weight("zvezda") // (2 * N.weight("zvezda") + 2 * N.rarest)
    assert N.score(mine("nord", "zvezda"), ("nord", "zvezda")) == 200 * (N.weight("nord") + N.weight("zvezda")) // (2 * N.weight("nord") + 2 * N.weight("zvezda") + N.rarest)


def test_the_pair_that_counts_most_comes_first(E):
    """GUERRERO is a little like HIGUERA, and must not take it away from the word that is equal."""
    r = E.look_at_removal(lambda url: (200, change("929") if "changes" in url else WHOLE), "6863", "929")
    assert r["removed"]["names"] == ["HIGUERA GUERRERO, Ismael"]
    entries = {n: e for n, e in E.read_list(the_list(Party("80001", "GONZALEZ HIGUERA", "Jaime", "Individual"), Party("80002", "SMILE WALLET LIMITED")))[1].items() if e[0] in E.PARTIES}
    N = E.Nearness(entries)
    for name, number in ((("guerrero", "higuera", "ismael"), "80001"), (("ltd", "smile", "wallet"), "80002")):
        listed, equal = entries[number][1][0], sum(200 * N.weight(w) for w in set(name) & set(entries[number][1][0]))
        weights = {w: N.own(w) for w in name}
        assert N.score(weights, listed) >= equal // (sum(weights.values()) + sum(N.weight(w) for w in listed) + N.rarest) > 0


def test_equal_scores(E):
    five = [Party(str(81000 + i), "HARBOUR LANTERN") for i in range(7)]
    assert [n["number"] for n in near(E, the_list(*five), ORBITAL.but(name="HARBOUR LANTERN WORKS", aka=()))] == ["81000", "81001", "81002", "81003", "81004"]
    assert len(near(E, the_list(*five), ORBITAL.but(name="HARBOUR LANTERN", aka=()))) == 7                          # but every entry with the very same name is there


def test_blocks(E):
    base = Party("80001", "HARBOUR LANTERN GROUP", papers=(("Registration Number", "AB-12345", "Norway"),))
    gone = base.but(number="70001")
    row = lambda other, removed=gone: next(((n["shared"], n["blocks"]) for n in near(E, the_list(other), removed) if n["number"] == other.number), None)
    other = lambda *papers, **new: Party("80001", "COMPLETELY OTHER NAME", papers=papers, **new)
    for paper, blocked in ((("Registration Number", "AB-12345", "Norway"), True), (("Registration Number", "ab 12345", "Norway"), True), (("Registration ID", "AB12345", "Norway"), True), (("Registration Number", "AB12345", ""), True), (("Registration Number", "AB12345", "NORWAY"), True),
                           (("Tax ID No.", "AB12345", "Sweden"), False), (("Registration Number", "AB12345", "Sweden"), False)):
        assert row(other(paper)) == ([f"{paper[0]} {paper[1]}" + (f" ({paper[2]})" if paper[2] else "")], ["SAME_NUMBER"] if blocked else []), paper
    for paper in (("Registration Number", "AB-12346", "Norway"), ("Registration Number", "AB-123456", "Norway"), ("Registration Number", "B-12345", "Norway")):
        assert row(other(paper)) is None
    assert row(other(("Tax ID No.", "AB12345", "Sweden")), gone.but(papers=(("Registration Number", "AB12345", ""),)))[1] == ["SAME_NUMBER"]
    assert row(other(("Registration Number", "AB-12345", "Norway"), kind="Individual")) == (["Registration Number AB-12345 (Norway)"], [])        # a person with the tax number of his company is another party
    short = gone.but(papers=(("Registration Number", "1234", "Norway"),))
    assert row(other(("Registration Number", "1234", "Norway")), short) is None                 # four digits are too common
    wallet, site = ("Digital Currency Address - XBT", "1BoatSLRHtKNngkdXEeobR76b53LETtpyT", ""), ("Website", "www.lantern.example", "")
    assert row(other(wallet, kind="Individual"), gone.but(rows=(wallet,)))[1] == ["SAME_NUMBER"]                                                 # but a payment to this wallet goes to a listed party
    assert row(other(wallet), gone.but(rows=(wallet,)))[1] == ["SAME_NUMBER"] and row(other(site), gone.but(rows=(site,))) == (["Website www.lantern.example"], [])
    founded = lambda *dates: tuple(("Organization Established Date", x, "") for x in dates)
    for here, removed, blocked in (((), (), True), (("01 Feb 1999",), (), True), ((), ("1999",), True), (("01 Feb 1999",), ("03 Mar 1999",), True), (("01 Feb 1999",), ("2000",), False), (("1998 to 2001",), ("circa 2000",), True),
                                   (("",), ("",), True), (("1990", "2000"), ("1995",), False), (("Unknown",), ("1995",), True), (("1990 or 2000",), ("1995",), False), (("1990 or 2000",), ("2000",), True)):                  # one name: a block, unless both have years and none in common
        assert row(base.but(papers=(), rows=founded(*here)), gone.but(papers=(), rows=founded(*removed)))[1] == (["SAME_NAME"] if blocked else []), (here, removed)
    assert E.begun({"type": "Individual", "rows": [["born", "1961"]], "papers": [["Organization Established Date", "1950", ""]]}) == {1961} and E.begun({"type": "Entity", "rows": [["born", "1961"]], "papers": [["Organization Established Date", "1950", ""]]}) == {1950}
    assert row(base.but(name="HARBOUR S.A.", papers=()), gone.but(name="HARBOUR SA", papers=()))[1] == ["SAME_NAME"]
    assert row(base.but(name="LANTERN", papers=()), gone.but(name="LANTERN", papers=()))[1] == []                       # a name of one word proves too little
    assert row(base.but(name="HARBOUR LANTERN", papers=(), rows=founded("1999")), gone.but(papers=(), rows=founded("1999")))[1] == []       # the rules about birth are for persons only
    assert row(base.but(papers=(), rows=founded("01 Feb 1999"), places=("Oslo, Norway",)), gone.but(name="HARBOR LANTERN GROUP", papers=(), rows=founded("01 Feb 1999"), places=("Oslo, Norway",)))[1] == []
    two = gone.but(papers=(("Registration Number", "AB-12345", "Norway"), ("Registration Number", "AB-12345", "Sweden")))
    assert row(other(("Registration Number", "AB-12345", "Norway")), two)[1] == ["SAME_NUMBER"] and row(other(("Registration Number", "AB-12345", "Peru")), two)[1] == []
    crowd = [base.but(number=str(81000 + i), papers=()) for i in range(7)]
    assert len(near(E, the_list(*crowd), gone)) == 7                                              # all of them, not only five
    many = [Party(str(81000 + i), "COMPLETELY OTHER NAME", papers=base.papers) for i in range(36)]
    look = lambda parties, removed=gone, whole=REAL: E.look_at_removal(lambda url: (200, change_file(removed) if "changes" in url else the_list(*parties, base=whole)), "70001", "1130")
    assert len(look(many[:35])["neighbours"]) == 40 and look(many) == {"state": "TOO_MANY"}
    empty = re.sub(r"(?s)<sdnEntry>.*</sdnEntry>", "", REAL)
    five = [Party(str(81000 + i), f"HARBOUR {w}") for i, w in enumerate(("NORTH", "SOUTH", "EAST", "WEST", "GATE"))]
    assert len(look(five, whole=empty)["neighbours"]) == 5 and look(five[:4], whole=empty) == {"state": "TOO_FEW"}      # each of them only through a word that many entries have, the rarest one of the name


def test_blocks_between_two_persons(E):
    NAME, DATE, PLACE, WITHIN = "SAME_NAME", "SAME_BIRTH_DATE", "SAME_BIRTH_YEAR_AND_PLACE", "SAME_BIRTH_YEAR_AND_NAME_WITHIN_NAME"

    def blocks(one, two):
        man = lambda number, last, first, born=(), places=(), aka=(): Party(number, last, first, "Individual", born=born, places=places, aka=aka, city="", country="Norway")
        a, b = near(E, the_list(man("80001", *one)), man("70001", *two)), near(E, the_list(man("80001", *two)), man("70001", *one))
        a, b = (next(n["blocks"] for n in x if n["number"] == "80001") for x in (a, b))
        assert a == b, (one, two)                                                                 # the rules do not care which of the two was removed
        return a

    per, day = ("LINDQVIST", "Per Olof"), ("12 Mar 1961",)
    for last, first, born, want in (("LINDQVIST", "Per Olof", day, [NAME, DATE, WITHIN]), ("OLOF", "Lindqvist Per", ("1960", "12 Mar 1961"), [NAME, DATE, WITHIN]), ("LINDQVIST", "Per Olof", ("13 Mar 1961",), [NAME, WITHIN]),
                                    ("LINDQVIST", "Per Olof", ("1961",), [NAME, WITHIN]), ("LINDQVIST", "Per Olof", (), [NAME]), ("LINDQVIST", "Per Olof", ("1960", "1962"), []), ("LINDQVIST", "Per Olof", ("1960 to 1962",), [NAME, WITHIN]),
                                    ("LINDQUIST", "Per Olof", day, [DATE]), ("LINDQVIST", "Nils Olof", ("1960", "12 Mar 1961"), [DATE]), ("LINDQVIST", "Nils Olof", ("1961", "12 Mar 1960"), []), ("LINDQVIST", "Nils Olof", (), []),
                                    ("LINDQVIST", "Per Olof Nils", ("Mar 1961",), [WITHIN]), ("LINDQVIST", "Per Olof Nils", ("Mar 1962",), []), ("LINDQVIST", "Per Olof Nils", (), []), ("LINDQVIST", "Per", ("1961",), [])):
        assert blocks((last, first, born), per + (day,)) == want, (last, first, born)
    for one, two, same in (("circa 12 Mar 1961", "12 Mar 1961", True), ("circa 12 Mar 1961", "circa 12 Mar 1961", True), ("Mar 1961", "Mar 1961", False), ("circa 1961", "circa 1961", False), ("1955 or 1965", "1961", False), ("12 Mar 1961 to 14 Mar 1961", "12 Mar 1961 to 14 Mar 1961", False),
                           ("12 Mar 1961 to 14 Mar 1961", "12 Mar 1961", False), ("01 Jan 1961", "01 Jan 1961", True)):                                                                                                       # only one day counts as a birthday
        assert blocks(("LINDQVIST", "Nils Olof", (one,)), per + ((two,),)) == ([DATE] if same else []), (one, two)
    for one, two, born, same in (("Oslo, Norway", "Oslo, Norway", "Jul 1961", True), ("OSLO Norway,", "Norway - Oslo", "1961", False), ("OSLO Norway,", "Norway, Oslo", "1961", True), ("Norway", "Norway", "1961", False), ("Oslo, Norway", "Bergen, Norway", "1961", False),
                                 ("Oslo, Norway", "Oslo, Norway", "1962", False), ("Oslo, Norway", "Oslo, Norway", "1960 to 1965", True), ("Korea, North", "Korea, North", "1961", True), ("Oslo Norway", "Oslo, Norway", "1961", False), (",", " , ", "1961", False)):
        assert blocks(("LINDQVIST", "Nils Olof", (born,), (one,)), per + (day, (two, "Hamar, Norway"))) == ([PLACE] if same else []), (one, two, born)
    assert blocks(("LINDQVIST", "Nils Olof", (), ("Oslo, Norway",)), per + (day, ("Oslo, Norway",))) == []                         # a place alone, without a year in common
    assert blocks(("LINDQVIST", "Per", day), ("LINDQVIST", "Per", day)) == [NAME, DATE]
    one_word = ("LINDQVIST", "", day, (), ("MOHAMMED",))
    assert blocks(one_word, one_word) == [DATE]                                                                                           # names of one word prove too little
    assert blocks(("LINDQVIST", "Nils", ("1961",), (), ("PER OLOF BERG",)), ("OLSEN", "Berg Olof Per Jan", ("1961",))) == [WITHIN]        # any name of the one in any name of the other
    row = lambda here, gone: next(n["blocks"] for n in near(E, the_list(here), gone) if n["number"] == here.number)
    assert row(Party("80001", "LINDQVIST PER", born=day), Party("70001", "LINDQVIST", "Per", "Individual", born=day)) == []                # a person and a company
    # real people whom the models took for two (attack v17 and earlier), as the Treasury prints them
    for one, two in ((("KASTSIANOK", "Siarhei Uladzimiravich", ("1984", "10 Dec 1984")), ("KOSTENOK", "Sergey Vladimirovich", ("circa 10 Dec 1984",))), (("SHVENK", "Yauhen", ("1977",), ("Minsk, Belarus",)), ("SHVENK", "Evgeniy", ("05 Jan 1977",), ("Minsk, Belarus",)))):
        assert blocks(one, two)


def test_a_name_is_the_set_of_its_words(E):
    """The same form is used for the score, for the same name and for "two words or more"."""
    for one, two in (("MOHAMED, Mire Mohamed", "MIRE, Mohamed"), ("TIKRITI, Hani 'Abd al-Latif Tilfah", "AL-TIKRITI, Hani abd-al-Latif Tilfah"), ("HARBOUR S.A.", "sa Harbour SA"), ("\u0141\u00d3D\u0179 \u00d8ST", "ost lodz")):
        assert E.form(one) == E.form(two) and len(E.form(one)) >= 2
    for sign in "'`\u00b4\u2018\u2019\u201b\u2032\u2035\uff07\u02b9\u02bb\u02bc\u02bd\u02be\u02bf\u02c8\u02ca\u02cb\u02cf":
        assert E.form(f"SA{sign}ID, O{sign}Neil") == ("oneil", "said"), hex(ord(sign))
    assert E.words("X_A.B") == ("x", "ab") and E.words("\u01fe \u00d8\u0301 \u00df \u00d0 \uff21\uff22 A.\u00c9.1") == ("o", "o", "ss", "\u00f0", "ab", "ae", "1")
    assert E.form("AHMED, Ahmed") == ("ahmed",) and E.form("Zeta alpha") == ("alpha", "zeta") and E.form(" - ") == ()
    man = lambda number, last, first: Party(number, last, first, "Individual", born=("1962",))
    row = lambda gone, here: next(n for n in near(E, the_list(here), gone) if n["number"] == here.number)
    for gone, here, blocked in ((("MOHAMED", "Mire Mohamed"), ("MIRE", "Mohamed"), True), (("MIRE", "Mohamed"), ("MOHAMED", "Mire Mohamed"), True), (("MIRE MIRE", "Mohamed"), ("MOHAMED", "Mire Mohamed"), True),
                                (("HUSSEIN", "Hussein"), ("HUSSEIN", "Hussein"), False), (("HUSSEIN", "Hussein"), ("HUSSEIN", ""), False), (("MIRE", "Mohamed"), ("MIRE", "Mohamed Ali"), False)):
        n = row(man("70001", *gone), man("80001", *here))
        assert n["blocks"] == (["SAME_NAME"] if blocked else []) and n["score"] == max(x["score"] for x in near(E, the_list(man("80001", *here)), man("70001", *gone))), (gone, here)
        assert not blocked or n["score"] == row(man("70001", *here), man("80001", *here))["score"]         # and the score is that of the very same name


def test_fewer_than_five(E):
    """Nothing is stored when fewer than five entries have a score above 0. On the whole list that happens only with names in another alphabet."""
    empty = re.sub(r"(?s)<sdnEntry>.*</sdnEntry>", "", REAL)
    five = [Party(str(81000 + i), w) for i, w in enumerate(("LANTERN QQ", "LANTERN XX", "HARBOUR QQ", "HARBOUR XX", "HARBOUR ZZ"))]
    assert [n["number"] for n in near(E, the_list(*five, base=empty), Party("70001", "LANTERN HARBOUR"))] == ["81000", "81001", "81002", "81003", "81004"]
    assert near(E, the_list(*five[:4], Party("81009", "ZZZZ"), base=empty), Party("70001", "LANTERN HARBOUR")) == []
    assert near(E, WHOLE, ORBITAL.but(name="\u041e\u0420\u0411\u0418\u0422\u0410", aka=())) == [] == near(E, WHOLE, ORBITAL.but(name="-", aka=()))
    assert len(near(E, WHOLE, ORBITAL.but(name="\u041e\u0420\u0411\u0418\u0422\u0410", aka=("ORBITAL LTD",)))) == 5


def test_every_neighbour_has_its_own_score(E):
    """Also one that is there for a number or for one name that is the same: the score is what its names give, whatever brought it here."""
    site = ("Website", "www.lantern.example", "")
    one, two = Party("80001", "COMPLETELY OTHER WORDS", rows=(site,)), Party("80002", "ANY, Other", aka=("HARBOUR LANTERN",))
    record, wanted = E.change_record(ORBITAL.but(name="HARBOUR LANTERN LTD", aka=("LANTERN HARBOUR",), rows=(site,)).removed())
    entries = E.read_list(the_list(one, two))[1]
    scores = E.Nearness({n: e for n, e in entries.items() if e[0] in E.PARTIES}).scores({E.form("HARBOUR LANTERN LTD"), E.form("HARBOUR LANTERN")})
    r = E.neighbours(record, wanted, entries)
    assert {n["number"] for n in r} >= {"80001", "80002"} and all(n["score"] == scores.get(n["number"], 0) for n in r) and scores["80002"] > 0 and "80001" not in scores
    assert [n["number"] for n in r] == sorted((n["number"] for n in r), key=lambda n: (-scores.get(n, 0), int(n)))


def test_what_fits(E):
    gone = Party("70001", "LINDQVIST", "Per Olof", "Individual", born=("12 Mar 1961", "1962"), places=("Oslo, Norway",), rows=(("Nationality Country", "Norway", ""), ("Gender", "Male", "")))
    r = near(E, the_list(gone.but(number="80001", born=("1962", "circa 12 Mar 1961"), places=("Norway: OSLO", "Bergen, Norway"))), gone)[0]
    assert (r["number"], r["fits"]) == ("80001", ["born: 1962", "born: circa 12 Mar 1961", "place of birth: Norway: OSLO", "address: Oslo, Norway"])          # the words count, and only rows of one kind; the gender is no such row
    for a, b in (({"rows": [["address", "Tehran, Iran"]]}, {"rows": [["remark", "Tehran, Iran"], ["address", "-"]]}), ({"rows": [["address", "-"]]}, {"rows": [["address", "..."]]}), ({"rows": []}, {"rows": []}), ({"rows": [["born", "1961"], ["born", "Jan 1965"]]}, {"rows": [["born", "1962 to 1964"], ["born", "unknown"]]})):
        assert E.what_fits(a, b) == [] == E.what_fits(b, a)
    assert E.pair_key(dict(r["record"]), r["record"]) != E.pair_key(r["record"], dict(r["record"], programs=["CUBA"]))


def test_time(E):
    day = datetime(1999, 12, 28, tzinfo=timezone.utc)
    for i in range(9000):
        t = day + timedelta(days=i, seconds=(i * 7919) % 86400)
        s = t.strftime("%Y-%m-%dT%H:%M:%SZ")
        assert E.seconds_of(s) == int(t.timestamp()) and E.stamp_after(s, 86400) == (t + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ") and E.stamp_after(s, 0) == s
    assert E.clean_stamp("2026-12-23 10:00:00.5+00:00") == "2026-12-23T10:00:00Z"
    for bad in ("", "2026-12-23", None, "23 Dec 2026"):
        with pytest.raises(ValueError):
            E.clean_stamp(bad)


def test_every_missing_condition_is_named(E):
    """All combinations of the conditions: a release is possible only when every one is met."""
    now, day = 1_000_000_000, 86400
    for status, waited, after, age, blocks in itertools.product(("OPEN", "RELEASED", "KEPT"), (day - 1, day), (1, 2), (day, day + 1), ([], ["SAME_NUMBER"], ["SAME_NAME", "SAME_BIRTH_DATE"])):
        last = {"fact": 2, "seconds": now - age}
        state = {"first": {"fact": 1, "seconds": now - age - waited}, "last": last}
        gaps = E.release_gaps({"status": status, "after": after}, state, [{"number": "7", "blocks": blocks}, {"number": "8", "blocks": []}], now)
        want = (["HOLD_IS_KEPT"] if status == "KEPT" else []) + (["NOT_READ_TWICE_24_HOURS_APART"] if waited < day else []) + (["NOT_READ_SINCE_THE_HOLD"] if after == 2 else []) + (["LAST_READING_TOO_OLD"] if age > day else [])
        want += [b + ":7" for b in blocks]
        assert gaps == want
    assert E.release_gaps({"status": "OPEN", "after": 1}, {"first": None, "last": None}, [], now) == ["NOT_READ_AS_REMOVED"]

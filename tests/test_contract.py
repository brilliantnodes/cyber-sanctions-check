from .common import *  # noqa

LISTED, GONE, FILE = the_list(ORBITAL, date="12/21/2026"), the_list(), change_file(ORBITAL)
D23, D24, D25, D26 = ("2026-12-%dT%s:00:00Z" % x for x in ((23, "10"), (24, "10"), (25, "09"), (26, "10")))


def ready(desk, whole=GONE, changes=FILE):
    """A hold opened while the party was listed, two readings 24 hours apart, and the model asked: everything a release needs."""
    hold = desk.open(desk.check(LISTED)["fact_id"])
    desk.removal(whole, changes, at=D24)
    desk.removal(whole, changes, at=D25.replace("09", "10"))
    desk.ask()
    return hold


def test_check_stores_the_whole_entry(desk):
    r = desk.check(LISTED)
    assert (r["fact_id"], r["outcome"], r["name"], r["list_date"]) == (1, "LISTED_CYBER", "ORBITAL QUARTZ TRADING", "2026-12-21") and desk.vm.run_validator() is True
    f = desk.c.get_fact(1)
    assert f["record"] == {"number": "70001", "type": "Entity", "names": ["ORBITAL QUARTZ TRADING", "ORBITAL QUARTZ LTD", "KVARTS ORBITA"], "programs": ["CYBER2"], "rows": [["address", "Oslo, Norway"]],
                           "papers": [["Tax ID No.", "7712-345678", "Norway"], ["Website", "www.orbital-quartz.example", ""]]}
    assert (f["at"], f["by"], f["entries"], f["entry_number"]) == ("2026-12-23T10:00:00Z", addr(desk.other), 410, "70001")
    for other in (the_list(ORBITAL.but(city="Bergen")), the_list(ORBITAL, date="12/22/2026"), GONE, LISTED.replace("7712-345678", "7712-345679"), the_list(ORBITAL, count=9), "blocked", None):
        desk.web(other)
        assert desk.vm.run_validator() is False                                         # a validator agrees only when its own reading is the same in every field
    assert desk.check(the_list(ORBITAL.but(programs=("SDGT", "CUBA")), date="12/21/2026"))["outcome"] == "LISTED"
    assert desk.check(the_list(ORBITAL.but(programs=("SDGT", "CYBER4")), date="12/21/2026"))["outcome"] == "LISTED_CYBER"
    assert desk.check(LISTED, "31212")["name"] == "SOUTHFRONT"
    n = desk.c.totals()["facts"]
    for whole, number, why in ((LISTED, "70002", "NOT_ON_LIST"), (the_list(ORBITAL.but(kind="Vessel")), "70001", "OTHER_TYPE"), (None, "70001", "FETCH"), ("blocked", "70001", "LAYOUT"), (the_list(ORBITAL, count=411), "70001", "LAYOUT"),
                               (LISTED.replace("</sdnList>", ""), "70001", "LAYOUT"), (the_list(ORBITAL, ORBITAL), "70001", "LAYOUT"), (the_list(ORBITAL, date="12/20/2026"), "70001", "NOT_THE_NEWEST_LIST")):
        refused(lambda: desk.check(whole, number), why)
    for number in ("070001", "", "70001 ", 70001, "7000x", None, "12345678", "\u0661\u0662"):
        refused(lambda: desk.check(LISTED, number), "entry_number")
    assert desk.c.totals() == {"facts": n, "holds": 0, "newest_list": "2026-12-21", "by_outcome": {"LISTED_CYBER": 3, "LISTED": 1}}
    for bad in (0, -1, 5, True, "1", None):
        refused(lambda: desk.c.get_fact(bad))


def test_a_removal_is_stored_with_its_neighbours(desk):
    r = desk.removal(GONE, FILE)
    assert (r["outcome"], r["name"], r["published"], r["list_date"]) == ("REMOVED", "ORBITAL QUARTZ TRADING", "2026-12-22", "2026-12-23") and len(r["neighbours"]) == 5 and desk.vm.run_validator() is True
    f = desk.c.get_fact(1)
    assert f["removed"]["names"] == ["ORBITAL QUARTZ TRADING", "ORBITAL QUARTZ LTD", "KVARTS ORBITA"] and f["publication"] == "1130"
    assert f["searched"] == ["Tax ID No. 7712-345678 (Norway)", "Website www.orbital-quartz.example"]
    for whole, changes in ((GONE, FILE.replace("7712", "7713")), (the_list(date="12/24/2026"), FILE), (the_list(ORBITAL.but(number="70002")), FILE), (the_list(ORBITAL), FILE), (GONE, None), (None, FILE)):
        desk.web(whole, changes)
        assert desk.vm.run_validator() is False
    changed, added = ORBITAL.removed(action=""), ORBITAL.removed(action=' action="add"')
    for whole, changes, why in ((the_list(ORBITAL.but(kind="Vessel")), FILE, "OTHER_TYPE"), (GONE, change_file(changed), "NOT_IN_FILE"), (GONE, change_file(added), "NOT_IN_FILE"), (GONE, change_file(ORBITAL.but(number="7000")), "NOT_IN_FILE"),
                                (GONE, change_file(ORBITAL, changed), "NOT_IN_FILE"), (GONE, change_file(ORBITAL.removed(lists=("Consolidated List",))), "NOT_SDN"), (GONE, change_file(ORBITAL.but(kind="Vessel")), "OTHER_TYPE"),
                                (GONE, change_file(ORBITAL, date="2026-12-24"), "OLD_LIST"), (the_list(date="12/22/2026"), FILE, "NOT_THE_NEWEST_LIST"), (GONE, "blocked", "LAYOUT"), (GONE, FILE[:-1], "LAYOUT"), (GONE, None, "FETCH"), (None, FILE, "FETCH"),
                                (GONE.replace("<sdnEntry>", "<sdnentry>", 1), FILE, "LAYOUT"), (GONE, change_file(ORBITAL.but(name="\u041e\u0420\u0411\u0418\u0422\u0410", aka=())), "TOO_FEW")):
        refused(lambda: desk.removal(whole, changes), why)
    desk.web(GONE, '"Could not retrieve delta with publication ID 1130."', status=400)
    refused(lambda: desk.c.read_removal("70001", "1130"), "NO_FILE")
    for number, publication in (("70001", "01130"), ("70001", 1130), ("70001", ""), ("x", "1130"), ("70001", "1130/..")):
        refused(lambda: desk.removal(GONE, FILE, number, publication), "entry_number is")
    assert desk.c.totals()["facts"] == 1


def test_real_duplicates_can_not_be_released(desk):
    """The Treasury removed these entries on 27 July 2026, and the same party is still listed under another number."""
    whole, seen = the_list(date="12/18/2026"), {}
    for number, kept in (("36397", "24143"), ("11744", "7006"), ("11746", "11311"), ("8264", "11743"), ("37526", "47488"), ("49463", "49247"), ("51149", "47585"), ("36065", "20201"), ("48745", "45766")):
        r = desk.removal(whole, change("929"), number, "929")
        assert r["neighbours"][0]["number"] == kept and r["neighbours"][0]["blocks"] and not any(n["blocks"] for n in r["neighbours"][1:])
        seen[number] = r["neighbours"][0]["blocks"]
    assert seen["36397"] == ["SAME_NAME_AND_DATE", "SAME_BIRTH_DATE"] and seen["49463"] == ["SAME_NUMBER"] and seen["36065"] == ["SAME_NUMBER", "SAME_NAME_AND_DATE"]
    assert desk.removal(whole, change("872"), "54707", "872")["neighbours"][0]["blocks"] == ["SAME_NUMBER", "SAME_NAME_AND_DATE", "SAME_BIRTH_DATE"]              # removed on 20 May 2026 and listed again
    r = desk.removal(whole, change("929"), "52293", "929")["neighbours"]                                                                       # eight names, no paper and no date: left to the model
    assert (r[0]["number"], r[0]["score"] > 80, r[0]["blocks"]) == ("11599", True, [])
    r = desk.removal(whole, change("789"), "48640", "789")["neighbours"]                                                                       # another company of another country with the same tax number
    assert (r[-1]["number"], r[-1]["score"], r[-1]["shared"], r[-1]["blocks"]) == ("47485", 0, ["Tax ID No. 7838098822 (Russia)"], [])
    for number, why in (("9639", "NOT_SDN"), ("52327", "OTHER_TYPE"), ("24143", "NOT_IN_FILE")):
        refused(lambda: desk.removal(whole, change("929"), number, "929"), why)


def test_a_whole_release(desk):
    fact = desk.check(LISTED)["fact_id"]
    hold = desk.open(fact)
    assert desk.payment() == ("HOLD", "OPEN") and desk.missing(hold) == ["NOT_READ_AS_REMOVED"]
    refused(lambda: desk.ask(), "was not read as removed")
    r = desk.removal(GONE, FILE, at=D24)
    numbers = [n["number"] for n in r["neighbours"]]
    assert desk.missing(hold) == ["NOT_READ_TWICE_24_HOURS_APART"] + ["MODEL_NOT_ASKED:" + n for n in numbers]
    a = desk.ask()
    assert a["answers"] == {n: "OPEN" for n in numbers} and desk.vm.run_validator() is True and desk.c.get_fact(a["fact_id"])["outcome"] == "MODEL_OPEN"
    desk.web(model={"kind.*": SAME})
    assert desk.vm.run_validator() is False
    refused(lambda: desk.ask(), "no neighbour left")
    desk.removal(GONE, FILE, at="2026-12-25T09:59:59Z")
    refused(lambda: desk.release(hold), "not released: NOT_READ_TWICE_24_HOURS_APART")
    desk.removal(GONE, FILE, at="2026-12-25T10:00:00Z")
    assert desk.missing(hold) == []                                                     # the same records: the model's answers still count
    for typed in ("", numbers[0], ", ".join(numbers[:4]), ", ".join(numbers + ["70001"]), ", ".join(numbers + numbers[:1]), " ".join(numbers), "all", None, 5, ", ".join(numbers) + ","):
        refused(lambda: desk.release(hold, typed if typed is not None else 7), "compare the payee with every neighbour")
    for note in ("", "ab", " spaces", "x" * 301, "caf\u00e9", None):
        refused(lambda: desk.release(hold, note=note), "note is")
    for who in (desk.payer, desk.other):
        refused(lambda: desk.release(hold, who=who), "only the person named")
    assert desk.release(hold, ",".join(reversed(numbers)))["valid_until"] == "2026-12-26T10:00:00Z" and desk.payment() == ("RELEASED", "RELEASED")
    h = desk.c.get_hold(hold)
    assert (h["status"], h["name"], h["entry_number"], sorted(h["releases"][0]["compared"])) == ("RELEASED", "ORBITAL QUARTZ TRADING", "70001", sorted(numbers))
    desk.vm.warp("2026-12-26T09:59:59Z")
    assert desk.payment() == ("RELEASED", "RELEASED")
    desk.vm.warp("2026-12-26T10:00:00Z")
    assert desk.payment() == ("HOLD", "EXPIRED") and desk.missing(hold) == []                # exactly 24 hours: the release is over, and the reading is just good enough
    desk.vm.warp("2026-12-26T10:00:01Z")
    assert desk.payment() == ("HOLD", "EXPIRED") and desk.missing(hold) == ["LAST_READING_TOO_OLD"]
    refused(lambda: desk.release(hold), "LAST_READING_TOO_OLD")
    desk.removal(GONE, FILE)
    desk.release(hold)
    assert desk.payment() == ("RELEASED", "RELEASED") and len(desk.c.get_hold(hold)["releases"]) == 2
    desk.keep(hold)
    assert desk.payment() == ("HOLD", "KEPT") and desk.missing(hold) == ["HOLD_IS_KEPT"]
    refused(lambda: desk.keep(hold), "kept already")
    refused(lambda: desk.release(hold), "HOLD_IS_KEPT")


def test_what_ends_a_release(desk):
    hold = ready(desk)
    desk.release(hold)
    desk.removal(GONE, FILE)
    assert desk.payment() == ("RELEASED", "RELEASED")                                   # a later reading with the same neighbours changes nothing
    twin = ORBITAL.but(number="70002", papers=(), rows=())
    desk.removal(the_list(twin), FILE)
    assert desk.payment() == ("HOLD", "NEW_NEIGHBOUR") and "MODEL_NOT_ASKED:70002" in desk.missing(hold)
    desk.ask()
    desk.release(hold)                                                                  # the model said OPEN and the person compared the new one too
    assert desk.payment() == ("RELEASED", "RELEASED")
    desk.removal(the_list(twin.but(city="Bergen")), FILE)
    assert desk.payment() == ("HOLD", "NEW_NEIGHBOUR")                                  # the record of a neighbour changed
    assert desk.ask({"Bergen": SAME})["answers"] == {"70002": "SAME"}
    assert desk.payment() == ("HOLD", "SAME_SINCE") and desk.missing(hold) == ["MODEL_SAYS_SAME:70002"]
    desk.removal(the_list(twin), FILE)
    assert desk.missing(hold) == ["MODEL_SAYS_SAME:70002"]                              # SAME stays while that entry is listed, whatever its record says
    desk.removal(GONE, FILE)
    assert desk.missing(hold) == []                                                     # that entry has left the list too
    desk.release(hold)
    assert desk.payment() == ("RELEASED", "RELEASED")
    desk.check(the_list(ORBITAL))
    assert desk.payment() == ("HOLD", "LISTED_AGAIN") and desk.missing(hold) == ["NOT_READ_AS_REMOVED"]
    refused(lambda: desk.removal(GONE, change_file(ORBITAL, date="2026-12-20")), "look for a later change file")
    assert desk.payment() == ("HOLD", "LISTED_AGAIN")
    desk.removal(GONE, FILE.replace("2026-12-22", "2026-12-23"))
    assert desk.missing(hold) == ["NOT_READ_TWICE_24_HOURS_APART"]                      # the 24 hours start again
    desk.removal(the_list(twin), FILE.replace("2026-12-22", "2026-12-23"))
    assert "MODEL_SAYS_SAME:70002" in desk.missing(hold)                                # and the model's SAME was not forgotten


def test_a_hold_does_not_become_released_by_itself(desk):
    """A new neighbour ends the release for good, also when the next reading does not have it any more."""
    hold = ready(desk)
    desk.release(hold)
    desk.removal(the_list(ORBITAL.but(number="70002", rows=())), FILE)
    assert desk.payment() == ("HOLD", "NEW_NEIGHBOUR") and desk.missing(hold) == ["SAME_NUMBER:70002"]
    desk.removal(GONE, FILE)
    assert desk.payment() == ("HOLD", "NEW_NEIGHBOUR") and desk.missing(hold) == []
    desk.release(hold)
    assert desk.payment() == ("RELEASED", "RELEASED")
    desk.removal(GONE, FILE)
    assert desk.payment() == ("RELEASED", "RELEASED")
    r = desk.removal(the_list(ORBITAL.but(number="70004", name="COMPLETELY OTHER", aka=(), papers=())), FILE)["neighbours"]
    assert (r[-1]["number"], r[-1]["blocks"]) == ("70004", []) and desk.payment() == ("HOLD", "NEW_NEIGHBOUR")          # the last of them, with the same website only


def test_a_reading_that_finds_the_entry_on_the_list(desk):
    hold = ready(desk)
    desk.release(hold)
    r = desk.removal(the_list(ORBITAL), FILE)                                           # back on the list: stored as check() does
    assert r["outcome"] == "LISTED_CYBER" and desk.vm.run_validator() is True and desk.c.get_fact(r["fact_id"])["record"]["number"] == "70001"
    assert desk.payment() == ("HOLD", "LISTED_AGAIN") and desk.missing(hold) == ["NOT_READ_AS_REMOVED"]
    desk.web(GONE, FILE)
    assert desk.vm.run_validator() is False


def test_change_files_and_lists_in_the_wrong_order(desk):
    """An older change file about the same entry, a list from before the last one, and a list with a wrong date in the future."""
    day = lambda d: FILE.replace("2026-12-22", d)
    desk.removal(GONE, day("2026-12-21"), publication="1129")
    desk.removal(GONE, day("2026-12-22"), publication="1131")
    for d, publication in (("2026-12-21", "1129"), ("2026-12-22", "1130"), ("2026-12-22", "999"), ("2026-12-21", "1132")):
        refused(lambda: desk.removal(GONE, day(d), publication=publication), "change file 1131 removed this entry later")
    assert desk.removal(GONE, day("2026-12-22"), publication="1131")["fact_id"] == 3 and desk.removal(GONE, day("2026-12-23"), publication="1132")["fact_id"] == 4
    refused(lambda: desk.removal(the_list(date="12/25/2026"), FILE, publication="1132", at=D23), "FUTURE_LIST")
    refused(lambda: desk.check(the_list(ORBITAL, date="12/23/2027")), "FUTURE_LIST")
    assert desk.c.totals()["newest_list"] == "2026-12-23" and desk.check(the_list(ORBITAL, date="12/24/2026"))["list_date"] == "2026-12-24"
    refused(lambda: desk.check(the_list(ORBITAL, date="12/23/2026")), "NOT_THE_NEWEST_LIST")
    refused(lambda: desk.check(the_list(date="12/25/2026"), at="2026-12-24T10:00:00Z"), "NOT_ON_LIST")           # a call that stores nothing leaves nothing behind
    assert desk.c.totals()["newest_list"] == "2026-12-24"
    assert desk.c.entry("70001")["newest_file"] == ["2026-12-23", 1132]


def test_the_newest_change_file_is_remembered_after_a_relisting(desk):
    """Removed, listed again and removed once more on one day: the first of the two change files is still the older one."""
    day = lambda d: FILE.replace("2026-12-22", d)
    desk.removal(GONE.replace("12/23/2026", "12/22/2026"), day("2026-12-22"), publication="1131")
    assert desk.check(the_list(ORBITAL, date="12/22/2026"))["outcome"] == "LISTED_CYBER" and desk.c.entry("70001")["newest_file"] == ["2026-12-22", 1131]
    refused(lambda: desk.removal(GONE, day("2026-12-22"), publication="1130"), "change file 1131 removed this entry later")
    assert desk.removal(GONE, day("2026-12-22"), publication="1133")["outcome"] == "REMOVED" and desk.c.entry("70001")["newest_file"] == ["2026-12-22", 1133]


def test_a_neighbour_that_was_called_the_same_is_always_shown(desk):
    """Also when five nearer names have pushed it out of the five nearest."""
    twin = ORBITAL.but(number="70002", name="ORBITA QUARZ", aka=(), papers=(), rows=())
    desk.removal(the_list(twin), FILE)
    assert desk.ask({"ORBITA QUARZ": SAME}, neighbours="70002")["answers"] == {"70002": "SAME"}
    crowd = [ORBITAL.but(number=str(80000 + i), aka=(), papers=(), rows=()) for i in range(6)]
    r = desk.removal(the_list(twin, *crowd), FILE)["neighbours"]
    assert [n["number"] for n in r] == ["80000", "80001", "80002", "80003", "80004", "70002"]
    hold = desk.open(1)
    assert "MODEL_SAYS_SAME:70002" in desk.missing(hold)


def test_ask_model(desk):
    desk.removal(GONE, FILE)
    numbers = [n["number"] for n in desk.c.get_fact(1)["neighbours"]]
    for typed in ("70001", numbers[0] + ", 70001", numbers[0] + "," + numbers[0], "x", numbers[0] + ";" + numbers[1], 5, None):
        refused(lambda: desk.ask(neighbours=typed), "type entry numbers of neighbours")
    refused(lambda: desk.ask(number="70002"), "was not read as removed")
    refused(lambda: desk.ask(number=70001), "was not read as removed")
    refused(lambda: desk.ask(model="  "), "NO_MODEL")
    refused(lambda: desk.ask(model={"no such text": SAME}), "NO_MODEL")
    assert desk.ask(neighbours=numbers[1] + ", " + numbers[0])["answers"] == {numbers[0]: "OPEN", numbers[1]: "OPEN"}
    refused(lambda: desk.ask(neighbours=numbers[0]), "type entry numbers")
    assert desk.ask()["answers"] == {n: "OPEN" for n in numbers[2:]}
    assert desk.c.totals()["by_outcome"] == {"REMOVED": 1, "MODEL_OPEN": 2}
    same = ORBITAL.but(number="70002", rows=())
    desk.removal(the_list(same), FILE)
    refused(lambda: desk.ask(), "no neighbour left")                                    # code has blocked it already, so nobody is asked about it


def test_a_person_beside_a_company(desk):
    """The model is never asked whether a person and a company are the same party: it once said SAME of a man and his firm (attack v16)."""
    person = ORBITAL.but(number="70002", kind="Individual", rows=(), born=("01 Jan 1970",))
    whole = the_list(person)
    desk.removal(whole, FILE, at=D24)
    hold = desk.open(1)
    desk.removal(whole, FILE, at="2026-12-25T10:00:00Z")
    near = {n["number"]: n for n in desk.c.hold_file(hold)["neighbours"]}
    assert near["70002"]["model"] == "OTHER_KIND" and near["70002"]["blocks"] == [] and near["70002"]["shared"] == ["Tax ID No. 7712-345678 (Norway)"]
    assert "MODEL_NOT_ASKED:70002" not in desk.missing(hold) and len(desk.missing(hold)) == len(near) - 1 >= 5 - 1
    refused(lambda: desk.ask(neighbours="70002"), "type entry numbers of neighbours of the same kind")
    assert "70002" not in desk.ask()["answers"]
    assert desk.missing(hold) == []
    refused(lambda: desk.ask(), "no neighbour left")
    refused(lambda: desk.release(hold, ", ".join(sorted(set(near) - {"70002"}))), "compare the payee with every neighbour")     # the person still compares it
    desk.release(hold)
    assert desk.payment() == ("RELEASED", "RELEASED")
    desk.removal(the_list(person.but(kind="Entity")), FILE)                                                                       # the Treasury corrects the kind: another record
    assert desk.payment() == ("HOLD", "NEW_NEIGHBOUR") and desk.missing(hold) == ["SAME_NUMBER:70002"]


def test_two_people_with_one_birthday(desk):
    """Nobody is asked about another person who was born on the same day: the models did not agree about KUZNETSOV, Andrey and KUZNETSOV, Eduard (attack v16), and took one man in two spellings for two men."""
    gone = Party("70001", "KASTSIANOK", "Siarhei Uladzimiravich", "Individual", born=("1984", "10 Dec 1984"))
    here = lambda *born: the_list(Party("70002", "KOSTENOK", "Sergey Vladimirovich", "Individual", born=born))
    desk.removal(here("10 Dec 1984"), change_file(gone), at=D24)
    hold = desk.open(1, name="Siarhei Uladzimiravich KASTSIANOK")
    fact = desk.removal(here("10 Dec 1984"), change_file(gone), at="2026-12-25T10:00:00Z")
    assert (fact["neighbours"][0]["number"], fact["neighbours"][0]["blocks"]) == ("70002", ["SAME_BIRTH_DATE"])
    refused(lambda: desk.ask(neighbours="70002"), "type entry numbers of neighbours of the same kind")
    assert "70002" not in desk.ask()["answers"] and desk.missing(hold) == ["SAME_BIRTH_DATE:70002"]
    refused(lambda: desk.release(hold), "SAME_BIRTH_DATE:70002")
    fact = desk.removal(here("1984"), change_file(gone), at="2026-12-25T11:00:00Z")                                               # the Treasury prints the year alone now: the model is asked
    assert fact["neighbours"][0]["blocks"] == [] and desk.missing(hold) == ["MODEL_NOT_ASKED:70002"]


def test_open_hold(desk):
    fact = desk.check(LISTED)["fact_id"]
    for name in ("ORBITAL QUARTZ", "", "...", "ORBITAL QUARTZ TRADING LTD", None, 5, "ORBITALQUARTZ TRADING", "x" * 400):
        refused(lambda: desk.open(fact, name=name), "not one of the names")
    refused(lambda: desk.open(fact, person=desk.payer), "another account")
    for bad in ("0x0", "0x" + "0" * 40, "", "0x" + "g" * 40):
        refused(lambda: desk.open(fact, person=bad), "0x address")
    for ref in ("", " x", "x" * 81, "caf\u00e9", None):
        refused(lambda: desk.open(fact, ref), "payment_ref is")
    for bad in (0, 2, -1, True, "1"):
        refused(lambda: desk.open(bad), "no fact with this number")
    company = desk.check(the_list(ORBITAL.but(number="70005", name="UNIVISA S.A.", aka=("AL-TURKI O'NEIL",)), date="12/21/2026"), "70005")["fact_id"]
    for i, name in enumerate(("UNIVISA SA", "univisa s.a.", "S.A. Univisa", "AL TURKI ONEIL", "O'Neil Al-Turki, Al")):
        desk.open(company, f"other {i}", name=name)
    for name in ("UNIVISA", "ALTURKI ONEIL", "UNIVISA S A"):
        refused(lambda: desk.open(company, name=name), "not one of the names")
    hold = desk.open(fact, name="  orbital quartz ltd. ")
    assert desk.c.get_hold(hold)["name"] == "ORBITAL QUARTZ LTD" and desk.payment() == ("HOLD", "OPEN") and desk.payment("invoice 2") == ("NO_HOLD", "NO_HOLD")
    refused(lambda: desk.open(fact), "used this payment_ref before")
    gone = desk.removal(GONE, FILE)["fact_id"]
    assert desk.open(gone, "invoice 2") == 7                                            # a hold can also begin with a removal
    asked = desk.ask()["fact_id"]
    refused(lambda: desk.open(asked, "invoice 3"), "a hold needs")
    for who in (desk.payer, desk.other):
        refused(lambda: desk.keep(hold, who), "only the person named")
    for bad in (0, 8, True, "1"):
        refused(lambda: desk.c.get_hold(bad), "no hold with this number")
    refused(lambda: desk.c.payment("0x12", "invoice 1"), "0x address")


def test_a_reading_from_before_the_hold_is_not_enough(desk):
    desk.removal(GONE, FILE, at=D23)
    gone = desk.removal(GONE, FILE, at=D24)["fact_id"]
    desk.ask()
    hold = desk.open(gone)
    assert desk.missing(hold) == ["NOT_READ_SINCE_THE_HOLD"]
    desk.removal(GONE, FILE)
    assert desk.missing(hold) == []


def test_one_hold_and_its_neighbour_do_not_touch_each_other(desk):
    first = ready(desk)
    fact = desk.c.entry("70001")["last"]["fact"]
    second = desk.open(fact, "invoice 2")
    desk.release(first)
    assert desk.payment() == ("RELEASED", "RELEASED") and desk.payment("invoice 2") == ("HOLD", "OPEN")
    desk.keep(second)
    assert desk.payment() == ("RELEASED", "RELEASED") and desk.payment("invoice 2") == ("HOLD", "KEPT")


def test_views(desk):
    desk.check(LISTED)
    desk.removal(GONE, FILE)
    desk.ask()
    h = desk.c.history("70001", 0, 50)
    assert [(x["id"], x["outcome"]) for x in h] == [(1, "LISTED_CYBER"), (2, "REMOVED"), (3, "MODEL_OPEN")] and h[1]["publication"] == "1130"
    assert [x["id"] for x in desk.c.history("70001", 1, 1)] == [2] and desk.c.history("5", 0, 50) == [] and desk.c.history("70001", -5, 2)[0]["id"] == 1
    e = desk.c.entry("70001")
    assert (e["listed"]["fact"], e["first"]["fact"], e["last"]["fact"], e["same"]) == (1, 2, 2, {}) and desk.c.entry("5") == {"listed": None, "first": None, "last": None, "newest_file": None, "changed": 0, "same": {}}
    assert e["newest_file"] == ["2026-12-22", 1130]
    r = desk.c.get_rules()
    assert "SAME_NUMBER" in r and "limits" in r


def test_no_call_reads_a_stored_text_twice(desk, monkeypatch):
    """Studio's engine gave back a damaged text for the second reading of some long texts in one call, so ask_model failed for 8397 and 12751 on every send (24 December 2026)."""
    import json
    seen, real = [], json.loads
    monkeypatch.setattr(json, "loads", lambda text, *a, **k: (seen.append(text), real(text, *a, **k))[1])

    def once(call):
        seen.clear()
        out = call()
        stored = [t for t in seen if '"entry_number"' in t]                              # facts and holds
        assert len(stored) == len(set(stored))
        return out, len(stored)

    fact = once(lambda: desk.check(LISTED))[0]["fact_id"]
    hold, n = once(lambda: desk.open(fact))
    assert n == 1
    once(lambda: desk.removal(GONE, FILE, at=D24))
    assert once(lambda: desk.ask())[1] == 1 and once(lambda: desk.removal(GONE, FILE, at="2026-12-25T10:00:00Z"))[1] == 1
    numbers = desk.near(hold)
    for call, reads in ((lambda: desk.release(hold, numbers), 2), (lambda: desk.payment(), 1), (lambda: desk.c.hold_file(hold), 2), (lambda: desk.c.history("70001", 0, 50), 4), (lambda: desk.keep(hold), 1), (lambda: desk.c.get_fact(2), 1)):
        assert once(call)[1] == reads
    once(lambda: desk.removal(the_list(ORBITAL), FILE))

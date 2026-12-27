"""Midnight. The files of the Treasury carry a day in Washington, and the transaction time is UTC, so the two days differ for some hours of every day.
Which facts count, and in which order, comes from the number of a fact alone and never from a day."""
from datetime import datetime, timedelta, timezone

from .common import *  # noqa

FILE = change_file(ORBITAL)                                   # removed on 22 December
GONE, LISTED = the_list(date="12/23/2026"), the_list(ORBITAL, date="12/23/2026")
at = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")


def story(desk, t, day="12/23/2026"):
    """Listed, removed twice, released, listed again and removed again. Every list has the same day. Returns all answers, without the times."""
    gone, listed, out = the_list(date=day), the_list(ORBITAL, date=day), []
    file = change_file(ORBITAL, date=f"{day[6:]}-{day[:2]}-{day[3:5]}")
    go = lambda seconds=0: at(t + timedelta(seconds=seconds))
    note = lambda hold: out.append((desk.payment(f"payment {hold}"), desk.missing(hold)))
    hold = desk.open(desk.check(listed, at=go())["fact_id"], ref="payment 1")
    assert hold == 1
    note(1)
    for s in (1, 86400, 86401):
        out.append(desk.removal(gone, file, at=go(s))["outcome"])
        note(1)
    desk.release(1, at=go(86402))
    note(1)
    desk.vm.warp(go(2 * 86400 + 1))
    note(1)
    desk.vm.warp(go(2 * 86400 + 2))
    note(1)
    desk.removal(gone, file, at=go(2 * 86400 + 3))
    desk.release(1)
    note(1)
    out.append(desk.check(listed)["outcome"])                 # in the very same second as the release
    note(1)
    out.append(desk.removal(gone, file)["outcome"])           # and the removal again in the same second: the 24 hours start again
    note(1)
    out.append([f["outcome"] for f in desk.c.history("70001", 0, 50)])
    return out


@pytest.mark.parametrize("start", ["2026-12-23T23:59:58Z", "2026-12-23T23:59:59Z", "2026-12-24T00:00:00Z", "2026-12-24T00:00:01Z", "2026-12-24T04:59:59Z", "2026-12-24T05:00:00Z", "2026-12-24T20:00:00Z", "2026-12-30T23:59:59Z", "2027-02-27T23:59:59Z", "2028-02-28T00:30:00Z"])
def test_the_answer_does_not_depend_on_where_midnight_falls(desk, start):
    out = story(desk, datetime.strptime(start, "%Y-%m-%dT%H:%M:%SZ"))
    assert out == [(("HOLD", "OPEN"), ["NOT_READ_AS_REMOVED"]), "REMOVED", (("HOLD", "OPEN"), ["NOT_READ_TWICE_24_HOURS_APART"]), "REMOVED", (("HOLD", "OPEN"), ["NOT_READ_TWICE_24_HOURS_APART"]),
                   "REMOVED", (("HOLD", "OPEN"), []), (("RELEASED", "RELEASED"), []), (("RELEASED", "RELEASED"), []), (("HOLD", "EXPIRED"), ["LAST_READING_TOO_OLD"]), (("RELEASED", "RELEASED"), []),
                   "LISTED_CYBER", (("HOLD", "LISTED_AGAIN"), ["NOT_READ_AS_REMOVED"]), "REMOVED", (("HOLD", "LISTED_AGAIN"), ["NOT_READ_TWICE_24_HOURS_APART"]),
                   ["LISTED_CYBER", "REMOVED", "REMOVED", "REMOVED", "REMOVED", "LISTED_CYBER", "REMOVED"]]


def test_the_day_in_washington_and_the_day_in_utc(desk):
    """In the evening in Washington it is already the next day in UTC. The last list of the evening and the first one of the next morning are both read, in that order."""
    listed, gone = (lambda d: the_list(ORBITAL, date=d)), (lambda d: the_list(date=d))
    desk.check(listed("12/23/2026"), at="2026-12-24T04:30:00Z")                       # 23:30 on 23 December in Washington
    assert desk.removal(gone("12/23/2026"), change_file(ORBITAL, date="2026-12-23"), at="2026-12-24T04:40:00Z")["outcome"] == "REMOVED"           # a second publication of the same evening
    assert desk.check(listed("12/23/2026"), at="2026-12-24T04:50:00Z")["outcome"] == "LISTED_CYBER"                                               # and a third one
    assert desk.c.entry("70001")["first"] is None
    assert desk.removal(gone("12/24/2026"), change_file(ORBITAL, date="2026-12-24"), publication="1131", at="2026-12-24T05:10:00Z")["outcome"] == "REMOVED"
    refused(lambda: desk.check(listed("12/23/2026"), at="2026-12-24T05:20:00Z"), "NOT_THE_NEWEST_LIST")
    refused(lambda: desk.removal(gone("12/24/2026"), change_file(ORBITAL, date="2026-12-23")), "change file 1131 removed this entry later")
    refused(lambda: desk.removal(gone("12/24/2026"), change_file(ORBITAL, date="2026-12-25"), publication="1132"), "OLD_LIST")
    assert [f["outcome"] for f in desk.c.history("70001", 0, 50)] == ["LISTED_CYBER", "REMOVED", "LISTED_CYBER", "REMOVED"]


def test_a_list_of_a_later_day(desk):
    """A list may be dated one day after the day in UTC, never two."""
    for t, day, good in (("2026-12-30T23:59:59Z", "12/31/2026", True), ("2026-12-30T23:59:59Z", "01/01/2027", False), ("2026-12-31T00:00:00Z", "01/01/2027", True), ("2026-12-31T23:59:59Z", "01/02/2027", False),
                         ("2027-02-27T12:00:00Z", "03/01/2027", False), ("2027-02-28T00:00:00Z", "03/01/2027", True), ("2028-02-28T23:59:59Z", "02/29/2028", True), ("2028-02-28T23:59:59Z", "03/01/2028", False)):
        if good:
            assert desk.check(the_list(ORBITAL, date=day), at=t)["outcome"] == "LISTED_CYBER"
        else:
            refused(lambda: desk.check(the_list(ORBITAL, date=day), at=t), "FUTURE_LIST")


def test_the_clock_against_the_one_of_python():
    """Every day from 1970 to 2199, at both ends of the day."""
    E, t = clock(), datetime(1970, 1, 1, tzinfo=timezone.utc)
    while t.year < 2200:
        for s in (0, 1, 86399):
            u = t + timedelta(seconds=s)
            assert E.seconds_of(at(u)) == int(u.timestamp())
        assert E.stamp_after(at(u), 86400) == at(u + timedelta(days=1)) and E.stamp_after(at(t), 86399) == at(u) and E.stamp_after(at(u), 1) == at(u + timedelta(seconds=1))
        t += timedelta(days=1)


def clock():
    return engine()

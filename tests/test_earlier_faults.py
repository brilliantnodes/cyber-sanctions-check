"""Kinds of faults that reviewers have found in other contracts, tried on this one."""
import copy
import json

from .common import *  # noqa

FILE, GONE, LISTED = change_file(ORBITAL), the_list(date="12/23/2026"), the_list(ORBITAL, date="12/21/2026")


def leaves(x, path=()):
    """The path of every value inside a result, and of every list and dictionary."""
    yield path
    for k in (x if isinstance(x, dict) else range(len(x)) if isinstance(x, list) else ()):
        yield from leaves(x[k], path + (k,))


def changed(x, path):
    """The same result with only the value at this path changed."""
    y = copy.deepcopy(x)
    if not path:
        return dict(y, more=1)
    at = y
    for k in path[:-1]:
        at = at[k]
    v = at[path[-1]]
    at[path[-1]] = v + "x" if isinstance(v, str) else v + 1 if isinstance(v, int) else v + ["x"] if isinstance(v, list) else dict(v, more=1)
    return y


def test_a_validator_accepts_no_result_with_one_changed_value(desk):
    """A verdict that is only partly the same must not be accepted: every single value of a reading is changed once."""
    for call in (lambda: desk.check(LISTED), lambda: desk.removal(GONE, FILE)):
        call()
        true = desk.vm._captured_validators[-1][0]
        assert desk.vm.run_validator(leader_result=true) is True
        result, n = json.loads(true), 0
        for path in leaves(result):
            wrong = json.dumps(changed(result, path), sort_keys=True)
            assert wrong != true and desk.vm.run_validator(leader_result=wrong) is False, path
            n += 1
        assert n > 20
        assert desk.vm.run_validator(leader_error=Exception("no")) is False


SIGNS = [".5 EUR", "-0.42", "- 0.42", "\u2212 0.42", "<0.05", "> 0.05", "<= 35", "35 or less", "1.00% (basis points)", "1,000", "1.000", "0.50", "5e-3", "(12)", "+7 495", "2:00", "01:00 p.m.", "31/12/2026", "12/31/2026"]


def test_signs_points_and_units_are_stored_as_printed(desk):
    """No value of a record is turned into a number: a sign, a leading point, a unit or a comparison stays."""
    party = ORBITAL.but(rows=tuple(("Secondary sanctions risk", s, "") for s in SIGNS), papers=tuple(("Tax ID No.", s, "Norway") for s in SIGNS))
    stored = json.dumps(desk.c.get_fact(desk.check(the_list(party, date="12/21/2026"))["fact_id"])["record"], ensure_ascii=False)
    removed = json.dumps(desk.c.get_fact(desk.removal(GONE, change_file(party))["fact_id"])["removed"], ensure_ascii=False)
    for s in SIGNS:
        assert json.dumps(s, ensure_ascii=False) in stored and json.dumps(s, ensure_ascii=False) in removed, s


def test_the_same_event_twice_changes_no_answer(desk):
    """Listed twice, removed twice, released twice and kept twice."""
    desk.check(LISTED)
    hold = desk.open(desk.check(LISTED)["fact_id"])
    assert desk.payment() == ("HOLD", "OPEN") and desk.missing(hold) == ["NOT_READ_AS_REMOVED"]
    for t in ("2026-12-24T10:00:00Z", "2026-12-24T10:00:01Z", "2026-12-25T10:00:01Z", "2026-12-25T10:00:02Z"):
        desk.removal(GONE, FILE, at=t)
        assert desk.payment() == ("HOLD", "OPEN")
    assert desk.c.entry("70001")["first"]["at"] == "2026-12-24T10:00:00Z" and desk.missing(hold) == []
    for _ in range(2):
        desk.release(hold)
        desk.removal(GONE, FILE)
        assert desk.payment() == ("RELEASED", "RELEASED")
    desk.keep(hold)
    refused(lambda: desk.keep(hold), "kept already")
    refused(lambda: desk.release(hold), "HOLD_IS_KEPT")
    assert desk.payment() == ("HOLD", "KEPT")
    refused(lambda: desk.open(1), "used this payment_ref before")          # the same payment cannot get a second hold, which would hide the first

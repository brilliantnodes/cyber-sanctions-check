"""Random histories against a second description of the rules, written from the list of events and not from the contract's state."""
import random
from datetime import datetime, timedelta, timezone

import pytest

from .common import *  # noqa

START = datetime(2026, 12, 23, 10, tzinfo=timezone.utc)
SMALL = REAL[:REAL.index("<sdnEntry>")] + "<sdnEntry>".join([""] + REAL[REAL.index("<sdnEntry>"):].split("<sdnEntry>")[1:121]).rstrip() + "\n</sdnList>\n"        # 120 entries, to be quick
TWINS = [ORBITAL.but(number="70002", papers=(), rows=()), ORBITAL.but(number="70002", papers=(), rows=(), city="Bergen"), ORBITAL.but(number="70003", name="ORBITAL KVARTS TRADING", rows=()),
         ORBITAL.but(number="70004", kind="Individual", papers=(), rows=())]     # an equal name, the same with a changed record, a shared number, and a person with the equal name


class Book:
    """What must be true, worked out again from all events every time."""

    def __init__(self):
        self.events = []                  # (kind, time, data)

    def add(self, kind, t, **data):
        self.events.append((kind, t, data))

    def since_listed(self):
        i = max([k for k, e in enumerate(self.events) if e[0] == "listed"], default=-1)
        return [(k, e) for k, e in enumerate(self.events) if k > i and e[0] == "removed"]

    def answer(self, near):
        """near: (number, record). SAME while the number is there; OPEN only for this very record."""
        said = [e[2]["answers"] for e in self.events if e[0] == "model"]
        if any(a == "SAME" and n == near[0] for s in said for (n, _r), a in s.items()):
            return "SAME"
        return "OPEN" if any(near in s for s in said) else ""

    def missing(self, hold, t):
        out, readings = set(), self.since_listed()
        if any(e[0] == "kept" and e[2]["hold"] == hold for e in self.events):
            out.add("HOLD_IS_KEPT")
        if not readings:
            return out | {"NOT_READ_AS_REMOVED"}
        (_i, first), (k, last) = readings[0], readings[-1]
        opened = next(i for i, e in enumerate(self.events) if e[0] == "opened" and e[2]["hold"] == hold)
        if last[1] - first[1] < timedelta(hours=24):
            out.add("NOT_READ_TWICE_24_HOURS_APART")
        if k < opened:
            out.add("NOT_READ_SINCE_THE_HOLD")
        if t - last[1] > timedelta(hours=24):
            out.add("LAST_READING_TOO_OLD")
        for near in last[2]["near"]:
            a = self.answer(near)
            if near[0] == "70003":
                out.add("SAME_NUMBER:70003")
            if a != "OPEN" and not (a == "" and near[0] in ("70003", "70004")):
                out.add(("MODEL_SAYS_SAME:" if a else "MODEL_NOT_ASKED:") + near[0])
        return out

    def payment(self, hold, t):
        mine = [(i, e) for i, e in enumerate(self.events) if e[2].get("hold") == hold]
        if any(e[0] == "kept" for _i, e in mine):
            return "HOLD"
        released = [(i, e) for i, e in mine if e[0] == "released"]
        if not released:
            return "HOLD"
        i, (_k, at, data) = released[-1]
        for kind, _t, d in self.events[i:]:
            if kind == "listed" or (kind == "model" and "SAME" in d["answers"].values()):
                return "HOLD"
        seen = data["near"]
        for kind, _t, d in self.events[i:]:                                              # one reading after the other: nothing that the one before it did not have
            if kind == "removed":
                if d["near"] - seen:
                    return "HOLD"
                seen = d["near"]
        return "HOLD" if t - at >= timedelta(hours=24) else "RELEASED"


@pytest.mark.parametrize("seed", range(50))
def test_history(desk, seed):
    rnd, book, t, holds, released = random.Random(seed), Book(), START, {}, 0
    on_list, twins = True, []
    for _step in range(45):
        t += timedelta(minutes=rnd.choice((1, 30, 300, 720, 1440)))
        desk.vm.warp(t.strftime("%Y-%m-%dT%H:%M:%SZ"))
        whole = the_list(*([ORBITAL] if on_list else []), *twins, date=t.strftime("%m/%d/%Y"), base=SMALL)
        move = rnd.choices(("list", "twins", "check", "removal", "ask", "open", "release", "keep"), (1 if on_list else 0.15, 0.7, 1, 6, 5, 1, 5, 0.3))[0]
        if move == "list":
            on_list = not on_list
        elif move == "twins":
            twins = rnd.choice(([], [], [TWINS[0]], [TWINS[1]], [TWINS[2]], [TWINS[0], TWINS[2]], [TWINS[3]], [TWINS[1], TWINS[3]]))
        elif move == "check":
            if on_list:
                book.add("listed", t, fact=desk.check(whole)["fact_id"])
            else:
                refused(lambda: desk.check(whole), "NOT_ON_LIST")
        elif move == "removal":
            file = change_file(ORBITAL, date=t.strftime("%Y-%m-%d"))
            if on_list:
                book.add("listed", t, fact=desk.removal(whole, file)["fact_id"])
            else:
                r = desk.removal(whole, file)
                book.add("removed", t, near={(n["number"], next((p.city for p in twins if p.number == n["number"]), "")) for n in r["neighbours"]}, fact=r["fact_id"])
                assert {n["number"] for n in r["neighbours"]} >= {p.number for p in twins}
        elif move == "ask":
            says = SAME if rnd.random() < 0.15 else DIFFERENT
            todo = {n for n in (book.since_listed() or [(0, (0, 0, {"near": set()}))])[-1][1][2]["near"] if not book.answer(n) and n[0] not in ("70003", "70004")}
            if todo:
                got = desk.ask({"name: ORBITAL QUARTZ TRADING.*": says, "": DIFFERENT})["answers"]
                assert set(got) == {n for n, _r in todo} and all(a == "OPEN" or n == "70002" for n, a in got.items())
                book.add("model", t, answers={n: got[n[0]] for n in todo})
            else:
                refused(lambda: desk.ask())
        elif move == "open" and book.events:
            fact = rnd.choice([e[2]["fact"] for e in book.events if e[0] in ("listed", "removed")])
            holds[desk.open(fact, f"invoice {len(holds)}")] = f"invoice {len(holds)}"
            book.add("opened", t, hold=len(holds))
        elif move in ("release", "keep") and holds:
            hold = rnd.choice(sorted(holds))
            if move == "keep":
                if "HOLD_IS_KEPT" in book.missing(hold, t):
                    refused(lambda: desk.keep(hold), "kept already")
                else:
                    desk.keep(hold)
                    book.add("kept", t, hold=hold)
            elif book.missing(hold, t):
                refused(lambda: desk.release(hold), "not released")
            else:
                desk.release(hold)
                released += 1
                book.add("released", t, hold=hold, near=book.since_listed()[-1][1][2]["near"])
        for hold, ref in holds.items():
            assert set(desk.missing(hold)) == book.missing(hold, t), (seed, _step, move)
            assert desk.payment(ref)[0] == book.payment(hold, t), (seed, _step, move)
    test_history.released = getattr(test_history, "released", 0) + released


def test_the_histories_had_releases():
    assert getattr(test_history, "released", 0) > 20

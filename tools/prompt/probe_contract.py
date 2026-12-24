# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

"""Prompt probe: one removed record and its neighbours, asked as the contract does."""

from genlayer import *

#ENGINE#


def reading(one, others) -> tuple:
    raw = []

    def ask(p):
        raw.append(str(gl.nondet.exec_prompt(p)))
        return raw[-1]

    got = {}
    for o in others:
        k = len(raw)
        a = pair_answer(ask, one, o)
        got[o["number"]] = a
        raw[k:] = [o["number"] + " " + a + " " + " / ".join(parse_answer(x) for x in raw[k:]) + " | " + raw[-1][-420:]]
    return got, raw


class PromptProbe(gl.Contract):
    n: u32

    def __init__(self):
        self.n = u32(0)

    @gl.public.write
    def ask(self, one: str, others: str) -> dict:
        def lead():
            a, raw = reading(json.loads(one), json.loads(others))
            return {"answers": json.dumps(a, sort_keys=True), "raw": raw}

        def check(r):
            a, raw = reading(json.loads(one), json.loads(others))
            print("PROBE " + json.dumps(a, sort_keys=True) + " ".join(raw)[-600:])
            return isinstance(r, gl.vm.Return) and r.calldata["answers"] == json.dumps(a, sort_keys=True)

        out = gl.vm.run_nondet_unsafe(lead, check)
        self.n = u32(int(self.n) + 1)
        return out

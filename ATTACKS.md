# Independent live attacks

Before anything was published, this contract was attacked on GenLayer Studio by independent testers who had not written it. For each attack the tester wrote the plan and the expected answers before the first transaction, sent each case once, and never sent one again to get a better answer. One wrong stored result was enough to fail a build.

Six designs were tested. The first five failed and were given up. This repository's history begins with the fifth.

| Design 6 | Transactions | Result |
|---|---|---|
| First attack | 433 | **Failed.** One wrong stored result, an answer of the validators' models: a man and his registered business were called the same party. Two planned cases ended without a majority. |
| Second attack | 510 | **Failed.** The models compared 230 pairs of records. 7 of the 213 stored answers were wrong, and 17 pairs got no majority. After one wrong answer, with made-up records, a test payment was released although the man was still listed in another spelling. |
| Third attack: this build, without a model | 387 | **No wrong stored result, no wrong answer of a view, and no release that the rules forbid.** No transaction was without a majority. 18 releases were given and 21 refused, each as the README says. |

After the second attack the question to the models was taken out. Five fixed rules in code now block a release, and a named person decides about the rest. `runs/with-a-model.json` has all questions of the second attack.

## What did not go as planned in the third attack

- 373 of the 380 easy cases ended as planned on their one send. The other seven are a mistake of the tester: a copy of the contract with a shortened list had lost the wrong five entries. One case was sent to that copy and got the right answer for the list that the copy really had. The other six were not sent. On a repaired copy all eight cases of this group ended as planned, once each. They are counted as extras.
- The tester found five sentences in the README that said too much or too little. They are corrected. The contract was not changed after the attack.
- Not tested in this attack: a real wait of 24 hours between two readings (copies with 60, 40 and 20 seconds were used), a change of the Treasury's list during the test, and a refusal by the Treasury's site.

All transactions of the third attack are in `runs/independent-test.json`.

## Checks by the author after the attacks

On 27 and 28 December 2026 the author of the contract tried two more things. These are own checks, not independent ones, and the contract was not changed.

- **Midnight.** From 00:00 to 05:00 UTC it is still the day before in Washington, and the Treasury's files carry Washington's day. 12 cases were written down first and sent once each to the live contract, five before midnight UTC and seven after it. All ended as planned. A release after a real wait of three days between the two readings stayed valid over midnight, with the same end. A second reading 85 minutes after the first one, but on the next day, did not count as 24 hours, and the release was refused. A blocked removal was still blocked after three days. All calls and answers are in `runs/midnight.json`, and `tests/test_midnight.py` tries ten starting times on both sides of midnight, of a month, of a year and of 29 February.
- **Faults found in other contracts** (`tests/test_earlier_faults.py`). A validator refuses a reading in which any single value is changed. Signs, leading points, units and comparisons such as `.5`, `- 0.42` or `35 or less` are stored as printed. The same event twice, listed, removed, released or kept, changes no answer.

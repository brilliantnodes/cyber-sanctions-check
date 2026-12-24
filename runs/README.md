# Recorded runs

| File | What it is |
|---|---|
| `easy-d7a.json` | The build in this repository on Studio, 24 December 2026: the README's example and other readings on the real build, and whole releases of really removed parties on the rehearsal build. All 52 steps and 18 views as expected. Four whole releases; two removals of parties that are still listed under another number, 52293 and 8378, were not released. |
| `removals-local.json` | Not a run on Studio: the contract's code, run on a computer (`tools/removals.py`) on every entry that the Treasury's change files 153 to 1126 (October 2023 to December 2026, 417 files, 111 of them with removals) removed and that was a person or a company on the SDN List, against the whole list of 18 December 2026. 1,517 entries: 899 persons and 618 companies. 17 have a block. For each: the change file, the name, and the neighbours with score and blocks. |
| `list-local.json` | Not a run on Studio: each of the 17,736 persons and companies on that list, one after the other, taken as if the Treasury had removed it, and compared with all others by the same code (`tools/removals.py` without change files). It names every pair in which one of the four rules about names, dates and places would block the one because of the other. |
| `spellings-local.json` | Not a run on Studio: 600 listed parties with two very alike names. One name stays on the list, and the entry with its other names is taken as the removed one (`tools/spellings.py`). 594 were among the five nearest, 563 of them the first. The others are named in the file. |
| `with-a-model.json` | Why this contract asks no model: all 201 questions of an independent test of the last build that asked one, on Studio, 24 December 2026. 230 pairs of records. 213 answers were stored, and 7 of them were not the right ones. For 17 pairs, in 16 transactions, the validators did not agree. The file says for each question what the leader's model said, whether it was stored, whether it was as expected, and the votes. |

`easy-d7a.json` is a run on GenLayer Studio, with every transaction, its hash, votes and result. Nothing was sent again to get a better answer. Only a step that did not reach the contract's answer from outside (a time-out, a crash of Studio's engine, a file that could not be loaded) would have been sent again, and then all sends would be in the record: here there was none.

## Earlier builds

This repository's history has the earlier builds and their runs. In December 2026 six designs of this contract were tested on Studio by independent attacks before anything was published. Five of them failed, among other things because they read the Treasury's web pages in place of its data files, or because text and code differed on unusual names. The sixth failed twice, only for the answers of the models; this build is that design without them.

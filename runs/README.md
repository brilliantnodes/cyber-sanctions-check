# Recorded runs

The files of runs on GenLayer Studio have every transaction with its hash, votes and result. Nothing was sent again to get a better answer. Only a step that did not reach the contract's answer from outside (a time-out, a crash of Studio's engine, a file that could not be loaded) was sent again, and then all sends are in the record.

| File | What it is |
|---|---|
| `questions-real.json` | The contract's question to the models of Studio about 56 real removals and their neighbours, 281 pairs, on 24 December 2026. All transactions were accepted, and no validator that voted disagreed. 11 pairs are the same party under two entry numbers: all `SAME`. One more `SAME` was not expected: 8378 and 7860, see the main README. All others `OPEN`. |
| `questions-made-up.json` | The same question about 17 made-up pairs: other spellings, translations, a changed date, a brother, a founder with his company. |
| `removals-local.json` | Not a run on Studio: the contract's code, run here on 667 real removals of August 2025 to December 2026 against the whole list of 18 December 2026. 615 were persons or companies on the SDN List. 10 of them have a block, and each of the 10 is the same party listed under another number. For each: the change file, the name, and the neighbours with score and blocks. |

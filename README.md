# Cyber Sanctions Check

An Intelligent Contract for GenLayer by Brilliant Nodes. It holds a payment to a party on the US Treasury's sanctions list, and after a removal from that list it lets a named person release the payment only when the removed entry has been compared with the whole list.

**The problem.** The Treasury sometimes removes an entry although the same party stays on the list under another entry number. On 27 July 2026 it removed entry 36397, "USTINOV, Vladimir Vasilyevich". The same man is still listed as entry 24143. Someone who only sees the removal pays a sanctioned party.

**The idea.** The contract never says "nobody else is there". It reads the Treasury's own data files, compares the removed entry with every person and company that is still listed, and stores the nearest ones, whoever they are. Code blocks the clear cases, a model can block more, and a named person must type the entry number of every one of them before the payment is released.

This is research on a test network. It is not legal advice and not a full sanctions check.

## Try it

1. `check("31212")`. The whole list has this entry, so a fact is stored: `LISTED_CYBER`, SOUTHFRONT, with the fields of the entry. Note its `fact_id`.
2. `open_hold(<fact_id>, "SOUTHFRONT", "invoice 1", "<address of another account>")`. The payment is now on hold: `payment("<your address>", "invoice 1")` answers `HOLD`.
3. `read_removal("36397", "929")`. Change file 929 of 27 July 2026 removed this entry, so the fact says `REMOVED`. Its nearest neighbour is 24143 with `SAME_NAME_AND_DATE` and `SAME_BIRTH_DATE` in `blocks`: no payment can be released on this removal.
4. `read_removal("6863", "929")`. The same change file removed "HIGUERA GUERRERO, Ismael". The fact has five neighbours, and none has a block. Then `ask_model("6863", "")` asks about all five.
5. `open_hold(<fact_id of step 4>, "HIGUERA GUERRERO, Ismael", "invoice 2", "<address of another account>")` and `hold_file(<hold_id>)`: it shows the five neighbours, and what is still missing. That is a second reading, 24 hours after the first one. After it the person can release the payment.

These examples were true on 24 December 2026. The Treasury can change its list at any time.

## Who decides what

- **Code** reads every number, date, name and field from the Treasury's own fields, compares names and numbers, and checks every condition of a release.
- **The model** compares the removed record with each neighbour of the same kind (person or company) that code has not blocked, side by side. `SAME` forbids the release. The model can not release anything, and it can be wrong.
- **A named person** compares the payee with every neighbour and decides. The payer names that person when the hold is opened. It cannot be the payer's own account, and it cannot be changed afterwards.

Every validator loads the files itself, does the whole comparison itself, and asks the model itself. It agrees only if its result is the same as the leader's in every field. A fact is stored when the majority agrees. There is no owner and no administrator.

## The facts

Anyone can add facts. Nobody can change or remove one, and no fact says that a party is free.

### `check(entry_number)`

Reads the whole SDN List (`SDN.XML`, about 30 million characters). If it has the entry, the fact stores the date of the list and the entry: its number, type, names (last name, comma, first name), programs, dates and places of birth, nationalities, citizenships, addresses, titles, remarks and identification rows (type, number, country). They are stored as the Treasury prints them, only with single spaces and without a colon or hyphen at the end of the name of a field. Nothing else of the entry is stored: for example not the kind of an alias, such as weak or former; which of several dates, places or countries is the main one; and the dates of issue and expiry of a paper.

| Fact | Meaning |
|---|---|
| `LISTED_CYBER` | On the SDN List, and at least one of its programs begins with `CYBER`. |
| `LISTED` | On the SDN List, and none of its programs does. |

If the number is not on the list, nothing is stored. That says nothing about any party. Nothing is stored either when the number belongs to a ship or an aircraft.

### `read_removal(entry_number, publication)`

`publication` is the number of the Treasury's change file. The numbers are in `https://sanctionslistservice.ofac.treas.gov/changes/history/2026/7` (year and month). `REMOVED` is stored only for a person or a company, and when

- the change file has this entry number once, with the action `remove`, from the SDN List, and
- the whole list, dated on that day or later, no longer has the number.

If the whole list still has the number, or has it again, the fact is `LISTED` or `LISTED_CYBER` instead, as from `check`. Readings of a removal before such a fact no longer count.

The fact stores the removed record in the same form, with its names in all alphabets, the parts of an address in the order of the change file, and its links to other parties. It also stores its **neighbours**, each with its number, its record, its score, its `blocks`, and `shared`: the identification rows of the neighbour that have a number of the removed entry. Nothing else of the removed record is stored: for example not whether the Treasury calls a detail confirmed or a paper valid, who issued a paper and where, and comments. The neighbours are:

- the **five nearest names** among the persons and companies on the list;
- every one that has a **number** of the removed entry in any identification field: of an identity document, a digital currency address, an email address, a website or a phone number;
- every one with the **same name** (of two words or more) **and the same date** of birth or of founding, printed the same;
- every one that the model once called `SAME` for this entry number, as long as it is on the list.

Three things forbid a release (`blocks`):

| Block | Meaning |
|---|---|
| `SAME_NUMBER` | The neighbour has a digital currency address of the removed entry. Or it has the number of one of its identity documents in any identification field, both are persons or both are companies, and the two fields do not print two different countries. When a number is printed more than once, one such pair of fields is enough. |
| `SAME_NAME_AND_DATE` | Both are persons or both are companies. They have the same name, of two words or more, and a date of birth or of founding that is printed the same. |
| `SAME_BIRTH_DATE` | Both are persons, and one date of birth with a day, a month and a year is printed the same for both. The names need not be the same: a neighbour with the same birthday is left to no model and no person. A year alone, a span of dates or a date with "circa" does not count here. |

**What is a name?** Everywhere in this contract a name is the set of its words. The order of the words does not count, and a word that stands in it twice counts once: "MOHAMED, Mire Mohamed" and "MIRE, Mohamed" are the same name. Capitals and accents do not count, `Ł`, `Ø` and `Đ` are L, O and D, and an i without a dot is an i. Apostrophes, and a point between two single letters, are left out: `S.A.` is `SA`, and `So'ng` is `Song`. Every other sign divides words. `get_rules()` has the exact signs under `name`.

**How near is a name?** Code compares every name of the removed entry with every name of every person and company on the list. The best of these comparisons is the score of the entry. A rare word counts much and a common one, such as `LIMITED`, little: these weights come from the list itself. Words that are not equal are compared by their letters and their sound (digits count as letters), so `TOUFEYL, Muhamad` is near `TUFAIL, Mohammed`. The score goes from 0 to nearly 100. Two names that are the same have 48 (one common word) to 97 (a long name). It is no probability: 60 can be a stranger and 40 the same party. The neighbours stand in the order of their scores, and with equal scores the lower entry number comes first. The exact measure is in `get_rules()` under `name`, `likeness`, `score` and `nearest`.

**What is compared of a number:** all its letters and digits together, when there are five or more. Capitals do not count. A paper counts here also when the Treasury marks it as not valid. `searched` in the fact lists the numbers that code looked for.

### `ask_model(entry_number, neighbours)`

Asks about the neighbours of the last reading: the ones whose entry numbers you type, separated by commas, or with `""` all that can be asked about and have no answer yet. A neighbour with a block is not asked about. Neither is a neighbour of another kind, a person beside a removed company or a company beside a removed person: code counts these as two parties, and `hold_file` shows `OTHER_KIND` in place of an answer. The named person still has to compare it with the payee. The model gets the two stored records, without their entry numbers, their programs and the rows that are only about sanctions, and says whether they are the very same party.

| Answer | Meaning |
|---|---|
| `SAME` | The model said twice that both records are the same party, and each time what fits besides the name. This forbids a release for as long as that neighbour is on the list. |
| `OPEN` | It did not. This is not a finding: the named person has to compare them. It is also the answer for two equal names when nothing more fits than a nationality or a country, because two parties can have one name. |

Example: change file 1046 removed entry 8378, "JASIM, Latif Nusayyif". Entry 7860, "AL-DULAYMI, Latif Nusayyif Jasim", is still listed. The two records share no number and no date that is printed the same, so code cannot block. In all our recorded runs on Studio (24 December 2026) the stored answer was `SAME`.

The fact is `MODEL_SAME` when one of the answers is `SAME`, and `MODEL_OPEN` when none is. An answer is final for exactly these two records. When one of them changes, an `OPEN` no longer counts and the question must be asked again. When the validators do not agree, nothing is stored and it can be asked again. One doubtful neighbour is enough for that, so it can help to ask about the neighbours one by one. It happened in one of our recorded runs, with five neighbours. In these runs an answer about five neighbours took one to four minutes.

## Holding and releasing a payment

`open_hold(fact_id, name, payment_ref, person)` needs a `LISTED`, `LISTED_CYBER` or `REMOVED` fact about the payee, and one of the names in it, so that a mistyped number is noticed. It is one of these names when it has the same words (see "What is a name?"), and it has 350 characters or less. An account can use each `payment_ref` once. It has 1 to 80 plain keyboard characters, with no space at either end.

`release(hold_id, neighbours, note)` works only for the person named in the hold, and only if all of this is true:

1. The entry was read as removed twice, 24 hours or more apart, and no fact after the first of these readings says that it is listed.
2. The last reading was made after the hold was opened, and at most 24 hours ago.
3. No neighbour in the last reading has a block.
4. The model has answered about every neighbour in it of the same kind (person or company), and never `SAME`.
5. The person typed the entry numbers of all neighbours in it, separated by commas.

The refusal names what is missing in conditions 1 to 4. `hold_file(hold_id)` shows the same list, and the neighbours, before you try.

A release lasts 24 hours. The same person can release the payment again, before or after its end: every condition is checked again, and new 24 hours begin. `note` is the person's reason, 3 to 300 plain keyboard characters, with no space at either end. `keep(hold_id, note)` ends the hold without a release, or takes a release back. It is final.

## For a payment contract

Ask `payment(opener, payment_ref)` at the moment of paying, and pay only on `RELEASED`.

| Answer | What to do |
|---|---|
| `HOLD` | Do not pay. |
| `RELEASED` | The named person released this payment, and the release is not over. `valid_until` says when it ends. |
| `NO_HOLD` | No hold was opened. This says nothing about the party. |

`why` gives the reason. A hold that was never released has `OPEN`, or `KEPT` when the person ended it. After a release the answer goes back to `HOLD` when the person takes the release back (`KEPT`), when a later fact shows the entry as listed (`LISTED_AGAIN`), when the model says `SAME` later (`SAME_SINCE`), when a later reading has a neighbour, or a record, that the reading before it did not have (`NEW_NEIGHBOUR`), or when the 24 hours are over (`EXPIRED`). When several of these are true, `why` names the first of them in this order. A `HOLD` never becomes `RELEASED` without a new act of the named person.

## Limits

- One country, and only its SDN List. Ships and aircraft are not compared.
- **A party that stays on the list, or comes back, under a name that is not alike and with other numbers is not found.** The five nearest names are then five strangers. Also a name that is alike can be the sixth: in a test with 600 pairs of very alike spellings of one party, taken from the list itself, 6 were not among the five (`tools/spellings.py`). The list prints names in Latin letters only, so a name in another alphabet finds nothing, except by digits or Latin letters in it. A name that is one word in one record and two words in the other gets a lower score, and can be missed: for ALQAIDA the listed AL QAIDA was only the fifth nearest name, with a score of 32.
- A block or a `SAME` can be wrong, for example for twins or two other people with one birthday among the nearest names, for two parties with the same name and the same year of birth, for two companies with one tax number, or when the Treasury prints a wrong number. Then the payment stays on hold for as long as that neighbour is on the list, and nobody can change that. On the list of 18 December 2026, 20 of 7,603 people have somebody with the same birthday among the five names nearest to theirs. In 625 real removals it happened only for parties that were still listed under another number.
- The contract knows only what someone has read here. If the party is listed again after the last reading, a release stays valid until someone reads the entry again or the 24 hours are over.
- The Treasury must have a change file for the removal. It has none for the older removals.
- Some removals cannot be stored, and then the payment stays on hold: when there are more than 40 neighbours (`TOO_MANY`), and when fewer than five persons and companies have a score above 0 (`TOO_FEW`), as with names in another alphabet only. None of 625 real removals of persons and companies was such a case. When the list no longer has the number, a change file is refused that is older than the newest one of a `REMOVED` fact for this number (or of the same day with a lower number), or older than the list of its last `LISTED` fact. A whole list is refused that is older than the list of any fact stored here (`NOT_THE_NEWEST_LIST`), or dated later than tomorrow (`FUTURE_LIST`).
- The contract cannot know who is behind the person's address. The payer must choose someone independent.
- The Treasury's site refuses readings when it gets too many in a short time. If it changes the form of its files, or if they become too large for the validators, readings fail and the payments stay on hold.
- The stored time is the transaction's time, not the moment a file was read.
- A person and a company never count as the same party, also when the Treasury has listed one party once as a person and once as a company. Such a neighbour is only blocked by a digital currency address that both have, or by a `SAME` from a time when the Treasury listed it as the other kind.
- A `CYBER` program does not prove a cyber attack, and it does not say which attack or which country.

`get_rules()` returns the contract's own statement of these rules. The other views are `entry`, `history`, `get_fact`, `get_hold` and `totals`.

## Tests

`python -m pytest tests` runs the local tests with real entries from the Treasury's files (`tests/files`) and a mocked model. `tools/deploy.py` deploys to Studio and runs the easy cases with the real files and real models. `tools/rehearsal.py` builds a second copy in which the 24 hours between the two readings are 60 seconds. Everything else in it is the same code. Never use that copy for real payments. `tools/prompt/` asks the models of Studio the contract's question about the near names of all 625 real removals of persons and companies from July 2025 to December 2026, and 233 harder cases: namesakes, brothers, twins, other spellings and languages, and companies with nearly the same name. Recorded runs are in `runs/`, and [runs/README.md](runs/README.md) says what each one is.

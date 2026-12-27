# Cyber Sanctions Check

An Intelligent Contract for GenLayer by Brilliant Nodes. It holds a payment to a party on the US Treasury's sanctions list, and after a removal from that list it lets a named person release the payment only when the removed entry has been compared with the whole list.

**The problem.** The Treasury sometimes removes an entry although the same party stays on the list under another entry number. On 27 July 2026 it removed entry 36397, "USTINOV, Vladimir Vasilyevich". The same man is still listed as entry 24143. Someone who only sees the removal pays a sanctioned party.

**The idea.** The contract never says "nobody else is there". It reads the Treasury's own data files, compares the removed entry with every person and company that is still listed, and stores the nearest ones, whoever they are, with what fits. Five fixed rules block a release when a number, a name or a birth fits one of them. They do not find every case. A named person must type the entry number of every one of them before the payment is released.

This is research on a test network. It is not legal advice and not a full sanctions check.

## Live contract

GenLayer Studio (studionet): `0xc71732e9489e56D9b2B8A08D33D196BEB8913daD`, deployed on 24 December 2026 (UTC) with transaction `0x1c740357b9c51668f56416b09fe94e5774736a9ab3441e31578e1b04c8a54c92`. It has exactly the code of `contracts/cyber_sanctions_check.py`. Its first 15 facts and 3 holds are the recorded run `runs/easy-d7a.json`. [ATTACKS.md](ATTACKS.md) says how it was tested before it was published, and what failed on the way.

## Try it

1. `check("31212")`. The whole list has this entry, so a fact is stored: `LISTED_CYBER`, SOUTHFRONT, with the fields of the entry. Note its `fact_id`.
2. `open_hold(<fact_id>, "SOUTHFRONT", "invoice 1", "<address of another account>")`. The payment is now on hold: `payment("<your address>", "invoice 1")` answers `HOLD`.
3. `read_removal("36397", "929")`. Change file 929 of 27 July 2026 removed this entry, so the fact says `REMOVED`. Its nearest neighbour is 24143, and its `blocks` say `SAME_NAME`, `SAME_BIRTH_DATE` and `SAME_BIRTH_YEAR_AND_NAME_WITHIN_NAME`: no payment can be released on this removal as long as that entry is listed like this.
4. `read_removal("6863", "929")`. The same change file removed "HIGUERA GUERRERO, Ismael". The fact has five neighbours, and none has a block.
5. `open_hold(<fact_id of step 4>, "HIGUERA GUERRERO, Ismael", "invoice 2", "<address of another account>")` and `hold_file(<hold_id>)`: it shows the five neighbours, and what is still missing: a second reading, 24 hours or more after the first one. After it the person can release the payment.

These examples were true on 24 December 2026. The Treasury can change its list at any time.

## Who decides what

- **Code** reads every number, date, name and field from the Treasury's own fields, compares names, dates, places and numbers by fixed rules, and checks every condition of a release.
- **A named person** compares the payee with every neighbour and decides. The payer names that person when the hold is opened. It cannot be the payer's own account, and it cannot be changed afterwards.
- **No model is asked.** Until 24 December 2026 this contract also asked the validators' models whether two records are the same party. An independent test on Studio put 230 pairs of records to them: 213 answers were stored, 7 of them not the right ones, and for 17 pairs the validators did not agree (`runs/with-a-model.json`). After one of the wrong answers a test payment was released, in a test with made-up records, although the same man was still listed in another spelling. What fixed rules cannot decide is now left to the named person.

Why this runs on GenLayer: every validator that votes loads the Treasury's files itself, about 30 million characters (for a removal the change file and the whole list, for `check` only the whole list). It does all the work itself, for a removal the whole comparison, and agrees only if its result is the same as the leader's in every field that is stored. A fact is stored when the majority of the validators agrees. On Studio that is three of five, and often one or two of the five do not vote. No operator, and no server of ours, stands between the Treasury and the payment. There is no owner and no administrator.

## The facts

Anyone can add facts. Nobody can change or remove one, and no fact says that a party is free. Beside what is described below, each fact has its own number (`id`), the outcome, the entry number, the time (`at`), the account that asked for the reading (`by`), the date of the list (`list_date`) and how many entries the list had (`entries`). A `REMOVED` fact also has the number of the change file (`publication`) and its date (`published`).

### `check(entry_number)`

Reads the whole SDN List (`SDN.XML`, about 30 million characters). If it has the entry, the fact stores the date of the list and the entry: its number, type, names (last name, comma, first name), programs, dates and places of birth, nationalities, citizenships, addresses, titles, remarks and identification rows (type, number, country). They are stored as the Treasury prints them, only with single spaces and without a colon or hyphen at the end of the name of a field. Nothing else of the entry is stored: for example not the kind of an alias, such as weak or former; which of several dates, places or countries is the main one; and the dates of issue and expiry of a paper.

| Fact | Meaning |
|---|---|
| `LISTED_CYBER` | On the SDN List, and at least one of its programs begins with `CYBER`. |
| `LISTED` | On the SDN List, and none of its programs does. |

If the number is not on the list, nothing is stored. That says nothing about any party. Nothing is stored either when the number belongs to a ship or an aircraft.

### `read_removal(entry_number, publication)`

`publication` is the number of the Treasury's change file. The numbers are in `https://sanctionslistservice.ofac.treas.gov/changes/history/2026/7` (year and month). `REMOVED` is stored only for a person or a company (the Treasury's types Individual and Entity; an Entity can also be a group or an authority), and when

- the change file has this entry number once, with the action `remove`, from the SDN List, and
- the whole list, dated on that day or later, no longer has the number.

If the change file has the removal, but the whole list, dated on that day or later, still has the number or has it again, the fact is `LISTED` or `LISTED_CYBER` instead, as from `check`. Readings of a removal before such a fact no longer count. A list that is older than the change file is refused (`OLD_LIST`).

The fact stores the removed record in the same form, with its names and addresses in all alphabets and spellings, the parts of an address in the order of the change file and then the country, and its links to other parties. Nothing else of the removed record is stored: for example not whether the Treasury calls a detail confirmed or a paper valid, the authority and the town that issued a paper, and comments.

The fact also stores the **neighbours** of the removed entry, each with its number, its record, its score, and

- `shared`: the identification rows of the neighbour that have a number of the removed entry;
- `fits`: the dates of birth of the neighbour that have a year in common with one of the removed record, and its places of birth, nationalities, citizenships, addresses, title and remarks that have the same words as one of the same kind in the removed record;
- `blocks`: the rules, of the five below, that forbid a release.

The neighbours are:

- the **five nearest names** among the persons and companies on the list;
- every one that has a **number** of the removed entry in any identification field: of an identity document, a digital currency address, an email address, a website or a phone number;
- every one with the **same name**, of two words or more.

| Block | Meaning |
|---|---|
| `SAME_NUMBER` | The neighbour has a digital currency address of the removed entry. Or it has the number of one of its identity documents in any identification field, both are persons or both are companies, and the two fields do not print two different countries. When a number is printed more than once, one such pair of fields is enough. |
| `SAME_NAME` | Both are persons or both are companies, and they have the same name, of two words or more. The only exception: both records have years of birth or of founding, and not one year in common. |
| `SAME_BIRTH_DATE` | Both are persons, and a date of birth with a day, a month and a year, printed as in "04 May 1961", is the same in both. |
| `SAME_BIRTH_YEAR_AND_PLACE` | Both are persons with a year of birth in common and the same place of birth. The place must be printed with a comma in both, as in "Oslo, Norway". A country alone does not count, except one that the Treasury prints with a comma, such as "Korea, North". |
| `SAME_BIRTH_YEAR_AND_NAME_WITHIN_NAME` | Both are persons with a year of birth in common, and all words of a name of the one, three or more, stand in one name of the other. |

In these rules a span of dates, such as "1958 to 1962", has every year from its first to its last one, and "circa" does not count: circa 1960 is 1960. A span is no date with a day, a month and a year. Places, countries and other rows are the same when they have the same words.

Two examples. Change file 1046 removed entry 8378, "JASIM, Latif Nusayyif", born 1941. Entry 7860, "AL-DULAYMI, Latif Nusayyif Jasim", born circa 1941, is still listed: `SAME_BIRTH_YEAR_AND_NAME_WITHIN_NAME`. Change file 929 removed entry 52293, a North Korean organisation with eight names. Entry 11599 is still listed and has all eight names too, and nothing speaks against it: `SAME_NAME`.

**A neighbour without a block can still be the same party.** Then only the named person can find it. **A block can also be wrong**, and nobody can lift it. Both are counted under [Limits](#limits).

**What is a name?** Everywhere in this contract a name is the set of its words. The order of the words does not count, and a word that stands in it twice counts once: "MOHAMED, Mire Mohamed" and "MIRE, Mohamed" are the same name. Capitals and accents do not count, `Ł`, `Ø` and `Đ` are L, O and D, and an i without a dot is an i. Apostrophes, and a point between two single letters, are left out: `S.A.` is `SA`, and `So'ng` is `Song`. Every other sign divides words. `get_rules()` has the exact signs under `name`.

**How near is a name?** Code compares every name of the removed entry with every name of every person and company on the list. The best of these comparisons is the score of the entry. A rare word counts much and a common one, such as `LIMITED`, little: these weights come from the list itself. Words that are not equal are compared by their letters and their sound (digits count as letters), so `TOUFEYL, Muhamad` is near `TUFAIL, Mohammed`. The score goes from 0 to nearly 100. Two names that are the same have 48 (one common word) to 97 (a long name). It is no probability: 60 can be a stranger and 40 the same party. The neighbours stand in the order of their scores, and with equal scores the lower entry number comes first. The exact measure is in `get_rules()` under `name`, `likeness`, `score` and `nearest`.

**What is compared of a number:** all its letters and digits together, when there are five or more. Capitals do not count, and full width letters and digits are the plain ones. A paper counts here also when the Treasury marks it as not valid. `searched` in the fact lists the numbers that code looked for.

## Holding and releasing a payment

`open_hold(fact_id, name, payment_ref, person)` needs a `LISTED`, `LISTED_CYBER` or `REMOVED` fact about the payee, and one of the names in it, so that a mistyped number is noticed. It is one of these names when it has the same words (see "What is a name?"), and it has 350 characters or less. An account can use each `payment_ref` once. It has 1 to 80 plain keyboard characters, with no space at either end.

`release(hold_id, neighbours, note)` works only for the person named in the hold, and only if all of this is true:

1. The entry was read as removed twice, 24 hours or more apart, and no fact after the first of these readings says that it is listed.
2. The last reading was made after the hold was opened, and at most 24 hours ago.
3. No neighbour in the last reading has a block.
4. The person typed the entry numbers of all neighbours in it, each once and no other, separated by commas.

The refusal names what is missing in conditions 1 to 3. `hold_file(hold_id)` shows the same list, and the neighbours, before you try.

A release lasts 24 hours. The same person can release the payment again, before or after its end: every condition is checked again, and new 24 hours begin. `note` is the person's reason, 3 to 300 plain keyboard characters, with no space at either end. `keep(hold_id, note)` ends the hold without a release, or takes a release back. It is final.

## For a payment contract

Ask `payment(opener, payment_ref)` at the moment of paying, and pay only on `RELEASED`.

| Answer | What to do |
|---|---|
| `HOLD` | Do not pay. |
| `RELEASED` | The named person released this payment, and the release is not over. `valid_until` says when it ends. |
| `NO_HOLD` | No hold was opened. This says nothing about the party. |

`why` gives the reason. A hold that was never released has `OPEN`, or `KEPT` when the person ended it. After a release the answer goes back to `HOLD` when the person takes the release back (`KEPT`), when a later fact shows the entry as listed (`LISTED_AGAIN`), when a later reading has a neighbour, or a record, that the reading before it did not have (`NEW_NEIGHBOUR`), or when the 24 hours are over (`EXPIRED`). When several of these are true, `why` names the first of them in this order. A `HOLD` never becomes `RELEASED` without a new act of the named person.

## Limits

- One country, and only its SDN List. Ships and aircraft are not compared.
- **A party that stays on the list, or comes back, under a name that is not alike and with other numbers is not found.** The five nearest names are then five strangers. Also a name that is alike can be the sixth: in a test with 600 pairs of very alike spellings of one party, taken from the list itself, 6 were not among the five (`tools/spellings.py`). The list prints names in Latin letters only, so a name in another alphabet finds nothing, except by digits or Latin letters in it. A name that is one word in one record and two words in the other gets a lower score, and can be missed: for ALQAIDA the listed AL QAIDA was only the fifth nearest name, with a score of 32.
- **The same party without a block.** The rules find a party under another entry number only when both records have a number, a name or a full date of birth in common, or a year of birth together with a place or with a name that stands in the other one. In 1,517 real removals of persons and companies (`runs/removals-local.json`) we know 16 parties that are, or very probably are, still listed under another number. The rules block 14 of them. They do not block 22263, AL-AJNIHAH, although 29052, WINGS PRIVATE JSC, has the other name AL-AJNAHA PRIVATE JOINT STOCK COMPANY, and they do not block 30228, NATIONAL DEFENSE FORCES, although 15588, JAYSH AL-SHA'BI, has the other name SYRIAN NATIONAL DEFENSE FORCES. Both are among the five nearest names, and the person who releases must see it.
- **A block without the same party.** It happens for twins, for two people with one name or alias, for two people who were born in one town or province in one year, for two parties with one digital currency address, for two companies with one name or one tax number, or when the Treasury prints a wrong number. Then the payment stays on hold here for as long as that neighbour is on the list with such a record, and nobody here can change that. In the same 1,517 removals it happened three times: 22260 has a twin (22259); 13367 has the alias ABU FARIS and a year of birth in common with another man (43817); and the alias 'ABD AL-RAHMAN of 7150, who was born in the same year, stands in the name of 12843. If the Treasury had removed each of the 17,736 persons and companies on the list of 18 December 2026, one at a time, the four rules about names, dates and places would have blocked 152 of them (60 persons and 92 companies) because of another entry. Among these are parties that really are listed twice, branches of one organisation, brothers and namesakes (`runs/list-local.json`). `SAME_NUMBER` would have blocked about 54 more (49 companies and 5 persons, `runs/numbers-local.json`): about, because the whole list does not say which of its numbers are numbers of a paper. `SAME_BIRTH_YEAR_AND_PLACE` has not yet found a party that no other rule found: in the 1,517 removals it never stands alone, and on the list it stands alone in 12 pairs, all of them two different people as far as we can see. It can only keep a payment on hold, never release one.
- The contract knows only what someone has read here. If the party is listed again after the last reading, a release stays valid until someone reads the entry again or the 24 hours are over.
- The Treasury must have a change file for the removal. It has none for the older removals.
- Some removals cannot be stored, and then the payment stays on hold: when there are more than 40 neighbours (`TOO_MANY`), and when fewer than five persons and companies have a score above 0 (`TOO_FEW`), as with names in another alphabet only. None of the 1,517 real removals was such a case. When the list no longer has the number, a change file is refused that is older than the newest one of a `REMOVED` fact for this number (or of the same day with a lower number), or older than the list of its last `LISTED` fact. Here days are compared, not hours: if the Treasury removes an entry, lists it again on the same day and removes it once more later, the first of the two change files is still accepted. None of the numbers of the 1,517 real removals was on the list again. The days in the Treasury's files are days in Washington, and the stored time is UTC. A day is only ever used to refuse a file: which facts count, and in which order, comes from their numbers. A whole list is refused that is older than the list of any fact stored here (`NOT_THE_NEWEST_LIST`), or dated later than tomorrow (`FUTURE_LIST`).
- The contract cannot know who is behind the person's address. The payer must choose someone independent.
- The Treasury's site refuses readings when it gets too many in a short time. If it changes the form of its files, or if they become too large for the validators, readings fail and the payments stay on hold.
- The stored time is the transaction's time, not the moment a file was read.
- A person and a company never count as the same party, also when the Treasury has listed one party once as a person and once as a company. Such a neighbour is only blocked by a digital currency address that both have.
- A `CYBER` program does not prove a cyber attack, and it does not say which attack or which country.

`get_rules()` returns the contract's own statement of these rules. The other views are `entry`, `history`, `get_fact`, `get_hold` and `totals`.

## Tests

`python -m pytest tests` runs the local tests with real entries from the Treasury's files (`tests/files`). `tools/deploy.py` deploys to Studio and runs the easy cases with the real files. `tools/rehearsal.py` builds a second copy in which the 24 hours between the two readings are 60 seconds. Everything else in it is the same code. Never use that copy for real payments. `tools/removals.py` runs the contract's rules over the Treasury's files on your own computer, and `tools/spellings.py` counts how often a name that is very alike is among the five nearest. Recorded runs are in `runs/`, and [runs/README.md](runs/README.md) says what each one is.

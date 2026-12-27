# What was tried for 014

On 27 December 2026, on `main` at b53034b, on one Linux computer in the cloud. Nothing of this is in the repo yet.
mutmut 3.10.0 and Hypothesis 6.179.0 ran on real parts of Homie.

## mutmut

| Part | Mistakes planted | Noticed | Time |
|---|---|---|---|
| `harness/records/service.py` | 149 | 132 (89%) | 33 s |
| `harness/gate/gate.py` | 270 | 243 (90%) | 84 s |
| `harness/adapters/sqlcipher` | 794 | 635 (80%) | 4 min |

Records and Gate were run with the tests in their own folder, and the store with the tests in `harness/adapters` and `harness/app/test_app.py`.

- Records promises 90% and has 89%. Nothing measured this before: Homie's nightly run plants mistakes only in `tools/checks`.
- mutmut also changes the test files, unless it is told not to. Without that, the figures are wrong.
- It left out three functions of the store, all with a decorator. The one that takes the lock before a write is among them.
- One test at a time is quick: the ten tests of Records took 25 seconds together. Of the 132 mistakes, 49 were noticed by one test only.

**A test without its own checks.** Each of those ten tests ran again with every `assert` turned into a plain line. Eight noticed fewer mistakes than
before. Two noticed the same number: `test_rec2_change_is_saved_whole_or_not_at_all` and `test_rec6_another_homes_key_opens_nothing`. That isn't a
verdict. The first also has a check that this trial left in, and both run on the store in memory, where nothing was broken.

## Hypothesis
Two homes with the same receipts, on the real encrypted store: add, change, undo, restart, and one home using the other's ids. After every step both
homes were compared with a plain list. No mistake was found in Homie. Then three mistakes were planted, one at a time:

| Planted | Hypothesis | Homie's own tests |
|---|---|---|
| Two homes share one file | Found | Found |
| A used receipt is taken for other words | Found | Found |
| Undo no longer sees the first change | Found in 5 of 9 runs, also missed with 400 orders | Found |

The last row is why a planted mistake must be found every time before such a test counts.
REC-3 asks for "random sequences of change and undo". No test does that today.

## At once
Eight processes started at one signal and added the same entry, fifteen rounds, on the real store: one entry each time, and no error. Then the lock was
taken later than it should be. This test failed, and so did one of Homie's own. The Hypothesis test passed, as expected: it does one thing at a time.

## Very much

| Entries in one list | One more, in ms | Read all, in ms | Memory of the program, in MB |
|---|---|---|---|
| 5 | 1.7 | 3.6 | 24 |
| 1,000 | 1.6 | 5.6 | 25 |
| 100,000 | 25.9 | 242.3 | 76 |

The store's time limit is 2 seconds. This is the store alone, once, for one home. A whole request was not tried.

## One key for all homes
The key was changed to be the same for every home. Homie noticed, in `test_adp2_keys_never_appear_in_error_or_disk_files`. The test that is named
after the rule about keys, REC-6, can't notice, because it uses the store in memory.

## Which of the six kinds Homie tests today
Read from the tests by the agent who wrote this. Nobody has reviewed it, so take it as claimed.

| Kind | Today | What is missing |
|---|---|---|
| **At once** | Yes, on the real store: the same entry twice, change against undo, writes against erase, two owners installing | On a store in memory only: the Runner's jobs, and one pairing code sent by eight patches |
| **Broken line** | Partly: a power cut, a full disk, a lost answer, a tool server that fails after the request left, an AI model that is written by the test and answers too late | A storm of retries, and a tool server that answers too late |
| **Many steps** | Partly: fixed orders of add, change, undo, restart and erase. There is no "delete an entry", so undoing a delete doesn't apply | Random orders |
| **Another's data** | Yes: store, Front door, Runner and whole requests, with two homes | A list that shows no operation was left out |
| **Very much** | Hardly: lists of up to about 150 entries | Everything above that |
| **Again** | Yes: one after the other, at once, after a restart, after a lost answer, and after an undo | One tagged test per rule |

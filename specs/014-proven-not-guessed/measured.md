# What was tried for 014

On 27 and 28 December 2026, on `main` at b53034b, on one Linux computer in the cloud. Nothing of this is in the repo yet.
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

## When a result ends (R10, R11)
All 753 tests of Homie ran once while a program noted every function of Homie that each of them ran, also in the processes they
start. All passed. That took about a minute, with four groups at a time. 668 of them are named after a rule of the harness.

- For 323 of the 668, some of the code they run is outside the folder that owns their rule. 18 of those run nothing in that folder. A result that ends
  only with the owner's folder would miss changes for all 323.
- The function that makes the keys is one of those: it is in the adapters, and REC-6 belongs to Records.
- The last 15 merges that changed code were played against today's tests. If a change to anything a test ran ends its review, the
  median merge ends 35% of them, and the mean is 27%. That is why only the evidence ends that way.

These figures use each test as it is today, and rules taken from test names. They show the size and nothing more.

## A break, or only a crash (R6)
Each break was put in alone. Then the tests ran that go through that place, from the adapters, Records and part of the app.

| Change to the code | Tests | Still pass | Fail at their own check | End with an error |
|---|---|---|---|---|
| REC-6: every home gets the same key | 46 | 35 | 4 | 7 |
| The same function only raises an error | 46 | 0 | 2 | 44 |
| REC-3: undo doesn't look whether the entry changed | 13 | 11 | 2 | 0 |
| The same function only raises an error | 13 | 0 | 2 | 11 |
| REC-4: nobody looks whether a home was erased | 44 | 36 | 7 | 1 |
| The same function only raises an error | 44 | 0 | 2 | 42 |

A crash also makes two tests fail at their own check, because they count what went right. So both conditions of R6 are needed.
A break that is wrong in a cleverer way than a crash passes both. Only the reviewer sees that.

**When hardly any other test runs the place (R6a).** Of 497 functions of the harness that tests run, 54 are run by fewer than three tests of another rule, and 25 by none.
There the second condition says nothing. It was tried on `validate_container_policy`, which only the test of RUN-5 runs, with a counter-test added in a copy:
a container that asks for nothing wrong is still allowed.

| Change to the code | The test of RUN-5 | The counter-test |
|---|---|---|
| The rule is gone: every container is allowed | Fails at its own check | Passes |
| Every container is refused | Fails at its own check | Fails, so the break is refused |
| The function only raises an error | Ends with an error | Ends with an error |

Without the counter-test, the second row would have counted as proof. The rules were taken from test names here too, so 54 and 25 show the size only.

## What a run shows of each kind (R12)

| Kind | What was looked for | Result |
|---|---|---|
| At once | One function running at the same time in two threads or processes | In 47 of 753 tests. All 17 that try it on purpose are among them. The other 30 are mostly the server's own threads |
| Broken line | An error from the system | Told for full and damaged disks. **Not told** for two tests with a tool server that can't be reached or fails late: the error stays inside a library |
| Many steps | Three changes to the store or more | In 372 tests. It hardly separates anything |
| Another's data | One id used with two homes | In 50 tests, those that mix homes on purpose at the store. **Not told** for the tests in `tests/tricks`, which go over the socket |
| Again | One id given twice to the same function | In 74 tests, some of them because of how the test is built |
| Very much | | Not tried in a test. Homie has none |

The two that are not told have to be solved while building, by watching the library's edge and the socket. Until then such a tag fails with "not seen
in this run", and its question stays open.

## How a stand-in is told (R13)
A program listed every class that has all operations of one of Homie's six ports and ran in a test, then took away those that ran when a test started the
real command, `python -m harness.app`. No name was used.

- Real: the encrypted store, the log file and the system clock.
- Stand-ins: 39 stores, 7 AI engines, and one each for the clock, the log, the tools and the link to a patch.
- **Wrong:** three real ones were called stand-ins, because no test starts the real command with an AI model, without one, or with a tool server in use. So
  R13 asks for a list of real starts.
- **Not seen:** a model written by the test that sits inside the real AI library, and a tool server that the test starts.
- Ten tests swap one function for another. That is seen too.

## Tags without Tellback (R15)
A tag was put on a test of Records on a copy without any Tellback. With the line in `pyproject.toml`, all ten tests of Records pass, also when pytest is set to
refuse unknown markers. Without that line pytest only warns.

Then Tellback was taken out of a copy of pull request 75. Only deleting its two folders fails Homie's `boundaries` check, because the boundary list still names
it. With that row, one line in `pyproject.toml` and one test in `tools/tests` gone too, the fast checks and the boundary tests pass. The full check was not run
on that copy.

## A gap in Homie today: REC-3
REC-3 asks for "random sequences of change and undo". No test does that. This is so whatever happens to this spec.

A small test was tried outside the repo: 20 orders of 25 steps on the real store, for two homes, from fixed starting numbers, so it is the same every
time. It needs no new package and takes under a second. It found no mistake in Homie. With either of two planted mistakes in undo, one of
them the one that Hypothesis sometimes missed, 9 of the 20 orders fail.

## Which of the six kinds Homie tests today
Read from the tests by the agent who wrote this. Nobody has reviewed it, so take it as claimed.

| Kind | Today | What is missing |
|---|---|---|
| **At once** | Yes, on the real store: the same entry twice, change against undo, writes against erase, two owners installing | On a store in memory only: the Runner's jobs, and one pairing code sent by eight patches |
| **Broken line** | Partly: a power cut, a full disk, a lost answer, a tool server that fails after the request left, an AI model that is written by the test and answers too late | A storm of retries, and a tool server that answers too late |
| **Many steps** | Partly: fixed orders of add, change, undo, restart and erase, but not the random ones that REC-3 asks for. There is no "delete an entry", so undoing a delete doesn't apply | Random orders |
| **Another's data** | Yes: store, Front door, Runner and whole requests, with two homes | A list that shows no operation was left out |
| **Very much** | Hardly: lists of up to about 150 entries | Everything above that |
| **Again** | Yes: one after the other, at once, after a restart, after a lost answer, and after an undo | One tagged test per rule |

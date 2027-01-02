# tellback

Shows a person what the code of this repository does, from the code itself and from real runs of its tests. A tool for the people and agents who build Homie. Homie never needs it.

| | |
|---|---|
| Level | **Critical** |
| Proof needed | 100% of lines run, 90% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Being built in pieces, [spec 012](../specs/012-tellback/spec.md). The share of deliberate bugs caught is not measured yet |

## Owns

- The map, the scenarios, the health view and the review page
- The program that watches a test run, and the one that breaks copies of the code on purpose
- The view of the plan, and the list of tests with what each rests on
- What a project may say about itself in `.tellback/`
- The picture of which part uses which, read from the code, and the list of what can't be read
- The toolkits: colours, drawings and marks that a project chooses, tries and shares

## Must never

- Be used by Homie, or change Homie’s code, data or tests
- Show a value that no run, file or person gave
- Listen to another computer, or send anything away

## Boundaries

- **May use:** nothing else in this repo
- **Used by:** nothing
- **What others see:** the command `python -m tellback`

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec. Tellback reads the
files of the repository and starts its tests as programs of their own, but never loads them.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| TEL-1 | Every value on a page was in its own run, or stands in a file of the project. | Put a value on the page that no run saw |
| TEL-2 | A result counts only as long as everything the run used is unchanged. | Change a file that a run opened, also while it runs |
| TEL-3 | What takes the place of something real is refused in a scenario, and marked everywhere else. | Play a scenario that uses a stand-in |
| TEL-4 | A secret is never kept, shown or saved. | Put a known secret into a run |
| TEL-5 | Only the page on this computer can start something, and only the project’s own tests. | Ask from another site, and for another command |
| TEL-6 | Watching, breaking and reviewing never change the project. | Break every place, then compare the files |

## When things go wrong

| If | Then |
|---|---|
| A test can’t be played | Say why, and never show it as passed |
| Something can’t be read | List it as a gap, and show the rest |
| A result was measured with older code | Call it out of date, never “no test” |
| Files change during a run | Throw the result away |
| New tests stop early, or a walkthrough fails on both versions | Say it first. Never show it as fine |
| Git doesn't know the main branch | Say that nobody knows what was built |
| A line in `.tellback/` is wrong | Name it, and use the usual value |

## Testing

A small shop that has nothing to do with Homie, played for real, and Homie’s own scenarios.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.

### Reading a component's state (TEL-1)

The map and run comparison read the leading status in the State row. “Not built”
and “Designed, not built” conflict with recorded execution. A sentence about
unfinished features after “Built” does not change the status of the whole component.

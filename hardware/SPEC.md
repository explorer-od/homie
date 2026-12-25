# hardware

The four devices: 3D designs, parts lists, wiring and what has really been measured.

| | |
|---|---|
| Level | **Physical** |
| Proof needed | Measured evidence, signed by a named person |
| Who approves a change | Another agent, and the owner |
| State | Designed, not built |

## Owns

- Designs, drawings, parts lists, wiring and build steps
- A record of each test, with photos and readings

## Must never

- Be called safe or waterproof by an agent
- Mark a check as passed from a computer estimate
- Contain firmware

## Boundaries

- **May use:** nothing else in this repo
- **Used by:** nothing
- **What others see:** Exported files, parts lists and wiring tables.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| HWD-1 | Every claim has a state: assumed, calculated, measured or checked by a qualified person. | Fail any claim without one |
| HWD-2 | Every design has an exported file made from the current source. | Compare the recorded fingerprint |
| HWD-3 | Moisture, cord, battery and magnet checks can only be passed by a named person. | Fail if the signer is an agent |

## When things go wrong

| If | Then |
|---|---|
| A real part doesn’t match its listed size | Stop the build. Record the measured size and review what it affects |

## Testing

File checks in CI. Real tests by people.

## Folders inside

| Folder | For | Level |
|---|---|---|
| [bathroom](bathroom/SPEC.md) | The bathroom speaker. | Physical |
| [kitchen](kitchen/SPEC.md) | The kitchen scale stand. | Physical |
| [fridge](fridge/SPEC.md) | The fridge list. | Physical |
| [nightstand](nightstand/SPEC.md) | The nightstand dock. | Physical |
| [common](common/SPEC.md) | Parts, screws, fits and drawings used by more than one device. | Physical |

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.

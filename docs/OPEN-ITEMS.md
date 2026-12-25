# Open items

What is still missing, as of 25 December 2026. The technical direction is closed. See the [register](decisions/README.md).

## Owner decisions

| Item | Recommendation | Holds up |
|---|---|---|
| Approve [foundation](../specs/000-foundation/spec.md) | Approve after the rows below are answered | All product code |
| Hold-to-talk or hands-free | Start with hold-to-talk. Allow hands-free later, started from the phone | Bathroom and kitchen use with wet hands |
| Private repo and first ten changes reviewed by the owner | Yes to both | Foundation |
| One agent to build, a different one to review | Claude Code and Antigravity | Foundation |
| Qualified person for power, battery, moisture and magnets | Name an electrician or electronics engineer | Building any device |

## Not proven

| Gap | What would settle it | If it fails |
|---|---|---|
| Marathi, Hindi and English speech in real rooms | The [speech test](../tests/speech/SPEC.md), before Homie features | Buttons and the phone do more |
| The checks exist only as documents. No CI workflow or `./check` command is here | Foundation, with deliberately bad samples | Agents can drift. Rules alone will not stop them |
| Docker: start, update, sudden stop, restore elsewhere | The tests in [0010](decisions/0010-container-first.md) | Hosting changes |
| Extension containers | A badly behaved extension, as in [0012](decisions/0012-simple-extensions.md) | Only steps and guides are allowed |
| Phone microphone, notifications and private storage | One iPhone and one Android phone, as in [0009](decisions/0009-phone-app.md) | The installed app comes sooner |
| Full storage tests, including a retry after a lost reply | The tests in [0005](decisions/0005-local-ledger.md) and [0007](decisions/0007-encrypted-files.md) | Another store behind the same port |

## Devices

- None of the four has been built. Strength figures are computer estimates.
- The nightstand dock has not had a safety review. The other three still need a qualified person's check.
- The bathroom patch has no water rating and has not been tested for moisture.
- Part costs are estimates that were not checked against shops.

## Can wait

- Where to rent the server, and its price.
- A Marathi voice that can be run at home.
- A tool for planting bugs in C code.
- The licence check, code of conduct and private security contact, all before the repo opens.

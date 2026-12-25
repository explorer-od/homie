# Governance proposal

The owner retains constitutional authority. No delegation takes effect until recorded and approved. The [approval table](docs/HOW-WE-WORK.md#who-must-say-yes) applies to bots and people.

## Open-source publication gates

- Select and record an explicit license for software, documentation, designs and examples. Check third-party assets, model weights, generated material and dependency terms separately. The owner agreed the direction in [decision 0013](docs/decisions/0013-licence.md). A licence check by someone qualified is still needed.
- Publish a code of conduct with confidential escalation, a verified private reporting route, support channels, ownership map, release policy and contributor terms. Remove private history and review sample data before publication.
- Verify a fork contribution from a clean checkout without secrets or paid tools. Require a human sponsor for each automation identity. Prove that untrusted work cannot change checks, publish or approve itself.
- Announce supported versions, a roadmap and a changelog. Rehearse rollback and a maintainer handoff. Record evidence and an owner decision before opening intake.

## Stewardship

Begin with the owner as fallback for unassigned areas. Nominate a primary and backup after two independently reviewed changes and a demonstrated incident drill. The owner records scope, expiry and conflicts of interest. Review access quarterly and revoke credentials on departure. A maintainer recuses from their own change. Unresolved decisions go to an uninvolved maintainer, then the owner with alternatives recorded in a new decision.

## Packages

Official packages have a named project maintainer. Community packages have a verified publisher and independent conformance evidence. Experimental packages stay off by default. All three need explicit binding and per-action permissions. Avoid name collisions with publisher namespaces. Pin the release digest, dependencies, declared rights and compatible API majors.

Move a package from experimental to supported after independent installation, negative tests and a tested uninstall. Announce deprecation with migration instructions and a support end date. If a maintainer disappears, freeze new installs, notify users, offer export and seek an independently verified successor. Quarantine compromised versions immediately and pause dependents. Never transfer a trusted package identity automatically.

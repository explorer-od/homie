# Shared vocabulary

Use these terms in specs, decisions, code reviews and task handoffs. Keep existing wire names until a reviewed contract migration. Where an everyday word has two meanings, use the qualified term. Ask for clarification if choosing a meaning changes access, data, ownership or behavior.

## People and authority

| Term | Meaning | Boundary |
|---|---|---|
| Project owner | Person accountable for the repository, architecture decisions and change approvals | Cannot consent for a household by approving code |
| Maintainer | Contributor delegated a specific area of project responsibility | Delegation has a recorded scope and expiry |
| Coding agent | Tool acting on a sponsored development task | Has no household authority |
| Home | Independent tenant and data boundary | A room or network address cannot identify it |
| Environment | Family defaults or a member’s personal settings within one home | An environment selects preferences and permitted bindings. It grants no authority and is separate from server environment variables |
| Household owner | Person administering one home | Installing a package does not grant access to another person's private data |
| Actor | Authenticated person, device or service for this operation | Derived from verified credentials. A voice or message cannot choose it |
| Grant | Current authority over a named resource and action | Check again before effects. An old receipt cannot renew it |
| Consent | A person's informed agreement to a particular use or disclosure | Record scope and expiry. Never infer from installation |
| Action approval | Single-use confirmation for the exact operation, payload and recipient | Does not override a denial or broader policy |
| Gate decision | Runtime allow, deny or ask result for one request under current facts | Distinct from an architecture decision |

## Product and runtime

| Term | Meaning | Boundary |
|---|---|---|
| Harness | Runtime that coordinates identity, policy, context and execution | A Python server in one Docker container |
| Patch | Paired endpoint for sensing and presenting | A bathroom is a deployment location. A patch does not infer permissions |
| Phone app | Personal interface for requests, private delivery and approvals | A spare phone in patch mode has patch authority only |
| Event | Something that wakes the harness: a person, timer, sensor or service | Its source is verified. It carries no authority beyond its grants |
| Job | Saved work started by an event, owned by one person or the home | The engine holds nothing between bursts |
| Engine | Replaceable adapter that chooses abilities until a job is finished | Acts only through the gate and runner |
| Item | Versioned installable unit with a manifest | Can declare several abilities |
| Ability | Named operation with typed inputs, effects and results | Capability in operation contracts means ability. Device capability means a physical feature |
| Skill | Item implementing a user workflow | A coding tool's development skill belongs to the authoring environment |
| Pack | Portable selection of items and configuration | Bundle is the user-facing synonym. It carries no live credentials or implicit grants |
| Blueprint | Proposed composition of parts, items and bindings | Review before installation |
| Port | Interface owned by the harness describing a required service | Declares limits and errors without provider code |
| Adapter | Concrete implementation of a port | Driver is the configuration term for an adapter implementation |
| Connection | Installable description of a provider endpoint and requested access | Provider protocol code belongs in an adapter |
| Binding | Validated choice of an adapter and settings for a port | References secrets without embedding them |
| Registry | Catalog of installed versions, declared needs and available abilities | Availability never implies authorization |
| Effect | Observable change, including an external send | Distinguish requested, committed, delivered and unknown |
| Trace | Id shared by the log lines of one request and of its repeats | For finding faults. It proves nothing and gives no authority |
| Receipt | Durable record of the outcome of an operation | Duplicate recovery uses the same operation identity. A trace is diagnostic evidence only |

## Project records

| Term | Meaning | Boundary |
|---|---|---|
| Folder contract | SPEC.md describing ongoing responsibilities, dependencies and invariants | Applies to the mapped folder. Parent prohibitions continue below it |
| Change spec | Numbered proposal in specs/NNN-name/spec.md | Frozen at the approved revision. It explains a change, never silently overrides a folder |
| Architecture decision | Recorded choice about a lasting technical question | Only an accepted record in the register is binding within its stated scope |
| Decision key | Stable name for one independently replaceable question | Reuse it for competing answers, even when the proposal uses different wording |
| Rule ID | Permanent identifier for a folder invariant | R4 is local to a change spec. Qualify it with its spec ID |
| Task | A bounded unit of approved change with evidence and write scope | A branch holds work. A current assignment authorizes work |
| Dependency | Direct project import or declared build input across mapped boundaries | A documentation link, runtime message or test through a public API is a different relationship |
| Must, should, may | Required, recommended with justified departures, optional | Wording in a proposal never grants approval on its own |

## Changing the vocabulary

Update this file in the same proposal as a new shared concept. Identify old names, consumers, examples and migration impact. Resolve conflicting meanings with affected maintainers before adoption. A glossary edit alone cannot change a wire format, grant a permission or replace an accepted decision.

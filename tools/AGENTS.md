# Working in tools

Read the [root instructions](../AGENTS.md) and this folder's [SPEC.md](SPEC.md) first. Follow the [repository map](../SPEC.md) to the affected leaf. Check the [vocabulary](../docs/VOCABULARY.md) and raise conflicts before writing.

The checks themselves. If these are wrong, everything else can look fine when it isn’t.

Most often forgotten here:

- Never skip a check quietly.
- Never differ between a laptop and CI.
- Never report success when a check didn’t run.

Once foundation is available, check your work with `./check tools`.

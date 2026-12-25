# Working in tests

Read the [root instructions](../AGENTS.md) and this folder's [SPEC.md](SPEC.md) first. Follow the [repository map](../SPEC.md) to the affected leaf. Check the [vocabulary](../docs/VOCABULARY.md) and raise conflicts before writing.

Tests that need more than one folder. Tests of a single folder live inside that folder.

Most often forgotten here:

- Never reach inside a folder; they use only the front door, the app or a patch.
- Never replace the harness with a pretend one.
- Never be made easier to get a change through.

Once foundation is available, check your work with `./check tests`.

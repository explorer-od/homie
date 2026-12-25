# Working in patch

Read the [root instructions](../AGENTS.md) and this folder's [SPEC.md](SPEC.md) first. Follow the [repository map](../SPEC.md) to the affected leaf. Check the [vocabulary](../docs/VOCABULARY.md) and raise conflicts before writing.

One firmware source for all four devices. A patch listens, shows and senses. It never decides.

Most often forgotten here:

- Never decide what a request means.
- Never store private words after sending them.
- Never listen without the talk control being held.
- Never have separate source code for each device.

Once foundation is available, check your work with `./check patch`.

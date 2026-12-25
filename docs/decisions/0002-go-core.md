# 0002 · Go for the harness, TypeScript for the app, C for the patches

**State:** proposed · **Date:** 2026-12-25

*On 25 December 2026 [0011](0011-python-core.md) was proposed in its place. Kept for the history.*

## What we had to decide

Which languages to build in. The current handbook already describes one Go program, called homied.

## What we chose

Keep that. Go gives one file to install at home or in the cloud. TypeScript suits a web app. The boards are ESP32-S3, whose official tools use C and C++. Items can be in any language because they run in their own process.

## What else we looked at

Python for the harness. It’s quicker to try things in, and the sample code in the handbook uses it, but it’s harder to install and keep running at home for years.

## Rechecked on 25 December 2026

[0010](0010-container-first.md) puts the harness in Docker. That removes easy installation as a reason for Go, because every language installs the same way in a container. Go is still proposed, by a smaller margin, for these reasons: few outside packages around private data, many timers and connections at once, the skill box built in, and old code that keeps building. TypeScript is the runner-up. Skills can now be written in TypeScript or Go, whichever language the harness uses. See the [comparison](../TECH-STACK.md).

## What this costs us

Three languages, so types are generated from one set of formats. Go’s own coverage tool counts statements, not branches, so deliberate bugs are used as the second measure.

## What would make us change our mind

You or your agents work much better in another language. Decide before spec 002.

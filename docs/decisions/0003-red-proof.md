# 0003 · Test-first is proved, not promised

**State:** proposed · **Date:** 2026-12-25

## What we had to decide

An agent can write the test after the code and say otherwise.

## What we chose

The first commit holds only tests and empty stubs. CI runs it and needs to see the new tests fail for the right reason.

## What else we looked at

Trusting the agent, or measuring coverage only. Coverage shows a line ran, not that a test would notice a mistake.

## What this costs us

A little more ceremony on each change. It proves the test failed first, not that it’s a good test. Deliberate bugs and review cover that.

## What would make us change our mind

The check regularly blocks good work.

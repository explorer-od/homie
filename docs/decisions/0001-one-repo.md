# 0001 · One repo

**State:** proposed · **Date:** 2026-12-25

## What we had to decide

A format change often touches the harness, patches and app together. Separate repos would let them disagree.

## What we chose

One repo, with strict folder boundaries that a check enforces.

## What else we looked at

One repo for each part. It gives harder walls, but every shared change becomes several changes that must land in order.

## What this costs us

Checks take longer as it grows, so they run only for the folders a change can affect.

## What would make us change our mind

Other people start adding items, or the design files make the repo slow.

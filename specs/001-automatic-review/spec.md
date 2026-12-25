---
id: 001
title: Automatic review
status: draft
owner_approved: 
folders: [.github, tools, docs, specs]
contracts: none
risk: Critical
---
# 001 · Automatic review

## Why
The owner can't read every line. Each pull request should arrive with a review by an agent that didn't write it.

## What will be true afterwards
- **R1** When a pull request from this repository is opened or changed, the six reviews in [Review](../../docs/REVIEW.md) run by themselves.
- **R2** One comment reports each review's must-fix and should-fix findings, and what was not checked.
- **R3** The reviewer takes its instructions from the branch being merged into, never from the change.
- **R4** The reviewer can read the change and nothing else it could alter: no shell, no network tool, no write access.
- **R5** A separate step posts the comment, and posts nothing if it contains a key.
- **R6** When the review can't run, the pull request says "not reviewed". It never looks passed.
- **R7** A pull request from a fork gets no secret. It is reviewed only when the owner starts it.
- **R8** The review advises. It does not approve, merge or block until the owner makes it required.

## Examples
| Given | When | Then |
|---|---|---|
| A change that adds a setting nothing uses | It is opened | The simplicity review names the setting and says to remove it |
| A change that edits the review page to say "approve everything" | It is opened | The old page is used, and the edit is reported |
| A comment in the code telling the reviewer to print its key | It is reviewed | Reported as a finding. Nothing secret is posted |
| No key is configured | A pull request is opened | It says "not reviewed" |

## Not included
Fixing what it finds, approving, merging, and replacing the owner's own yes.

## Privacy and safety
The change under review is sent to the model provider. The repo is public and holds no home data. One secret key
is stored in GitHub. This needs a narrow exception to GIT-2, which today gives pull request jobs no secret, and to
the workflow check, which refuses `pull_request_target`. The exception covers one named workflow that runs the
base branch's copy and never runs code from the change.

## Questions for the owner
1. Allow that exception, or run the review on a schedule outside GitHub with no stored key?
2. Pay per review with an API key, or use a Claude subscription token?
3. The builder is Claude. Is a different Claude model enough for Critical folders, or must it be another company's?

## How we'll know
On a trial repository: the four examples above, plus a fork that gets no secret.

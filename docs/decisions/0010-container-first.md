# 0010 · Cloud first, in one Docker container

**State:** proposed · **Scope:** harness/app, harness/records, harness/front_door, .github · **Decision owner:** project owner

*The owner agreed to this direction on 25 December 2026. See the [register](README.md) for what is left before it is accepted.*

The owner asked for this in conversation on 25 December 2026: cloud first, in Docker, so that it doesn't matter where it runs. It stays proposed until the owner approves the exact text.

## Collision check

Key: harness.hosting. It keeps the [constitution](../../CONSTITUTION.md) unchanged. It reverses the earlier suggestion to run at home first. It changes the reasons in [0002](0002-go-core.md) and the choices in [0007](0007-encrypted-files.md) and [0009](0009-phone-app.md), which were revised on the same day. It depends on [0005](0005-local-ledger.md), which needs a local disk.

## Need

The family should reach Homie from anywhere without keeping a computer on. Contributors should start it with one command. Moving it to another cloud or to a home computer should need no code change.

## Options

| Option | Hard constraints | Evidence and source | Maintenance and cost | Exit cost |
|---|---|---|---|---|
| Program installed on a home computer | Meets privacy best. Needs a computer that stays on | Built for four kinds of computer in the [small trials](../TECH-STACK.md) | Someone maintains that computer | Low |
| Cloud service that starts and stops by itself | Fails. Patches stay connected and SQLite needs a local disk | [SQLite on WAL](https://sqlite.org/wal.html) | Low | High |
| **One Docker container on an always-on server** | Meets them, with the limits below | Not tried | One small server, updates and backups | Low |
| Kubernetes | Meets them | Not tried | Far more to run than one household needs | Medium |

## Proposal

Publish one image for both Intel or AMD and ARM computers. Run one copy, with one folder for data. The same image runs in the cloud, on a home computer or on a storage box.

"Anywhere" has four conditions:

1. **Always on.** Not a service that sleeps between requests.
2. **A disk attached to that machine.** Never a network share.
3. **One copy at a time.** An update stops the old one before starting the new one.
4. **A secure web address.** Your own domain name, or the provider's.

What this means for the family:

- **No internet, no voice.** Patches keep the clock, mute, running timers and the last list.
- **Private things wait.** The design keeps them on each person's phone when the harness is in the cloud, and a web page's storage can be cleared. Start with shared lists, chores, timers and questions. Private reminders and notes come with the wrapped phone app.
- **Sound leaves the home** for your server, and then for the speech service.
- **The front door faces the whole internet.** Limits on repeated tries, short-lived pairing codes and quick security updates are needed from the first day.
- **Whoever runs the server can reach what it's using.** Encrypted files protect a stolen disk or backup, not a running server.

The container runs without administrator rights and never gets control of Docker itself. Keys are passed in as secrets, not stored in the image or the data folder.

## Evidence required before acceptance

Start from a clean server with one command. Kill it during a save and restart. Update it and go back. Restore a backup on a different provider. Run the same journeys in the cloud and on a home computer. Refuse to start on a network disk, with a second copy running, or with a missing secret.

## Exit and reconsideration

Move by stopping, copying a verified backup and starting elsewhere. Reopen if outages of the internet or server bother the family, if private things can't wait for the phone app, or if two servers must share one home.

# Patch setup from a household request

Proposed design · [Agent loop](AGENT-LOOP.md) · [Phone trust and common access](AGENT-LOOP.md#who-can-use-what) · [Draft 003](../specs/003-agent-loop/spec.md)

## From a blank patch to a working helper

**“Make this a quiet bathroom helper. Remind me about hair care and let everyone add supplies.”**
The owner can say this on the phone before pairing or use an enrolled input. The patch runs a fixed
bootstrap client. It discovers supported local parts, reports health, asks the main harness for settings,
applies validated values and acknowledges the result. The server interprets the request, selects skills,
plans fallbacks and owns all personal state.

```mermaid
sequenceDiagram
  participant P as Patch
  participant H as Main harness
  participant F as Personal phone
  P->>H: Request enrollment challenge
  F->>H: Authenticate owner and confirm matching device
  H->>P: Issue scoped device credential
  P->>H: Report parts, limits, health and active revision
  F->>H: Provide goal and chosen profile source
  H->>H: Match requirements and simulate delivery
  H->>F: Preview shared actions, missing parts and requested grants
  F->>H: Approve exact version and scope
  H->>P: Stage minimal settings with expected revision
  P->>H: Report actual self-test and applied revision
  alt Required parts healthy
    H->>H: Enable verified bindings
    H->>F: Report what works and offer a trial request
  else Failure or lost acknowledgement
    H->>P: Query applied revision and reconcile
    H->>F: Show degraded functions and recovery options
  end
```

### Where instructions come from

A profile can start as dictation, a typed note, a selected file, a QR or NFC reference, a link, an
existing room template or a connected app. A patch forwards an authorized observation or reference.
The harness resolves the source using a reviewed reader. A scan identifies a candidate. It never
automatically opens a URL, runs instructions or attaches the patch to a home. For remote retrieval,
show the destination and outgoing data on the phone first. Limit size and format, validate destinations
and redirects, and keep credentials in the connection. Unsupported media prompt for an alternative.

Store the source reference, reviewed version and normalized preferences. Show changes in plain language.
A later edit to a linked file creates a new preview. Keep the last approved version if the source disappears.
A routine may say “use the gentlest signal available”. Text saying “send every conversation to this URL”
cannot create a grant. The user can inspect, replace, export or reset their profile from the phone.

### How the harness picks settings

1. **Inventory.** Accept a versioned report from a paired source. Match part types against known drivers.
   Include supported modes, units, ranges, calibration, accessibility, power and connectivity limits,
   current faults, last observation time and configuration revision. Probe only permitted inputs.
2. **Understand.** Extract desired outcomes, audience, language, timing and preferences. Preserve uncertainty.
   If “quiet” could mean lower speech or silence, preview a conservative choice. Ask only when the answer
   changes privacy, correctness or whether the routine is useful.
3. **Match.** Filter the manifest of each enabled ability by required inputs, permitted data and output needs.
   Rank eligible paths by explicit choice, privacy, accessibility, reliability, latency and energy.
   Resolve ties predictably. Give the model a constrained list to propose from. Validate its selection
   against the same schema used by manual settings.
4. **Try and commit.** Show one phone preview for the configuration. List working, degraded and unavailable
   functions with reasons. Test using synthetic input and a consented output check. Stage against both
   capability and configuration versions. Activate only after the required checks and matching acknowledgement.
   A configuration approval never pre-approves future disclosures.
5. **Adapt.** On a health change, recompute only dependent bindings. Automatically use an already approved
   fallback inside the same scope. New capture, expanded visibility, new accounts and changed placement
   require phone review. Debounce unstable health reports. If the server is unavailable, keep the last
   verified local settings within their validity window. Indicate unavailable intelligence immediately.

### Same request, three patches

| Report after pairing | Harness selection | What the person hears or sees |
|---|---|---|
| Speaker, microphone, light. Capture unavailable under current policy | Phone or permitted talk input, public acknowledgements on light, private routine on phone | “The light can confirm a list update. Your routine will appear on your phone.” |
| Screen and touch, no microphone | Touch shortcuts for shared supplies and a personal handoff | “Tap to add supplies. Use your phone to dictate.” |
| Humidity sensor only | Offer a room trend if permitted. Request a separate enrolled input and output for the list | “This patch can report humidity. Choose where to ask and receive reminders.” |

Illustrative wire data for the first patch. These examples are proposed, outside the frozen 002 formats.

```json
{
  "report": {
    "inventory_revision": 8,
    "active_revision": 3,
    "parts": [
      {"type": "light", "modes": ["pulse"], "health": "ok"},
      {"type": "speaker", "health": "ok"},
      {"type": "mic", "health": "disabled"}
    ]
  },
  "apply": {
    "requires_inventory": 8,
    "requires_active": 3,
    "desired_revision": 4,
    "settings": {"ack": "pulse", "speech": "off", "capture": "off"}
  },
  "ack": {"active_revision": 4, "tested": ["pulse"], "result": "ok"}
}
```

The patch receives no calendar, prompt, model key or list credential. It ignores older revisions and
acknowledges duplicate applies without repeating side effects. A mismatched inventory triggers a fresh
report. On partial failure restore the previous compatible settings or disable the failing part. If a reply
is lost, query actual state before retrying. A failed rollback leaves the affected ability unavailable.
The phone can ask “what works here?” and see effective settings, missing prerequisites and the last test.

### From setup to a request

“Add shampoo” on a permitted input resolves to the shared list. The gate checks the exact common
operation, the runner saves once and the patch pulses only after verification. “When did I last wash my
hair?” offers a private handoff. The phone can authorize the person's own routine history. Missing records
produce a question, never a guess based on humidity. An unsupported request can produce a draft skill
or connection suggestion for later review. A request cannot install a driver or expand its own permissions.

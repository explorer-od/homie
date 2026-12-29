# Family and personal settings before phone integration

> config will be for all users and their envs

## Want
- Keep family settings separate from a member's overrides. `you: "config will be for all users and their envs"`
- Store a revision per scope and refuse a conflicting write. `code: harness/records/preferences.py`

## Examples
| Kind | Given | When | Then | Test |
|---|---|---|---|---|
| works | Two homes and two members | One resets settings | The other records stay unchanged | `test_rec1_reset_and_replay_never_overwrite_a_sibling_or_another_home` `rule: REC-1` |
| refused | A revoked personal binding | A family default exists | Refuse the stale choice | `test_gate2_revoked_or_expired_personal_access_never_falls_back_to_family` `rule: GATE-2` |
| breaks | A full disk | A new edit arrives | Keep the previous revision | `test_rec2_full_disk_preserves_the_entire_last_good_revision` `rule: REC-2` |

## Failure
- The caller gets a conflict or storage error. The phone UI is still pending. `code: harness/records/preferences.py`

## Touches
- Records, revisions and per-home settings. `code: harness/records/preferences.py`
- Gate selection from already verified facts. `code: harness/gate/environment.py`
- Contracts, generated types, request and answer references. `code: contracts/schemas/SPEC.md`
- Tests and proxy gestures. `code: tests/standins/patch.py`
- Tellback state and real app recordings. `code: tellback/story.py`

## Must not change
- A binding never gives action permission. `rule: GATE-2`
- Older requests still work. `rule: CON-1`

## Proof
- `test_rec2_one_edit_wins_then_reopen_and_erase_only_its_home`
- `test_con1_old_requests_and_answers_need_no_conversation_or_question`
- `test_con2_accept_exact_settings_limits_and_refuse_one_more`
- `test_jou2_four_patches_keep_lists_apart_after_replay_and_speaker_loss`

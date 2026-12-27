# Approval of spec 005

On 26 December 2026 the builder asked in conversation whether the owner approves spec 005, including decision 0017's
direction and the packages `google-adk` and `mcp`. The owner answered "yes". Asked whether ₹100 was the right limit for
the Gemini trial, the owner answered "1000rs", and the spec was changed before approval was recorded.

The owner's merge of the pull request that carries this file confirms it. If that reading is wrong, do not merge.

## Addendum: direct declaration of `google-genai`

On 27 December 2026 the owner explicitly approved declaring and exact-pinning `google-genai==3.12.0` as a direct dependency in `pyproject.toml` alongside `google-adk==2.17.1` and `mcp==2.4.1`, because the ADK adapter imports `google.genai` directly and constitution rule 15 requires every directly imported package to be declared and pinned. The owner's merge of PR #63 confirms this addendum.

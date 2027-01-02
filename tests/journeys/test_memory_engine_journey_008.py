"""End-to-end Engine Memory & R9 Export Consent journey across SQLCipher restart (008 T07)."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
MASTER = "journey-memory-008-sqlcipher-master-key"

_ENGINE_PROBE_SCRIPT = """
import sys
from pathlib import Path
from contracts.generated.homie_fact_1 import Fact
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from google.adk.models import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field
from harness.adapters.adk.engine import AdkEngine
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.app.wiring import EngineLinks
from harness.ports.clock import FakeClock
from harness.ports.engine import FakeEngine, Goal, Perform
from harness.records.export_grants import StoredExportGrant
from harness.runner.job_types import JobConfig, JobRequest, ReplyOptions

USAGE = types.GenerateContentResponseUsageMetadata(
    prompt_token_count=7, candidates_token_count=2, thoughts_token_count=1
)

class _Rec(BaseLlm):
    model: str = "rec"
    turns: int = 0
    inst: list[str] = Field(default_factory=list[str])
    cont: list[str] = Field(default_factory=list[str])
    async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False):
        del stream
        self.turns += 1
        self.inst.append(llm_request.config.model_dump_json(include={"system_instruction"}))
        self.cont.append(str(llm_request.contents))
        if self.turns == 1 and llm_request.tools_dict:
            tools = llm_request.tools_dict
            name = next((n for n in tools if "add" in n), next(iter(tools)))
            parts = [
                types.Part(text="Allergic to peanuts thought", thought=True),
                types.Part(function_call=types.FunctionCall(name=name, args={"value": "oat"})),
            ]
        else:
            parts = [types.Part(text="Done.")]
        yield LlmResponse(content=types.Content(role="model", parts=parts), usage_metadata=USAGE)

class _FollowupEngine(FakeEngine):
    def burst(self, goal: Goal, perform: Perform, *, max_rounds: int, deadline_s: float):
        if goal.text == "Add two of those":
            mem = goal.memory_for_call() if goal.memory_for_call is not None else None
            if mem is not None and any("oat milk" in t for t in mem.recent_talk):
                self.script = [[("homie.lists.add", "2 oat milk")], "Added 2 oat milk."]
            else:
                self.script = ["What would you like to add?"]
        return super().burst(goal, perform, max_rounds=max_rounds, deadline_s=deadline_s)

db, key = Path(sys.argv[1]), sys.argv[2]
db.mkdir(exist_ok=True)
clock = FakeClock(1700000000.0)

def boot(kind, eng):
    s = Settings(
        host="127.0.0.1", port=0, data_dir=db, master_key=key,
        bootstrap_home="home-a", named_homes=("home-a", "home-b"),
        engine=EngineSettings(kind=kind, model="m", config=JobConfig()),
    )
    rt = HomieRuntime(s, clock=clock, links=EngineLinks(engine=eng))
    item = Item.model_validate_json((Path.cwd() / "items/skills/lists/item.json").read_text())
    for h in ("home-a", "home-b"):
        if rt.registry.find(h, item.id) is None:
            rt.registry.install(h, item)
            rt.registry.switch_on(h, item.id)
    return rt

eng = _FollowupEngine()
rt = boot("local", eng)
def pair(h, lbl, member="", approver=False):
    c = rt.front_door.issue_code(h, approver=approver, member=member)
    return rt.front_door.pair(
        Pair(format="homie.pair/1", code=c, label=lbl, parts=["mic", "speaker"]), source="127.0.0.1"
    )
kp, bp = pair("home-a", "kitchen"), pair("home-a", "bedroom")
k, b = kp.patch_id, bp.patch_id
admin_p = pair("home-a", "admin-phone", approver=True)
pair("home-a", "asha-p", member="asha")
pair("home-a", "ravi-p", member="ravi")
rt.front_door.set_ownership("home-a", k, ["asha", "ravi"], personal=False)
rt.front_door.set_ownership("home-a", b, ["asha", "ravi"], personal=False)
rt.memory.save_fact("home-a", Fact(
    format="homie.fact/1", fact_id="f1", owner_scope="shared", owners=["asha", "ravi"],
    text="Allergic to peanuts", created_at=1700000000, source_patch_id=k, from_outside=False,
))

# Normal model request creates REMEMBER: suggestion -> phone approves -> persists across restart
eng.script = ["Noted.\\nREMEMBER: Likes oat milk from recipe", "Ok", "Ok"]
k_caller = rt.front_door.verify(kp.token, source="127.0.0.1")
a_caller = rt.front_door.verify(admin_p.token, source="127.0.0.1")
sug_req = Request(
    format="homie.request/1", request_id="m-sug", text="Note oat milk", held=True, language="en"
)
sug_ans = rt.handle_request(k_caller, sug_req)
assert "REMEMBER:" not in sug_ans.spoken
_, st = rt.memory_api.handle(a_caller, "state", {})
pf = st["pending_facts"]
assert len(pf) == 1 and pf[0]["text"] == "Likes oat milk from recipe"
rt.memory_api.handle(a_caller, "decide", {"suggestion_id": pf[0]["suggestion_id"], "yes": True})

# 1m follow-up mutates list; 11m follow-up asks clarification with zero writes
parts = ("mic", "speaker", "screen")
rt.desk.jobs.start(JobRequest("home-a", k, parts, "r1", "en", "We are out of oat milk"))
clock.advance(60.0)
r2 = rt.desk.jobs.start(
    JobRequest("home-a", k, ("mic", "speaker", "screen"), "r2", "en", "Add two of those")
)
assert r2.status == "finished"
assert [e.value for e in rt.records.read("home-a", "shopping")] == ["2 oat milk"]
clock.advance(660.0)
r3 = rt.desk.jobs.start(
    JobRequest("home-a", k, ("mic", "speaker", "screen"), "r3", "en", "Add two of those")
)
assert r3.text == "What would you like to add?"
assert [e.value for e in rt.records.read("home-a", "shopping")] == ["2 oat milk"]
eng.script = ["Ok"]
rt.desk.jobs.start(JobRequest("home-a", b, ("speaker",), "r4", "en", "Hello"))
assert eng.call_memories[-1].facts == ()

# claim_then_return_to_shared
rt.front_door.set_ownership("home-a", k, ["asha"], personal=True)
eng.script = ["Ok", "Ok"]
rt.desk.jobs.start(JobRequest("home-a", k, ("speaker",), "r5", "en", "Private medical note"))
rt.front_door.set_ownership("home-a", k, ["asha", "ravi"], personal=False)
rt.desk.jobs.start(JobRequest("home-a", k, ("speaker",), "r6", "en", "Shared check"))
assert "Private medical note" not in eng.call_memories[-1].recent_talk

# R9: remember_without_export + revoke_during_wait + A->B->A across SQLCipher restart
e2 = FakeEngine()
rt2 = boot("gemini", e2)
asha_facts = [f.text for f in rt2.memory.facts_for_person("home-a", "asha")]
assert "Likes oat milk from recipe" in asha_facts
e2.script = ["Ok", [("homie.lists.clear", "")]]
rt2.desk.jobs.start(JobRequest("home-a", k, ("speaker",), "g1", "en", "Check"))
assert e2.call_memories[0].facts == ()
rt2.export_grants.save_grant(
    StoredExportGrant("eg-w", "home-a", "facts", "shared", "shared", "gemini", "admin", 10, 0)
)
w = rt2.desk.jobs.start(JobRequest("home-a", k, ("mic", "speaker", "screen"), "g2", "en", "Clear"))
assert w.status == "waiting" and "Allergic to peanuts" in e2.call_memories[1].facts
rt2.export_grants.revoke_grant("home-a", "eg-w")
e3 = FakeEngine()
rt3 = boot("gemini", e3)
e3.script = ["Cleared"]
rt3.desk.jobs.answer("home-a", w.approval_id, yes=True, reply=ReplyOptions(person="asha"))
assert e3.call_memories[0].facts == ()
rt3.export_grants.save_grant(
    StoredExportGrant("eg-s", "home-a", "facts", "shared", "shared", "gemini", "admin", 10, 0)
)
boot("openai", FakeEngine())
e4 = FakeEngine()
rt4 = boot("gemini", e4)
e4.script = ["Ok"]
rt4.desk.jobs.start(JobRequest("home-a", k, ("speaker",), "g3", "en", "After switch"))
assert e4.call_memories[0].facts == ()

# Mid-burst revocation through the REAL production Jobs + memory_supplier + AdkEngine
rec = _Rec()
rt5 = boot("gemini", AdkEngine(lambda: rec))
rt5.export_grants.save_grant(
    StoredExportGrant("eg-m", "home-a", "facts", "shared", "shared", "gemini", "admin", 10, 0)
)
orig_run = rt5.runner.run
def _revoking_run(decision, ability, run_input):
    res = orig_run(decision, ability, run_input)
    rt5.export_grants.revoke_grant("home-a", "eg-m")
    return res
rt5.runner.run = _revoking_run
rt5.desk.jobs.start(JobRequest("home-a", k, ("mic", "speaker", "screen"), "g-mid", "en", "Add oat"))
assert "Allergic to peanuts" in rec.inst[0]
assert "Allergic to peanuts" not in rec.inst[1]
assert "Allergic to peanuts" not in rec.cont[1]
print("ENGINE_JOURNEY_OK", flush=True)
"""


def test_jrn_008_engine_memory_and_r9_export_consent_across_sqlcipher_restart(
    tmp_path: Path,
) -> None:
    """008 R1/R4/R6/R9: 1m vs 11m list action, REMEMBER:, claim-return, A->B->A, live mid-burst."""
    proc = subprocess.run(
        [sys.executable, "-c", _ENGINE_PROBE_SCRIPT, str(tmp_path / "eng-db"), MASTER],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "ENGINE_JOURNEY_OK" in proc.stdout

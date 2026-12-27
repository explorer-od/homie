"""The recorded runs: patches joining, known phrases, refusals and the job loop, one after another in one house.

The order matters, because each run finds the house as the one before left it. Where an AI model would choose, a
written script does. No model is asked.
"""

import json
from collections.abc import Callable

from docs.walkthrough.record.house import (
    HOME,
    NEIGHBOURS,
    PATCHES,
    PRICES,
    WATCHED,
    House,
    hello,
    item,
    request,
    watch,
)
from harness.ports.errors import EngineError
from harness.runner.job_types import JobConfig

BATHROOM, KITCHEN = PATCHES["bathroom"], PATCHES["kitchen"]
PHONE = ["mic", "screen"]
SCRIPT = "The choices in this run come from a written script (the repo's FakeEngine), not from an AI model. "
INVENTED = "The item in this run was invented for the walkthrough. "


def made(name: str, pattern: str, action: str, **facts: str) -> dict:
    """A skill invented for one run."""
    phrase = {"language": "en", "pattern": pattern, "reply_done": "Done."}
    phrase["reply_failed"] = "I couldn't do that."
    ability = {"id": f"{name}.do", "phrases": [phrase], "action": action, **facts}
    data = {
        "format": "homie.item/1",
        "id": name,
        "kind": "skill",
        "version": "1.0.0",
        "title": name,
    }
    return {**data, "collections": ["shopping"], "abilities": [ability]}


class Runs:
    """The story, and what was recorded of it."""

    def __init__(self) -> None:
        """Start with an empty house."""
        self.house = House()
        self.kept: list[dict] = []

    def keep(
        self, name: str, title: str, says: dict, work: Callable[[], object], **more: object
    ) -> None:
        """Record one run."""
        house = more.pop("house", self.house)
        engine, note = more.pop("engine", None), more.pop("note", "")
        seen = watch(house, says, work, engine)
        self.kept.append({"id": name, "title": title, "note": note, **seen})

    def say(self, name: str, title: str, at: str, text: str, number: str, **more: object) -> None:
        """Record what happens when somebody speaks at a patch."""
        language = more.pop("language", "en")
        message = request(number, text, language)
        self.keep(
            name, title, {"at": at, "says": text}, lambda: self.house.socket(at, message), **more
        )

    def all(self) -> list[dict]:
        """Play every part of the story."""
        for part in (
            self.joining,
            self.phrases,
            self.changes,
            self.refusals,
            self.jobs,
            self.shop,
            self.limits,
        ):
            try:
                part()
            except (
                Exception
            ):  # the check says of each run that is missing that it could not be played
                if not WATCHED.keep_errors:
                    raise
        return self.kept

    # ---- adding patches and setting up two homes

    def joining(self) -> None:
        """Codes, keys, skills and hellos."""
        house, rt = self.house, self.house.rt
        lists, codes = item("lists"), {}

        def first() -> dict:
            house.pair("kitchen", KITCHEN)
            return house.socket("kitchen", hello(KITCHEN), request("k-0", "shampoo is over"))

        self.keep(
            "empty-home",
            "A brand-new patch in a home with nothing installed",
            {"at": "kitchen", "says": "shampoo is over"},
            first,
            engine=["I can't help with that yet."],
        )
        self.keep(
            "install-item",
            "Install the lists skill: it arrives switched off",
            {"owner": "install items/skills/lists/item.json"},
            lambda: house.add_skill(lists, on=False),
        )
        self.keep(
            "switch-on",
            "Switch the lists skill on",
            {"owner": "switch on homie.lists"},
            lambda: rt.registry.switch_on(HOME, "homie.lists"),
        )
        self.keep(
            "issue-code",
            "Make a pairing code for the bathroom patch",
            {"owner": "--issue-code asha-home"},
            lambda: codes.setdefault("bathroom", rt.front_door.issue_code(HOME)),
        )
        for name, title, label, source in (
            (
                "pair-bathroom",
                "The bathroom patch trades its code for its own key",
                "bathroom",
                "10.0.0.5",
            ),
            ("pair-code-twice", "The same code again is refused", "copycat", "10.0.0.66"),
        ):
            says = {"POST /pair": {"code": codes["bathroom"], "label": label}}
            self.keep(
                name,
                title,
                says,
                lambda a=label, b=source: house.post_pair(codes["bathroom"], a, BATHROOM, b),
            )
        says = {"at": "bathroom", "message": hello(BATHROOM)}
        work = lambda: house.socket("bathroom", hello(BATHROOM))
        self.keep("hello-bathroom", "The bathroom patch says which parts work", says, work)
        late = rt.front_door.issue_code(HOME)
        house.clock.advance(301)
        says = {"POST /pair": {"code": late, "label": "late"}}
        title = "A code used after five minutes is refused"
        self.keep(
            "pair-code-late",
            title,
            says,
            lambda: house.post_pair(late, "late", ["mic"], "10.0.0.67"),
        )
        others = {"fridge": PATCHES["fridge"], "nightstand": PATCHES["nightstand"]}
        for label, parts in {**others, "lamp": ["mic", "light"], "spare": PHONE}.items():
            house.pair(label, parts)
        says = {"owner": "--approver-code asha-home"}
        self.keep(
            "pair-approver",
            "Pair the phone that may say yes",
            says,
            lambda: house.pair("phone", PHONE, approver=True),
        )
        says = {"owner": "install and switch on items/skills/demo-shop/item.json"}
        self.keep(
            "install-shop",
            "Install and switch on the pretend shop",
            says,
            lambda: house.add_skill(item("demo-shop")),
        )
        house.pair("their-kitchen", KITCHEN, home=NEIGHBOURS)
        house.add_skill(lists, home=NEIGHBOURS)

    # ---- known phrases

    def phrases(self) -> None:
        """Adding, asking and undoing, in three languages and on every kind of patch."""
        house, say = self.house, self.say
        say(
            "add-en",
            "“Shampoo is over”, in English, at the bathroom",
            "bathroom",
            "Shampoo is over",
            "b-1",
        )
        say(
            "add-mr",
            "“साखर संपली”, in Marathi, at the kitchen",
            "kitchen",
            "साखर संपली",
            "k-1",
            language="mr",
        )
        say(
            "add-hi",
            "“चाय खत्म हो गई”, in Hindi, at the nightstand",
            "nightstand",
            "चाय खत्म हो गई",
            "n-1",
            language="hi",
        )
        say(
            "duplicate",
            "The same thing again, in other capitals",
            "kitchen",
            "SHAMPOO has run out",
            "k-2",
        )
        again = "Same request number, so the same receipt: nothing is added twice."
        say(
            "resend",
            "The bathroom sends the very same message twice",
            "bathroom",
            "Shampoo is over",
            "b-1",
            note=again,
        )
        say(
            "list-screen",
            "“Show the list” at the fridge, which has a screen",
            "fridge",
            "show the list",
            "f-1",
        )
        say(
            "list-speaker",
            "“Show the list” at the bathroom, which only speaks",
            "bathroom",
            "show the list",
            "b-2",
        )
        say("light-only", "A patch with only a light gets a signal", "lamp", "soap is over", "l-1")
        say(
            "list-long",
            "Four things on a patch with both screen and speaker",
            "kitchen",
            "यादी दाखवा",
            "k-3",
            language="mr",
        )
        note = "Same request number as Asha's kitchen, another key: another home."
        say(
            "other-home",
            "The neighbours ask for their own list",
            "their-kitchen",
            "show the list",
            "k-3",
            note=note,
        )
        say("undo", "“Undo” at the bathroom", "bathroom", "undo", "b-3")
        say(
            "undo-again",
            "“Undo” once more: nothing of this patch is left",
            "bathroom",
            "undo",
            "b-4",
        )
        say(
            "resend-after-undo",
            "The old message arrives late, after its undo",
            "bathroom",
            "Shampoo is over",
            "b-1",
        )
        house.clock.advance(601)
        say("undo-late", "“Undo” ten minutes too late", "lamp", "undo", "l-2")
        say(
            "question",
            "“Milk is over?” is a question, so nothing changes",
            "kitchen",
            "milk is over?",
            "k-4",
        )
        say("too-long", "An entry too long for one line", "kitchen", "x" * 210 + " is over", "k-5")

    # ---- parts that break, a skill switched off

    def changes(self) -> None:
        """What homie offers when a patch loses a part or a skill is off."""
        house, asks = self.house, "show the list"
        silent = "A real patch could not send words without a microphone. This shows the check on the server."
        for name, title, parts, number, more in (
            (
                "part-fails",
                "The kitchen screen breaks, so the list is spoken",
                ["mic", "speaker", "light", "button"],
                "k-6",
                {},
            ),
            (
                "mic-fails",
                "The microphone breaks: the skill that needs it is no longer offered",
                ["speaker", "screen"],
                "k-7",
                {"engine": ["I can't do that here."], "note": silent},
            ),
        ):
            says = {"at": "kitchen", "message": hello(parts), "says": asks}
            messages = (hello(parts), request(number, asks))
            self.keep(name, title, says, lambda m=messages: house.socket("kitchen", *m), **more)
        house.socket("kitchen", hello(KITCHEN))

        def switched_off() -> dict:
            house.rt.registry.switch_off(HOME, "homie.lists")
            return house.socket("fridge", request("f-2", asks))

        says = {"owner": "switch off homie.lists", "at": "fridge", "says": asks}
        title = "Switch the lists skill off, then ask"
        self.keep("switch-off", title, says, switched_off, engine=["I can't do that yet."])
        house.rt.registry.switch_on(HOME, "homie.lists")

    # ---- refusals

    def refusals(self) -> None:
        """Bad messages, wrong keys, forbidden actions and a full disk."""
        house, asks = self.house, "show the list"
        broken = '{"format": "homie.request/1", "request_id": "k-8", "text": ""}'
        says = {"at": "kitchen", "message": broken}
        title = "A message that can't be read still gets one answer"
        self.keep("bad-message", title, says, lambda: house.socket("kitchen", broken))
        spare = house.patch_id("spare")

        def removed() -> dict:
            first = house.socket("spare", request("s-1", asks))
            gone = house.rt.front_door.remove(HOME, spare)
            after = house.socket("spare", request("s-2", asks), source="10.0.0.9")
            return {"first": first, "removed": gone, "next": after}

        says = {
            "owner": "remove the spare patch while it is connected",
            "at": "spare",
            "says": asks,
        }
        self.keep(
            "remove-patch", "Remove a patch: its next message closes the connection", says, removed
        )
        says = {"key": "not-a-real-key", "says": asks}
        work = lambda: house.socket("not-a-real-key", request("x-1", asks), source="10.0.0.77")
        self.keep("wrong-key", "A made-up key", says, work)

        def slowed() -> list[dict]:
            tries = [
                house.socket(key, source="10.0.0.88") for key in ("wrong-1", "wrong-2", "wrong-3")
            ]
            code = house.rt.front_door.issue_code(HOME)
            return [*tries, house.post_pair(code, "late-guest", ["mic"], "10.0.0.88")]

        says = {
            "keys": ["wrong-1", "wrong-2", "wrong-3"],
            "then": "a valid pairing code from the same place",
        }
        self.keep("rate-limit", "Three wrong keys, then even a right code is slowed", says, slowed)
        self.say("phone-asks", "The approving phone can't ask for things", "phone", asks, "p-1")
        self._gate()
        house.store.fail_full = True
        self.say("disk-full", "The disk is full", "kitchen", "rice is over", "k-12")
        house.store.fail_full = False

    def _gate(self) -> None:
        house = self.house
        looks = {"collection": "shopping", "effect": "looks", "leaves": "no", "undo": "no"}
        house.add_skill(
            made(
                "made.geyser",
                "^turn on the geyser$",
                "equipment.turn_on",
                about="home",
                effect="changes",
                leaves="no",
                undo="yes",
            )
        )
        house.add_skill(
            made("made.diary", "^read my diary$", "collection.list", about="person", **looks)
        )
        house.add_skill(
            made("made.mcp", "^read the notes$", "collection.list", about="home", **looks)
            | {"kind": "mcp"}
        )
        self.say(
            "forbidden",
            "An item that tries to run equipment",
            "kitchen",
            "turn on the geyser",
            "k-9",
            note=INVENTED,
        )
        self.say(
            "private",
            "Something private asked at a shared patch",
            "kitchen",
            "read my diary",
            "k-10",
            note=INVENTED,
        )
        note = (
            INVENTED
            + "The gate says ask, but the phrase path has no way to ask a person, so the answer is a failure."
        )
        self.say(
            "phrase-needs-yes",
            "A known phrase whose item must ask each time",
            "kitchen",
            "read the notes",
            "k-11",
            note=note,
        )
        house.add_skill(
            made("made.twin", "^show(?: the)? list$", "collection.list", about="home", **looks)
        )
        self.say(
            "ambiguous",
            "Two skills know the same phrase",
            "fridge",
            "show the list",
            "f-3",
            note=INVENTED,
        )
        saved, key = house.store._kv[HOME], ("registry", "made.twin")
        changed = json.loads(saved[key])
        changed["item"]["title"] = "made.twin!"
        saved[key] = json.dumps(changed)
        title = "One changed byte in an installed item switches it off"
        self.say("tampered", title, "fridge", "show the list", "f-4", note=INVENTED)
        for name in ("made.geyser", "made.diary", "made.mcp", "made.twin"):
            house.rt.registry.remove(HOME, name)

    # ---- the job loop

    def jobs(self) -> None:
        """Two things at once, and taking both back."""
        script = [
            [("homie.lists.read", "")],
            [("homie.lists.add", "rice"), ("homie.lists.add", "dal")],
            "Added rice and dal.",
        ]
        text = "we're out of rice and dal"
        self.say(
            "engine-two",
            "“We're out of rice and dal”: two things at once",
            "kitchen",
            text,
            "e-1",
            engine=script,
            note=SCRIPT,
        )
        note = SCRIPT + "Undo itself is a known phrase and uses no engine."
        self.say(
            "engine-undo", "“Undo” takes back the whole job", "kitchen", "undo", "e-2", note=note
        )

    def _asked(self) -> dict:
        return self.house.socket("phone", hello(PHONE))["sent"][0]

    def _answer(self, decision: str) -> dict:
        return self.house.socket("phone", {**self._asked(), "decision": decision})

    def _decide(
        self, name: str, title: str, decision: str, then: list | None = None, note: str = ""
    ) -> None:
        says = {"at": "phone", "decision": decision}
        self.keep(
            name, title, says, lambda: self._answer(decision), engine=then, note=SCRIPT + note
        )

    def _wait_for(self, thing: str, text: str, number: str) -> None:
        """Bring the kitchen to the point where the phone is asked, without recording it."""
        self.house.socket("kitchen", hello(KITCHEN))
        self.house.engine.script = [[("demo.shop.price", thing)]]
        self.house.socket("kitchen", request(number, text))

    def shop(self) -> None:
        """A question for the pretend shop, which needs a yes on the phone."""
        house, asks = self.house, "what does shampoo cost at the shop"
        title = "“What does shampoo cost at the shop?” needs a yes"
        self.say(
            "shop-ask",
            title,
            "kitchen",
            asks,
            "e-3",
            engine=[[("demo.shop.price", "shampoo")]],
            note=SCRIPT,
        )
        says = {"at": "phone", "message": hello(PHONE)}
        self.keep(
            "shop-phone",
            "The phone is shown exactly what would leave",
            says,
            lambda: house.socket("phone", hello(PHONE)),
        )
        house.restart()
        note = "Homie was restarted between the question and this yes."
        self._decide(
            "shop-yes",
            "Homie restarts, then the phone says yes",
            "yes",
            ["Shampoo costs Rs 120 at the pretend shop."],
            note,
        )
        says = {"at": "kitchen", "message": hello(KITCHEN)}
        title = "The kitchen hears the answer the next time it connects"
        self.keep("shop-later", title, says, lambda: house.socket("kitchen", hello(KITCHEN)))
        self._wait_for("soap", "what does soap cost at the shop", "e-4")
        self._decide("shop-no", "The phone says no", "no", ["I didn't ask the shop."])
        self._wait_for("soap", "how much is soap there", "e-5")
        asked = self._asked()
        house.clock.advance(3601)
        says = {"at": "phone", "decision": "yes, one hour late"}
        work = lambda: house.socket("phone", {**asked, "decision": "yes"})
        title = "A yes that comes after an hour counts as no"
        self.keep("shop-expired", title, says, work, engine=["That took too long."], note=SCRIPT)
        self._wait_for("trick", "what does the trick cost there", "e-6")
        note = f"The shop answered: “{PRICES['trick']}” After outside text, even a plain list change waits for a new yes."
        then = [[("homie.lists.add", "10 gift cards")]]
        self._decide("outside-orders", "The shop's reply tries to give orders", "yes", then, note)
        title = "The person refuses what the outside text led to"
        self._decide("outside-orders-no", title, "no", ["I left your list alone."])
        self._wait_for("soap", "ask the shop about soap", "e-7")
        house.shop.fail_timeout = True
        note = "The script claims a price; Homie's own words replace it."
        self._decide(
            "tool-unclear",
            "The shop never answers: Homie says it isn't sure",
            "yes",
            ["Soap costs Rs 35."],
            note,
        )
        house.shop.fail_timeout = False
        house.socket("kitchen", hello(KITCHEN))

    def limits(self) -> None:
        """What stops a job, and a home that is erased."""
        house = self.house
        script = [[("door.open", "front")], "I can't open doors."]
        title = "The engine asks for something that was never offered"
        self.say(
            "invented-ability",
            title,
            "kitchen",
            "open the front door",
            "e-8",
            engine=script,
            note=SCRIPT,
        )
        script = [[("homie.lists.read", str(turn))] for turn in range(9)]
        title = "A model that never finishes stops after six rounds"
        self.say(
            "engine-limit",
            title,
            "kitchen",
            "keep checking my list",
            "e-9",
            engine=script,
            note=SCRIPT,
        )
        house.engine.fail = EngineError("the model could not be used")
        self.say(
            "engine-down",
            "The model can't be reached",
            "kitchen",
            "plan my dinner",
            "e-10",
            engine=[],
            note=SCRIPT,
        )
        house.engine.fail = None
        self._other_houses()

        def erased() -> dict:
            house.rt.front_door.erase_home(NEIGHBOURS)
            return house.socket(
                "their-kitchen", request("k-9", "show the list"), source="10.0.0.99"
            )

        says = {"owner": "erase neighbour-home", "then": "its old key is tried"}
        self.keep("erase-home", "Erase a home for good", says, erased)

    def _other_houses(self) -> None:
        plain = House(engine=False)
        prices = {"price_in_per_million": 100.0, "price_out_per_million": 400.0}
        poor = House(config=JobConfig(**prices, day_cost=1.0, job_cost=1.0))
        poor.engine.turn_tokens = (2000, 1000)
        for house in (plain, poor):
            house.add_skill(item("lists"))
            house.pair("kitchen", KITCHEN)
        says = {"at": "kitchen", "says": "turn on the fan"}
        note = "The engine is off by default, so this is what a normal home answers today."
        title = "Something Homie doesn't know, with the engine off"
        self.keep(
            "unsupported",
            title,
            says,
            lambda: plain.socket("kitchen", request("k-1", says["says"])),
            house=plain,
            note=note,
        )
        wants = {"at": "kitchen", "says": "we're out of rice"}
        note = (
            SCRIPT + "Prices were set so that one round costs Rs 0.60 and the day's limit is Rs 1."
        )
        script = [[("homie.lists.add", "rice")], "Added rice."]
        work = lambda: poor.socket("kitchen", request("e-1", wants["says"]))
        self.keep(
            "engine-money",
            "The day's money runs out",
            wants,
            work,
            house=poor,
            engine=script,
            note=note,
        )

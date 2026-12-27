"""The scenes in the house: hand-written, with the answers that homie gave when they were played."""

from docs.walkthrough.make.repo import words

SPOKEN = {"steps": "engine-two", "tools": "shop-ask"}
"""Scenes that a recorded AI job answers."""


def _heard(act: dict, answer: dict) -> dict:
    shown = ", ".join(answer["lines"]) if answer["lines"] else answer["shown"]
    return {**act, "answer": answer["spoken"], "signal": answer["signal"], "shown": shown}


def _played(scene: dict, said: list[dict]) -> list[dict]:
    """Give each act the answer of the request it stands for. Two at once are told apart by their patch."""
    left, out = list(enumerate(said, 1)), []
    for act in scene["acts"]:
        number, one = next(
            x for x in left if (x[1]["at"], x[1]["says"]) == (act["at"], act["says"])
        )
        left.remove((number, one))
        out.append({**_heard(act, one["answer"]), "run": f"{scene['scene']}-{number}"})
    if left:
        raise ValueError(f"the scene “{scene['title']}” leaves out something that was said")
    return out


def scenes(home: dict, runs: list[dict]) -> list[dict]:
    """All scenes. `proof` says what stands behind the picture: a recording, a scripted AI, or only a plan."""
    jobs, out = {run["id"]: run for run in runs}, []
    for scene in words("scenarios")["scenarios"]:
        made = {**scene, "proof": "Illustration"}
        if "scene" in scene:
            made |= {
                "acts": _played(scene, home["acts"][scene["scene"]]["said"]),
                "proof": "Recorded run",
            }
        elif name := SPOKEN.get(scene["id"]):
            first = _heard(scene["acts"][0], jobs[name]["result"]["sent"][0])
            made |= {"acts": [first, *scene["acts"][1:]], "proof": "Recorded run, scripted AI"}
            if name == "shop-ask":
                made["acts"][-1] |= {"answer": jobs["shop-yes"]["result"]["sent"][0]["spoken"]}
        elif scene["state"] == "design":
            made["acts"] = [{**act, "plan": True} for act in scene["acts"]]
        out.append(made)
    return out

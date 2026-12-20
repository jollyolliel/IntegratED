"""A small but complete skills-check item bank for tests, and a scripted client that plays it."""

from __future__ import annotations

from helpers.learning._skills import SKILLS
from models import SkillsCheckItem


def seed_bank(session, *, scored: int = 8) -> None:
    """Every skill gets a practice item and `scored` scored items; sets get two items per target.

    Multiple-choice items are answered by the option value `"a"`; helper-marked items by `tutor_mark`;
    spelling by tiles that spell `cat`.
    """
    rows = []

    def add(skill, key, **fields):
        base = {
            "item_key": f"{skill.id}.{key}", "skill": skill.id, "difficulty": fields.pop("difficulty", 1),
            "content_type": "multiple_choice", "prompt": "Tap it", "tutor_text": f"Say: {key}",
            "domain": "food_shopping" if skill.strand == "oral" else None, "practice": False,
        }
        if skill.kind == "tutor":
            base.update(content_type="tutor_check", criterion="Says it", prompt=None, options=None, answer=None)
        elif skill.options == 0:
            base.update(content_type="word_build", tiles=["c", "a", "t", "x"], answer="cat", prompt=None)
        else:
            count = 2 if skill.options == 2 else 4
            base.update(options=[{"value": v, "glyph": v} for v in "abcd"[:count]], answer="a")
        base.update(fields)
        rows.append(SkillsCheckItem(**base))

    for skill in SKILLS.values():
        add(skill, "p", practice=True)
        if skill.kind == "set":
            for target in skill.targets or ():
                add(skill, f"{target}1", target=target, prompt_audio=f"phonemes/{target}.mp3")
                add(skill, f"{target}2", target=target, difficulty=2, prompt_audio=f"phonemes/{target}.mp3")
        else:
            for number in range(scored):
                add(skill, f"s{number}", difficulty=1 + number % 3)
    session.add_all(rows)
    session.commit()


def play(client, knows, *, intake=None, part_two=True, limit=300):
    """Drive the step API like the learner page: start, intake, answer until the check ends.

    Args:
        knows: `skill_id -> bool`, whether the learner answers that skill's items correctly.
        intake: Overrides for the helper's answers (`helper_present`, `scripts`, `english`, ...).
        part_two: Continue into Part 2 when Part 1 ends.

    Returns:
        list[dict]: Every response, in order; the last one is the part-done or done payload.
    """
    answers = {"helper_present": "yes", "scripts": [], "name_writing": "cannot",
               "schooling": "none", "english": "none", "keyboard": "no", **(intake or {})}
    responses = []
    body = {"action": "start"}
    for _ in range(limit):
        reply = client.post("/api/skills-check/step", json=body)
        assert reply.status_code == 200, reply.get_data(as_text=True)
        payload = reply.get_json()
        responses.append(payload)
        if payload["kind"] == "practice_feedback":
            payload = payload["next"]
        match payload["kind"]:
            case "demo":
                body = {"action": "demo_done"}
            case "intake":
                body = {"action": "intake", "intake_step": payload["step"], "intake_value": answers[payload["step"]]}
            case "item":
                right = knows(payload["skill"])
                body = {"action": "answer", "item_id": payload["item_id"], "response_ms": 2500}
                if payload["content_type"] == "tutor_check":
                    body["tutor_mark"] = "yes" if right else "no"
                elif payload["content_type"] == "word_build":
                    body["tiles"] = ["c", "a", "t"] if right else ["t", "a", "c"]
                else:
                    body["answer"] = "a" if right else "b"
            case "part_done":
                if not part_two:
                    return responses
                body = {"action": "continue"}
            case _:
                return responses
    raise AssertionError("the check never ended")

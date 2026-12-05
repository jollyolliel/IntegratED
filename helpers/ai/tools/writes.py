"""Curated write tools. Every one stages a proposal; none mutates anything.

Each validates through `helpers/teacher_ops.py` at call time, so the model is
told immediately when a request is impossible ("that volunteer is already
full") instead of the teacher discovering it on apply.

Each is still declared by hand, one per operation; the one-change tools just
share `staged_tool` for the plumbing of staging a call. Curated on purpose: a
generic create/update over the mapper would gain every new scoped table for free, but it would bypass the invariants
that live in code rather than in the schema — an absence must carry zero hours,
a capacity may not drop below the count already matched, a full volunteer may
not take another learner, unmatching must re-derive `is_matched` on both sides.
A staged row that is *legal but wrong* still looks fine in review. Reads are
safe to auto-derive because the worst case is a useless answer.
"""

from collections.abc import Callable
from typing import Any, TypedDict

from helpers.ai import staging
from helpers.ai.tools import ToolContext, ai_tool
from helpers.ai.tools.domain import AutoMatchProposal, preview_auto_match

_STAGED = (
    " Nothing is written: this is proposed for the teacher to review and apply."
)


class StagedChangePayload(TypedDict):
    """A single proposed write, as every one-change tool below returns it."""
    staged_change_id: int
    summary: str | None


class StagedPair(TypedDict):
    """One pair staged by `log_attendance_batch`."""
    staged_change_id: int
    learner_id: int | None


class BatchStageResult(TypedDict):
    """Result of staging a whole day's attendance pairs.

    `skipped` carries every key from the caller's own pair dict (arbitrary —
    see the tool's `parameters` schema) plus `reason`, so `dict[str, Any]`
    rather than a fixed shape.
    """
    staged: list[StagedPair]
    skipped: list[dict[str, Any]]


class AutoMatchStageResult(TypedDict):
    """Result of staging the automatic matcher's plan as one change."""
    staged_change_id: int | None
    summary: str | None
    moves: list[AutoMatchProposal]
    # Moves left out for scoring under `min_score`.
    skipped: list[AutoMatchProposal]
    unmatched: list[str]


def staged_tool(name: str, description: str, label: str, properties: dict[str, dict[str, Any]], required: list[str]) -> Callable[..., StagedChangePayload]:
    """Register a write tool that stages exactly one `WriteOp` of the same name.

    Arguments may come by keyword (the model) or by position in `properties`
    order (tests and callers). Integer-typed arguments are coerced with
    `int()`, and arguments left as None are left out of the change, so an
    update keeps the row's current value. Everything else — types, ranges,
    ownership — is the `WriteOp`'s `validate`, called by `staging.stage`.

    Args:
        name (str): Tool name, and the `WriteOp` it stages.
        description (str): Shown to the model; `_STAGED` is appended.
        label (str): Step chip shown to the teacher.
        properties (dict[str, dict[str, Any]]): JSON Schema properties, in positional order.
        required (list[str]): Properties the call must give.

    Returns:
        Callable[..., StagedChangePayload]: The registered tool function.
    """
    order = list(properties)

    def tool(ctx: ToolContext, *args: Any, **kwargs: Any) -> StagedChangePayload:
        if len(args) > len(order):
            raise TypeError(f"{name} takes at most {len(order)} arguments.")
        given = dict(zip(order, args))
        for key, value in kwargs.items():
            if key not in properties or key in given:
                raise TypeError(f"{name} got an unexpected or repeated argument {key!r}.")
            given[key] = value
        missing = [key for key in required if given.get(key) is None]
        if missing:
            raise TypeError(f"{name} is missing {', '.join(missing)}.")
        staged_args = {
            key: int(value) if properties[key].get("type") == "integer" else value
            for key, value in given.items() if value is not None
        }
        change = staging.stage(ctx, name, staged_args)
        return {"staged_change_id": change.id, "summary": change.summary}

    tool.__name__ = tool.__qualname__ = name
    ai_tool(
        name=name, description=description + _STAGED, label=label, writes=True,
        parameters={"type": "object", "properties": properties, "required": required},
    )(tool)
    return tool


# ── one change per call ──────────────────────────────────────────────────────

assign_worksheet = staged_tool(
    "assign_worksheet",
    "Propose giving one worksheet to one learner.",
    "Proposing a worksheet for learner {learner_id}",
    {"learner_id": {"type": "integer"}, "worksheet_id": {"type": "integer"}},
    required=["learner_id", "worksheet_id"],
)

update_attendance = staged_tool(
    "update_attendance",
    "Propose a correction to one attendance record — a learner's own or a "
    "volunteer's own, whichever id is given. Marking a session absent "
    "always zeroes its hours; a session that took place must carry more "
    "than zero. Always give the session date (the record's current date if "
    "it isn't changing); other omitted fields keep their current value.",
    "Proposing an attendance fix",
    {
        "attendance_id": {"type": "integer"},
        "date": {"type": "string", "description": "'YYYY-MM-DD', the session's date."},
        "is_present": {"type": "boolean"},
        "duration": {"type": "number", "description": "Hours; ignored when absent."},
        "notes": {"type": "string"},
    },
    required=["attendance_id", "date"],
)

set_volunteer_capacity = staged_tool(
    "set_volunteer_capacity",
    "Propose how many learners one volunteer may hold at once (1-5). "
    "Cannot go below the number they already have.",
    "Proposing a limit for volunteer {volunteer_id}",
    {"volunteer_id": {"type": "integer"}, "capacity": {"type": "integer"}},
    required=["volunteer_id", "capacity"],
)

set_default_capacity = staged_tool(
    "set_default_capacity",
    "Propose the learner limit that newly registering volunteers start on "
    "(1-5). Never rewrites a volunteer already on the roster.",
    "Proposing a new default limit",
    {"capacity": {"type": "integer"}},
    required=["capacity"],
)

match_pair = staged_tool(
    "match_pair",
    "Propose matching one learner with one volunteer. The learner's current "
    "volunteer, if any, is released.",
    "Proposing a match for learner {learner_id}",
    {"learner_id": {"type": "integer"}, "volunteer_id": {"type": "integer"}},
    required=["learner_id", "volunteer_id"],
)

unmatch_pair = staged_tool(
    "unmatch_pair",
    "Propose dissolving one learner's current match.",
    "Proposing an unmatch for learner {learner_id}",
    {"learner_id": {"type": "integer"}},
    required=["learner_id"],
)


# ── many changes per call ────────────────────────────────────────────────────

@ai_tool(
    name="log_attendance_batch",
    description=(
        "Propose logging attendance for a set of pairs on one day — one "
        "reviewable change per pair, so the teacher can apply some and skip "
        "others. Each pair creates a learner session and, when it has a "
        "volunteer, a mirrored volunteer session (same mark and hours unless "
        "the pair gives its own volunteer_is_present / volunteer_duration / "
        "volunteer_notes). A volunteer keeps one session record per day "
        "however many learners they hold. Re-submitting a pair already logged "
        "that day corrects it rather than duplicating it." + _STAGED
    ),
    label="Proposing attendance for {date}",
    writes=True,
    parameters={
        "type": "object",
        "properties": {
            "date": {"type": "string", "description": "'YYYY-MM-DD'."},
            "default_duration": {
                "type": "number",
                "description": "Fallback hours for a pair with no duration of its own.",
            },
            "pairs": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "learner_id": {"type": "integer"},
                        "volunteer_id": {"type": "integer"},
                        "is_present": {"type": "boolean"},
                        "duration": {"type": "number"},
                        "notes": {"type": "string"},
                        "volunteer_is_present": {"type": "boolean"},
                        "volunteer_duration": {"type": "number"},
                        "volunteer_notes": {"type": "string"},
                    },
                    "required": ["learner_id"],
                },
            },
        },
        "required": ["date", "pairs"],
    },
)
def log_attendance_batch(ctx: ToolContext, date: str, pairs: list[dict[str, Any]], default_duration: float | None = None) -> BatchStageResult:
    """Stage one attendance change per pair for a single day.

    Args:
        ctx (ToolContext): Tool call context.
        date (str): Session date ('YYYY-MM-DD').
        pairs (list[dict[str, Any]]): One dict per pair, see the tool's `parameters` schema.
        default_duration (float | None): Fallback hours for a pair with none of its own.

    Returns:
        BatchStageResult: `{"staged": [...], "skipped": [...]}`.
    """
    staged: list[StagedPair] = []
    skipped: list[dict[str, Any]] = []
    for pair in pairs:
        args = dict(pair)
        args["date"] = date
        if default_duration is not None:
            args["default_duration"] = default_duration
        try:
            change = staging.stage(ctx, "log_attendance_pair", args)
        except (ValueError, LookupError, PermissionError) as exc:
            # One bad pair (unknown learner, no duration anywhere) must not
            # cost the rest of the roster their staged changes.
            skipped.append({**pair, "reason": str(exc)})
            continue
        staged.append({"staged_change_id": change.id, "learner_id": pair.get("learner_id")})
    return {"staged": staged, "skipped": skipped}


@ai_tool(
    name="stage_auto_match",
    description=(
        "Run the automatic matcher — the same one as the Auto-Match button — "
        "and propose its whole plan as ONE reviewable change: it places "
        "unmatched learners and may move matched learners between volunteers, "
        "so the moves only make sense applied together. Use preview_auto_match "
        "first if the teacher only wants to see the plan." + _STAGED
    ),
    label="Proposing automatic matches",
    writes=True,
    parameters={
        "type": "object",
        "properties": {
            "min_score": {
                "type": "integer",
                "description": "Leave out moves onto a volunteer scoring below this. Omit for all.",
            }
        },
    },
)
def stage_auto_match(ctx: ToolContext, min_score: int | None = None) -> AutoMatchStageResult:
    """Run the Auto-Match button's planner and stage its moves as one change.

    Args:
        ctx (ToolContext): Tool call context.
        min_score (int | None): Leave out moves onto a volunteer scoring below this; omit for all.

    Returns:
        AutoMatchStageResult: `{"staged_change_id", "summary", "moves", "skipped", "unmatched"}`;
            `staged_change_id` is None when there was nothing to stage.
    """
    preview = preview_auto_match(ctx)
    try:
        floor = int(min_score) if min_score is not None else None
    except (TypeError, ValueError):
        floor = None

    moves: list[AutoMatchProposal] = []
    skipped: list[AutoMatchProposal] = []
    for proposal in preview["proposals"]:
        below = floor is not None and proposal["score"] is not None and proposal["score"] < floor
        (skipped if below else moves).append(proposal)

    if not moves:
        return {"staged_change_id": None, "summary": preview.get("note"), "moves": [],
                "skipped": skipped, "unmatched": preview["unmatched"]}

    change = staging.stage(ctx, "stage_auto_match", {"moves": [
        {"learner_id": m["learner_id"], "volunteer_id": m["volunteer_id"]} for m in moves
    ]})
    return {"staged_change_id": change.id, "summary": change.summary, "moves": moves,
            "skipped": skipped, "unmatched": preview["unmatched"]}

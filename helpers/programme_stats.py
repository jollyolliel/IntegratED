"""The programme's public numbers, for the whole programme or one school: the one place the landing,
About, Donations and school pages count them."""

from __future__ import annotations

from typing import TypedDict

from extensions import db
from helpers.cache import cached

__all__ = ["PROGRAMME_STATS_TTL", "ProgrammeStats", "programme_stats"]

#: Seconds a process reuses the numbers before counting again. They are headline
#: totals on public pages, so a few minutes behind is invisible, and each count
#: saved is a round trip to the database for every visitor.
PROGRAMME_STATS_TTL = 300


class ProgrammeStats(TypedDict):
    """Counts for the public pages; `hours` is rounded to one decimal and `raised` is in whole units."""

    learners: int
    volunteers: int
    pairs: int
    hours: float
    schools: int
    raised: float


def programme_stats(school_id: int | None = None) -> ProgrammeStats:
    """Learners, volunteers, matched pairs, session hours, partner schools and money raised.

    Cached per process for `PROGRAMME_STATS_TTL` seconds (helpers/cache.py), so a
    new learner or donation can take that long to show.

    Args:
        school_id (int | None): Count only this school's; the whole programme when None.

    Returns:
        ProgrammeStats: The counts (`schools` is 1 for a single school).
    """
    return cached(("programme_stats", school_id), PROGRAMME_STATS_TTL, lambda: _count_programme(school_id))


def _count_programme(school_id: int | None) -> ProgrammeStats:
    """Every number in one statement — each count is a scalar subquery, so one round trip."""
    from models import Attendance, Donation, Learner, School, Volunteer

    def in_school(model):
        return [model.school_id == school_id] if school_id is not None else []

    def count(model, *where):
        return db.select(db.func.count()).select_from(model).where(*in_school(model), *where).scalar_subquery()

    hours = Attendance.programme_hours_select().where(*in_school(Learner)).scalar_subquery()
    raised = (
        db.select(db.func.coalesce(db.func.sum(Donation.amount), 0)).where(*in_school(Donation)).scalar_subquery()
    )
    schools = db.literal(1) if school_id is not None else count(School)

    row = db.session.execute(
        db.select(
            count(Learner),
            count(Volunteer),
            count(Learner, Learner.volunteer_id.isnot(None)),
            hours,
            schools,
            raised,
        )
    ).one()
    learners, volunteers, pairs, hours_total, school_count, raised_cents = row
    return ProgrammeStats(
        learners=learners or 0,
        volunteers=volunteers or 0,
        pairs=pairs or 0,
        hours=round(float(hours_total or 0), 1),
        schools=school_count or 0,
        raised=(raised_cents or 0) / 100,
    )

"""The minigame pages, and how each lesson type is launched and badged.

`GAME_LAUNCH` is the one place a game's page lives: its URL, start event,
start button and lesson-list badge. Scoring and dealing live in
`helpers.learning.GAMES`; a game needs an entry in both.
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any, NamedTuple

from flask import abort, redirect, url_for

from extensions import db
from helpers.analytics import capture_event
from helpers.audio_cache import clip_url
from helpers.current_user import current_learner as current_user
from helpers.learning import GARDEN_PLOTS
from helpers.render import render_template
from models import Lesson
from routes.learner import learner_bp


class GameLaunch(NamedTuple):
    #: URL segment: the page is /learn/<path>/<lesson_id>, endpoint `learner_<game_type>`.
    path: str
    started_event: str
    title_key: str
    start_key: str
    #: Font Awesome icon on the lesson list's badge.
    badge_icon: str
    #: SVG path drawn on the overview's start button.
    start_icon: str
    #: Extra template context the game's page needs.
    context: Mapping[str, Any] = MappingProxyType({})


GAME_LAUNCH: dict[str, GameLaunch] = {
    "rocket": GameLaunch(
        "rocket", "rocket_game_started", "learner.rocket.title", "learner.rocket.start_button",
        "fa-rocket", "M13 10V3L4 14h7v7l9-11h-7z",
    ),
    "word_storm": GameLaunch(
        "word-storm", "word_storm_started", "learner.word_storm.title", "learner.word_storm.start_button",
        "fa-bolt",
        "M3 15a4 4 0 004 4h9a5 5 0 10-.1-9.999 5.002 5.002 0 10-9.78 2.096A4.001 4.001 0 003 15z",
    ),
    "match_up": GameLaunch(
        "match-up", "match_up_started", "learner.match_up.title", "learner.match_up.start_button",
        "fa-link", "M8 9l4-4 4 4m0 6l-4 4-4-4",
        context={"clip_url": clip_url},
    ),
    "garden_grow": GameLaunch(
        "garden-grow", "garden_grow_started", "learner.garden_grow.title", "learner.garden_grow.start_button",
        "fa-seedling",
        "M3.055 11H5a2 2 0 012 2v1a2 2 0 002 2 2 2 0 012 2v2.945M8 3.935V5.5A2.5 2.5 0 0010.5 8h.5a2 2 0 012 2"
        " 2 2 0 104 0 2 2 0 012-2h1.064M21 12a9 9 0 11-18 0 9 9 0 0118 0z",
        context={"garden_plots": GARDEN_PLOTS},
    ),
    "potion_workshop": GameLaunch(
        "potion-workshop", "potion_workshop_started", "learner.potion_workshop.title",
        "learner.potion_workshop.start_button", "fa-flask",
        "M19.428 15.428a2 2 0 00-1.022-.547l-2.387-.477a6 6 0 00-3.86.517l-.318.158a6 6 0 01-3.86.517L6.05"
        " 15.21a2 2 0 00-1.806.547M8 4h8l-1 1v5.172a2 2 0 00.586 1.414l5 5c1.26 1.26.367 3.414-1.415"
        " 3.414H4.828c-1.782 0-2.674-2.154-1.414-3.414l5-5A2 2 0 009 10.172V5L8 4z",
        context={"clip_url": clip_url},
    ),
}

# The plain quiz, for a lesson with no game.
_QUIZ_BADGE = {"key": "quiz", "icon": "fa-list-check", "title_key": "learner.quiz.title"}


def lesson_badge(game_type: str | None) -> dict[str, str]:
    """The lesson list's badge for a lesson type: CSS key, icon and title.

    Args:
        game_type (str | None): `Lesson.game_type`; None (or an unknown game) is the quiz.

    Returns:
        dict[str, str]: `{"key", "icon", "title_key"}`.
    """
    launch = GAME_LAUNCH.get(game_type or "")
    if launch is None:
        return _QUIZ_BADGE
    return {"key": game_type or "", "icon": launch.badge_icon, "title_key": launch.title_key}


def lesson_start(lesson: Lesson) -> dict[str, str]:
    """The overview's start button for a lesson: where it goes, its label and icon.

    Args:
        lesson (Lesson): The lesson being started.

    Returns:
        dict[str, str]: `{"url", "label_key", "icon"}`.
    """
    launch = GAME_LAUNCH.get(lesson.game_type or "")
    if launch is None:
        return {
            "url": url_for("learner.learner_questions", lesson_id=lesson.id),
            "label_key": "learner.overview.start_quiz", "icon": "M9 5l7 7-7 7",
        }
    return {
        "url": url_for(f"learner.learner_{lesson.game_type}", lesson_id=lesson.id),
        "label_key": launch.start_key, "icon": launch.start_icon,
    }


def _game_page(game_type: str, launch: GameLaunch):
    """The page view for one game; a lesson of any other type falls back to the quiz."""

    def view(lesson_id: int):
        lesson = db.session.get(Lesson, lesson_id)
        if not lesson:
            abort(404)
        if lesson.game_type != game_type:
            return redirect(url_for("learner.learner_questions", lesson_id=lesson_id))
        capture_event(
            str(current_user.id), launch.started_event,
            properties={"lesson_id": lesson_id, "lesson_name": lesson.title},
        )
        return render_template(
            f"pages/learner/learning/{game_type}.jx",
            lesson=lesson,
            already_completed=lesson_id in (current_user.completed_lesson_ids or []),
            **launch.context,
        )

    return view


for _game_type, _launch in GAME_LAUNCH.items():
    learner_bp.add_url_rule(
        f"/learn/{_launch.path}/<int:lesson_id>",
        endpoint=f"learner_{_game_type}",
        view_func=_game_page(_game_type, _launch),
    )

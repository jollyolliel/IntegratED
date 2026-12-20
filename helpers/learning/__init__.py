"""Learning path — placement staircase, game completion, progress snapshots,
answer validation.

Layout:
  _placement.py   the adaptive placement-test staircase, one per placement scale
  _placement_test.py  the whole placement test around it: start, grade, next, finish, defer
                  (CONFIRM, FLOOR_MISSES, apply_map_answer)
  _answer_log.py  the per-lesson answer log: one row per learner and lesson, one
                  entry per try at a unit (a question, or a Match Up pair)
  _completion.py  lock_learner and record_lesson_completion: XP, progress, next lesson
  _games.py       GAMES — the quiz and the 5 games as one table — deal (what a run
                  serves and scores), check_match_pair, and complete_lesson
  _run.py         lesson_run (what a run serves, where it resumes) and hint
  _snapshot.py    pair/progress snapshots, recommended course + start, worksheets
  _course_placement.py  placement bands: the course and starting topic a level points at
  _validators.py  grade — a validator per quiz content type, dispatched on it
  _skills_check.py  the skills check's pure routing: queue, run conditions, blocks, sets, budgets
  _skills_check_test.py  the check around the database: session, grading, writing the profile
  _placement_engine.py  which placement engine a learner takes (SKILLS_CHECK_MODE, audio guard)
  _skills.py      the skill registry: strands, skills, letter and sight-word sets, intake lists
  _skill_profile.py  the skills profile: validation, legacy projection, coarse profile, confidence, merge
  _skill_profile_view.py  the profile as the staff card shows it
  _skill_path.py     the profile read against the path: strand starts, gap queue, next steps
  _skill_sample.py  a complete sample profile for the dev login and previews

The placement-test staircase algorithm is documented on `apply_map_answer`.
Matching algorithm (Hungarian, capacity): `docs/features/matching.md`.
"""

from helpers.learning import _answer_log as answer_log  # noqa: F401
from helpers.learning._completion import (  # noqa: F401
    CompletionPayload,
    lock_learner,
    record_lesson_completion,
)
from helpers.learning._games import (  # noqa: F401
    GAMES,
    GARDEN_PLOTS,
    IncompleteLesson,
    Unit,
    check_match_pair,
    complete_lesson,
    deal,
    dealt_questions,
    lesson_type,
    result_type,
)
from helpers.learning._placement import (  # noqa: F401
    CONFIRM,
    FLOOR_MISSES,
    apply_map_answer,
    get_subject_id,
    new_scale_state,
    next_placement_question_for_subject,
    placement_estimate,
    subject_max_level,
)
from helpers.learning._run import (  # noqa: F401
    HINT_AFTER_WRONG,
    HINT_TYPES,
    LessonRun,
    hint,
    lesson_run,
)
from helpers.learning._skill_path import (  # noqa: F401
    get_gap_queue,
    get_recommended_starts,
    read_path,
)
from helpers.learning._skill_profile import effective_profile  # noqa: F401
from helpers.learning._skill_profile_view import profile_source, skill_profile_card  # noqa: F401
from helpers.learning._snapshot import (  # noqa: F401
    build_teacher_pair_summaries,
    get_current_topic_progress,
    get_first_step,
    get_learner_progress_position,
    get_pair_learning_snapshot,
    get_recommended_start,
    get_recommended_worksheets,
    get_teacher_pair_or_404,
    learner_journey,
)
from helpers.learning._validators import (  # noqa: F401
    Grade,
    grade,
    validate_drag_drop,
    validate_fill_blank,
    validate_multiple_choice,
    validate_open_answer,
    validate_word_selection,
)

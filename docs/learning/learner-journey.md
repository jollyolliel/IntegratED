# The learner journey

From sign-up to levelling up, and the state that carries a learner through
it.

```
register (invite code) → survey → placement test (or defer) → dashboard → learning path → lesson → completion → XP / level / avatar items
```

The placement test's last answer hands over to its result through
`<JourneyLoader>`, which lasts at least 3s on purpose so the result has a
moment to land — don't trim it as a performance fix.

## Gates

Every learner page past onboarding — dashboard, learning path, games,
worksheets — waits on `Learner.onboarding_step`: the learner blueprint's
`before_request` sends an unfinished learner to the survey, then to
`/map-intro`, and the learner `/api` blueprint refuses them with 403. Two flags,
two meanings for the placement test (ADR 0004):

- `completed_map_test` is the **gate**: true once the learner has finished
  *or deferred* the test.
- `map_test_deferred` is the **record**: true when they chose "I'll do this
  later".

"Assessed" means `completed_map_test and not map_test_deferred`. Anything
that means "this learner was really placed" — the dashboard's reminder
banner, the volunteer's view of their learner, whether the placement routes
stay reachable — checks both. Checking the gate alone treats a skip as a
result.

## Placement test

One adaptive staircase per **placement scale**, the subjects that have
placement questions (`apply_map_answer` in `helpers/learning/_placement.py`
documents the algorithm). Each scale starts at level 2. It climbs after 2
correct answers in a row and steps down after a wrong one. At level 1 it needs
2 misses in a row before the floor counts. A scale **settles** once its level
is bracketed, or it hits the floor or ceiling, *and* it has had its share of
`MIN_QUESTIONS`. Until then it keeps probing around its estimate, so answers
can still move the level up or down. Every learner answers 10 to 20 questions
(`MIN_QUESTIONS`, `MAX_QUESTIONS` in `helpers/learning/_placement_test.py`). The test is
shorter only when the questions run out: a dry level borrows from the level
next to it, then the scale settles early. State lives server-side in a
`LearningSession`, so a reload resumes. The learner never sees right or wrong.
There are no wrong answers in a placement test.

On completion the result is just `Learner.subject_levels` (`{scale: level}`)
plus the two flags; the session is deleted and no detail is kept (ADR 0002).
Deferring sets `subject_levels` to `{}` — empty means *not assessed*.

## Skills profile

`Learner.skill_profile` holds a status per skill (`helpers/learning/_skills.py`
is the registry), with confidence and item-level detail. `None` means no
profile. `effective_profile(learner)` is how everything reads it: the stored
profile if there is one, otherwise, for a learner placed by the old test, a
coarse low-confidence profile computed on the spot from their `English` level
(`coarse_profile_from_level`, never writing anything back). Staff see it as
the skills profile card on the teacher's learner page and the volunteer's
partner page. ADR 0018.

### Staying current: lesson evidence and the light re-check

A profile is a photograph, so two things keep it current (schema v2).

- **Lesson evidence.** A lesson question tagged with `skill` (and `target`)
  feeds its first-try result into the stored profile when the lesson is
  finished (`_lesson_evidence.py`, called from `complete_lesson`). Evidence must
  come from different days: a letter is `likely` after one right answer and
  `known` after right answers on two days, and drops after two later misses.
  Learners with no stored profile are left alone.
- **Light re-check** (`_skills_recheck.py`). Up to eight auto-graded items, two
  each for up to four skills (the emerging ones, plus one secure), never helper
  items, preferring items not yet seen. It is owed after 14 days away, six
  weeks after the last check, or when a teacher or volunteer presses
  Re-check. A learner owing one is sent to `/learner/map` (page title "Quick
  check") before a topic's lessons; "later" waits until tomorrow. A skill moves
  at most one level: up when every answer is right, down when two or more are
  all wrong. The result stamps `administration.rechecked_at`, which the
  staff card shows as the check date. A full re-check is not built.

### The two placement engines

`placement_engine_for(learner)` (`helpers/learning/_placement_engine.py`) picks
the test. `SKILLS_CHECK_MODE` is the switch: `off` is a kill switch that serves
the classic test to everyone; `opt_in` serves the skills check only to learners
a teacher switched (`Learner.placement_engine`, the toggle on the teacher's
learner page, allowed only before the learner has taken the test or while it is
deferred); `on` makes it the default. In production a skills check that is
wanted but has under 90% of its audio in the bucket falls back to the classic
test (`skills_check_audio_unready`).

The skills check is `POST /api/skills-check/step` (`routes/api/skills_check.py`),
a state machine kept server-side in a `LearningSession(session_type="skills_check")`
(`helpers/learning/_skills_check.py` routes, `_skills_check_test.py` stores).
Intake (helper present, scripts read, name writing, schooling,
English, keyboard) builds Part 1's queue, then skills run in a fixed order with
run conditions, so failing the reading ladder never removes the oral or
numbers skills. Blocks stop as soon as the outcome is decided; letter and
sight-word sets continue while accuracy holds; helper-marked skills settle
`not_assessed` when no helper is there. Part 1 is capped at 45 scored items and
Part 2 at 30; what is left settles `not_reached`. A reload re-serves the same
pending item, a double submit is ignored, and a session untouched for 21 days
restarts only its in-progress skill.

Finishing Part 1 writes the partial profile (Part 2 skills `part_not_taken`),
projects `subject_levels["English"]` with `project_level`, and opens the gate;
the session stays so Part 2 can follow. Finishing Part 2 merges into the
profile and deletes the session (ADR 0002). "Later" defers as in ADR 0004 and
keeps both the session and an earlier placement. `/learner/map` serves `pages/learner/skills_check.jx` when
`placement_engine_for` says so: sound check, intake, demo, practice, then the
scored items. Part 1 and Part 2 each have an active-time budget (12 and 8
minutes, `TIME_BUDGETS`; a gap over `IDLE_CAP_SECONDS` counts as one minute, so
a break is free), after which what is left settles `not_reached`. Between the
parts the learner sees a part-done screen and can stop ("Later" goes to the
dashboard, where a Numbers check card waits; the gate is already open). A pause
keeps the session. Each practice item is preceded once per look by a demo
(`kind: "demo"`), and every learner-facing line is speech or a picture. If a
clip fails the helper sees the prompt text in a strip; a solo learner skips the
item. Not built yet: the optional spoken-letters grid.

## Where to start, where they are

- `get_recommended_start(learner)` turns an assessed level into a starting
  **course and topic** (ADR 0016). The course is the one whose placement band
  holds the level, clamped to the lowest or highest band. When nothing is
  banded on the scale, the scale itself is the course, if it is a course. The
  topic is the first one at the highest `Topic.level` at or below the level.
  It's computed live from current content and shown as a suggestion until the
  first lesson is finished: on the placement result, the dashboard, the
  course list and the topic list. Every course and topic stays open
  regardless.
- **With a stored skills profile** the start is read from the profile instead
  (`helpers/learning/_skill_path.py`, ADR 0018). Topics carry `skills`,
  `targets` and `strand` tags. For each strand, in path order (course band,
  topic level, id), the start is the first tagged topic the profile does not
  show as known: a topic is known when every target it lists is `known` or
  `likely` and every skill it lists without targets is `secure`; a skill that
  was not assessed counts as not secure, so the start errs low.
  `get_recommended_starts` returns one start per strand that has one, with
  the earlier known topics as `skip_topic_ids`; `get_recommended_start` keeps
  its shape and returns the code strand's start, else oral, else numbers.
  When no topic is tagged, or the learner has no stored profile (the coarse
  profile from an old level never places anyone), it answers from the level
  as above. The dashboard's "Your map" row links to up to three strand
  starts; the topic list marks the skipped topics "You know these", a badge
  only: they are never added to `completed_lesson_ids` and earn no XP.
  `get_gap_queue` lists the letters and sight words still to learn (not yet,
  then untested, then likely, in set order) with the topic that teaches each,
  or none, shown on the profile card as "No lesson yet". `next_steps` turns
  the three into up to three lines for the helper.
- `get_learner_progress_position(learner)` answers "what should they do
  next": in their current course (last finished topic's, else the
  recommended one), the lowest-level topic with unfinished lessons and its
  first unfinished lesson.
- `get_pair_learning_snapshot(learner)` answers "what have they done" for
  staff dashboards.

`Topic.level` drives both ranking and recommendation. In a course on a
placement scale it is a scale level inside the course's band; in any other
course it is the course's own rank, aligned with its placement questions'
`MapQuestion.level`. The authoring rules are in [content.md](content.md).

## Completion and progress

Every activity finishes through `complete_lesson`, which locks the learner
row (`lock_learner`) before scoring, then `record_lesson_completion` in
`helpers/learning/_completion.py`, which on the **first** completion only appends the lesson to `completed_lesson_ids` and
awards XP. A topic becomes complete when all its lessons are. Replays are
always allowed and earn nothing. `completed_lesson_ids` is the single source
of truth for "done"; `LearningSession` rows hold in-progress state and the
last result.

`completed_lesson_ids` has no timestamps — "lessons finished this week" is
not derivable; `LearningSession.updated_at` is the only activity timestamp.

## XP, levels, avatar

All in `helpers/gamification/`:

- XP per completion is computed by the activity (base + game bonuses, see
  [lesson-activities.md](lesson-activities.md)), doubled once by a waiting
  golden potion boost, and passed through `apply_xp`, which applies the
  multiplier of the learner's current level.
- Level = `min(7, xp // XP_PER_LEVEL + 1)`, names in `LEVEL_NAMES`. Use
  `compute_level` / `level_name`, or `level_progress(xp)` for the dashboard's
  level bar, rather than recomputing in a template.
- The avatar is the **Face System**: a full-body character whose layers
  (`FACE_LAYER_ORDER`) stack in one 200×300 box from `static/svg/avatar/`,
  plus an outfit colour that tints the clothes (ADR 0017). Species, outfit and
  colour are `FACE_REQUIRED_SLOTS` and can't be taken off. Items unlock by level
  (`FACE_UNLOCK_LEVEL`, enforced server-side when equipping). New item =
  an SVG in `static/svg/avatar/` (200×300 viewBox, drawing in `<g id="art">`) plus a catalogue row in `_face.py`.
  `resolve_face` is how every reader sees what a learner wears; a level-up lists
  the items it unlocks in the level-up modal.

## Worksheets

Teachers assign printable worksheets to a learner; the learner sees them on
the dashboard and marks them done. The flow is in
[../features/worksheets.md](../features/worksheets.md).

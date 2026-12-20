# Placement measures skills separately; courses stay banded

ADR 0016 put every course on one placement scale and measured it with one staircase, on the view that pre-literacy, phonics, everyday English and grammar are stretches of one ability. For our learners they are not: a teenager can speak English and not read, read Arabic script and know no English, or handle money and multi-digit numbers while knowing no letter sounds. One number misplaces all three, and hides strengths the path doesn't cover.

The decision is that placement produces a **skills profile**: a status (not yet, emerging, secure, not assessed) with confidence per skill, plus item-level detail for letters, sight words and survival vocabulary. Skills are defined in code (`helpers/learning/_skills.py`), not in content. Courses keep their bands on the "English" scale. The profile is **projected** to one scale level by fixed, monotone rules, written to `subject_levels` so every existing reader works, and used for course banding. Starting points per strand come from the profile itself.

Consistent with ADR 0002, the in-progress session and per-answer history are deleted at the end. The profile is an outcome and is kept on the learner. Learners placed before this change get a coarse, low-confidence profile computed on read from their old level. Nothing is backfilled.

Rejected: one staircase per strand as extra placement scales (no item-level detail, no skip logic between strands, and bands on four scales); full IRT adaptive testing (needs a calibrated pool and response data we don't have).

Status: accepted.

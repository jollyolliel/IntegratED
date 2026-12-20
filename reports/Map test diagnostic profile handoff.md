# Map test → diagnostic skills profile: implementation handoff

**Status:** design handoff, ready for milestone 1. No code, data or config has been changed.
**Date:** 2026-12-20. Repo state read: `301bccc` (HEAD). Production content read from `gs://integrated-worksheets/content/questions.json` (read-only).
**Audience:** a developer agent (or person) implementing this, and the programme team for the decisions in §12.

The user's requirement: *"For the map test, like a real one, not just give one score. Some kids might be good at some things and bad at others, that aren't necessarily in our levels."* This document turns the placement test from a single-number staircase into a short, tutor-supported **diagnostic** that produces a **skills profile**: a status per skill, with confidence and item-level detail (which letters, which sight words, which survival-word domains, which kinds of number). The profile drives where each learner starts on each strand of the path and which gaps get targeted.

## How to read this document

Every claim carries a tag:

| Tag | Meaning |
|---|---|
| **[C]** | A fact about the current code or data, with `file:line`. Checked in this session. |
| **[E]** | Research evidence, with source, from the research notes in `research_notes/Refugee literacy curriculum review/` or the report `reports/Refugee literacy curriculum review.md`. |
| **[E\*]** | Research evidence seen **only through search-result snippets or extracts** (the primary host was blocked). Verify before hard-coding a number from it. |
| **[B]** | General background knowledge from the author, **not** verified against a source in this session. |
| **[I]** | Inference or design choice by the author. Defensible, not validated for this population. |

Section map: §1 summary and what changes · §2 the current system · §3 skill model · §4 profile output and JSON schema · §5 test design (intake, routing, skip logic, length, guessing, tutor items, accessibility) · §6 item bank · §7 using the profile · §8 implementation architecture · §9 milestones with acceptance criteria (start here to build) · §10 analytics, translations, tests, docs lists · §11 rollout and data deletion · §12 open decisions and risks · Appendix A sample items for every skill · Appendix B mapping of all 108 current placement items.

---

## 1. Summary

**What changes for the learner.** The test is still "the map: finding your starting point", taken with their helper beside them. It no longer starts with "Which letter does sun start with?". A 60-second sound check and a tutor-led intake (home language, which scripts they read, schooling, how much English they speak) come first. Then come two short parts: **Part 1 "Words and letters"** (about 10 minutes) and **Part 2 "Numbers"** (about 5–6 minutes). The parts can be done on different days, and a reload resumes the same item. Every instruction is spoken and demonstrated. Every option is a photo, a big glyph, or a dot pattern, with 4 options per item (8-item 2-option blocks where a 2-way choice is the natural task). An "I don't know" button is always there. There are no timers and no scores. The end screen shows starting places and strengths ("You know lots of numbers!"), never a list of failures.

**What changes for staff.** Teachers and volunteers see a **skills profile card**: one row per strand (Oral English, Print and letters, Reading code, Numbers), a status pill per skill (not yet / emerging / secure / not checked) with a confidence marker, a 26-letter grid, a sight-word list, a survival-word domain map, intake facts, "strengths outside the path", and 2–3 recommended next steps with links to topics.

**What stays compatible.** The diagnostic still writes `Learner.subject_levels = {"English": L}` through a defined **projection** (§4.5), so every existing reader keeps working: dashboard, volunteer and teacher views, `get_recommended_start`, the AI assistant's tools, and prune. Learners placed by the old test get a **coarse profile computed on read** from their old level (§4.6). No data backfill migration is needed.

**Ordered milestones** (detail in §9):

| # | Milestone | Ships alone? | Learner-visible? |
|---|---|---|---|
| M0 | Ops: fix production audio and verify it in a browser (prerequisite) | yes | indirectly |
| **M1** | **Skill registry, profile schema, storage column, legacy projection and coarse profile, staff profile card (read-only)** | yes | no (staff only) |
| M2 | Item bank: `skills_check_items` table, importer entry "Skills Check", option objects with photos and glyphs, `tutor_check` and `word_build` types, dev sample | yes | no |
| M3 | Diagnostic engine: pure routing rules, session orchestration, API, engine switch (`SKILLS_CHECK_MODE`, per-learner opt-in) | yes (flag off) | no |
| M4 | Learner diagnostic page: sound check, intake, demo and practice, tutor turn, pause and resume, end screen | yes (opt-in) | yes |
| M5 | Profile → path: topic skill tags, per-strand starts, letter and sight-word gap queue, next-steps card | yes | yes |
| M6 | Re-check: light re-check after absence or every 6 weeks, teacher-requested re-check, profile updates from lesson evidence | yes | yes |
| M7 | Default on, retire the legacy staircase, ADR updates | yes | yes |

---

## 2. The current system (what we are replacing)

### 2.1 Engine

- One staircase per placement scale. In production there is one scale, "English", levels 1–10 [C: `helpers/learning/_placement.py:150-222`; prod file has 108 "Map Test" items, all `subject_name: "English"`].
- Start at level 2 (`START_LEVEL = 2`), 10–20 questions (`MIN_QUESTIONS = 10`, `MAX_QUESTIONS = 20`) [C: `helpers/learning/_placement_test.py:34-36`]. Climb after 2 correct in a row (`CONFIRM = 2`). Step down after any miss. Floor after 2 misses in a row at level 1 (`FLOOR_MISSES = 2`) [C: `_placement.py:10,13,170-222`].
- State is server-side in `LearningSession(session_type="placement")` JSON: `subject_state`, `asked_ids`, `history`, `count` [C: `models_learning.py:206-239`; `_placement_test.py:48-88`]. The session row is locked with `with_for_update()` against double submits [C: `_placement_test.py:65`].
- Grading is exact match, case-blind [C: `_placement_test.py:110`]. The learner never sees right or wrong [C: `docs/learning/learner-journey.md:46-47`].
- `finish` writes `learner.subject_levels = {scale: level}`, sets the two flags and deletes the session [C: `_placement_test.py:155-173`] (ADR 0002). `defer` sets `subject_levels = {}` [C: `_placement_test.py:176-188`] (ADR 0004).
- One API endpoint grades the previous answer and serves the next: `POST /api/map/question` [C: `routes/api/map_test.py:14-63`]. Gated learners may call it because it is in `PLACEMENT_ENDPOINTS` [C: `routes/api/__init__.py:32,48`].
- Analytics: `map_started`, `map_answer_submitted {question_id, subject, is_correct, level, audio_only}`, `map_completed {subject_levels, reason, question_count, recommended_*}`, `map_skipped`, `map_recommendation_clicked` [C: `routes/api/map_test.py:34,69-75,83-91,106`; `templates/pages/learner/map.jx:294-299`].

### 2.2 Content and question types

- Placement accepts only `multiple_choice` and `open_answer` (`PLACEMENT_CONTENT_TYPES`) [C: `helpers/content/_schema.py:51`]. Options are plain strings [C: `models_learning.py` `MapQuestion.options`; `templates/components/mc_options.jx:5-9` takes `string[]`].
- All 103 multiple-choice placement items have **3 options**, so guessing scores 33% [C: prod `questions.json`, verified this session].
- Pool sizes per level: 16, 12, 11, 11, 11, 10, 10, 9, 9, 9. Level 1 is 12 oral nouns and colours plus 4 number items, with no letters. Level 2 is letter knowledge [C: prod file; full mapping in Appendix B].
- The page shows the written question when a listening item's audio fails (`onError → showQuestionWords`) [C: `templates/pages/learner/map.jx:123-136`]. For a pre-literate learner that is unreadable. For a reader it can give away the answer ("Select the word book.").
- Production audio: the release job logged **"Audio: ready for 0 of 1990 spoken texts."** on 2026-12-20 10:25 UTC and on every deploy checked [C: `gcloud logging read`, this session]. The browser fallback is `speechSynthesis` at `en-US` [C: `templates/components/read_aloud.jx:33`].

### 2.3 Where the result is used

| Reader | Location |
|---|---|
| Course and starting topic | `get_recommended_start` → `_first_placement` → `placed_course` / `starting_topic` [C: `helpers/learning/_snapshot.py:128-137,287-321`; `helpers/learning/_course_placement.py:59-94`] |
| Learner dashboard banner and level line | [C: `templates/pages/learner/dashboard.jx:29-51`] |
| Volunteer "my partner" | [C: `templates/pages/volunteer/my_partner.jx:66-71,105-109`] |
| Teacher learner detail ("academic levels") | [C: `templates/pages/teacher/learner_detail.jx:85-91`] |
| Teacher people roster | [C: `templates/pages/teacher/people.jx:99-101`] |
| AI assistant learner tool | `placement_levels`, `placement_deferred` [C: `helpers/ai/tools/domain.py:330-331`] |
| Prune | drops removed scales from `subject_levels` [C: `helpers/content/_prune.py:180-187`] |
| Dev login | `&map_test=0|1|deferred` [C: `routes/base/_dev_login.py:145-155`] |

### 2.4 Decisions on record that this design touches

- **ADR 0002**: the placement session is deleted on completion. Only the outcome is kept. → The profile *is* an outcome (statuses and item-level known/not-yet), so it is kept. Per-response history is still deleted (§11.3).
- **ADR 0004**: `completed_map_test` is the gate, `map_test_deferred` the record. → Unchanged. The gate opens after Part 1 or a deferral (§5.8).
- **ADR 0016**: courses are bands on one placement scale, because "these are not independent skills". → Bands stay as the path's structure. The **measurement** stops being one staircase: skills are measured separately and projected onto the scale for course banding. This needs a new ADR (0018, text in §9 M1) that partly supersedes 0016's "one staircase per scale" decision.

---

## 3. Skill model

### 3.1 Principles

1. **Measure separately what can differ separately.** Oral English, print and letter knowledge, decoding and numeracy are scored as separate strands in every reference tool for this level: EGRA and EGMA are separate instruments; BEST Plus (oral) is separate from BEST Literacy; LASLLIAM gives the written code its own scale [E: placement_and_mastery.md §2; LASLLIAM [E\*], rm.coe.int was blocked].
2. **Only test what changes what we do.** A skill is in the test only if its status changes a starting point, a gap lesson, a tutor instruction, or something a teacher needs to know (for example, literacy in another script). Arithmetic, letter names and handwriting fail this test today (§3.4) [I].
3. **Skills are decoupled from path levels.** A skill has a status, not a level. Path levels are a *projection* of the profile (§4.5) used only for course banding [I].
4. **Item-level detail where instruction is item-level.** Letter sounds, sight words and survival vocabulary are taught item by item, so the profile records which items are known [I, following TaRL/ASER practice of grouping by what is known; E: placement_and_mastery.md §1].
5. **Oral and receptive first.** For non-readers, the subtasks that tell learners apart are oral vocabulary, listening comprehension, letter-sound identification, number identification and quantity discrimination. Connected-text reading only produces zeros at this level [E: placement_and_mastery.md §1, AFLEARN; EGRA zero-score reporting].

### 3.2 Strands and skills

IDs are stable strings, used in the profile, the item bank and topic tags. Language-specific skills carry the target language prefix `en.` so a Greek strand can be added as `el.*` without schema change (§12). The registry lives in code (`helpers/learning/_skills.py`, §8.1), not in content, so prune never touches it.

**Intake facts (recorded, not scored).** Detailed in §5.2.

| Fact | Values | Why |
|---|---|---|
| `home_languages` | up to 3 codes from §5.2 | Chooses instruction audio and interpreter, explains oral English results [I] |
| `scripts_read` | ISO 15924 codes: `Arab`, `Latn`, `Cyrl`, `Ethi`, `Beng`, `Deva`, `other`, or `[]` | Learners literate in another script need script transfer, not literacy from scratch, and progress faster [E: report Part 2a, LESLLA Netherlands & Flanders; LASLLIAM non-literate / low-literate / literate-in-another-script distinction E\*] |
| `l1_name_writing` | `fluent` / `slow` / `cannot` (tutor observes the learner write their name on paper in any script) | Cheap check on self-reported literacy; also a handwriting signal for worksheets [I] |
| `schooling` | `none` / `1-2` / `3-5` / `6+` years | Sets start points (err low) [E: report Part 2a stage 0] |
| `age` | from `survey_data.age` [C: `templates/pages/learner/survey.jx:66-76`; `routes/learner/_dashboard.py:91`] | Register of content, aging-out planning; not asked again |
| `english_speaking` | tutor estimate: `none` / `words` / `sentences` / `conversation` | Prior for the oral strand start [I] |
| `keyboard` | tutor: `yes` / `a_bit` / `no` | Chooses tiles vs restricted keyboard for spelling. Replaces a "device familiarity" test [I] |

**Strand O: Oral English (no reading needed).**

| ID | Skill | Task (receptive unless marked) | Evidence |
|---|---|---|---|
| `en.oral.vocab_core` | Core receptive vocabulary: concrete, high-frequency, teen/adult register (bus, bread, water, doctor, phone, shoes, money, door, colours) | Hear a word, tap one of 4 photos | EGRA oral-vocabulary subtask; BEST Plus oral [E: notes §1–2] |
| `en.oral.vocab_extended` | Less frequent and abstract words, verbs, adjectives | Same format, harder words and same-category distractors | [I] tiering |
| `en.oral.domains` | Survival vocabulary by domain (see 3.3), reported per domain | 6-item sweep across domains, photos | Bottom rung of every framework includes oral survival language [E: report Part 2b, LASLLIAM level 1 E\*, Maryland standards]. Survival language currently starts at path level 6 [C: current_app_content.md §4] |
| `en.oral.listening_instructions` | Follow one-step spoken instructions | Hear "Point to the door" / "Turn left", tap the photo or arrow | "Follow one-step spoken directions" at Beginning Literacy [E: report Part 2b, Maryland] |
| `en.oral.listening_sentences` | Understand short sentences and everyday phrases | Hear a sentence ("It's raining"), tap the scene | BEST Plus oral items [E] |
| `en.oral.speaking` | Basic spoken production: name, age, origin, naming pictures, "again please" | **Tutor-marked** ✓/✗/? per prompt | Adult involvement is the main moderator of app effects: g = 0.48 vs ≈0 [E: report Part 1, McTigue et al.]; EGRA/ASER examiner-scored format [E] |

**Strand P: Print and letters.**

| ID | Skill | Task | Evidence |
|---|---|---|---|
| `print.concepts` | Concepts of print in Latin script: letter vs number vs picture vs other script; optional "find your own name" | 2-option "tap the letter" (8-item block) | Concepts-of-print probes [E: notes §2, Reading Rockets]; "Can distinguish numerical from alphabetical information" (LASLLIAM 1) [E: report Part 1 table, LAMI LLAT] |
| `print.letter_shapes` | Visual letter discrimination, including mirror letters (b d p q) and upper↔lower case | 4-option visual match, no sound | Path teaches it as a level-1 topic, "Letter shapes" [C: current_app_content.md §4] [I] |

**Strand R: Reading code (phonics, decoding, reading, spelling).**

| ID | Skill | Task | Item detail | Evidence |
|---|---|---|---|---|
| `en.code.letter_sounds` | Letter-sound knowledge, per letter | Hear an isolated sound /m/, tap one of 4 lowercase letters | **26-letter grid** | Letter-sound identification is the core EGRA non-reader subtask [E]; teach sounds before names [E: report Part 2b, Vinogradov; Cochrane et al.] |
| `en.code.letter_sounds_spoken` | Letter-sound production (optional) | **Tutor grid**: learner says the sound for each letter shown; tutor taps ✓/✗ | upgrades letters in the grid to `known` | EGRA letter-sound subtask is oral production scored by the examiner [E\*: SA EGRA guide] |
| `en.phon.syllables` | Syllable awareness | Hear a word, tap the dot pattern for its syllables (●, ●●, ●●●, ●●●●) | — | LESLLA learners find syllables easiest [E: report Part 1, Morand 2026] |
| `en.phon.initial_sound` | Initial-sound isolation | Hear /s/ and "Which one starts with sss?", tap one of 4 photos | — | Current path and placement already use it [C]; standard PA task [B] |
| `en.phon.rhyme` | Rhyme recognition | Hear "cat", tap the photo that rhymes | — | Gomes et al. 2026 gains from PA training [E]. Non-literate adults often do poorly on rhyme and phoneme tasks until they learn to read [B: Morais et al. 1979 and later LESLLA work; not verified this session] |
| `en.phon.blending` | Phoneme blending | Hear /c/…/a/…/t/, tap the photo | — | Letter-sound plus blending is the most effective combination [E: report Part 1, Vanden Bempt et al. 2021] |
| `en.code.decoding_cvc` | Decoding CVC words | Hear a word, tap 1 of 4 written words (minimal pairs); or see a written word, tap 1 of 4 photos | words read | ASER word level, 4 of 5 [E\*] |
| `en.code.decoding_digraphs` | sh ch th ck ng, adjacent consonants | Same | words | Path level 4 [C] |
| `en.code.decoding_long_vowels` | ai/ay ee/ea oa/ow igh, split digraph, r-controlled | Same | words | Path level 5 [C] |
| `en.code.sight_words` | The 20 path sight words, per word | Hear a word, tap 1 of 4 written look-alikes | **20-word list** | The path teaches exactly 20 [C: current_app_content.md §4] |
| `en.spelling.cvc` | Encoding: segment and spell CVC words | Hear a word, build it from letter tiles (`word_build`) | attempts recorded | Encoding outcomes in the word-reading meta-analysis [E: Verhoeven et al. 2022]; tiles rank 3 in report Part 1 |
| `en.read.sentences` | Read a simple sentence for meaning | Read a sentence, tap the matching photo | — | ASER paragraph level is reached via sentences [E\*] |
| `en.read.passage` | Read a 3–4-sentence decodable passage and answer | 2 passages × 2 questions | — | ASER story level [E\*] |
| `en.grammar.basic` | to be, pronouns, plurals, a/an, prepositions | Written 4-option items (literate learners) | — | Path level 8 [C]; reuses existing items |
| `en.grammar.present` | Present simple and progressive, do/does, question words | Same | — | Path level 9 [C] |
| `en.grammar.past` | Past simple | Same | — | Path level 10 [C] |

**Strand N: Numbers.** Language-independent skills have no `en.` prefix.

| ID | Skill | Task | Item detail | Evidence |
|---|---|---|---|---|
| `num.quantity` | Quantity comparison (non-verbal) | Two dot groups or objects, "tap the one with more" (2-option, 8-item block), 3–30 objects | — | EGMA quantity discrimination [E]; Lee et al. 2020 RCT gains from quantity comparison [E] |
| `num.numerals_1digit` | Recognise 0–9 | See a numeral, tap the group of that many dots (4 options) | Eastern Arabic numerals (٠–٩) known: yes/no | EGMA number identification [E]. Arabic-Indic digits differ from Western digits [E: notes §2 inference] |
| `num.numerals_2digit` | Read 2-digit numbers, place value | "Tap the biggest number" (19, 91, 39, 13); "same number" match | — | Teen/ty and reversal confusion [I] |
| `num.numerals_multidigit` | Read 3–4-digit numbers, phone numbers, bus numbers | "Tap the same number" among 4 close look-alikes (2405 vs 2450, 2045, 4205); biggest price | — | Oral adults: only 12 of 80 could pick a number out of a written list of similar multi-digit numbers [E: report Part 2b, FinDev Gateway / CGAP] |
| `en.num.number_words` | English number words | Hear "fifteen", tap 1 of 4 numerals (15, 50, 51, 5) | bands 1–10 / 11–20 / 21–100 | A learner can count in their language but not know English "fifteen"; needed for prices and times [I] |
| `num.money` | Prices and coins (€) | Price tag to coins, "which costs more", hear "two euros fifty" and tap €2.50 | — | Practitioner guidance: target money, time, calendars [E: report Part 2b, CAL digest; VALRC] |
| `num.time_dates` | Clock times, dates, appointment cards | Digital↔analog match, find the date on a card | — | Same [E] |
| `num.counting` | One-to-one counting, any language (optional) | **Tutor-marked**: learner counts 12 objects aloud, in any language, pointing | — | Oral adults are often strong at verbal counting [E: CGAP]; checks a strength the app cannot see [I] |

### 3.3 Survival-vocabulary domains

Domain tags on oral items (`domain` field): `self_greetings`, `body_health`, `school_classroom`, `food_shopping`, `transport_places`, `time_days`, `home_family`, `help_safety`. These follow the oral survival list in report Part 2b: name, age, country; "I don't understand"; body and "it hurts here"; food, transport, shop and money; shelter and school; help phrases [E: report Part 2b]. Every oral item has a domain, so domain detail builds up from all oral items, not only the sweep. A domain gets a status only once ≥4 of its items have been answered. Below that, it shows the raw words known and not yet known [I].

### 3.4 Dropped or merged, and why

| Candidate | Decision | Reason |
|---|---|---|
| Letter names, alphabet order | **Dropped** | Research says teach sounds, postpone names [E: report Part 2b]. No starting point depends on them. Two current items retire (Appendix B) |
| Phoneme segmenting (tutor-marked) | **Merged into `en.spelling.cvc`** | Building a word from tiles requires segmenting. A separate oral segmenting task adds tutor load for little new information [I] |
| Keyboard/device familiarity | **Intake observation**, not a test | Its only consequence is tiles vs keyboard. Passive signals (mis-taps, `response_ms`) are logged anyway [I] |
| Own-name recognition | **Optional item inside `print.concepts`** | Personally relevant word (LASLLIAM 1) [E\*], but the learner's name may not be stored in Latin script [I] |
| Functional sign reading (EXIT, PHARMACY) | **Postponed**. Domain *words* are covered orally | Needs real photos and decoding. Add as `en.read.signs` once photos exist [I] |
| Arithmetic (add, subtract) | **Postponed** | The path has no arithmetic content, so a status would change nothing. Money items cover simple totals [I] |
| Handwriting / tracing | **Out of scope for the app**. Intake records name writing | Tracing on glass is the least effective writing tool; paper is best [E: Mayer et al. 2020] |
| Reading fluency (timed) | **Dropped** | Timing fits neither anxious learners nor an app with audio prompts [E: notes §1, §5 inference]. `response_ms` is logged silently |
| Greek | **Open decision** (§12) | Taxonomy is namespaced, so `el.oral.*` can be added |

---

## 4. Profile output

### 4.1 Status, confidence, basis

**Status** per skill:

| Status | Meaning for the tutor | Typical evidence |
|---|---|---|
| `secure` | Can do this. Skip or move fast. | Block pass (4 of 5 with 4 options, 7 of 8 with 2 options) |
| `emerging` | Partly there. Start here. | 3 of 5, or 6 of 8 |
| `not_yet` | Not yet. Teach from the beginning. | ≤2 of 5, early stop, or inferred from a prerequisite |
| `not_assessed` | We don't know. | Skipped, no tutor, not reached, legacy |

`secure` can carry `ceiling: true`, meaning the top block was passed and the test could not find the learner's limit.

**Confidence** ∈ `high` / `medium` / `low` (null when `not_assessed`), computed by `confidence_for(...)` in `_skill_profile.py` [I]:

- `high`: ≥5 scored items in the block, decision not borderline (pass with ≥1 to spare, or fail with ≤1 correct), basis `tested`, at most 1 rapid guess.
- `medium`: decision on exactly the threshold (4/5, 7/8, 3/5); or basis `tutor` (tutor-only evidence is capped at medium); or basis `inferred`; or 2–3 rapid guesses.
- `low`: pool ran out before a decision (<5 items); basis `legacy`; ≥4 rapid guesses; 2-option `emerging`; or a status older than 56 days with no lesson evidence since. Staleness is applied **at read time** and never stored.

**Basis** ∈ `tested` (auto-scored items), `tutor` (tutor-marked), `inferred` (from a prerequisite or intake; see skip rules in §5.5), `lessons` (updated from lesson performance, M6), `legacy` (coarse profile from an old single level).

**Item-level states** (letter grid, sight words, domain words, decoding words): `known` (≥2 correct pieces of evidence, or tutor-confirmed production), `likely` (1 receptive correct; a 4-option item can be guessed 25% of the time), `not_yet` (most recent evidence wrong), `untested`.

### 4.2 Statuses for "set" skills

- `en.code.letter_sounds`: let `k` be the count of letters `known` or `likely`. `secure` if k ≥ 22 of 26, or the Latin-literate sample passes (§5.4); `emerging` if 6 ≤ k ≤ 21; `not_yet` if k ≤ 5 [I; cut-offs chosen so "secure" means ready for CVC with all of the path's first three sound groups (19 letters) plus most of the rest].
- `en.code.sight_words`: `secure` k ≥ 16 of 20; `emerging` 5–15; `not_yet` ≤ 4 [I].
- `en.oral.domains`: overall status from the sweep block (same thresholds as a 4-option block). Per-domain status only when ≥4 items in that domain have been answered [I].

### 4.3 Profile JSON schema (version 1)

Stored in `Learner.skill_profile` (JSON, nullable, §8.3). `None` means **no profile**. Never default it to an empty profile, for the same reason `subject_levels` must not default to a level [C: `models.py:143-146`].

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "integrated/skill-profile/v1",
  "type": "object",
  "required": ["schema_version", "taxonomy_version", "language", "updated_at", "administration", "intake", "skills"],
  "additionalProperties": false,
  "properties": {
    "schema_version": {"const": 1},
    "taxonomy_version": {"type": "string", "pattern": "^[0-9]{4}\\.[0-9]+$"},
    "language": {"enum": ["en"]},
    "updated_at": {"type": "string", "format": "date-time"},
    "administration": {
      "type": "object",
      "required": ["mode", "source"],
      "additionalProperties": false,
      "properties": {
        "mode": {"enum": ["tutor", "solo", "legacy"]},
        "source": {"enum": ["skills_check", "recheck", "legacy_placement"]},
        "parts_done": {"type": "array", "items": {"enum": ["words_letters", "numbers"]}, "uniqueItems": true},
        "item_count": {"type": "integer", "minimum": 0},
        "started_at": {"type": ["string", "null"], "format": "date-time"},
        "completed_at": {"type": ["string", "null"], "format": "date-time"},
        "engine_version": {"type": "string"}
      }
    },
    "intake": {
      "type": "object",
      "additionalProperties": false,
      "properties": {
        "home_languages": {"type": "array", "maxItems": 3, "items": {"type": "string", "pattern": "^[a-z]{2,3}$|^other$"}},
        "scripts_read": {"type": "array", "items": {"enum": ["Arab", "Latn", "Cyrl", "Ethi", "Beng", "Deva", "other"]}, "uniqueItems": true},
        "l1_name_writing": {"enum": ["fluent", "slow", "cannot", null]},
        "schooling": {"enum": ["none", "1-2", "3-5", "6+", null]},
        "age": {"type": ["integer", "null"], "minimum": 5, "maximum": 30},
        "english_speaking": {"enum": ["none", "words", "sentences", "conversation", null]},
        "keyboard": {"enum": ["yes", "a_bit", "no", null]},
        "reported_by": {"enum": ["tutor", "learner", null]}
      }
    },
    "skills": {
      "type": "object",
      "propertyNames": {"pattern": "^(en\\.|num\\.|print\\.)[a-z_.]+$"},
      "additionalProperties": {"$ref": "#/$defs/skill"}
    },
    "domains": {
      "type": "object",
      "propertyNames": {"enum": ["self_greetings", "body_health", "school_classroom", "food_shopping", "transport_places", "time_days", "home_family", "help_safety"]},
      "additionalProperties": {
        "type": "object",
        "required": ["asked", "correct"],
        "additionalProperties": false,
        "properties": {
          "asked": {"type": "integer", "minimum": 0},
          "correct": {"type": "integer", "minimum": 0},
          "known": {"type": "array", "items": {"type": "string"}},
          "not_yet": {"type": "array", "items": {"type": "string"}}
        }
      }
    },
    "legacy": {
      "type": "object",
      "additionalProperties": false,
      "properties": {"subject_levels": {"type": "object", "additionalProperties": {"type": "integer"}}}
    }
  },
  "$defs": {
    "skill": {
      "type": "object",
      "required": ["status", "basis"],
      "additionalProperties": false,
      "properties": {
        "status": {"enum": ["not_yet", "emerging", "secure", "not_assessed"]},
        "confidence": {"enum": ["low", "medium", "high", null]},
        "basis": {"enum": ["tested", "tutor", "inferred", "lessons", "legacy", "none"]},
        "reason": {"enum": ["pass", "fail", "emerging_band", "early_stop", "ceiling", "pool_empty",
                            "skipped_prerequisite", "needs_oral_english", "inferred_from_intake",
                            "no_tutor", "not_reached", "part_not_taken", "legacy_single_level", null]},
        "ceiling": {"type": "boolean"},
        "asked": {"type": "integer", "minimum": 0},
        "correct": {"type": "integer", "minimum": 0},
        "options": {"enum": [0, 2, 4]},
        "rapid_guesses": {"type": "integer", "minimum": 0},
        "dont_know": {"type": "integer", "minimum": 0},
        "assessed_at": {"type": ["string", "null"], "format": "date-time"},
        "items": {
          "type": "object",
          "additionalProperties": {"enum": ["known", "likely", "not_yet", "untested"]}
        },
        "attempts": {
          "type": "array", "maxItems": 10,
          "items": {"type": "object", "required": ["target", "given"], "additionalProperties": false,
                    "properties": {"target": {"type": "string", "maxLength": 12}, "given": {"type": "string", "maxLength": 12}}}
        }
      }
    }
  }
}
```

Rules the validator enforces beyond JSON Schema [I]:
- Every skill ID must be in the registry for `taxonomy_version`; unknown IDs are dropped on read with a logged warning, never raised (old profiles must keep rendering).
- `not_assessed` ⇒ `confidence` null, `basis` `none` or `legacy`, `reason` set.
- `correct ≤ asked`.
- `items` keys must be in the skill's registered target list (letters a–z for letter sounds, the 20 words for sight words).
- `attempts` only on `en.spelling.*` (spelling error patterns are useful to tutors: "sat" → "sta").

**Example: profile of persona C** (reads Dari in Arabic script, 6+ years of school, a few English words):

```json
{
  "schema_version": 1, "taxonomy_version": "2027.1", "language": "en",
  "updated_at": "2027-02-03T10:14:00Z",
  "administration": {"mode": "tutor", "source": "skills_check", "parts_done": ["words_letters", "numbers"],
                     "item_count": 58, "started_at": "2027-02-03T09:58:10Z", "completed_at": "2027-02-03T10:14:00Z",
                     "engine_version": "1"},
  "intake": {"home_languages": ["prs"], "scripts_read": ["Arab"], "l1_name_writing": "fluent", "schooling": "6+",
             "age": 16, "english_speaking": "words", "keyboard": "a_bit", "reported_by": "tutor"},
  "skills": {
    "print.concepts":        {"status": "secure", "confidence": "high", "basis": "tested", "reason": "pass", "asked": 7, "correct": 7, "options": 2},
    "print.letter_shapes":   {"status": "emerging", "confidence": "medium", "basis": "tested", "reason": "emerging_band", "asked": 5, "correct": 3, "options": 4},
    "en.oral.vocab_core":    {"status": "emerging", "confidence": "medium", "basis": "tested", "reason": "emerging_band", "asked": 5, "correct": 3, "options": 4},
    "en.oral.listening_instructions": {"status": "not_yet", "confidence": "high", "basis": "tested", "reason": "early_stop", "asked": 3, "correct": 0, "options": 4},
    "en.oral.speaking":      {"status": "emerging", "confidence": "medium", "basis": "tutor", "reason": "emerging_band", "asked": 4, "correct": 2, "options": 0},
    "en.code.letter_sounds": {"status": "emerging", "confidence": "medium", "basis": "tested", "reason": "emerging_band", "asked": 12, "correct": 7, "options": 4,
                              "items": {"s": "likely", "a": "likely", "t": "likely", "p": "not_yet", "i": "not_yet", "n": "likely", "m": "likely", "d": "not_yet",
                                        "g": "likely", "o": "likely", "c": "not_yet", "k": "not_yet", "e": "untested"}},
    "en.code.decoding_cvc":  {"status": "not_assessed", "confidence": null, "basis": "none", "reason": "skipped_prerequisite"},
    "en.phon.syllables":     {"status": "secure", "confidence": "high", "basis": "tested", "reason": "pass", "asked": 5, "correct": 5, "options": 4},
    "num.quantity":          {"status": "secure", "confidence": "high", "basis": "tested", "reason": "pass", "asked": 7, "correct": 7, "options": 2},
    "num.numerals_1digit":   {"status": "secure", "confidence": "high", "basis": "tested", "reason": "pass", "asked": 4, "correct": 4, "options": 4,
                              "items": {"eastern_arabic": "known"}},
    "num.numerals_multidigit": {"status": "secure", "confidence": "medium", "basis": "tested", "reason": "pass", "asked": 5, "correct": 4, "options": 4, "ceiling": true},
    "en.num.number_words":   {"status": "not_yet", "confidence": "high", "basis": "tested", "reason": "early_stop", "asked": 3, "correct": 0, "options": 4},
    "num.money":             {"status": "secure", "confidence": "medium", "basis": "tested", "reason": "pass", "asked": 5, "correct": 4, "options": 4}
  },
  "domains": {"food_shopping": {"asked": 2, "correct": 2, "known": ["bread", "water"], "not_yet": []},
              "body_health": {"asked": 1, "correct": 0, "known": [], "not_yet": ["doctor"]}}
}
```

What a staff member reads from this: strong schooled numeracy (shown as a **strength outside the path**), literate in Arabic script (→ script transfer, faster letter pace), early oral English, English number words not yet (→ number-word lessons even though numeracy is secure), 7 likely letter sounds with p, i, d, c, k to target. One number could not show any of that.

### 4.4 Taxonomy versioning

`taxonomy_version` is `YYYY.N`, starting at `2027.1`. Adding a skill bumps N; old profiles simply lack it (read as `not_assessed`, reason `part_not_taken`). Renaming or splitting a skill needs an entry in `TAXONOMY_RENAMES` in `_skills.py`, applied by `upgrade_profile()` on read. Changing the JSON shape bumps `schema_version`, with an upgrader from every older version. Readers never write back an upgraded profile on a GET [I].

### 4.5 Legacy projection (profile → `subject_levels`)

So that nothing downstream breaks, every profile write also writes `learner.subject_levels = {LEGACY_SCALE: project_level(profile)}`. `LEGACY_SCALE` is resolved at write time: the placement-only subject named `"English"` if present, otherwise the single scale that has banded courses, otherwise nothing is written. This handles the dev sample, whose Map Test also uses `subject_name: "English"` [C: `seed/files/content/questions.json`, 26 items].

`project_level(profile)` = the highest L such that conditions C2…CL **all** hold (monotone, errs low); L = 1 when C2 fails. `≥ emerging` means emerging or secure.

| Level | Condition (cumulative with all lower ones) | Path meaning [C: current_app_content.md §4] |
|---|---|---|
| C2 | `en.code.letter_sounds` ≥ emerging | First Steps sound groups |
| C3 | `en.code.letter_sounds` = secure | Reading Start: short vowels, CVC |
| C4 | `en.code.decoding_cvc` = secure | sh/ch/th, sight words |
| C5 | `en.code.decoding_digraphs` = secure **and** `en.code.sight_words` ≥ emerging | long vowels |
| C6 | `en.code.decoding_long_vowels` = secure **and** `en.read.sentences` = secure | Everyday L6 |
| C7 | `en.oral.listening_sentences` = secure | Everyday L7 |
| C8 | `en.oral.domains` = secure **and** `en.read.passage` = secure | Grammar L8 |
| C9 | `en.grammar.basic` = secure | L9 |
| C10 | `en.grammar.present` = secure | L10 |

This projection exists for course banding and old readers only. The per-strand starts (§7.1) are the real use of the profile.

### 4.6 Coarse profile for learners placed by the old test (no backfill migration)

`effective_profile(learner)` returns the stored profile if there is one. Otherwise, if `subject_levels` has a level L on `LEGACY_SCALE` and the learner is assessed (`completed_map_test and not map_test_deferred`), it returns `coarse_profile_from_level(L)`, computed on the fly. Otherwise it returns `None`. Nothing is written, so no data migration runs, no app code is imported into Alembic, and a later diagnostic simply replaces it [I; simpler than a backfill and reversible].

`coarse_profile_from_level(L)`: `administration.mode = "legacy"`, `source = "legacy_placement"`, every listed skill `basis = "legacy"`, `confidence = "low"`, `assessed_at = null`, `legacy.subject_levels = {"English": L}`. A skill gets `secure` if L ≥ its secure-from level, `emerging` if L equals its emerging level, and otherwise `not_assessed` with reason `legacy_single_level`. **`not_yet` is never asserted from a legacy level**: the old test was noisy (3 options, 2-in-a-row) and blended constructs, so the absence of evidence is not evidence of absence [I].

| Skill | emerging at L | secure from L |
|---|---|---|
| `en.oral.vocab_core` | 2 | 3 |
| `en.code.letter_sounds` | 2 | 3 |
| `en.code.decoding_cvc` | 3 | 4 |
| `en.code.decoding_digraphs` | 4 | 5 |
| `en.code.sight_words` | 4 | 5 |
| `en.read.sentences` | 4 | 5 |
| `en.code.decoding_long_vowels` | 5 | 6 |
| `en.read.passage` | 6 | 7 |
| `en.oral.listening_instructions` | 6 | 7 |
| `en.oral.listening_sentences` | 6 | 7 |
| `en.oral.domains` | 7 | 8 |
| `en.grammar.basic` | 8 | 9 |
| `en.grammar.present` | 9 | 10 |
| `en.grammar.past` | 10 | — |
| every other skill | — | — (`not_assessed`) |

**Round-trip invariant (unit test):** `project_level(coarse_profile_from_level(L)) == L` for every L in 1..10. The table above was built to satisfy it: at each L, C2…CL hold and C(L+1) fails.

---

## 5. Test design

### 5.1 Flow

```
/learner/map-intro (helper brief) → /learner/map
  sound check ─► intake (tutor-led) ─► Part 1 "Words and letters" ─► part-1 end screen
                                                         │                 ├─ "Keep going" ─► Part 2 "Numbers" ─► final end screen
                                                         │                 └─ "Later" ─► dashboard (gate open, Numbers card waiting)
                        pause anywhere ("Take a break") ─┘ resumes at the same item
```

- **Sound check** (first screen): a voice says "Can you hear me? Tap the ear." with a big ear button. If nothing is tapped within one prompt replay, or the clip fails (`onError`), the helper sees "No sound? Turn the volume up, or tap 'Helper reads aloud'". Helper-reads mode shows each item's `tutor_text` in a helper strip for the helper to read out [I]. In **solo mode** (no helper, §5.7) with no sound, the page shows a calm "Ask your helper to start this with you" screen and offers deferral.
- **Audio readiness guard**: the engine refuses to start in production when fewer than 90% of the diagnostic's spoken texts and recorded clips exist in the bucket. It serves the legacy test instead and captures `skills_check_audio_unready` [I; protects against the current 0/1990 state, C: §2.2].

### 5.2 Intake (tutor-led, about 2 minutes)

The helper holds or shares the device. Each screen has a large icon or illustration, an English voice line (plus a home-language recording where one exists, §6.6), and a short text line for the helper. Answers are big tiles.

| Step | Helper sees | Learner sees and hears | Stored as |
|---|---|---|---|
| I0 | "Are you sitting with your learner now?" Yes / No | — | `administration.mode` = tutor / solo |
| I1 | "Which language does your learner speak at home? Up to 3." | Grid of language tiles, each with the language name **in its own script** (endonym) plus a recorded spoken name where available. No flags | `intake.home_languages` |
| I2 | "Which of these can your learner read?" | 6 cards each showing one common word: Arabic script `سلام`, Persian-letter word `خانه`, Latin `bus`, Cyrillic `дом`, Ge'ez `ሰላም`, Bengali `বাড়ি`, plus "None of these" | `intake.scripts_read` |
| I3 | "Ask them to write their name on paper, in any language. How did it go?" Fluently / slowly / couldn't | (paper) | `intake.l1_name_writing` |
| I4 | "How many years of school?" | Icon timeline: none / 1–2 / 3–5 / 6+ | `intake.schooling` |
| I5 | "Chat for a minute in English. How much do they speak?" None / a few words / simple sentences / conversation | — | `intake.english_speaking` |
| I6 | "Have they typed on a phone keyboard before?" Yes / a bit / no | — | `intake.keyboard` |

Age comes from the survey [C: `routes/learner/_dashboard.py:91`]. Language codes for I1, shown with endonyms: `ar` العربية, `fa` فارسی, `prs` دری, `ps` پښتو, `ur` اردو, `ckb` کوردی (سۆرانی), `kmr` Kurmancî, `so` Soomaali, `ti` ትግርኛ, `am` አማርኛ, `ln` Lingála, `fr` Français, `en` English, `bn` বাংলা, `pa` ਪੰਜਾਬੀ / پنجابی, `rhg` Ruáingga, `tr` Türkçe, `uk` Українська, `sw` Kiswahili, `other`. Endonyms are data in `_skills.py` (`INTAKE_LANGUAGES`), **not** translation keys: they must look the same in every UI language. The survey's language list is narrower and lacks Farsi, Dari, Pashto and Urdu [C: current_app_content.md §7]. Folding it into the intake is a follow-up decision (§12).

In solo mode, I1, I2 and I4 are asked of the learner directly with audio and icons. I3, I5 and I6 are skipped (null), and `reported_by = "learner"` [I].

### 5.3 Item mechanics (every scored item)

1. Prompt audio plays automatically. The options are visible but **not tappable until the prompt has played once** (about 1–2 s), which stops tapping before listening. A replay button is always there [I].
2. 4 options in a 2×2 grid (2 options side by side for 2-option skills), plus a smaller **"I don't know"** button (question-mark icon). It counts as wrong and is demonstrated in practice as a normal choice. This reduces blind guessing and frustration [I; no source tested it with this population].
3. Tapping an option selects it, and a large green "next" arrow confirms (the current pattern [C: `map.jx:304-316`]). After confirmation, a neutral footstep animation plays on the map path. No right or wrong is shown [C: current behaviour, `learner-journey.md:46-47`].
4. Option order is shuffled server-side per serve. The answer key never goes to the client [C: current API already omits `answer`, `map_test.py:53-63`].
5. **Rapid guess**: confirming within 700 ms of options becoming tappable, or for a whole 2×2 grid of photos that couldn't have been looked at, is flagged `rapid`. Three rapid guesses in a block show the helper a nudge: "Slow down. Listen first." Rapid guesses still count, but they lower confidence (§4.1) [I].
6. **No timers**, and nothing visible counts time. `response_ms` is logged silently [E: notes §5 inference, trauma-informed guidance].
7. **Practice**: every skill's first appearance starts with one **demo** (an animated hand taps the right answer while the voice says the prompt) and one or two **practice items** *with* feedback (a gentle tick, or the right option pulsing). Practice is never scored [E: EGMA practice items with feedback, Levante adaptation]. Skills that share a format (all 4-photo listening skills) share a demo: the demo plays once per format per session.

### 5.4 Routing rules (per skill)

All rules are implemented as pure functions in `helpers/learning/_skills_check.py` (§8.2) and unit-tested from the tables below.

**Block skills** (most skills). Items are served easy first (`difficulty` 1 → 3), random within a difficulty, never repeating within a session.

| Parameter | 4-option block | 2-option block | Tutor block |
|---|---|---|---|
| Block size | 5 | 8 | 4 (speaking), 5 others |
| `secure` | ≥4 correct | ≥7 correct | ≥3 of 4 / ≥4 of 5 |
| `emerging` | 3 | 6 | 1–2 of 4 / 2–3 of 5 |
| `not_yet` | ≤2 | ≤5 | 0 of 4 / ≤1 of 5 |
| Chance of a pure guesser reaching `secure` | 1.6% | 3.5% | n/a (no guessing) |
| Chance of a pure guesser reaching ≥ `emerging` | 10.4% | 14.5% | n/a |

The guessing figures are binomial arithmetic [I, matching notes §3: 4 of 5 with 4 options ≈ 1.6%, 7 of 8 with 2 options ≈ 3.5%]. Because emerging carries a real false-positive rate, a 2-option `emerging` is always confidence `low`. ASER-style 4-of-5 thresholds come from [E\*: ASER 2022/2024 assessment tasks].

**Stop as soon as the outcome is determined.** After each answer, with `c` correct, `n` asked, `r = size − n` remaining:
- `c ≥ secure_threshold` → settle `secure` (4/4 settles after 4 items).
- `c + r < emerging_threshold` → settle `not_yet`, reason `early_stop`. For a 4-option block this fires at 0/3, which is the "3 misses in a row at the start" rule, echoing EGRA's stop-if-the-first-line-is-wrong [E\*: SA EGRA guide] and EGMA's discontinue rule [E\*, unverified: source text garbled].
- `n == size` → settle by the thresholds.
- Pool exhausted before any of these → settle by proportion (`c/n ≥ 0.8` secure, `≥ 0.6` emerging, else not_yet) with reason `pool_empty`, confidence `low`.

**Set skills** (`en.code.letter_sounds`, `en.code.sight_words`): targets are grouped in fixed ordered sets. Each target is tested once in the diagnostic (the pool has 2 items per target so a re-check can use the other).

- Letter-sound sets follow the path's taught order, Letters and Sounds style [E: Letters and Sounds Phase 2 sets; C: path groups]: **S1** s a t p · **S2** i n m d · **S3** g o c k · **S4** e u r h · **S5** b f l · **S6** j v w x · **S7** y z q. (j q v w x y z are never taught as sounds today [C: current_app_content.md §4]; they are still tested, and the gap feeds a content fix.)
- Sight-word sets of 5 in path order: **W1** the and can see not · **W2** for here come make find · **W3** they what was but with · **W4** been had from then does.
- **Continue** to the next set while the set just served has ≥ half correct (≥2 of 4, ≥3 of 5) **or** cumulative accuracy ≥ 50%. **Stop** when a set scores ≤1 **and** cumulative accuracy < 50%. A learner who knows nothing stops after S1 (4 items). A learner who knows a scattering keeps going [I: tuned so isolated known letters later in the sequence are still found, which is what the gap queue needs].
- **Latin-literate fast path** (`Latn` in `scripts_read`): serve a sample set of 8 letters across the alphabet (`m s t b k g h j`). ≥7 of 8 → skill `secure`, basis `tested`, confidence `medium`; untested letters stay `untested` in the grid (the first lessons confirm them). Fewer than 7 → continue with the standard set sequence, skipping letters already tested [I].
- Untested targets stay `untested`, never `not_yet`.

**Tutor skills**: served only in tutor mode. Each item: ✓ "Said it" / ✗ "Not yet" / ? "Not sure". "Not sure" counts as not correct and is counted separately in analytics. A "No helper now" link settles the skill `not_assessed`, reason `no_tutor` (§5.7).

**Start points from intake priors ("when unsure, place lower").** Start one step *below* the intake estimate. If the start skill passes, the skills below it are set `secure`, basis `inferred`, confidence `medium`. If it fails, route down and test the skill below [E: notes §3 "err low"; I for the exact rules].

| Intake | Oral strand start | Code strand start |
|---|---|---|
| `english_speaking` none / words / null | `en.oral.vocab_core` | — |
| `english_speaking` sentences | `en.oral.vocab_core` (one below the estimate) | — |
| `english_speaking` conversation | `en.oral.vocab_extended`; pass ⇒ `vocab_core` inferred secure; fail ⇒ test `vocab_core` | — |
| `Latn` in `scripts_read` | — | `print.concepts` and `print.letter_shapes` inferred secure (reason `inferred_from_intake`); letter-sound fast path |
| other script read, `l1_name_writing` fluent | — | `print.concepts` runs as a 4-item check (stop at 4/4) |
| no script | — | full `print.concepts` |

### 5.5 Skip logic between strands (the queue)

The engine walks an ordered queue per part. A skill runs only when its **run condition** holds at the moment it comes up; otherwise it settles with the listed outcome and costs no items. Strands are independent: failing the code ladder never removes the oral or numbers skills. That is how strengths outside the reading ladder get found [I].

**Part 1 "Words and letters"** (language-free items first, for a confident start):

| # | Skill | Run when | Otherwise |
|---|---|---|---|
| 1 | `print.concepts` | not inferred from intake | inferred `secure` |
| 2 | `print.letter_shapes` | not inferred from intake | inferred `secure` |
| 3 | `en.oral.vocab_core` (or `vocab_extended` start, §5.4) | always | — |
| 4 | `en.oral.listening_instructions` | always | — |
| 5 | `en.oral.speaking` | tutor mode | `not_assessed`, `no_tutor` |
| 6 | `en.code.letter_sounds` | always | — |
| 7 | `en.phon.syllables` | `vocab_core` ≥ emerging | `not_assessed`, `needs_oral_english` |
| 8 | `en.phon.initial_sound` | `vocab_core` ≥ emerging | `not_assessed`, `needs_oral_english` |
| 9 | `en.phon.blending` | `letter_sounds` ≥ emerging **or** `initial_sound` = secure | `not_assessed`, `skipped_prerequisite` |
| 10 | `en.code.decoding_cvc` | ≥10 letters `likely`/`known` **or** `Latn` read | `not_yet`, basis `inferred`, confidence `medium`, reason `skipped_prerequisite` |
| 11 | `en.code.sight_words` | `decoding_cvc` ≥ emerging **or** `Latn` read | `not_assessed`, `skipped_prerequisite` |
| 12 | `en.spelling.cvc` | `decoding_cvc` ≥ emerging | `not_assessed`, `skipped_prerequisite` |
| 13 | `en.code.decoding_digraphs` | `decoding_cvc` = secure | `not_assessed`, `skipped_prerequisite` |
| 14 | `en.code.decoding_long_vowels` | `decoding_digraphs` = secure | `not_assessed`, `skipped_prerequisite` |
| 15 | `en.read.sentences` | `decoding_cvc` = secure **and** `sight_words` ≥ emerging | `not_assessed`, `skipped_prerequisite` |
| 16 | `en.read.passage` | `read.sentences` = secure | `not_assessed`, `skipped_prerequisite` |
| 17 | `en.grammar.basic` | `read.passage` = secure | `not_assessed`, `skipped_prerequisite` |
| 18 | `en.grammar.present` | `grammar.basic` = secure | same |
| 19 | `en.grammar.past` | `grammar.present` = secure | same |
| 20 | `en.oral.vocab_extended` | `vocab_core` = secure (and not already run as the start) | `not_assessed`, `skipped_prerequisite` |
| 21 | `en.oral.listening_sentences` | `listening_instructions` = secure | `not_assessed`, `skipped_prerequisite` |
| 22 | `en.oral.domains` (6-item sweep) | `vocab_core` = secure | domain detail from the items already answered |
| 23 | `en.phon.rhyme` | `vocab_core` = secure | `not_assessed`, `needs_oral_english` |
| 24 | `en.code.letter_sounds_spoken` (tutor grid) | tutor mode **and** ≥4 letters `likely` | skipped silently (optional) |

Why the PA skills depend on oral vocabulary: a phonological task on words the learner doesn't know measures vocabulary, not phonology. Phonological awareness may well exist in the learner's own language, so the outcome is `not_assessed`, never `not_yet` [I].

Why `decoding_cvc` is inferred `not_yet` but `sight_words` is `not_assessed`: a learner who knows fewer than 10 letter sounds cannot decode CVC (safe to place low). Sight words can be memorised without decoding, so we don't claim to know [I].

Why the oral extension skills (20–23) come after the code ladder: if the item budget runs out, the code ladder and core oral skills have already been measured. Extensions settle `not_assessed`, reason `not_reached`, and go into the re-check queue (§7.5) [I].

**Part 2 "Numbers"** (independent of Part 1 outcomes):

| # | Skill | Run when | Otherwise |
|---|---|---|---|
| 1 | `num.quantity` | always | — |
| 2 | `num.numerals_1digit` | always | — |
| 3 | `en.num.number_words` | always (English number words are often known without any reading) | — |
| 4 | `num.numerals_2digit` | `numerals_1digit` ≥ emerging | `not_yet`, inferred |
| 5 | `num.money` | `numerals_1digit` ≥ emerging | `not_assessed`, `skipped_prerequisite` |
| 6 | `num.time_dates` | `numerals_1digit` ≥ emerging | `not_assessed`, `skipped_prerequisite` |
| 7 | `num.numerals_multidigit` | `numerals_2digit` = secure | `not_yet`, inferred |
| 8 | `num.counting` (tutor) | tutor mode **and** `numerals_1digit` ≠ secure | if `numerals_1digit` secure: inferred `secure`; if solo: `not_assessed`, `no_tutor` |

### 5.6 Length and budget

**Budgets** [I]: Part 1 at most **45 scored items or 12 minutes**, Part 2 at most **30 items or 8 minutes**, whichever comes first. Practice items and intake don't count against the budget. When the budget runs out mid-skill, that skill settles on its evidence so far (`pool_empty` rules, confidence low). Remaining queued skills settle `not_assessed`, reason `not_reached`.

The time estimate assumes about 10–12 s per scored item (audio prompt, looking, confirming, transition) [I; to be replaced by measured `response_ms` after the pilot]. BEST Plus averages 6–8 minutes and runs 5–15 [E: CAL FAQ]. The report targets 10–15 minutes [E: report Part 2a].

**Expected item counts for four personas** (scored items; "s/e/n" = secure / emerging / not yet) [I, worked from the rules above]:

| Skill | A: unschooled, no English, no script | B: speaks English, can't read | C: reads Arabic script, few English words | D: schooled, reads some English |
|---|---|---|---|---|
| print.concepts | 8 (s) | 7 (s) | 4 (s) | inferred |
| print.letter_shapes | 5 (e) | 4 (s) | 5 (e) | inferred |
| oral vocab_core | 3 (n) | 4 (s) | 5 (e) | 4 (s) |
| listening_instructions | 3 (n) | 4 (s) | 3 (n) | 4 (s) |
| speaking (tutor) | 4 (n) | 4 (s) | 4 (e) | 4 (s) |
| letter_sounds | 4 (n) | 4–8 (n/e) | 12 (e) | 8 fast path (s) |
| syllables / initial sound | skipped | 4 + 4 | 5 + 5 | 4 + 4 |
| blending | skipped | 0–5 | 5 | 4 |
| decoding cvc → long vowels | inferred n | inferred n | skipped | 4 + 4 + 5 |
| sight words / spelling | skipped | skipped | skipped | 10 + 4 |
| sentences / passage | skipped | skipped | skipped | 4 + 4 |
| oral extensions + rhyme | skipped | 4 + 4 + 6 + 4 (budget may cut) | skipped | budget cut → not_reached |
| **Part 1 total** | **≈27** (~6 min) | **≈45** (cap) | **≈48 → capped at 45** | **≈45** (cap) |
| Part 2: quantity, 1-digit, number words | 8 + 5 + 3 | 7 + 4 + 4 | 7 + 4 + 3 | 7 + 4 + 4 |
| 2-digit, money, time, multi-digit | 3 + 3 + 3 + 0 | 4 + 4 + 4 + 5 | 4 + 4 + 4 + 5 | 4 + 4 + 4 + 5 |
| counting (tutor) | 2 | inferred | inferred | inferred |
| **Part 2 total** | **≈27** (~5 min) | **≈36 → 30 cap** | **≈31 → 30 cap** | **≈32 → 30 cap** |

Persona A, the programme's core learner, finishes in about 11 minutes plus intake. The test stays short because skills he can't do yet cost 3 items each.

### 5.7 Tutor-marked items and tutor bias

The learner is signed in on the device; the helper sits beside them [C: learner accounts; `docs/ui-design/designing-for-learners.md` "They sit with a volunteer tutor some of the time"].

**"Helper's turn" screen** (`tutor_check` items):
- Top half (learner side): the stimulus, large (a photo to name, a letter to sound out, a question being asked). The prompt is spoken *only if* the item's `prompt` is meant for the learner ("What's your name?"). For letter production there is no audio (audio would model the answer).
- Bottom sheet (helper side, visually distinct: a hand-over icon and a different card tone): the instruction and a **specific, binary criterion**. Example: "Point to the letter. Ask: *what sound?* ✓ = a short /m/ hum, 'mmm'. ✗ = the letter name 'em', or no answer." Then three large buttons: ✓ Said it / ✗ Not yet / ? Not sure.

**Bias controls** [I unless marked]:
1. A 60-second **helper briefing** on `map-intro` before the first tutor item, and as a one-time card: "Don't say the answer. Don't mouth it. One try. Mark it straight away. 'Not sure' is fine."
2. Criteria are binary and specific, with the common wrong answer named.
3. Tutor-only evidence is capped at confidence `medium` and never alone moves a code-strand status above `emerging`. `letter_sounds_spoken` can upgrade grid cells to `known` or downgrade `likely` → `not_yet`; the skill status stays driven by the receptive set.
4. Tutor items are optional. "No helper now" gives `not_assessed`, which is never a penalty.
5. Analytics watches leniency: the distribution of ✓ rates per volunteer (PostHog, `marked_by = tutor`), and agreement between receptive letter results and spoken-grid marks for the same letters. A volunteer whose ✓ rate is >2 SD above the mean, with poor receptive agreement, is flagged to the teacher (a later teacher-dashboard nudge, not in M4) [I].
6. EGRA/ASER examiners are trained adults [E]. Volunteers are untrained school students, so the criterion text carries the training [E: report conclusion, J-PAL on structured volunteer instruction].

**Solo mode** (I0 = No): all tutor skills settle `not_assessed` (`no_tutor`), intake is learner-answered, and `administration.mode = "solo"`. The profile card shows "Checked without a helper. Re-check speaking with a helper." [I].

### 5.8 Gate, pause, resume, defer

- **Gate (ADR 0004).** Finishing Part 1 calls `finish_part(...)`: it writes the partial profile (Part 2 skills `not_assessed`, reason `part_not_taken`), projects `subject_levels`, and sets `completed_map_test = True`, `map_test_deferred = False`. Part 2 can then be done from a dashboard card ("Numbers check: 5 minutes with your helper"). Finishing Part 2 merges into the profile and deletes the session [I].
- **Resume.** State is server-side. Each answer commits. The session stores `pending_item_id`, so a reload re-serves **the same item** (no re-roll) [I; the current engine instead draws a fresh question on reload, C: `map.jx:226-245` posts `{}`, `_placement_test.py:125-153` picks anew]. After 21 days of inactivity, completed skills are kept and an in-progress skill restarts.
- **Pause.** A "Take a break" button (pause icon) stores state and shows a calm card. If Part 1 isn't done, the learner is still behind the gate and returns to `map-intro`, which offers "Continue" [I].
- **Defer.** "I'll do this later" keeps today's semantics (ADR 0004): `completed_map_test = True`, `map_test_deferred = True`. The in-progress session is **kept** so the evidence isn't lost. `subject_levels` is left untouched rather than cleared when a profile already exists from an earlier Part 1 (a re-check deferral must not erase a placement) [I].
- **Double submit**: an answer for an item other than `pending_item_id` is ignored, and the current item is re-served (idempotent) [I; mirrors `_placement_test.py:107-108`].

### 5.9 Learner experience: no reading, no failure framing, accessibility

- **No reading for any instruction.** Instructions are speech plus demo. Text on screen is for the helper and screen readers [C: principle, `designing-for-learners.md` "Meaning never rides on text alone"].
- **Audio failure.** Never show the item's words to the learner. The current fallback does that [C: `map.jx:130-134`], and in a reading test the words *are* the answer. Instead, show the helper strip "Read this aloud: …" with `tutor_text`, fetched on demand (§8.4). In solo mode, skip the item unscored and capture `skills_check_audio_failed` [I].
- **Framing.** "Finding your starting point." The progress strip is footsteps along a path per part (one per *skill*, not per item, so it never shows how many were missed) [I, following "Progress means work done" C: `designing-for-learners.md`].
- **End screens.** A map with 2–3 illustrated "start here" flags (Words, Letters, Numbers) and up to 3 **strength stickers**: any secure skill in a strand earns that strand's sticker ("You know lots of English words!", "You know your numbers!", "You can read!"). Never a list of not-yet skills, never a score [E: notes §5, positive end screens; I for stickers].
- **Phone width (360 px).** A 2×2 photo grid with tiles of at least 150 × 150 px and gaps of at least 12 px. The "I don't know" button sits below the grid, full width, secondary style. The helper sheet is a bottom sheet with ≥56 px buttons [I; "big targets" C: designing-for-learners.md].
- **RTL** (ar, fa, ps UI) [C: `helpers/i18n.py:12`]. The layout mirrors via logical properties, but **glyph options (letters, words, numbers, prices, times) are always rendered `dir="ltr"`** and never mirrored, so b/d and 2405/5042 stay correct. Option order is randomised, so mirrored grid order doesn't matter [I].
- **No A–D letter labels** on diagnostic options. The current options show letters A–F as a second cue [C: designing-for-learners.md "letters A–F as a second cue"], which in a letter test is a confound. Use colour + shape markers instead [I].
- **Screen readers**: during scored items, options get neutral labels ("picture 1 of 4"), because alt text would announce the answer. Alt text is in `tutor_text` for the helper [I].
- **Calm**: no timers, no lives, no sounds for wrong answers [C: principle].

---

## 6. Item bank

### 6.1 Where items live

A new top-level entry in `questions.json`, **`"Skills Check"`**, next to `"Map Test"`. Its items go into a new table `skills_check_items` (model `SkillsCheckItem`), not `map_questions`. The shape differs (skill instead of scale and level, option objects, stable keys, tutor criteria), and keeping them apart lets the legacy test run unchanged until M7 [I].

### 6.2 Item schema (JSON in the content file)

```json
{
  "item_key": "oral.core.bus.1",
  "skill": "en.oral.vocab_core",
  "difficulty": 1,
  "content_type": "multiple_choice",
  "prompt": "Bus. Tap the bus.",
  "prompt_audio": null,
  "tutor_text": "Learner hears: 'Bus. Tap the bus.' Answer: the bus.",
  "options": [
    {"value": "bus",   "image": "skills/photos/bus.webp",   "alt": "a city bus"},
    {"value": "car",   "image": "skills/photos/car.webp",   "alt": "a car"},
    {"value": "bread", "image": "skills/photos/bread.webp", "alt": "bread"},
    {"value": "phone", "image": "skills/photos/phone.webp", "alt": "a phone"}
  ],
  "answer": "bus",
  "target": "bus",
  "domain": "transport_places",
  "practice": false
}
```

| Field | Required | Rule |
|---|---|---|
| `item_key` | yes | Unique across the file, `^[a-z0-9][a-z0-9._-]{2,79}$`. The importer's natural key, so editing text never creates a copy. Never reuse a retired key |
| `skill` | yes | A registry skill ID |
| `difficulty` | yes | 1, 2 or 3. Served easy first |
| `content_type` | yes | `multiple_choice`, `tutor_check` or `word_build`; `open_answer` is accepted only for `en.grammar.*` skills (literate learners, OS keyboard; Appendix B) |
| `prompt` | yes unless `prompt_audio` | The full spoken line (goes through the TTS batch, §6.6) |
| `prompt_audio` | no | Bucket key under `content/audio/` for a **recorded** clip (phonemes, segmented blends, home-language lines). Overrides TTS |
| `tutor_text` | yes | What the helper reads in helper-reads mode, including the answer. Never sent with the item (§8.4) |
| `options` | MC: yes | Exactly 4, or exactly 2 when the skill's registry `options == 2`. Each option is an object with `value` (graded, unique within the item) and exactly one of `image` (bucket key under `content/images/`) or `glyph` (short text drawn large: a letter, word, number, price, time, or a dot pattern written as `"●●●"`). `alt` is required with `image` |
| `answer` | MC: yes | One option's `value` |
| `target` | set skills: yes | The item-level key recorded in the profile (a letter, a sight word). Must be in the skill's target list |
| `domain` | oral skills: yes | One of the 8 domains (§3.3) |
| `practice` | no | `true` = demo/practice item, never scored. ≥1 per skill required |
| `criterion` | `tutor_check`: yes | Binary criterion text for the helper (§5.7) |
| `stimulus` | `tutor_check`: no | `{"image": …}` or `{"glyph": …}` shown to the learner |
| `tiles`, `slots` | `word_build`: yes | `tiles`: 4–6 single letters including the answer's letters plus decoys from taught letters. `answer` is the target word. `slots` = answer length |

**New importer validation** (in `helpers/content/_validate.py`, which fails loudly and writes nothing [C: `docs/learning/content.md:226-244`]): unknown skill or domain; duplicate `item_key`; option count not 4 (or 2 for 2-option skills); option missing `value`, or with both or neither of `image`/`glyph`; image without `alt`; `answer` not among the values; `target` outside the skill's targets; a skill with no `practice` item; `tutor_check` without `criterion`; `word_build` whose tiles can't spell the answer; `en.code.letter_sounds` items without `prompt_audio` (TTS can't say isolated phonemes reliably [E: report Part 1, inference]).

**Pool-size shortfalls are warnings, not errors.** `flask import-questions` prints "Skills Check: en.code.blending has 6 items, needs 15". The engine copes with thin pools (`pool_empty`). That way a half-authored bank never blocks a deploy [I].

### 6.3 Required pool sizes

The minimum is enough for one administration plus a re-check without repeating (≈2× block, or 2 items per target). The recommended size allows rotation. Reusable and new counts come from Appendix B.

| Skill | Block | Min pool | Recommended | From the current 108 (rewrite / light edit) | New to write (to reach min) |
|---|---|---|---|---|---|
| print.concepts | 8 × 2-opt | 16 | 20 | 0 | 16 |
| print.letter_shapes | 5 | 12 | 15 | 3 rewrite | 9 |
| en.oral.vocab_core | 5 | 15 | 20 | 12 rewrite | 3 |
| en.oral.vocab_extended | 5 | 15 | 20 | 0 | 15 |
| en.oral.domains | 6 sweep | 24 (3 per domain) | 32 | 5 rewrite | 19 |
| en.oral.listening_instructions | 5 | 12 | 15 | 2 rewrite | 10 |
| en.oral.listening_sentences | 5 | 12 | 15 | 1 rewrite | 11 |
| en.oral.speaking | 4 tutor | 8 | 10 | 2 rewrite | 6 |
| en.code.letter_sounds | sets | 52 (2 per letter) + 26 recorded phoneme clips | 52 | 5 rewrite | 47 |
| en.code.letter_sounds_spoken | grid | generated from the letter list, no pool | — | — | 0 |
| en.phon.syllables | 5 | 12 | 15 | 0 | 12 |
| en.phon.initial_sound | 5 | 12 | 15 | 3 rewrite | 9 |
| en.phon.rhyme | 5 | 12 | 15 | 1 rewrite | 11 |
| en.phon.blending | 5 | 12 + recorded segmented clips | 15 | 0 | 12 |
| en.code.decoding_cvc | 5 | 15 | 20 | 8 rewrite | 7 |
| en.code.decoding_digraphs | 5 | 12 | 15 | 4 rewrite | 8 |
| en.code.decoding_long_vowels | 5 | 15 | 15 | 12 rewrite | 3 |
| en.code.sight_words | sets | 40 (2 per word) | 40 | 4 rewrite | 36 |
| en.spelling.cvc | 4 word_build | 10 | 12 | 0 | 10 |
| en.read.sentences | 5 | 12 | 15 | 2 rewrite | 10 |
| en.read.passage | 2 × 2 | 8 questions (4 passages) | 12 | 4 light edit | 4 |
| en.grammar.basic | 5 | 10 | 12 | 11 light edit | 0 |
| en.grammar.present | 5 | 10 | 12 | 10 light edit | 0 |
| en.grammar.past | 5 | 10 | 12 | 7 light edit | 3 |
| num.quantity | 8 × 2-opt | 16 | 20 | 0 | 16 |
| num.numerals_1digit | 5 | 12 (+4 Eastern Arabic) | 16 | 0 | 16 |
| num.numerals_2digit | 5 | 12 | 15 | 0 | 12 |
| num.numerals_multidigit | 5 | 12 | 15 | 0 | 12 |
| en.num.number_words | 5 | 15 | 15 | 5 rewrite | 10 |
| num.money | 5 | 12 | 15 | 1 rewrite | 11 |
| num.time_dates | 5 | 12 | 15 | 1 rewrite | 11 |
| num.counting | 2 tutor | 3 | 4 | 0 | 3 |
| **Total** | | **≈470** | | **71 rewrite + 32 light edit (103 used), 5 retired** | **≈370 new** |

Pilot-first subset [I]: ship M4 with the **Part 1 core** (print ×2, vocab_core, listening_instructions, speaking, letter_sounds, syllables, initial_sound, decoding_cvc, sight_words, read.sentences) and **Part 2 core** (quantity, numerals_1digit, number_words, money). That is about 230 items. The rest settle `not_reached` until authored, which the engine supports.

### 6.4 Distractor rules (for authors)

| Skill | Distractors |
|---|---|
| Oral vocab, domains | Difficulty 1: three distractors from **other** domains. Difficulty 2–3: one same-category distractor (bus vs train). Real photos of teens and adults in Athens settings; no emoji, no cartoons of baby animals (the report flags emoji ambiguity 🎩 hat, 🟤 brown, 🐥 chick and the nursery register [E: report Part 1, 2b]) |
| Listening instructions | Scenes that differ only in the instructed action or object (door / window / chair / table) |
| print.concepts | Target class (a Latin letter) vs one of: digit, Arabic-script letter, picture, punctuation mark |
| Letter shapes | One mirror or rotation (b/d/p/q, n/u), one similar shape (m/n/w, h/n), one random letter |
| Letter sounds | Target, one **visual** confusable (b–d, p–q, m–w, n–u), one **auditory** confusable (b–p, f–v, m–n, e–i, d–t, k–g), one other taught letter. Lowercase only. Recorded pure sounds without an added schwa ("mmm", not "muh") |
| Initial sound, rhyme, blending | Photos whose words are known (from vocab_core tier 1); distractors share the **rime** (initial-sound items) or the **onset** (rhyme items) with the target, to force attention to the right part |
| Decoding | Minimal pairs differing by one grapheme: vowel (pig/peg/pug), onset (pig/dig), coda (pig/pin). Real words preferred; one invented word is allowed |
| Sight words | Visual look-alikes: the/then/they/them; was/saw/has/wax; what/when/that/with |
| Number words | Teen/ty (15/50), reversal (15/51), single digit (5), neighbour (14 or 16) |
| Numerals multi-digit | Same digits in a different order; one digit swapped (2405 / 2450 / 2045 / 4205) |
| Money | Decimal confusion: €2.50 / €25.00 / €0.25 / €2.05 |
| Time | Hands swapped (3:00 vs 12:15); half past vs half to; a.m./p.m. scene only at difficulty 3 |

### 6.5 Question-type dependencies

| Need | Exists? | Where / work |
|---|---|---|
| 4-option picture choice with real images | **Partly.** Options are strings, emoji only [C: `mc_options.jx:5-9`]; `context_image` exists on `Question` but is unused [C: `models_learning.py:160`; current_app_content.md §1] | New option objects (`image`/`glyph`) rendered by a new `SkillOptions` component (don't overload `MCOptions`, which the quiz and games share) |
| 2-option block | No (only counts differ) | Same component, 2-column layout |
| "I don't know" button | No | `SkillOptions` |
| Tutor-marked item (`tutor_check`) | No [C: `CONTENT_TYPES` `_schema.py:41-49`] | New type in the skills-check engine. The report also wants it in lessons (replacing self-reported `read_word`); share the renderer later |
| Letter-tile spelling (`word_build`) | No | New type, pointer events (tap tile → fills next slot; tap a filled slot → returns it), no HTML5 drag (no touch fallback in the current drag-drop [C: current_app_content.md §2]) |
| Restricted keyboard typing | No | Postponed: `word_build` covers spelling for M4. Add `keyboard: [letters]` mode when `intake.keyboard == "yes"` later |
| Blending audio | No (TTS by hash only [C: `helpers/audio_cache.py:56`]) | Recorded clips via `prompt_audio` |
| Recorded clip playback by key | Partly. `ReadAloud.play(text, {url})` plays any URL [C: `read_aloud.jx:5`] | Serve `content/audio/*` through a learner-authenticated route (§8.4) |
| Photos | No content images in use | Bucket `content/images/skills/...`, learner-authenticated route (§8.4) |
| Dot-pattern options (syllables, numerals) | No | `glyph` strings of `●`, drawn large |

### 6.6 Audio dependency

- **M0 is a hard prerequisite.** With the release job's "0 of 1990" [C: log, this session], every TTS prompt 404s and falls back to `speechSynthesis` in a robot voice, or nothing on phones without an English voice [C: `read_aloud.jx:25-35`]. The report's likely cause: the `integrated-release` job lacks `ELEVEN_API_KEY` while the service has it (inference from env var names; secret values not read) [E: report "Before anything else"]. Fixing it needs deploy and secret rights that the read-only account doesn't have [C: CLAUDE.md].
- TTS prompts: `spoken_texts()` must include every `SkillsCheckItem.prompt`, option `glyph` that is spoken (number words, words), and intake voice lines [C: `helpers/audio_cache.py:79-100` gathers map questions today].
- **Recorded audio** (people, not TTS): 26 letter phonemes, about 30 segmented blending words, and the home-language instruction set: about 15 lines (sound check, demo intros per format, "I don't know is OK", pause/resume, end) × the first 3 languages chosen in §12. Store as `content/audio/phonemes/m.mp3`, `content/audio/blend/cat.mp3`, `content/audio/l1/<lang>/<line_id>.mp3`. Whether ElevenLabs voices Dari or Pashto well enough was not checked [B: unverified]. Human recordings by community interpreters are cheap at about 15 lines per language [I].

---

## 7. Using the profile

### 7.1 Per-strand starting points

**Topic tagging (M5).** Topics in `questions.json` get two optional fields:

```json
{"title": "Sounds s,a,t,p,i,n", "level": 2,
 "skills": ["en.code.letter_sounds"], "targets": ["s", "a", "t", "p", "i", "n"], "strand": "code"}
```

- `strand` ∈ `oral`, `print`, `code`, `num`. Defaults to `code` in English courses.
- `skills`: registry IDs the topic teaches.
- `targets`: item-level keys (letters, sight words) the topic teaches.

These are stored as new JSON columns on `Topic` and **refresh on re-import** (add them to the refreshed-fields list [C: `docs/learning/content.md:253-256`]).

**Rule:** for each strand, walk that strand's topics in path order (course band, then `Topic.level`, then file order). The start is the first topic where it is **not** the case that every tagged skill is `secure` and every target is `known` or `likely`. Topics whose skills are all `not_assessed` count as not secure (err low) [I].

New function `get_recommended_starts(learner) -> list[StrandStart]`:

```python
class StrandStart(TypedDict):
    strand: Literal["oral", "print", "code", "num"]
    topic_id: int
    topic_title: str
    course: str
    reason: str          # translation key suffix, e.g. "letters_to_learn"
    skip_topic_ids: list[int]  # earlier topics in this strand the profile shows as secure
```

`get_recommended_start` [C: `_snapshot.py:287-321`] keeps its signature. When a stored profile exists, it returns the **code** strand's start (falling back to oral, then num, when the code strand is fully secure), so the dashboard, course list and topic list stay consistent. Without a profile it behaves as today.

**Mapping of skills to current production topics** (for the content author doing the tagging [C: current_app_content.md §4]):

| Production topic(s) | strand | skills | targets |
|---|---|---|---|
| First Steps L1 "Look and listen" | oral | en.oral.vocab_core | — |
| First Steps L1 "Colours" | oral | en.oral.vocab_core | — |
| First Steps L1 "Numbers 1 to 10" | num | num.numerals_1digit, en.num.number_words | — |
| First Steps L1 "Letter shapes" | print | print.letter_shapes | — |
| First Steps L2 "Sounds s,a,t,p,i,n" / "m,d,g,o,c,k" / "e,u,r,h,b,f,l" | code | en.code.letter_sounds | the letters in the title |
| First Steps L2 "The alphabet" | code | (letter names, not assessed) | — always recommended after letter sounds are secure |
| First Steps L2 "First words" | code | en.code.decoding_cvc | — |
| Reading Start L3 "Short vowels", "CVC words" | code | en.code.decoding_cvc | — |
| Reading Start L3 "Little stories" | code | en.read.sentences | — |
| Reading Start L4 "sh/ch/th" | code | en.code.decoding_digraphs | — |
| Reading Start L4 "Sight words 1", "Sight words 2" | code | en.code.sight_words | the 10 words each |
| Reading Start L5 vowel topics | code | en.code.decoding_long_vowels | — |
| Everyday L6 "Hello and goodbye", "In the classroom", "My day" | oral | en.oral.listening_sentences, en.oral.speaking | — |
| Everyday L6 "Numbers and time", "Days and months" | num | en.num.number_words, num.time_dates | — |
| Everyday L7 "Shopping", "Food and drink" | num / oral | num.money / en.oral.domains | — |
| Everyday L7 "My body and health", "Around Athens", "Weather", "Sport and hobbies" | oral | en.oral.domains | — |
| Sentences & Grammar L8 / L9 / L10 | code | en.grammar.basic / present / past | — |

**Honest gap:** the path has no oral survival strand at levels 1–2, and no topic teaches j, q, v, w, x, y, z as sounds [E: report Part 2b; C]. Until content adds them, the oral-strand start for a non-English speaker is "Look and listen", and letters in S6–S7 queue no lesson. The profile card shows them as "letters to practise with your helper (no lesson yet)", linked to worksheets where they exist [I].

### 7.2 Targeted gap queue

`get_gap_queue(learner, strand="code") -> list[Gap]`. For `en.code.letter_sounds`: letters `not_yet`, then `untested`, then `likely`, in set order S1→S7. Each maps to the topic or lesson whose `targets` contain it. Example: a learner with 15 known letters missing b, d, p gets "Sounds s,a,t,p,i,n" (for p) and then "Sounds e,u,r,h,b,f,l" (for b), with the tutor card noting "Watch b/d: test with the b–d worksheet". The same applies to sight words [I].

**Earlier lessons are suggested, never locked or auto-completed.** The path shows a "You know these" badge on topics in `skip_topic_ids`. They are never added to `completed_lesson_ids`, because XP and "done" must reflect work done [C: principles "Suggest, never block" and "Progress means work done", designing-for-learners.md].

### 7.3 What the learner sees

The end screen (§5.9). On the dashboard: the existing recommendation card shows the code-strand start. A small "Your map" row shows up to 3 strand flags with icons (letters, words, numbers), each linking to its strand start. No statuses, scores or levels on learner screens. The current dashboard line `"English: Level 3"` [C: `dashboard.jx:44-47`] is replaced for learners with a profile, because a level number is exactly the single score the user wants to move away from [I].

### 7.4 What the tutor and teacher see: the skills profile card

One component, `components/skill_profile_card.jx`, used on the teacher learner detail (replacing "academic levels" [C: `learner_detail.jx:85-91`]), the volunteer my-partner page (replacing the level stats [C: `my_partner.jx:66-71`]), and as compact strand pills in the teacher roster [C: `people.jx:99-101`].

Contents, top to bottom:
1. **Header**: "Skills profile", date checked, mode ("with helper" / "without helper" / "from old map test, low confidence"), plus a "Re-check" button (teacher and volunteer, §7.5).
2. **Strengths outside the path**: secure skills in a strand where the learner's path start is low (for example "Numbers: money and multi-digit secure"; "Reads Arabic script → can move faster through letters"; "Speaks English in sentences"). Rules in `profile_strengths()`.
3. **Four strand rows** (Oral English, Print and letters, Reading code, Numbers), each with skill pills. Shape first, then colour [C: "Colour is never the only cue" principle]: ○ not yet, ◐ emerging, ● secure, – not checked. Low confidence draws a dashed outline. Each pill has an `sr-only` sentence ("Letter sounds: emerging, medium confidence"), and a tap shows evidence ("7 of 12 letters, tested 3 Feb").
4. **Letter grid**: 26 lowercase cells in set order: filled = known, half = likely, empty ring = not yet, grey dot = untested.
5. **Sight words**: chips known / not yet / untested.
6. **Survival words**: one row per domain with known and not-yet words.
7. **Next steps** (2–3 bullets from `next_steps(profile, starts, gaps)`), each linking to a topic or worksheet. Examples: "Start letter sounds at set 2: i n m d. Review p and t." · "English number words: start 'Numbers 1 to 10', even though counting is secure." · "Speaking wasn't checked (no helper). Re-check with your learner."
8. **Intake facts**: languages (endonyms), scripts, schooling, age, name writing.

Volunteers see the same card for their own learners only. Teachers see learners they manage [C: access rules, `docs/backend/access-control.md`; the existing routes already scope `learner_detail` and `my_partner`].

### 7.5 Re-assessment and lesson evidence

- **Light re-check** (8 items, about 2 minutes) runs before the next lesson when: (a) the learner returns after **>14 days** without activity (the only timestamp is `LearningSession.updated_at` [C: `learner-journey.md:86-87`]); (b) **6 weeks** have passed since the last check; or (c) a teacher or volunteer taps "Re-check". It picks up to 8 items from skills that are `emerging`, `not_reached`, or low-confidence, plus 2 from `secure` skills (to catch forgetting), using pool items not seen before. Each touched skill is re-settled with the same thresholds scaled to the items given [I: report "return after absence" 5–8 items].
- **Full re-check** (teacher request): re-runs both parts, keeps intake (editable).
- **Lesson evidence (M6)**: in `record_lesson_completion` [C: `_completion.py:65`], *before* the answer log is cleared [C: `_answer_log.py:120-126`], `update_profile_from_lesson()` reads first-try results per question. This needs question tags `skill`/`target` (content work), and applies:
  - an item target moves `likely` → `known` after first-try correct on **2 different days**;
  - `known` → `not_yet` after 2 first-try misses on a later day;
  - a skill rises to `secure` (basis `lessons`) only at ≥80% first-try across ≥2 sessions on different days, and drops to `emerging` below 50% on review items.
  This follows mastery criteria of 80–90% [E: Slavin 1987] and the finding that in-session accuracy overstates learning (spaced 72% vs massed 38% at post-test) [E: Kryzanowski & Carnine 1980]. It needs per-target "last seen" dates, stored inside the profile's `items` (as `{"state": ..., "days": ["2027-02-03"]}` in schema v2; M6 bumps `schema_version` to 2 with an upgrader).

---

## 8. Implementation architecture

### 8.1 Code layout (new modules mirror the existing split)

| Module | Contents | Pure? |
|---|---|---|
| `helpers/learning/_skills.py` | `SkillDef` dataclass and `SKILLS` registry (§3.2), `STRANDS`, `PARTS`, `LETTER_SETS`, `SIGHT_WORD_SETS`, `DOMAINS`, `INTAKE_LANGUAGES` (code → endonym), `TAXONOMY_VERSION = "2027.1"`, `TAXONOMY_RENAMES` | yes |
| `helpers/learning/_skill_profile.py` | `SkillProfile` TypedDicts mirroring §4.3, `validate_profile()`, `upgrade_profile()`, `confidence_for()`, `project_level()`, `coarse_profile_from_level()`, `effective_profile(learner)`, `merge_profiles(old, new)`, `profile_strengths()` | yes (except `effective_profile` reads learner attributes, no queries) |
| `helpers/learning/_skills_check.py` | Routing state machine: `new_check_state(intake, mode)`, `start_skill()`, `apply_answer(state, item, correct, flags)`, `settle()`, `next_action(state, pool)`, run-condition functions (§5.5), budgets | yes: takes items as plain dicts |
| `helpers/learning/_skills_check_test.py` | Orchestration around `LearningSession(session_type="skills_check")`: `start`, `record_intake`, `answer`, `next_step`, `finish_part`, `defer`, `pause`. Queries `SkillsCheckItem`. Never commits (the route commits once), like `_placement_test.py` [C: module docstring lines 1-10] | no |
| `helpers/learning/_skill_path.py` (M5) | `get_recommended_starts`, `get_gap_queue`, `next_steps` | pure over a snapshot context |
| `routes/api/skills_check.py` | `POST /api/skills-check/step`, `POST /api/skills-check/tutor-text` | — |
| `templates/pages/learner/skills_check.jx` + `static/js/skills_check.js` (or inline per house style) | Learner page | — |
| `templates/components/skill_options.jx`, `tutor_sheet.jx`, `word_build.jx`, `skill_profile_card.jx` | Components | — |

`SkillDef` fields: `id`, `strand`, `part` (1 or 2), `kind` (`block` / `set` / `tutor` / `sweep` / `grid`), `options` (0/2/4), `block_size`, `secure_at`, `emerging_at`, `targets` (tuple or None), `label_key`, `run_when` (name of a run-condition function), `otherwise` (status, basis, reason).

### 8.2 State machine

Stored in `LearningSession.subject_state["skills_check"]` (reusing the JSON column; reassign or `flag_modified` it, since JSON columns are not mutation-tracked [C: `docs/backend/data-model.md:21-26`]):

```json
{
  "v": 1,
  "mode": "tutor",
  "phase": "intake | part1 | part1_done | part2 | done",
  "intake_step": "helper_present | home_languages | scripts | name_writing | schooling | english | keyboard | null",
  "intake": {},
  "part": 1,
  "queue": ["en.oral.vocab_core", "..."],
  "current": {"skill": "en.code.letter_sounds", "asked": [12, 40], "correct": 1, "consec_miss": 0,
              "set_index": 0, "set_correct": 1, "rapid": 0, "dont_know": 0, "demo_done": true, "practice_left": 0},
  "pending_item_id": 41,
  "results": {"print.concepts": {"status": "secure", "...": "..."}},
  "items": {"en.code.letter_sounds": {"s": "likely"}},
  "domains": {},
  "attempts": {},
  "demos_seen": ["photo4"],
  "budget": {"part1_items": 9, "part1_started": "2027-02-03T09:58:10Z"},
  "seen_item_ids": [12, 40, 41]
}
```

Transitions:

```
intake ──(all steps answered)──► part1: queue := PART1_QUEUE adjusted by priors
part1/part2 step:
  if current is None: pop queue → skill; if run_when false → settle(otherwise); repeat
  if not demo_done for the skill's format → serve demo; then practice items (feedback)
  serve next item (pending_item_id); on answer → apply_answer → maybe settle
  budget exhausted → settle current by evidence; settle the rest as not_reached
  queue empty → part1_done (finish_part 1) | done (finish_part 2)
```

Server-side, not client-side: grading must stay off the client (answer keys), resume must survive device swaps and reloads, and there is already a proven pattern [C: `_placement_test.py`] [I].

### 8.3 Data model and migrations

| Change | Migration | Milestone |
|---|---|---|
| `learners.skill_profile` JSON, nullable, no default (`Mapped[dict[str, Any] \| None]`; use `db.Column`, never `mapped_column` [C: `data-model.md:92-96`]) | add column | M1 |
| `learners.placement_engine` String(16), nullable: `null` = follow `SKILLS_CHECK_MODE`, `"legacy"`, `"skills_check"` | add column | M3 |
| `skills_check_items`: `id` PK; `item_key` String(80) unique not null; `skill` String(60) not null, indexed; `difficulty` SmallInteger not null; `content_type` String(30) not null; `prompt` Text null; `prompt_audio` String(300) null; `tutor_text` Text not null; `options` JSON null; `answer` String(120) null; `target` String(40) null; `domain` String(30) null; `practice` Boolean not null default false; `criterion` Text null; `stimulus` JSON null; `tiles` JSON null | create table | M2 |
| `topics.skills` JSON null, `topics.targets` JSON null, `topics.strand` String(10) null | add columns | M5 |

- `LearningSession.session_type` is String(20) [C: `models_learning.py:232`]; `"skills_check"` fits. No schema change there.
- Migrations must be dialect-agnostic, and CI replays them on Postgres [C: `data-model.md:101-111`].
- **No data backfill.** Legacy learners get `effective_profile()` computed on read (§4.6).
- **Prune** (`plan_prune` [C: `helpers/content/_prune.py:101`]): add `SkillsCheckItem` rows whose `item_key` is gone. In-progress `skills_check` sessions: drop removed ids from `seen_item_ids` and `current.asked`, and if `pending_item_id` was removed, clear it (the next step serves another item). Don't delete the session (contrast with the current rule for placement sessions [C: `_prune.py:167`]). `content.md`'s rule "a new table that points at content needs a line in `plan_prune`" applies [C: `content.md:315-316`].
- **Deletion**: `skill_profile` and `placement_engine` are columns on `learners`, so they go with the row. `skills_check` sessions are `LearningSession` rows, already deleted by `_clear_learner` [C: `helpers/roster_ops.py:52`]. Nothing new to add there.

### 8.4 API

`POST /api/skills-check/step`, on `learner_api`, added to `PLACEMENT_ENDPOINTS` [C: `routes/api/__init__.py:32`] so gated learners can call it. Request (all fields optional):

```json
{"action": "start | intake | answer | demo_done | pause | continue | no_tutor | audio_failed_skip",
 "intake_step": "schooling", "intake_value": "1-2",
 "item_id": 41, "answer": "m", "tutor_mark": "yes | no | unsure", "dont_know": false,
 "tiles": ["s", "a", "t"], "response_ms": 3120, "rapid": false,
 "audio": {"plays": 1, "failed": false}}
```

Response: one of

```json
{"kind": "sound_check", "audio_url": "..."}
{"kind": "intake", "step": "home_languages", "multi": true, "max": 3,
 "choices": [{"value": "prs", "label": "دری", "audio_url": "..."}], "helper_text_key": "learner.skills_check.intake.home_languages"}
{"kind": "demo", "format": "photo4", "skill": "en.oral.vocab_core", "audio_url": "...", "item": {"...": "same shape as item, with answer"}}
{"kind": "item", "item_id": 41, "content_type": "multiple_choice | tutor_check | word_build", "practice": false,
 "prompt_audio_url": "...", "options": [{"value": "m", "glyph": "m"}, {"value": "w", "glyph": "w"}],
 "stimulus": null, "criterion": null, "tiles": null, "slots": null, "options_count": 4,
 "progress": {"part": 1, "skills_done": 5, "skills_total": 11}}
{"kind": "practice_feedback", "correct": true, "answer": "m", "next": {"...": "the next payload"}}
{"kind": "part_done", "part": 1, "can_continue": true, "strengths": ["words"]}
{"kind": "done", "starts": [{"strand": "code", "topic_url": "...", "topic_title": "..."}], "strengths": ["numbers", "words"]}
```

- `criterion` is sent only for `tutor_check` items (the helper must see it). `tutor_text` is **never** in the item payload. `POST /api/skills-check/tutor-text {item_id}` returns it only for the current `pending_item_id`, and only after a failed play is reported (`audio.failed = true` was recorded for that item). This stops a literate learner from reading answers in the DOM [I].
- Image and audio URLs: `GET /learner/content-file/<path:key>`, behind the learner gate, serving keys under `content/images/skills/` and `content/audio/` via `get_bucket().send(...)`, with `is_safe_path` checks [C: storage rules `docs/backend/shared-services.md:168-180`]. Volunteers and teachers also need read access (the profile card shows no photos, so learner-only is enough for M4).
- One commit per call, like the current API [C: `map_test.py:49,55`].
- Engine switch: `GET /learner/map` [C: `routes/learner/_dashboard.py:118-125`] renders `skills_check.jx` when `placement_engine_for(current_user) == "skills_check"`, otherwise `map.jx`. `map-intro` shows the helper briefing variant. No new learner URLs, so the onboarding gate and dev-login flags keep working.

`placement_engine_for(learner)`: if `learner.placement_engine` is set, use it. Otherwise `"skills_check"` when `settings.skills_check_mode == "on"`, else `"legacy"`. Under `"off"`, always `"legacy"`, even when the column says otherwise (kill switch). Also `"legacy"` when the audio readiness guard fails (§5.1).

### 8.5 Settings

`settings.py` gains `skills_check_mode: Literal["off", "opt_in", "on"]` read from env `SKILLS_CHECK_MODE`, default `"off"`, invalid values raising `SettingsError` like other settings [C: `settings.py:74-92,95-122`]. Previews: `"opt_in"`. Document it in `docs/operations/deployment.md` with the other env vars [C: `TTS_ENABLED` is documented there].

Teacher opt-in: `helpers/teacher_ops/` gains `set_placement_engine(teacher, learner_id, engine)` (ownership checked inside, commits, raises `Refusal` when the mode is `off`) with a `validate_` twin [C: teacher_ops rules, `shared-services.md:118-140`]. Route `POST /teacher/learners/<id>/placement-engine` maps exceptions the standard way. A teacher may switch only a learner who is not assessed or deferred, or request a re-check for an assessed one.

### 8.6 Dev and preview support

- `routes/base/_dev_login.py`: add `&skills_check=0|part1|1` (none / Part 1 done with a sample partial profile / complete sample profile) and `&engine=legacy|skills_check` (sets `placement_engine`). Document them in the module docstring [C: lines 1-13] and in the CLAUDE.md dev-login line if it lists flags.
- `helpers/preview/seed.py` [C: lines 113-125, 167]: give one preview learner a full sample profile, so `/teacher/learners/<id>` shows the card in PR previews.

---

## 9. Milestones (ordered, independently shippable PRs)

Each milestone follows the hard rules: tests first; `uv run -m pytest` for the covered tests; `uv run ruff check .` and `uv run ty check`; new UI text through `uv run scripts/add_translation_key.py`; PostHog events on new actions; docs that become false fixed in the same PR; a Playwright pass for anything a user sees; PR triage labels (`release:*`, plus `deploy:skip` when a redeploy is pointless).

### M0: Audio works in production (ops prerequisite, not a code PR)

- **Do:** give the `integrated-release` job `ELEVEN_API_KEY` (or move generation elsewhere), redeploy, confirm the release log says ready for ≥95% of spoken texts. Load `/learner/map` on production; the network tab shows MP3 200s, not 404s. Check PostHog `read_aloud_fallback` drops.
- **Who:** someone with deploy and secret rights (the read-only account can't [C: CLAUDE.md]).
- **Acceptance:** release log ≥95% ready; manual check on a cheap Android phone and an iPhone.

### M1: Skill registry, profile model, legacy projection, staff profile card ← **build this first**

**Scope.**
1. `helpers/learning/_skills.py`: the full registry from §3.2, with the constants from §8.1 (`LETTER_SETS`, `SIGHT_WORD_SETS`, `DOMAINS`, `INTAKE_LANGUAGES`, `STRANDS`, `TAXONOMY_VERSION`). Every `label_key` points to a translation key added in this PR.
2. `helpers/learning/_skill_profile.py`: TypedDicts for §4.3, `validate_profile`, `upgrade_profile` (v1 identity plus rename map), `confidence_for`, `project_level` (§4.5), `coarse_profile_from_level` (§4.6), `effective_profile(learner)`, `merge_profiles(old, new)` (newer skill entries replace older per skill; intake fields replace when non-null), `profile_strengths(profile)`. Staleness is applied in a read helper `displayed_confidence(skill, now)`.
3. Model: `Learner.skill_profile` (JSON, nullable) with a field comment like `subject_levels`'s [C: `models.py:143-146`]. Alembic migration (read the generated file; dialect-agnostic).
4. `components/skill_profile_card.jx` in **read-only** form: header, strand rows with pills, letter grid, sight words, domains, intake facts, strengths. **No** next steps (they need M5 tagging) and **no** re-check button (M6). Rendered on teacher learner detail in place of "academic levels" when `effective_profile(learner)` is not None (otherwise the existing block stays), and on volunteer my-partner under the learner card. Legacy-derived profiles show the "from old map test, low confidence" banner.
5. The legacy staircase's `finish` stays as is: legacy learners show coarse profiles via `effective_profile`. Nothing writes `skill_profile` yet except tests and dev-login.
6. `_dev_login.py`: `&skills_check=1` writes a sample full profile (persona C from §4.3) so the card can be checked in a browser. `&skills_check=0` clears it.
7. ADR **0018** "Placement measures skills separately; courses stay banded" (text below). Update ADR 0016's status line to "Partly superseded by ADR 0018 (measurement); bands unchanged".
8. Docs: `docs/backend/data-model.md` (a `skill_profile` bullet next to `subject_levels`: `None` means no profile, never default it; legacy learners get a computed coarse profile), `docs/CONTEXT.md` (new terms: **Skill**, **Strand**, **Skills profile**, **Skills check**, **Tutor-marked item**, **Legacy projection**), `docs/learning/learner-journey.md` (short "Skills profile" subsection: where it lives and how `effective_profile` works).
9. PostHog: `skills_profile_viewed {viewer_role, learner_id, source, profile_source: skills_check|legacy}` fired from the teacher and volunteer routes when the card renders (server-side `capture_event`, `<thing>_<past-tense>` pattern [C: `shared-services.md:192-194`]).

**Tests first.**

`tests/unit/test_skill_profile.py` (`pytestmark = pytest.mark.unit`):
- `test_project_level_is_1_when_letter_sounds_not_emerging`
- `test_project_level_requires_every_lower_condition` (secure grammar but `not_yet` letter sounds → 1)
- `test_coarse_profile_round_trips_every_legacy_level` (parametrised 1..10)
- `test_coarse_profile_never_asserts_not_yet`
- `test_coarse_profile_marks_legacy_basis_and_low_confidence`
- `test_effective_profile_prefers_stored_profile`
- `test_effective_profile_is_none_for_deferred_learner`
- `test_effective_profile_is_none_when_not_assessed`
- `test_effective_profile_ignores_scales_other_than_legacy_scale`
- `test_validate_profile_rejects_unknown_status`
- `test_validate_profile_rejects_correct_above_asked`
- `test_validate_profile_rejects_letter_outside_alphabet`
- `test_upgrade_profile_drops_unknown_skill_with_warning`
- `test_upgrade_profile_applies_taxonomy_rename`
- `test_confidence_high_for_clear_pass_of_five`
- `test_confidence_medium_on_threshold_pass`
- `test_confidence_capped_at_medium_for_tutor_basis`
- `test_confidence_low_for_two_option_emerging`
- `test_displayed_confidence_drops_one_step_after_56_days`
- `test_merge_profiles_newer_skill_replaces_older`
- `test_merge_profiles_keeps_skills_not_in_new_profile`
- `test_profile_strengths_lists_secure_numbers_when_code_not_yet`

`tests/unit/test_skills_registry.py`:
- `test_every_skill_has_known_strand_and_part`
- `test_every_label_key_exists_in_english_translations`
- `test_letter_sets_cover_alphabet_once`
- `test_sight_word_sets_cover_twenty_unique_words`
- `test_intake_languages_have_endonyms`

`tests/web/test_skill_profile_card.py` (`pytestmark = pytest.mark.web`):
- `test_teacher_learner_detail_shows_profile_card_for_profiled_learner`
- `test_teacher_learner_detail_shows_legacy_banner_for_old_placement`
- `test_teacher_learner_detail_keeps_levels_block_when_no_profile`
- `test_volunteer_partner_page_shows_profile_card`
- `test_volunteer_cannot_see_another_volunteers_learner_profile` (use `assert_denied`)
- `test_profile_viewed_event_captured` (fixture `external_events`)

`tests/unit/test_migrations.py` already replays the chain; the new revision must pass it [C: test file exists].

**ADR 0018 text** (save as `docs/adr/0018-placement-measures-skills-separately.md`):

> # Placement measures skills separately; courses stay banded
>
> ADR 0016 put every course on one placement scale and measured it with one staircase, on the view that pre-literacy, phonics, everyday English and grammar are stretches of one ability. For our learners they are not: a teenager can speak English and not read, read Arabic script and know no English, or handle money and multi-digit numbers while knowing no letter sounds. One number misplaces all three, and hides strengths the path doesn't cover.
>
> The decision is that placement produces a **skills profile**: a status (not yet, emerging, secure, not assessed) with confidence per skill, plus item-level detail for letters, sight words and survival vocabulary. Skills are defined in code (`helpers/learning/_skills.py`), not in content. Courses keep their bands on the "English" scale. The profile is **projected** to one scale level by fixed, monotone rules, written to `subject_levels` so every existing reader works, and used for course banding. Starting points per strand come from the profile itself.
>
> Consistent with ADR 0002, the in-progress session and per-answer history are deleted at the end. The profile is an outcome and is kept on the learner. Learners placed before this change get a coarse, low-confidence profile computed on read from their old level. Nothing is backfilled.
>
> Rejected: one staircase per strand as extra placement scales (no item-level detail, no skip logic between strands, and bands on four scales); full IRT adaptive testing (needs a calibrated pool and response data we don't have).
>
> Status: accepted.

**Acceptance criteria.**
- [ ] All tests above pass; ruff and ty clean on touched files; migration replays on Postgres in CI.
- [ ] `/dev/login-as?type=teacher&next=/teacher/learners/<id>` for a learner with `&skills_check=1` shows the card at 1280 px and 375 px. In Arabic UI, glyph cells (letters) are LTR and not mirrored. No console errors (Playwright screenshots).
- [ ] A learner with only `subject_levels={"English": 3}` shows the legacy banner and pills: letter sounds ●, CVC ◐, numbers "not checked".
- [ ] No learner-facing page changes.
- [ ] ADR 0018 added, ADR 0016 status updated, docs bullets updated.

### M2: Item bank and importer

**Scope.** `SkillsCheckItem` model and migration; the `"Skills Check"` entry in `_schema.py` (`SKILLS_CHECK_ENTRY`, keyed entries `("skills_item", item_key)`); validation (§6.2); upsert by `item_key` (all fields refresh on re-import); prune support (§8.3); `spoken_texts()` includes prompts and spoken glyphs; `flask import-questions` prints pool-size warnings; dev sample gets a "Skills Check" entry with ≥1 practice item and ≥5 scored items for each Part 1 core and Part 2 core skill (§6.3 pilot subset; photos as small placeholder webp files under `seed/files/content/images/skills/`, clearly licensed); learner-authenticated `GET /learner/content-file/<path>` (§8.4). `docs/learning/content.md` gets a "Skills check items" section (schema, distractor rules summary, pool table, recorded-audio keys).

**Tests first.** `tests/unit/test_content_import.py` additions: `test_skills_item_with_three_options_is_refused`, `test_skills_item_two_option_skill_needs_two_options`, `test_skills_item_unknown_skill_is_refused`, `test_skills_item_duplicate_key_is_refused`, `test_skills_item_image_needs_alt`, `test_skills_item_option_needs_exactly_one_of_image_or_glyph`, `test_skills_item_target_outside_skill_targets_is_refused`, `test_letter_sound_item_needs_recorded_audio`, `test_word_build_tiles_must_spell_answer`, `test_skill_without_practice_item_is_refused`, `test_thin_skill_pool_warns_but_imports`, `test_reimport_updates_item_by_key`, `test_prune_lists_removed_skills_items`, `test_prune_clears_pending_item_in_skills_check_session`. `tests/unit/test_question_import_audio.py`: `test_spoken_texts_include_skills_check_prompts`. `tests/web/test_media.py`: `test_content_file_requires_learner_login`, `test_content_file_refuses_path_outside_content_prefix`.

**Acceptance.** Dev database imports the sample with no errors and lists warnings for thin pools. Re-importing an unchanged file writes nothing. `--prune` dry run lists removed items. Production `questions.json` without a "Skills Check" entry still imports unchanged (the release must not break).

### M3: Diagnostic engine and API (flag off in production)

**Scope.** `_skills_check.py` (pure routing, §5.4–5.6, §8.2), `_skills_check_test.py` (orchestration), `routes/api/skills_check.py` (§8.4), `PLACEMENT_ENDPOINTS` updated, `Learner.placement_engine` column, `settings.skills_check_mode`, `placement_engine_for`, `teacher_ops.set_placement_engine` plus route and a learner-detail control (a toggle with `t()` text), audio readiness guard, finish writes `skill_profile` (via `merge_profiles`) and `subject_levels` (via `project_level`), session deleted after Part 2 (ADR 0002). PostHog server events from §10.1. `docs/learning/learner-journey.md` placement section rewritten to describe both engines and the switch.

**Tests first.** `tests/unit/test_skills_check_routing.py` (pure, table-driven):
- Blocks: `test_four_option_block_secure_after_four_correct`, `test_four_option_block_stops_after_three_misses_at_start`, `test_four_option_block_three_of_five_is_emerging`, `test_two_option_block_needs_seven_of_eight`, `test_two_option_block_stops_when_seven_unreachable`, `test_thin_pool_settles_by_proportion_with_low_confidence`, `test_dont_know_counts_as_wrong`, `test_three_rapid_guesses_lower_confidence`.
- Sets: `test_letter_sounds_stop_after_first_set_all_wrong`, `test_letter_sounds_continue_past_weak_set_when_cumulative_accuracy_high`, `test_latin_literate_fast_path_secure_at_seven_of_eight`, `test_latin_literate_fast_path_falls_back_without_retesting_letters`, `test_untested_letters_stay_untested`.
- Skip logic: `test_decoding_inferred_not_yet_below_ten_letters`, `test_phonological_skills_not_assessed_without_oral_english`, `test_numbers_part_runs_even_when_all_code_skills_not_yet`, `test_number_words_run_when_oral_vocab_not_yet`, `test_conversation_prior_starts_at_extended_vocab_and_infers_core`, `test_failed_high_start_routes_down`, `test_latin_script_infers_print_concepts_secure`.
- Budget: `test_part_one_budget_settles_remaining_as_not_reached`, `test_budget_cut_mid_skill_settles_on_evidence`.
- Tutor: `test_tutor_skills_not_assessed_in_solo_mode`, `test_not_sure_counts_as_not_correct`, `test_tutor_basis_cannot_raise_code_skill_above_emerging`.
- Determinism: `test_items_served_easy_first_and_never_repeat`.

`tests/unit/test_skills_check_session.py`: `test_start_creates_one_session_per_learner`, `test_reload_reserves_pending_item`, `test_answer_for_non_pending_item_is_ignored`, `test_finish_part_one_opens_gate_and_writes_partial_profile`, `test_finish_part_two_merges_and_deletes_session`, `test_finish_writes_projected_subject_levels`, `test_defer_keeps_session_and_existing_levels`, `test_stale_session_restarts_current_skill_only`.

`tests/web/test_skills_check_api.py`: `test_gated_learner_can_call_skills_check_step`, `test_other_roles_denied`, `test_item_payload_has_no_answer_or_tutor_text`, `test_tutor_text_only_after_audio_failure_for_pending_item`, `test_map_page_serves_legacy_when_mode_off_even_if_learner_opted_in`, `test_map_page_serves_skills_check_for_opted_in_learner`, `test_audio_unready_falls_back_to_legacy`, `test_teacher_can_opt_in_unassessed_learner`, `test_teacher_cannot_opt_in_learner_of_another_teacher`, `test_events_captured_for_start_answer_settle_complete`.

**Acceptance.** With `SKILLS_CHECK_MODE=opt_in` locally, a scripted client completes both parts through the API for each of the four personas (fixture answer patterns). The stored profiles match the expected statuses in §5.6 and validate against the schema. Production behaviour is unchanged with the mode off.

### M4: Learner diagnostic page

**Scope.** `skills_check.jx` with sound check, intake screens, demo and practice, `SkillOptions` (photo/glyph 2×2, 2-option, "I don't know", options locked until the prompt plays, no A–D labels), `TutorSheet`, `WordBuild` (pointer events), helper-reads fallback, pause, part-done and done screens with strength stickers, footstep progress per skill, `map-intro` helper briefing variant, dashboard "Numbers check" card when Part 2 is pending. Client events (§10.1) via `window.analytics.trackEvent`; `trackedFetch` with `flow: "skills_check"` like the current page [C: `map.jx:238-245`]. Home-language instruction audio when available, English otherwise. Translation keys from §10.2. `docs/ui-design/designing-for-learners.md` gets a short "Helper's turn" pattern paragraph (bottom sheet, distinct tone, binary criterion) and the rule "glyph options are always LTR". `docs/learning/learner-journey.md` describes the parts, pause and gate.

**Tests first.** `tests/web/test_learner.py` additions: `test_map_page_renders_skills_check_shell_for_opted_in_learner`, `test_map_intro_shows_helper_briefing_for_skills_check`, `test_dashboard_shows_numbers_check_card_when_part_two_pending`. JX component tests (`tests/unit/test_components_*.py` pattern): `test_skill_options_renders_glyphs_ltr_in_rtl`, `test_skill_options_has_no_letter_labels`, `test_tutor_sheet_has_three_mark_buttons`.

**Playwright flows** (`uv run --with playwright python <script>` in a temp dir, dev server, `/dev/login-as?type=learner&survey=1&map_test=0&engine=skills_check&next=/learner/map-intro`):
1. Persona A path, tutor mode: sound check → intake → Part 1 (choose answers to force early stops) → part-done → "Later" → dashboard shows the Numbers card → return → Part 2 → done screen shows stickers, no numbers or scores.
2. Reload mid-item: the same item comes back (compare `item_id`).
3. Audio failure: block `*.mp3` with route interception → helper strip appears with tutor text; the learner area never shows the prompt words.
4. Solo mode: "No" at I0 → no tutor screens; profile `mode = solo`.
5. Arabic UI at 375 px: grid fits, glyphs not mirrored, no horizontal scroll.
6. Teacher view after completion shows the card with the new profile.
Screenshots at 1280 px and 375 px (plus RTL); console errors checked on each page.

**Acceptance.** All flows pass. Part 1 median time ≤12 min in a pilot of ≥5 real learners (stretch measure, reported after rollout, not blocking merge). No item shows text the learner must read to know what to do.

### M5: Profile → path

**Scope.** Topic `skills`/`targets`/`strand` (schema, validation: unknown skill refused, targets must be in the skill's targets), migration, upsert refresh; `_skill_path.py` (`get_recommended_starts`, `get_gap_queue`, `next_steps`); `get_recommended_start` uses the code-strand start when a stored profile exists; "You know these" badge on topic cards (`components/topic_card.jx`); next-steps section and links on the profile card; learner dashboard "Your map" row. Content PR (bucket): tag production topics per §7.1. Docs: `content.md` topic fields; `learner-journey.md` "Where to start" rewritten.

**Tests first.** `tests/unit/test_skill_path.py`: `test_code_start_is_first_topic_with_unknown_target_letters`, `test_secure_strand_falls_through_to_next_strand`, `test_not_assessed_skills_count_as_not_secure`, `test_gap_queue_orders_not_yet_then_untested_then_likely`, `test_gap_queue_maps_letters_to_topics_by_targets`, `test_letters_without_topic_reported_as_no_lesson_yet`, `test_recommended_start_unchanged_without_stored_profile`. `tests/unit/test_content_import.py`: `test_topic_unknown_skill_is_refused`, `test_topic_targets_outside_skill_are_refused`, `test_topic_skills_refresh_on_reimport`. `tests/web/test_placement_courses.py`: `test_dashboard_recommendation_uses_profile_code_start`.

**Acceptance.** For the persona profiles, starts and gap queues match a hand-written expected table checked into the test. Topic badges never change `completed_lesson_ids` or XP.

### M6: Re-check and lesson evidence

**Scope.** Light re-check (§7.5) with triggers; teacher and volunteer "Re-check" button (`teacher_ops.request_skills_recheck`; a volunteer variant scoped to their own learners); `update_profile_from_lesson` hooked into `record_lesson_completion` before the answer log clears; question `skill`/`target` tags in content (`Question.skill`, `Question.target` columns); profile schema v2 with per-target day stamps and an upgrader; tutor fit feedback prompt on the volunteer page after 2 sessions ("Was the starting point right? too easy / right / too hard").

**Tests first.** `test_recheck_triggered_after_14_days_inactivity`, `test_recheck_uses_unseen_items`, `test_recheck_updates_only_touched_skills`, `test_likely_letter_becomes_known_after_two_days_correct`, `test_known_letter_drops_after_two_later_misses`, `test_skill_secure_from_lessons_needs_two_days_at_80_percent`, `test_upgrade_v1_profile_to_v2`, `test_volunteer_can_request_recheck_only_for_own_learner`.

**Acceptance.** A learner inactive 15 days sees a 2-minute check before their next lesson, and the profile card shows the updated date.

### M7: Default on, retire the legacy staircase

**Scope.** `SKILLS_CHECK_MODE=on` in production after the §11.1 criteria are met. Then, in a later PR: remove the legacy engine (`_placement.py`, `_placement_test.py`, `map.jx`, `/api/map/question`), the Map Test pool, and the `PLACEMENT_CONTENT_TYPES` rule. Change the importer so a scale can be declared without placement questions (the "Skills Check" entry declares `"projects_to": {"scale": "English", "levels": 10}`), since bands require a scale with questions today [C: `content.md:240-244`]. Update ADR 0016 → superseded, ADR 0002 wording (placement session → skills check session), CONTEXT.md (Settle and Placement scale entries), and content.md placement sections.

**Acceptance.** A prune dry run against production content shows only intended removals. No learner loses a placement (their `subject_levels` and profiles are untouched).

---

## 10. Lists

### 10.1 PostHog events

Run `uv run scripts/list_analytics_events.py` before adding events [C: `shared-services.md:192`]. (In this session it failed on a uv version mismatch, so the list was checked by grep: existing map events are `map_started`, `map_answer_submitted`, `map_completed`, `map_skipped`, `map_recommendation_clicked`.) New events, server-side unless marked (client):

| Event | Properties | Fired |
|---|---|---|
| `skills_check_started` | `engine_version`, `mode` (tutor/solo), `entry` (onboarding/dashboard/teacher_request/recheck), `resumed` | first step of a session, or a resume |
| `skills_check_intake_completed` | `mode`, `home_language_count`, `home_languages` (codes), `scripts_read`, `schooling`, `english_speaking`, `keyboard` | end of intake |
| `skills_check_item_answered` | `item_key`, `skill`, `strand`, `content_type`, `difficulty`, `is_correct`, `dont_know`, `rapid`, `response_ms`, `audio_plays`, `audio_failed`, `marked_by` (auto/tutor), `tutor_mark`, `practice` | each answer (practice included, flagged) |
| `skills_check_skill_settled` | `skill`, `status`, `confidence`, `basis`, `reason`, `asked`, `correct` | each settle, including skips |
| `skills_check_part_completed` | `part`, `item_count`, `duration_s`, `mode` | Part 1 or 2 done |
| `skills_check_paused` (client and server) | `part`, `skill`, `item_count` | pause |
| `skills_check_completed` | `item_count`, `duration_s`, `statuses` (skill → status dict), `legacy_level`, `start_topic_ids` | Part 2 done |
| `skills_check_audio_failed` (client) | `item_key`, `kind` (prompt/phoneme/instruction), `fallback` (tutor_read/skipped) | failed play |
| `skills_check_audio_unready` | `ready_ratio` | guard falls back to legacy |
| `skills_check_deferred` | `part`, `item_count` | "I'll do this later" in the new engine (`map_skipped` stays for legacy) |
| `skills_profile_viewed` | `viewer_role`, `learner_id`, `source` (teacher_detail/volunteer_partner/roster), `profile_source` | card render (M1) |
| `skills_next_step_clicked` (client) | `skill`, `topic_id`, `viewer_role` | next-step link (M5) |
| `skills_strength_shown` (client) | `strands` | end screen (M4) |
| `placement_engine_changed` | `learner_id`, `engine`, `by_role` | teacher toggle (M3) |
| `skills_recheck_requested` | `learner_id`, `by_role`, `kind` (light/full) | button (M6) |
| `skills_recheck_completed` | `skills_changed`, `raised`, `lowered`, `trigger` (absence/interval/request) | re-check end (M6) |
| `skills_start_feedback_given` | `fit` (too_easy/right/too_hard), `strand`, `engine` | volunteer feedback (M6) |

`page_viewed` is reused for the new page (`page: "learner_skills_check"`). Nothing personal goes into properties: language codes and categories only, no names [C: redaction rules `shared-services.md:198-201`].

### 10.2 Translation keys (English values)

Add with `uv run scripts/add_translation_key.py <key> "<English>"`, never by hand-editing `translations/*.json` [C: CLAUDE.md]. Do not translate. Keys by milestone:

**M1 (profile card, staff):**
`teacher.skills_profile.title` "Skills profile" · `teacher.skills_profile.checked_on` "Checked {date}" · `teacher.skills_profile.mode_tutor` "With helper" · `teacher.skills_profile.mode_solo` "Without a helper" · `teacher.skills_profile.legacy_banner` "From the old map test. Low confidence: re-check when you can." · `teacher.skills_profile.strengths` "Strengths outside the path" · `teacher.skills_profile.status_secure` "Secure" · `teacher.skills_profile.status_emerging` "Emerging" · `teacher.skills_profile.status_not_yet` "Not yet" · `teacher.skills_profile.status_not_assessed` "Not checked" · `teacher.skills_profile.confidence_low` "low confidence" · `teacher.skills_profile.confidence_medium` "medium confidence" · `teacher.skills_profile.confidence_high` "high confidence" · `teacher.skills_profile.evidence` "{correct} of {asked} correct" · `teacher.skills_profile.letter_grid` "Letter sounds" · `teacher.skills_profile.letter_known` "Known" · `teacher.skills_profile.letter_likely` "Probably known" · `teacher.skills_profile.letter_not_yet` "Not yet" · `teacher.skills_profile.letter_untested` "Not checked" · `teacher.skills_profile.sight_words` "Sight words" · `teacher.skills_profile.domains` "Survival words" · `teacher.skills_profile.intake` "About this learner" · `teacher.skills_profile.languages` "Home languages" · `teacher.skills_profile.scripts` "Reads" · `teacher.skills_profile.schooling` "School" · `teacher.skills_profile.name_writing` "Writes own name" · `teacher.skills_profile.no_profile` "No skills check yet."
Strand labels: `skills.strand.oral` "Oral English" · `skills.strand.print` "Print and letters" · `skills.strand.code` "Reading" · `skills.strand.num` "Numbers".
Skill labels (one per registry entry): `skills.skill.en_oral_vocab_core` "Everyday words (listening)" · `skills.skill.en_oral_vocab_extended` "More words (listening)" · `skills.skill.en_oral_domains` "Survival words" · `skills.skill.en_oral_listening_instructions` "Following instructions" · `skills.skill.en_oral_listening_sentences` "Understanding sentences" · `skills.skill.en_oral_speaking` "Speaking" · `skills.skill.print_concepts` "Letters vs numbers" · `skills.skill.print_letter_shapes` "Letter shapes" · `skills.skill.en_code_letter_sounds` "Letter sounds" · `skills.skill.en_code_letter_sounds_spoken` "Saying letter sounds" · `skills.skill.en_phon_syllables` "Syllables" · `skills.skill.en_phon_initial_sound` "First sounds" · `skills.skill.en_phon_rhyme` "Rhyme" · `skills.skill.en_phon_blending` "Blending sounds" · `skills.skill.en_code_decoding_cvc` "Reading short words" · `skills.skill.en_code_decoding_digraphs` "sh, ch, th words" · `skills.skill.en_code_decoding_long_vowels` "Long vowel words" · `skills.skill.en_code_sight_words` "Sight words" · `skills.skill.en_spelling_cvc` "Spelling short words" · `skills.skill.en_read_sentences` "Reading sentences" · `skills.skill.en_read_passage` "Reading short texts" · `skills.skill.en_grammar_basic` "Grammar: basics" · `skills.skill.en_grammar_present` "Grammar: present" · `skills.skill.en_grammar_past` "Grammar: past" · `skills.skill.num_quantity` "More or less" · `skills.skill.num_numerals_1digit` "Numbers 0–9" · `skills.skill.num_numerals_2digit` "Numbers to 99" · `skills.skill.num_numerals_multidigit` "Big numbers and phone numbers" · `skills.skill.en_num_number_words` "Number words in English" · `skills.skill.num_money` "Money and prices" · `skills.skill.num_time_dates` "Time and dates" · `skills.skill.num_counting` "Counting aloud".
Domains: `skills.domain.self_greetings` "Me and greetings" · `skills.domain.body_health` "Body and health" · `skills.domain.school_classroom` "School" · `skills.domain.food_shopping` "Food and shopping" · `skills.domain.transport_places` "Transport and places" · `skills.domain.time_days` "Time and days" · `skills.domain.home_family` "Home and family" · `skills.domain.help_safety` "Help and safety".
Intake values (staff display): `skills.intake.schooling_none` "No school" · `skills.intake.schooling_1_2` "1–2 years" · `skills.intake.schooling_3_5` "3–5 years" · `skills.intake.schooling_6_plus` "6+ years" · `skills.intake.writing_fluent` "Fluently" · `skills.intake.writing_slow` "Slowly" · `skills.intake.writing_cannot` "Not yet" · `skills.intake.script_none` "No script yet".

**M3:** `teacher.learner_detail.engine_label` "Map test version" · `teacher.learner_detail.engine_legacy` "Classic map test" · `teacher.learner_detail.engine_skills_check` "Skills check (new)" · `teacher.learner_detail.engine_saved` "Saved."

**M4 (learner page; the helper reads the text, the learner hears the voice):**
`learner.skills_check.title` "Your map" · `learner.skills_check.sound_check` "Can you hear me? Tap the ear." · `learner.skills_check.no_sound_helper` "No sound? Turn the volume up, or let the helper read aloud." · `learner.skills_check.helper_reads` "Helper reads aloud" · `learner.skills_check.need_helper` "Ask your helper to do this with you." · `learner.skills_check.dont_know` "I don't know" · `learner.skills_check.next` "Next" · `learner.skills_check.replay` "Listen again" · `learner.skills_check.pause` "Take a break" · `learner.skills_check.paused_title` "Good work. Rest for a bit." · `learner.skills_check.resume` "Keep going" · `learner.skills_check.part1_name` "Words and letters" · `learner.skills_check.part2_name` "Numbers" · `learner.skills_check.part_done_title` "Great, part done!" · `learner.skills_check.continue_part2` "Do numbers now" · `learner.skills_check.later` "Later" · `learner.skills_check.done_title` "Here is your map!" · `learner.skills_check.start_here` "Start here" · `learner.skills_check.strength_words` "You know lots of English words!" · `learner.skills_check.strength_letters` "You know many letters!" · `learner.skills_check.strength_reading` "You can read!" · `learner.skills_check.strength_numbers` "You know your numbers!" · `learner.skills_check.practice_good` "Yes, that's it!" · `learner.skills_check.practice_try` "Let's look again." · `learner.skills_check.helper_turn` "Helper's turn" · `learner.skills_check.mark_yes` "Said it" · `learner.skills_check.mark_no` "Not yet" · `learner.skills_check.mark_unsure` "Not sure" · `learner.skills_check.no_helper_now` "No helper now" · `learner.skills_check.read_this` "Read this aloud:" · `learner.skills_check.slow_down` "Slow down. Listen first." · `learner.skills_check.option_label` "Picture {n} of {total}".
Intake (helper text): `learner.skills_check.intake.helper_present` "Are you sitting with your learner now?" · `.home_languages` "Which languages does your learner speak at home? Choose up to 3." · `.scripts` "Which of these can your learner read?" · `.scripts_none` "None of these" · `.name_writing` "Ask them to write their name on paper, in any language. How did it go?" · `.schooling` "How many years of school?" · `.english` "Chat for a minute in English. How much do they speak?" · `.english_none` "None" · `.english_words` "A few words" · `.english_sentences` "Simple sentences" · `.english_conversation` "Conversation" · `.keyboard` "Have they typed on a phone keyboard before?" · `.yes` "Yes" · `.a_bit` "A bit" · `.no` "No". (Each of these keys is prefixed `learner.skills_check.intake.`.)
Helper briefing on map-intro: `learner.map_intro.helper_title` "Helper, before you start" · `learner.map_intro.helper_rule_answer` "Don't say or mouth the answer." · `learner.map_intro.helper_rule_once` "One try per question. Mark it straight away." · `learner.map_intro.helper_rule_unsure` "'Not sure' is fine." · `learner.map_intro.helper_rule_dont_know` "Tell them 'I don't know' is OK to tap."
Dashboard: `learner.dashboard.numbers_check_title` "Numbers check" · `learner.dashboard.numbers_check_desc` "5 minutes with your helper."
Tutor criteria are content (`criterion` in `questions.json`), not translation keys.

**M5:** `learner.dashboard.your_map` "Your map" · `learner.topic.you_know_these` "You know these" · `teacher.skills_profile.next_steps` "Next steps" · `teacher.skills_profile.no_lesson_yet` "No lesson yet: practise with your helper" · plus one key per next-step template in `next_steps()`: `skills.next.letters_start_set` "Start letter sounds at set {set}: {letters}." · `skills.next.review_letters` "Review {letters}." · `skills.next.number_words` "Teach English number words. Counting is already secure." · `skills.next.script_transfer` "Reads {script}: move faster through letter shapes." · `skills.next.recheck_speaking` "Speaking wasn't checked. Re-check with a helper." · `skills.next.oral_first` "Start with listening and speaking topics."

**M6:** `teacher.skills_profile.recheck` "Re-check" · `teacher.skills_profile.recheck_requested` "Re-check requested. It runs before the next lesson." · `learner.skills_check.recheck_title` "Quick check" · `volunteer.my_partner.start_fit_question` "Was the starting point right?" · `volunteer.my_partner.start_fit_easy` "Too easy" · `volunteer.my_partner.start_fit_right` "About right" · `volunteer.my_partner.start_fit_hard` "Too hard".

Spoken interface lines that need AI voice go in `SPOKEN_UI_KEYS` [C: `helpers/audio_cache.py:42`]: the sound check, `dont_know`, `practice_good`, `practice_try`, `part_done_title`, `done_title`, the strength lines and `slow_down`.

### 10.3 Docs to update (by milestone)

| Doc | Change | Milestone |
|---|---|---|
| `docs/adr/0018-placement-measures-skills-separately.md` | new | M1 |
| `docs/adr/0016-…` | status line: partly superseded | M1, then superseded in M7 |
| `docs/CONTEXT.md` | Skill, Strand, Skills profile, Skills check, Tutor-marked item, Legacy projection; later amend Settle and Placement scale | M1, M7 |
| `docs/backend/data-model.md` | `skill_profile` bullet; placement detail bullet mentions the profile | M1 |
| `docs/learning/README.md` | "takes an adaptive placement test once and gets a suggested course" → profile and per-strand starts | M3 |
| `docs/learning/learner-journey.md` | Skills profile (M1); placement section, both engines (M3); parts, pause, gate (M4); "Where to start" (M5); re-check (M6) | M1–M6 |
| `docs/learning/content.md` | "Skills check items" section (M2); topic `skills`/`targets`/`strand` (M5); question `skill`/`target` (M6); placement sections (M7) | M2, M5–M7 |
| `docs/ui-design/designing-for-learners.md` | Helper's turn pattern; glyph options LTR; no A–D labels in tests | M4 |
| `docs/operations/deployment.md` | `SKILLS_CHECK_MODE` env var | M3 |
| `docs/adr/0002-…` | wording: the skills check session is deleted the same way | M7 |
| `routes/base/_dev_login.py` docstring and CLAUDE.md dev-login line | new flags | M1, M3 |

---

## 11. Rollout, evaluation and data

### 11.1 Rollout

1. **M1–M3 ship with `SKILLS_CHECK_MODE=off`.** Staff see coarse profiles from old levels; learners see nothing new.
2. **Opt-in pilot** (`opt_in`): one teacher switches 5–10 *new* learners to the skills check. Run it *with* the programme team present for the first 3 administrations. Collect: Part 1 and 2 durations, audio failure rate, volunteer feedback on fit after 2 sessions, the teacher's judgement of the profile card.
3. **Comparison** (honest framing): a randomised A/B isn't meaningful at programme size (tens of learners) [I]. Compare descriptively: (a) fit feedback, too easy / right / too hard, for opted-in vs legacy learners over the same weeks; (b) first-week first-try accuracy on recommended topics (target band 70–90%: too high means placed low, too low means placed high) [I]; (c) Part 1 completion rate.
4. **Go-on criteria** for `on` [I]: Part 1 completion ≥90% of starts; median Part 1 ≤12 min; audio failure <2% of plays; "about right" fit ≥ the legacy rate; no unresolved P1 bugs on phones.
5. **Retire legacy (M7)** after 4 weeks at `on` without rollback.

Kill switch: setting the env var to `off` serves the legacy test to everyone not yet assessed. In-progress skills-check sessions stay resumable once switched back on.

### 11.2 Item calibration later

Item statistics come from PostHog `skills_check_item_answered` events (`item_key`, `is_correct`, `response_ms`): classical difficulty (p-value) per item and per persona band, and distractor analysis if `answer` is included as an option value (category data, not personal). That avoids keeping per-learner response rows in the database. IRT calibration needs a few hundred administrations [E: EuLeApp calibrated 183 items on 307 children], so it is out of scope for now.

### 11.3 Data deletion and retention (ADR 0002)

- The **session** (`LearningSession(session_type="skills_check")`) is deleted after Part 2, and by `_clear_learner` when a learner is deleted [C: `roster_ops.py:52`]. This is ADR 0002 applied to the new engine.
- The **profile** is an outcome kept on `learners.skill_profile`. It holds statuses, counts, item-level known/not-yet lists, intake facts, and at most 10 short spelling attempts. It holds no per-question answer history, no timestamps per answer, and no free text from the learner or tutor [I].
- **PostHog** item events are per (hashed) user and already exist for the legacy test (`map_answer_submitted` sends `question_id` and `is_correct` [C: `map_test.py:69-75`]). Deleting a learner doesn't delete PostHog events today. That is unchanged and should be noted in the privacy page review (§12, decision 6).
- Intake contains **home language and literacy**. These are personal, potentially sensitive data about minors (refugee background inferable). They are visible only to the learner's teacher and matched volunteer, never in analytics beyond language codes, and are deleted with the learner [I; decision 6].

---

## 12. Open decisions for the programme team, and risks

### 12.1 Decisions (owner: programme team unless noted)

1. **Target language** (English only / English plus Greek oral survival / Greek track) [E: report "English vs Greek"]. The design is ready for a Greek oral strand (`el.oral.*`), but item authoring and recorded Greek audio are content work. If Greek oral is chosen, add `el.oral.vocab_core`, `el.oral.listening_instructions` and `el.oral.speaking` to Part 1 and budget +10 items.
2. **Which home languages get recorded instruction audio first.** Suggest the top 3 from The Home Project's intake data. Without data, Dari, Pashto and Arabic is a guess [I].
3. **Tutor role.** Are volunteers briefed and willing to mark speaking and letter production? If not, ship tutor skills off (`no_tutor`) and rely on receptive items.
4. **Photo sourcing and licence.** Commission or source (for example Pexels, licence allows commercial use) about 250 photos of teens and adults in Athens settings. Agree who owns them and whether they live in the bucket (proprietary content) or in the repo.
5. **Survey vs intake.** Fold the survey's language question into the intake (and fix its missing Farsi/Dari/Pashto/Urdu [C: current_app_content.md §7])?
6. **Data protection.** Agree that intake facts (languages, literacy, schooling) may be stored for minors, who can see them, and update the privacy notice. Decide whether deleted learners' PostHog events must also be deleted.
7. **Re-check cadence**: 6 weeks and >14 days absence are inferences. Adjust to the real meeting frequency [E: report open question 3].
8. **Letters j q v w x y z**: commission the missing sound topic, so the gap queue has somewhere to send learners.

### 12.2 Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Production audio still silent (0/1990) | high today | the test asks non-readers to read | M0 first; readiness guard (§5.1); helper-reads mode |
| Thresholds and timings not validated for this population | certain | misplacement | Err low; re-checks; lesson evidence; PostHog calibration; thresholds in the registry, not scattered |
| Tutor leniency or prompting | medium | inflated speaking and letter results | Binary criteria, briefing, medium-confidence cap, receptive cross-check, leniency analytics (§5.7) |
| Item bank authoring (≈370 new items, photos, recorded audio) | high | delays M4 | Pilot subset of about 230 items (§6.3); thin pools degrade gracefully |
| Photo ambiguity or cultural mismatch | medium | noisy items | Author review by programme staff and 2 learners; replace items with p-value <0.3 or >0.95 after the pilot |
| Teen register: test feels childish | medium | disengagement | Adult/teen photos, no nursery vocabulary, calm adult voice |
| Fatigue and anxiety | medium | drop-off | Two parts, pause, no timers, strengths framing, budgets |
| Learner reads answers from DOM or `tutor_text` | low | inflated results | No answer key client-side; `tutor_text` only after audio failure for the pending item |
| Profile overwhelms volunteers | medium | card ignored | Next steps first, details collapsed below; measure `skills_next_step_clicked` |
| Scope creep into a full CAT | low | delay | ADR 0018 rejects IRT for now |
| Coarse legacy profiles read as real | medium | wrong teaching | "Low confidence: from old map test" banner; `not_yet` never asserted from legacy |

---

## Appendix A: sample items (one or more per skill, for authors to copy)

Image keys are illustrative; `alt` text describes the intended photo. All photos show teens or adults in realistic settings.

```json
[
  {"item_key": "print.concepts.letter-vs-digit.1", "skill": "print.concepts", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": "Tap the letter.", "tutor_text": "Learner hears 'Tap the letter.' Answer: m (not 7).",
   "options": [{"value": "m", "glyph": "m"}, {"value": "7", "glyph": "7"}], "answer": "m"},
  {"item_key": "print.concepts.letter-vs-arabic.1", "skill": "print.concepts", "difficulty": 2, "content_type": "multiple_choice",
   "prompt": "Tap the English letter.", "tutor_text": "Answer: s (not the Arabic letter س).",
   "options": [{"value": "s", "glyph": "s"}, {"value": "seen", "glyph": "س"}], "answer": "s"},

  {"item_key": "print.shapes.b-mirror.1", "skill": "print.letter_shapes", "difficulty": 2, "content_type": "multiple_choice",
   "prompt": "Find the same one.", "stimulus": {"glyph": "b"}, "tutor_text": "Shown 'b'. Answer: b.",
   "options": [{"value": "b", "glyph": "b"}, {"value": "d", "glyph": "d"}, {"value": "p", "glyph": "p"}, {"value": "q", "glyph": "q"}], "answer": "b"},
  {"item_key": "print.shapes.upper-lower-g.1", "skill": "print.letter_shapes", "difficulty": 3, "content_type": "multiple_choice",
   "prompt": "Find the small one that matches.", "stimulus": {"glyph": "G"}, "tutor_text": "Shown 'G'. Answer: g.",
   "options": [{"value": "g", "glyph": "g"}, {"value": "q", "glyph": "q"}, {"value": "c", "glyph": "c"}, {"value": "j", "glyph": "j"}], "answer": "g"},

  {"item_key": "oral.core.bread.1", "skill": "en.oral.vocab_core", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": "Bread. Tap the bread.", "tutor_text": "Answer: bread.", "domain": "food_shopping", "target": "bread",
   "options": [{"value": "bread", "image": "skills/photos/bread.webp", "alt": "a loaf of bread"},
               {"value": "bus", "image": "skills/photos/bus.webp", "alt": "a city bus"},
               {"value": "shoes", "image": "skills/photos/shoes.webp", "alt": "a pair of trainers"},
               {"value": "door", "image": "skills/photos/door.webp", "alt": "a door"}], "answer": "bread"},
  {"item_key": "oral.ext.queue.1", "skill": "en.oral.vocab_extended", "difficulty": 2, "content_type": "multiple_choice",
   "prompt": "A queue. Tap the queue.", "tutor_text": "Answer: people standing in a queue.", "domain": "food_shopping", "target": "queue",
   "options": [{"value": "queue", "image": "skills/photos/queue.webp", "alt": "people waiting in a line at a counter"},
               {"value": "crowd", "image": "skills/photos/crowd.webp", "alt": "a crowd in a square"},
               {"value": "team", "image": "skills/photos/team.webp", "alt": "a football team"},
               {"value": "class", "image": "skills/photos/class.webp", "alt": "students in a classroom"}], "answer": "queue"},
  {"item_key": "oral.domain.pharmacy.1", "skill": "en.oral.domains", "difficulty": 2, "content_type": "multiple_choice",
   "prompt": "Where do you buy medicine?", "tutor_text": "Answer: pharmacy.", "domain": "body_health", "target": "pharmacy",
   "options": [{"value": "pharmacy", "image": "skills/photos/pharmacy.webp", "alt": "a Greek pharmacy with a green cross"},
               {"value": "bakery", "image": "skills/photos/bakery.webp", "alt": "a bakery counter"},
               {"value": "kiosk", "image": "skills/photos/kiosk.webp", "alt": "a street kiosk"},
               {"value": "bus_stop", "image": "skills/photos/bus-stop.webp", "alt": "a bus stop"}], "answer": "pharmacy"},

  {"item_key": "oral.instr.turn-left.1", "skill": "en.oral.listening_instructions", "difficulty": 2, "content_type": "multiple_choice",
   "prompt": "Turn left.", "tutor_text": "Answer: arrow pointing left.", "domain": "transport_places",
   "options": [{"value": "left", "glyph": "⬅"}, {"value": "right", "glyph": "➡"}, {"value": "up", "glyph": "⬆"}, {"value": "down", "glyph": "⬇"}], "answer": "left"},
  {"item_key": "oral.instr.open-book.1", "skill": "en.oral.listening_instructions", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": "Open your book.", "tutor_text": "Answer: hands opening a book.", "domain": "school_classroom",
   "options": [{"value": "open_book", "image": "skills/photos/open-book.webp", "alt": "hands opening a book"},
               {"value": "close_door", "image": "skills/photos/close-door.webp", "alt": "a hand closing a door"},
               {"value": "sit_down", "image": "skills/photos/sit-down.webp", "alt": "a teen sitting down on a chair"},
               {"value": "write", "image": "skills/photos/write.webp", "alt": "a hand writing with a pen"}], "answer": "open_book"},
  {"item_key": "oral.sent.raining.1", "skill": "en.oral.listening_sentences", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": "It's raining. He needs an umbrella.", "tutor_text": "Answer: man with umbrella in rain.", "domain": "time_days",
   "options": [{"value": "umbrella", "image": "skills/photos/rain-umbrella.webp", "alt": "a young man holding an umbrella in the rain"},
               {"value": "sunny", "image": "skills/photos/sunny-beach.webp", "alt": "people on a sunny beach"},
               {"value": "sleep", "image": "skills/photos/sleeping.webp", "alt": "a teen asleep in bed"},
               {"value": "eat", "image": "skills/photos/eating.webp", "alt": "friends eating at a table"}], "answer": "umbrella"},

  {"item_key": "oral.speak.name.1", "skill": "en.oral.speaking", "difficulty": 1, "content_type": "tutor_check",
   "prompt": "What's your name?", "tutor_text": "Ask: What's your name?",
   "criterion": "✓ = says their name, with or without 'My name is'. ✗ = no answer, or answers in another language only."},
  {"item_key": "oral.speak.again.1", "skill": "en.oral.speaking", "difficulty": 3, "content_type": "tutor_check",
   "prompt": null, "tutor_text": "Say quickly in English: 'The bus to Piraeus leaves from platform two.' Then wait.",
   "criterion": "✓ = asks you to repeat in English ('Again, please', 'Sorry?', 'Repeat'). ✗ = silence, a nod, or another language."},

  {"item_key": "code.ls.m.1", "skill": "en.code.letter_sounds", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": null, "prompt_audio": "phonemes/m.mp3", "target": "m",
   "tutor_text": "Say the sound /m/ (a hum: 'mmm', not 'em'). Answer: m.",
   "options": [{"value": "m", "glyph": "m"}, {"value": "w", "glyph": "w"}, {"value": "n", "glyph": "n"}, {"value": "s", "glyph": "s"}], "answer": "m"},
  {"item_key": "code.ls.b.1", "skill": "en.code.letter_sounds", "difficulty": 2, "content_type": "multiple_choice",
   "prompt": null, "prompt_audio": "phonemes/b.mp3", "target": "b",
   "tutor_text": "Say a short /b/ (no 'buh'). Answer: b.",
   "options": [{"value": "b", "glyph": "b"}, {"value": "d", "glyph": "d"}, {"value": "p", "glyph": "p"}, {"value": "t", "glyph": "t"}], "answer": "b"},

  {"item_key": "phon.syl.computer.1", "skill": "en.phon.syllables", "difficulty": 2, "content_type": "multiple_choice",
   "prompt": "Computer. Com-pu-ter. How many beats?", "tutor_text": "Answer: 3 dots.",
   "options": [{"value": "1", "glyph": "●"}, {"value": "2", "glyph": "●●"}, {"value": "3", "glyph": "●●●"}, {"value": "4", "glyph": "●●●●"}], "answer": "3"},
  {"item_key": "phon.init.s.1", "skill": "en.phon.initial_sound", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": "Which one starts with sss?", "prompt_audio": "prompts/starts-with-s.mp3", "tutor_text": "Answer: sun. (Others: bus, phone, bread.)",
   "options": [{"value": "sun", "image": "skills/photos/sun.webp", "alt": "the sun in a blue sky"},
               {"value": "bus", "image": "skills/photos/bus.webp", "alt": "a city bus"},
               {"value": "phone", "image": "skills/photos/phone.webp", "alt": "a phone"},
               {"value": "bread", "image": "skills/photos/bread.webp", "alt": "a loaf of bread"}], "answer": "sun"},
  {"item_key": "phon.rhyme.cat.1", "skill": "en.phon.rhyme", "difficulty": 2, "content_type": "multiple_choice",
   "prompt": "Cat. Which one sounds like cat?", "tutor_text": "Answer: hat. Distractors share the first sound: car, cup, key.",
   "options": [{"value": "hat", "image": "skills/photos/cap-hat.webp", "alt": "a woolly hat"},
               {"value": "car", "image": "skills/photos/car.webp", "alt": "a car"},
               {"value": "cup", "image": "skills/photos/cup.webp", "alt": "a cup"},
               {"value": "key", "image": "skills/photos/key.webp", "alt": "a key"}], "answer": "hat"},
  {"item_key": "phon.blend.bus.1", "skill": "en.phon.blending", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": null, "prompt_audio": "blend/bus.mp3", "tutor_text": "Say slowly /b/ … /u/ … /s/. Answer: bus.",
   "options": [{"value": "bus", "image": "skills/photos/bus.webp", "alt": "a city bus"},
               {"value": "bed", "image": "skills/photos/bed.webp", "alt": "a bed"},
               {"value": "sun", "image": "skills/photos/sun.webp", "alt": "the sun"},
               {"value": "cup", "image": "skills/photos/cup.webp", "alt": "a cup"}], "answer": "bus"},

  {"item_key": "code.cvc.pig.1", "skill": "en.code.decoding_cvc", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": "Pig. Tap the word pig.", "tutor_text": "Answer: the written word 'pig'.", "target": "pig",
   "options": [{"value": "pig", "glyph": "pig"}, {"value": "peg", "glyph": "peg"}, {"value": "dig", "glyph": "dig"}, {"value": "pin", "glyph": "pin"}], "answer": "pig"},
  {"item_key": "code.cvc.word-to-photo.bed.1", "skill": "en.code.decoding_cvc", "difficulty": 2, "content_type": "multiple_choice",
   "prompt": "Read the word. Tap the picture.", "stimulus": {"glyph": "bed"}, "tutor_text": "Word shown: bed. Answer: bed photo.", "target": "bed",
   "options": [{"value": "bed", "image": "skills/photos/bed.webp", "alt": "a bed"},
               {"value": "bag", "image": "skills/photos/bag.webp", "alt": "a backpack"},
               {"value": "bus", "image": "skills/photos/bus.webp", "alt": "a city bus"},
               {"value": "red", "image": "skills/photos/red-shirt.webp", "alt": "a red T-shirt"}], "answer": "bed"},
  {"item_key": "code.digraph.shop.1", "skill": "en.code.decoding_digraphs", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": "Read the word. Tap the picture.", "stimulus": {"glyph": "shop"}, "tutor_text": "Word: shop. Answer: shop front.", "target": "shop",
   "options": [{"value": "shop", "image": "skills/photos/shop.webp", "alt": "a shop front"},
               {"value": "chips", "image": "skills/photos/chips.webp", "alt": "chips"},
               {"value": "ship", "image": "skills/photos/ferry.webp", "alt": "a ferry at Piraeus"},
               {"value": "sock", "image": "skills/photos/socks.webp", "alt": "socks"}], "answer": "shop"},
  {"item_key": "code.long.train.1", "skill": "en.code.decoding_long_vowels", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": "Read the word. Tap the picture.", "stimulus": {"glyph": "train"}, "tutor_text": "Word: train.", "target": "train",
   "options": [{"value": "train", "image": "skills/photos/metro-train.webp", "alt": "an Athens metro train"},
               {"value": "tree", "image": "skills/photos/tree.webp", "alt": "a tree"},
               {"value": "rain", "image": "skills/photos/rain.webp", "alt": "rain on a window"},
               {"value": "tram", "image": "skills/photos/tram.webp", "alt": "a tram"}], "answer": "train"},
  {"item_key": "code.sight.was.1", "skill": "en.code.sight_words", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": "Was. Tap the word was.", "tutor_text": "Answer: was.", "target": "was",
   "options": [{"value": "was", "glyph": "was"}, {"value": "saw", "glyph": "saw"}, {"value": "has", "glyph": "has"}, {"value": "wax", "glyph": "wax"}], "answer": "was"},

  {"item_key": "spell.cvc.sat.1", "skill": "en.spelling.cvc", "difficulty": 1, "content_type": "word_build",
   "prompt": "Sat. Make the word sat.", "tutor_text": "Answer: s-a-t.", "target": "sat",
   "tiles": ["s", "a", "t", "p", "m"], "slots": 3, "answer": "sat"},

  {"item_key": "read.sent.boy-bus.1", "skill": "en.read.sentences", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": "Read it. Tap the picture.", "stimulus": {"glyph": "The man is on the bus."},
   "tutor_text": "Sentence: The man is on the bus. Answer: man sitting on a bus.",
   "options": [{"value": "on_bus", "image": "skills/photos/man-on-bus.webp", "alt": "a man sitting on a bus"},
               {"value": "at_stop", "image": "skills/photos/man-at-stop.webp", "alt": "a man waiting at a bus stop"},
               {"value": "in_shop", "image": "skills/photos/man-in-shop.webp", "alt": "a man in a shop"},
               {"value": "on_bike", "image": "skills/photos/man-on-bike.webp", "alt": "a man on a bike"}], "answer": "on_bus"},
  {"item_key": "read.passage.ali-shop.q1", "skill": "en.read.passage", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": "Read it. Then answer.", "stimulus": {"glyph": "Ali has a bag. He gets milk and bread at the shop. The shop is next to the bus stop."},
   "prompt_audio": null, "tutor_text": "Question: What does Ali get? Answer: milk and bread.",
   "options": [{"value": "milk_bread", "glyph": "milk and bread"}, {"value": "a_bag", "glyph": "a bag"},
               {"value": "a_bus", "glyph": "a bus"}, {"value": "a_cat", "glyph": "a cat"}], "answer": "milk_bread"},
  {"item_key": "grammar.basic.she-is.1", "skill": "en.grammar.basic", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": "She ___ my friend.", "tutor_text": "Answer: is.",
   "options": [{"value": "am", "glyph": "am"}, {"value": "are", "glyph": "are"}, {"value": "is", "glyph": "is"}, {"value": "be", "glyph": "be"}], "answer": "is"},

  {"item_key": "num.qty.18-23.1", "skill": "num.quantity", "difficulty": 2, "content_type": "multiple_choice",
   "prompt": "Which has more? Tap it.", "tutor_text": "Left: 18 dots. Right: 23 dots. Answer: right.",
   "options": [{"value": "18", "image": "skills/dots/18.svg", "alt": "18 dots"}, {"value": "23", "image": "skills/dots/23.svg", "alt": "23 dots"}], "answer": "23"},
  {"item_key": "num.1d.7.1", "skill": "num.numerals_1digit", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": "Tap the one that matches.", "stimulus": {"glyph": "7"}, "tutor_text": "Shown 7. Answer: 7 dots.",
   "options": [{"value": "7", "image": "skills/dots/7.svg", "alt": "7 dots"}, {"value": "1", "image": "skills/dots/1.svg", "alt": "1 dot"},
               {"value": "4", "image": "skills/dots/4.svg", "alt": "4 dots"}, {"value": "9", "image": "skills/dots/9.svg", "alt": "9 dots"}], "answer": "7"},
  {"item_key": "num.1d.eastern-7.1", "skill": "num.numerals_1digit", "difficulty": 2, "content_type": "multiple_choice", "target": "eastern_arabic",
   "prompt": "Tap the same number.", "stimulus": {"glyph": "٧"}, "tutor_text": "Shown ٧ (Eastern Arabic 7). Answer: 7.",
   "options": [{"value": "7", "glyph": "7"}, {"value": "2", "glyph": "2"}, {"value": "6", "glyph": "6"}, {"value": "8", "glyph": "8"}], "answer": "7"},
  {"item_key": "num.2d.biggest.1", "skill": "num.numerals_2digit", "difficulty": 2, "content_type": "multiple_choice",
   "prompt": "Tap the biggest number.", "tutor_text": "Answer: 91.",
   "options": [{"value": "19", "glyph": "19"}, {"value": "91", "glyph": "91"}, {"value": "39", "glyph": "39"}, {"value": "13", "glyph": "13"}], "answer": "91"},
  {"item_key": "num.md.same-phone.1", "skill": "num.numerals_multidigit", "difficulty": 2, "content_type": "multiple_choice",
   "prompt": "Tap the same number.", "stimulus": {"glyph": "697 245 1308"}, "tutor_text": "Answer: 697 245 1308.",
   "options": [{"value": "a", "glyph": "697 245 1308"}, {"value": "b", "glyph": "697 254 1308"},
               {"value": "c", "glyph": "697 245 1380"}, {"value": "d", "glyph": "679 245 1308"}], "answer": "a"},
  {"item_key": "num.words.fifteen.1", "skill": "en.num.number_words", "difficulty": 2, "content_type": "multiple_choice",
   "prompt": "Fifteen. Tap fifteen.", "tutor_text": "Answer: 15.", "target": "15",
   "options": [{"value": "15", "glyph": "15"}, {"value": "50", "glyph": "50"}, {"value": "51", "glyph": "51"}, {"value": "5", "glyph": "5"}], "answer": "15"},
  {"item_key": "num.money.2-50.1", "skill": "num.money", "difficulty": 1, "content_type": "multiple_choice",
   "prompt": "Two euros fifty. Tap two euros fifty.", "tutor_text": "Answer: €2.50.",
   "options": [{"value": "2.50", "glyph": "€2.50"}, {"value": "25.00", "glyph": "€25.00"}, {"value": "0.25", "glyph": "€0.25"}, {"value": "2.05", "glyph": "€2.05"}], "answer": "2.50"},
  {"item_key": "num.money.coins-3.1", "skill": "num.money", "difficulty": 2, "content_type": "multiple_choice",
   "prompt": "Which coins make this price?", "stimulus": {"glyph": "€3.00"}, "tutor_text": "Answer: €2 coin + €1 coin.",
   "options": [{"value": "2+1", "image": "skills/coins/2-1.webp", "alt": "a 2 euro coin and a 1 euro coin"},
               {"value": "2+0.5", "image": "skills/coins/2-050.webp", "alt": "a 2 euro coin and a 50 cent coin"},
               {"value": "1+1", "image": "skills/coins/1-1.webp", "alt": "two 1 euro coins"},
               {"value": "2+2", "image": "skills/coins/2-2.webp", "alt": "two 2 euro coins"}], "answer": "2+1"},
  {"item_key": "num.time.8-30.1", "skill": "num.time_dates", "difficulty": 2, "content_type": "multiple_choice",
   "prompt": "Tap the clock that matches.", "stimulus": {"glyph": "8:30"}, "tutor_text": "Answer: analog clock at half past eight.",
   "options": [{"value": "8:30", "image": "skills/clocks/0830.svg", "alt": "clock at half past eight"},
               {"value": "6:40", "image": "skills/clocks/0640.svg", "alt": "clock at twenty to seven (hands swapped)"},
               {"value": "8:00", "image": "skills/clocks/0800.svg", "alt": "clock at eight o'clock"},
               {"value": "3:30", "image": "skills/clocks/0330.svg", "alt": "clock at half past three"}], "answer": "8:30"},
  {"item_key": "num.count.12.1", "skill": "num.counting", "difficulty": 1, "content_type": "tutor_check",
   "stimulus": {"image": "skills/photos/12-oranges.webp"}, "prompt": null,
   "tutor_text": "Ask them to count the oranges aloud, in any language, pointing at each one.",
   "criterion": "✓ = points at each orange once and ends on 12 (any language). ✗ = skips or double-counts, or stops early."}
]
```

Practice items copy the same shape with `"practice": true` and an easy target (for example `oral.core.water.practice`).

## Appendix B: mapping of the 108 current placement items

All multiple-choice items have 3 options, so every reused item needs at least a 4th option. "Rewrite" = new format (audio + photos or glyph options, new prompt). "Light edit" = keep the text, add an option, fix the register. Verified against the production file this session [C].

| Old level | Items (verbatim stems abbreviated) | → New skill | Action |
|---|---|---|---|
| 1 | Tap the cat / dog / fish / apple / bus / book / sun / ball / hand (9) | en.oral.vocab_core | Rewrite ×9: photos, teen register (replace cat/dog/ball with phone/shoes/doctor) |
| 1 | Tap red / blue / green (3) | en.oral.vocab_core (difficulty 2) | Rewrite ×3 |
| 1 | Tap two stars / three apples / the number four / the number one (4) | en.num.number_words | Rewrite ×4 |
| 2 | Which letter does sun / dog / moon / pig / fish start with? (5) | en.code.letter_sounds (targets s, d, m, p, f) | Rewrite ×5 as "hear /s/ → tap s" with recorded phonemes |
| 2 | Which one starts like bus / cat / snake? (3) | en.phon.initial_sound | Rewrite ×3 (photos, 4 options) |
| 2 | Tap the letter G / M; Find b (3) | print.letter_shapes | Rewrite ×3 (upper→lower match; mirror set b d p q) |
| 2 | What comes after A? (1) | — | **Retire** (alphabet order not assessed) |
| 3 | Which word says pig / bus / hen / cup; Which word matches 🐶 / 🎩 / 🦊; Select the word frog (8) | en.code.decoding_cvc (frog at difficulty 3) | Rewrite ×8 (photos replace emoji; 4 minimal-pair options) |
| 3 | Select the word book (1) | en.code.decoding_long_vowels | Rewrite ×1 |
| 3 | The cat is on the mat. Where is the cat? (1) | en.read.sentences | Rewrite ×1 (photo options) |
| 3 | Which word rhymes with cat? (1) | en.phon.rhyme | Rewrite ×1 (photo options) |
| 4 | Which word matches 🚢 / 🐟 / 🛁 / 🐥 (4) | en.code.decoding_digraphs | Rewrite ×4 (photos; chick emoji is ambiguous) |
| 4 | I can see a dog. What can I see? (1) | en.read.sentences | Rewrite ×1 |
| 4 | Choose the missing word: the / What / and / was (4) | en.code.sight_words (targets the, what, and, was) | Rewrite ×4 as "hear → tap written word" |
| 4 | Select the word cloud / spoon (2) | en.code.decoding_long_vowels | Rewrite ×2 |
| 5 | Which word matches 🌧️ / 🐐 / 🌳 / 🪁 / 💡 / ⭐ (6) | en.code.decoding_long_vowels | Rewrite ×6 |
| 5 | Select the word night / wheel (2); same sound as play (1) | en.code.decoding_long_vowels | Rewrite ×3 |
| 5 | Two short passages (boat; Kate's cake) (2) | en.read.passage | Light edit ×2 |
| 6 | Select the word know (1) | — | **Retire** (irregular spelling outside the phonics sequence) |
| 6 | 8 o'clock, what do you say? (1) | en.oral.listening_sentences | Rewrite ×1 (hear "Good night!" → tap scene) |
| 6 | How are you?; You don't understand, what do you say? (2) | en.oral.speaking | Rewrite ×2 as tutor_check |
| 6 | Which number is twelve? (1) | en.num.number_words | Rewrite ×1 |
| 6 | It is 3:00. What time is it? (1) | num.time_dates | Rewrite ×1 |
| 6 | Which day comes after Monday? (1) | — | **Retire** (needs reading; days covered in the time_days domain) |
| 6 | The teacher says: Open your book (1) | en.oral.listening_instructions | Rewrite ×1 (audio-only, photos) |
| 6 | I get up ___ seven o'clock (1) | en.grammar.basic | Light edit ×1 |
| 6 | Type: Hello, my ___ is Sam (1) | — | **Retire** (typing on an OS keyboard) |
| 7 | Select the word through (1) | — | **Retire** |
| 7 | Bakery / headache / umbrella / fruit / museum (5) | en.oral.domains | Rewrite ×5 (audio question → 4 photos) |
| 7 | €2.50, how do you say it? (1) | num.money | Rewrite ×1 (hear → tap price) |
| 7 | Turn left. Which arrow? (1) | en.oral.listening_instructions | Rewrite ×1 (audio-only, 4 arrows) |
| 7 | I like ___ football (1) | en.grammar.present | Light edit ×1 |
| 7 | Type: two ___, please (apple) (1) | en.grammar.basic | Light edit ×1 (open answer kept for literate learners) |
| 8 | 9 items (to be, pronouns, plurals, a/an, opposites, prepositions, there is/are, "children") | en.grammar.basic | Light edit ×9 |
| 9 | 9 items (present simple and progressive, do/does, question words, "watches") | en.grammar.present | Light edit ×9 |
| 10 | went / watched / did / were / past verb / didn't / "walked" (7) | en.grammar.past | Light edit ×7 |
| 10 | Mia and Leo passage, 2 questions (2) | en.read.passage | Light edit ×2 |

**Totals:** 71 rewrite + 32 light edit + 5 retire = 108. Grammar and passage items may keep `open_answer`; the skills-check engine accepts `open_answer` only in `en.grammar.*` (literate learners, OS keyboard). Add this to the M2 validation: `open_answer` refused for any other skill.

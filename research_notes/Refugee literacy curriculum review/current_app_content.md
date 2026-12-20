# Current app content — inventory and audit (IntegratED learner area)

Read-only audit, 2026-12-20. Sources: repo at `/home/user/IntegratED` (commit deployed to prod is
`3837a4c`), the production content file `gs://integrated-worksheets/content/questions.json`
(381 KB, read with `gcloud storage cp` to a scratch dir), the bucket's worksheet manifest and
files, `gcloud run services/jobs describe`, and `gcloud logging read` on the release job.
The dev Postgres (`DATABASE_URL`) was **not available** in this session (variable unset), and
PostHog needs a secret key, so **no learner-level analytics were obtained** (see section 8).

Note: the repo copy of `questions.json` (`seed/files/content/`) is only a small dev sample; the real
curriculum is the bucket copy (`docs/learning/content.md:3-13`). Everything below about content
refers to the bucket copy.

---

## 1. Content model and size

`Subject (shown as "Course") → Topic → Lesson → Question`; a lesson is either a quiz
(`game_type: null`) or one minigame (`docs/learning/README.md`, `docs/learning/content.md:21-142`).

Production file = 5 top-level entries:

| Entry | Placement band (English scale) | Topics | Lessons | Items* |
|---|---|---|---|---|
| Map Test (placement pool) | – | – | – | 108 placement questions |
| English: First Steps | levels 1–2 | 9 | 33 | ~178 |
| English: Reading Start | levels 3–5 | 12 | 45 | ~224 |
| English: Everyday | levels 6–7 | 11 | 41 | ~187 |
| English: Sentences & Grammar | levels 8–10 | 10 | 40 | ~181 |
| **Total courses** | | **42** | **159** | **~770 top-level entries** |

*Top-level entries per lesson; `text_group` wrappers hold 106 further child questions.

Lesson modes: quiz 99, match_up 21, word_storm 11, rocket 11, garden_grow 9, potion_workshop 8.

Item counts by `content_type` (top level / inside text_groups):
multiple_choice 543 · text_comprehension_multiple_choice 0 / 72 · text_comprehension_fill_blank 63 / 9 ·
vocabulary_audio 37 · text_comprehension_drag_drop 33 / 3 · text_comprehension_read_word 27 / 4 ·
text_group 23 · open_answer 22 / 4 · match 21 · text_comprehension_word_selection 1 / 14 ·
text_comprehension_picture **0** · text_comprehension_image_selection **0**.
`context_image` (real images) is used **0** times — every "picture" in the curriculum is an emoji.

**Language taught: English only.** No Greek content anywhere in courses, placement or worksheets,
although learners live in Athens (Greek appears only as a survey language option and as UI
translation `el`).

---

## 2. Question / activity types (what each really is)

Accepted types: `CONTENT_TYPES` in `helpers/content/_schema.py:37-54`; grading in
`helpers/learning/_validators.py:118-144`; quiz rendering in
`templates/pages/learner/learning/quiz.jx:395-500`. All interaction is **tap, drag or keyboard
typing**; there is no tracing, handwriting, drawing, recording, speech recognition or
listening-to-a-sentence-and-building-it type.

Common fields on every type: `content_type`, `question_prompt` (header line, e.g. "Listen and
tap"), `question_text` (the instruction/stem, always **displayed as English text**),
optional `question_subtext`, `question_sound`/`option_sound` (flags now ignored —
`content.md:206-211`), optional `context_text` / `context_image` (via text_group).

| Type | Schema (required) | Real interaction (code) | Graded? | Audio / pictures / L1 |
|---|---|---|---|---|
| `multiple_choice` (+ `text_comprehension_multiple_choice`, `_picture`, `_image_selection` — identical behaviour) | `options[]`, `answer` ∈ options | Tap one card (`MCOptions.render`, `quiz.jx:637-641`); a wrong tap clears selection, learner retries until right | exact match, case-blind (`_validators.py:33-45`) | Speaker button reads `question_text` on tap only (`quiz.jx:275-279`), no auto-play in quiz; options are emoji or English words; no option read-aloud found in `components/mc_options.jx` |
| `vocabulary_audio` | `word_bank[]` | Row of word chips; tap a chip to hear it (`quiz.jx:592-607`); "Continue" | always correct (`_validators.py:121-123`) | The only "listen and repeat" activity; repeating is unverified (no mic) |
| `text_comprehension_read_word` | `options: ["I read it"]` | Shows a word/phrase; subtext "Read it to your volunteer, then tap I read it." | always correct | Self-report; depends on a volunteer being present |
| `text_comprehension_fill_blank` | `question_text` with `{input}`, `fill_blank_options[]` (accepted answers) | Inline `<input type=text>` → **keyboard typing** (`quiz.jx:445-447`) | any accepted answer, exact (`_validators.py:63-77`) | After 3rd wrong try the answer is offered as a hint (`helpers/learning/_run.py`) |
| `open_answer` | `answer` (+ optional extra accepted in `fill_blank_options`) | Free text box → typing (`quiz.jx:649-655`) | exact match | Hint after 3 wrong |
| `text_comprehension_drag_drop` | `{input}` blanks, `fill_blank_options[]` in order, `word_bank[]` (incl. decoys) | HTML5 drag of chips into blanks (`quiz.jx:448-466, 569-631`); **no touch/pointer fallback in code** (grep for touch/pointer finds nothing) | all blanks right | – |
| `text_comprehension_word_selection` | `word_selection_correct_words[]`, usually `context_text` | Tap every matching word in a passage | all and only correct words; partial credit shown (`_validators.py:80-100`) | – |
| `match` | `match_pairs[{left,right}]` (4–8) | Only in Match Up game: tap word, then partner; builds a train | per pair (`POST /api/match-up/<id>/pair`) | Items read aloud via GameKit |
| `text_group` (import-only wrapper) | `context_text`/`context_image`, `questions[]` | Shared passage/emoji row shown beside each child question | – | Used for stories and "look and count" |

Examples (verbatim from production file):
- MC (listening, picture options): `{"question_prompt":"Listen and tap","question_text":"Tap the cat.","options":["🐱","🐶","🐟"],"answer":"🐱"}` — First Steps > Look and listen > Animals.
- MC (phonics): `"Which letter does sun start with?"`, options `["a","s","t"]` — First Steps > Sounds s,a,t,p,i,n.
- vocabulary_audio: `"Tap each word to hear it. Say it after me."`, word_bank `cat, dog, fish, bird, cow, duck`.
- read_word: `question_text:"sat"`, subtext "Read it to your volunteer, then tap I read it."
- fill_blank: `"{input}ig 🐷"`, accepted `["p"]`, subtext "What sound does pig start with?"
- open_answer: `"Type the first letter of dog."` → `d` (First Steps, level 2 — typing a letter before the alphabet topic).
- drag_drop: `"1, 2, 3, {input}, 5, 6, {input}, 8"`, fill `["4","7"]`, bank `["7","2","9","4"]`.
- word_selection: `"Tap every b."`, context `"b   d   b   p   b   q   d"`.
- match: `cat=🐱, dog=🐶, book=📖, bag=🎒, sun=☀️, apple=🍎`.
- text_group story (Reading Start L3): "Sam is a boy. Sam has a cat. The cat is big. The cat is on a mat. Sam can pat the cat…" + MC "What does Sam have?".

Quiz rules (`docs/learning/lesson-activities.md:456-473`): every question must eventually be
answered right to finish (unlimited retries); score = first-try correct; **no pass threshold** —
a lesson with 0 first-try correct still completes and earns full XP. Replays allowed, earn nothing.

---

## 3. Placement ("Map") test

Code: `helpers/learning/_placement.py`, `helpers/learning/_placement_test.py`,
page `templates/pages/learner/map.jx`, API `routes/api/map_test.py`.

**Algorithm.** One staircase per placement scale (only "English" exists). Start at level 2
(`START_LEVEL`). Climb a level after **2 correct in a row** (`CONFIRM=2`); step down one level after
any wrong answer; at level 1 two misses in a row settle at the floor (`FLOOR_MISSES=2`). Settles
when bracketed (pass L, fail L+1) or floor/ceiling reached **and** ≥10 answers. Length **10–20
questions** (`MIN_QUESTIONS`, `MAX_QUESTIONS`, `_placement_test.py`). Questions picked at random
from the pool at the target level; dry level borrows from a neighbour. Learner never sees right or
wrong. Only `multiple_choice` and `open_answer` allowed (`PLACEMENT_CONTENT_TYPES`). All MC
items have **3 options → 33 % guess rate**; with 2-in-a-row to climb, a pure guesser climbs a level
with p≈0.11 per pair.

**Result.** Only `Learner.subject_levels = {"English": L}` is kept; the session and per-item history
are deleted (ADR 0002). `get_recommended_start` maps L to the course whose band holds it and the
first topic at the highest topic level ≤ L (`docs/learning/learner-journey.md:369-390`). All
courses/topics stay open; the result is a suggestion. Learners can defer ("I'll do this later").

**Pool: 108 questions on 10 levels** (16, 12, 11, 11, 11, 10, 10, 9, 9, 9). Audio-only
("listening", no words shown when the clip plays): all of L1–L2, 7/11 of L3, 2 of L4, 2 of L5,
1 of L6, 1 of L7. Open-answer (typing): one each at L6–L10.

| Level | Skills tested (all items) |
|---|---|
| 1 (16) | Spoken English noun → emoji: cat, dog, fish, apple, bus, book, sun, ball, hand (9); colours red/blue/green (3); counting "two stars", "three apples" (2); numeral recognition "number four/one" (2). **4/16 = 25 % numeracy, 3/16 colours; 0 letters.** |
| 2 (12) | Initial letter of spoken word (5: sun, dog, moon, pig, fish); initial-sound picture match (3); letter names G, M (2); visual letter match "Find b" (1); alphabet order "after A" (1) |
| 3 (11) | Spoken word → choose written CVC (6 incl. book, frog); word ↔ emoji reading (3); 1-sentence comprehension (1); rhyme (1) |
| 4 (11) | Digraph words ship/fish/bath/chick; sight-word cloze (the, what, and, was); listening cloud/spoon; sentence→picture |
| 5 (11) | Long vowels/r-controlled (rain, goat, tree, kite, light, star); 2 two-sentence comprehension; "same sound as play"; listening night/wheel |
| 6 (10) | Greetings, "How are you?", numeral twelve, telling time, days, classroom instruction, "say it again please", preposition *at*, type "name" |
| 7 (10) | Bakery, €2.50, headache, umbrella, turn-left arrow, fruit, "like playing", museum, type "apples" |
| 8 (9) | to be, pronouns, plurals, a/an, opposites, prepositions, there is/are, type "children" |
| 9 (9) | present simple vs progressive, do/does, question words, type "watches" |
| 10 (9) | past simple, a 3-sentence passage with 2 questions, type "walked" |

Full verbatim list was extracted (see scratch dump); every question text is English, e.g. L1
"Tap the hand." `['👃','👂','✋']`; L2 "Which letter does moon start with?" `['m','d','n']`.

---

## 4. Learning path (production `questions.json`)

Order = topic `level`, then file order. Lessons ≈ 6 items each (games exactly 6 MC; match 6 pairs).

**English: First Steps (L1–2)** — "Listen, look and tap"
- L1 Look and listen (4 lessons, 21 items): 12 nouns (animals, school objects) — listen & tap emoji; match; Lantern Sky.
- L1 Colours (4, 19): 9 colours.
- L1 Numbers 1 to 10 (4, 24): counting emoji sets, numeral recognition, number order drag-drop; Potion & Rocket games.
- L1 Letter shapes (3, 13): visual discrimination b/d/p/q, m/n/w, u/n/v; capital↔small match.
- L2 Sounds s,a,t,p,i,n (4, 25): initial sound → letter, picture with same initial sound, first CVC words (sat, pin), typing first letter.
- L2 Sounds m,d,g,o,c,k (3, 19); L2 Sounds e,u,r,h,b,f,l (3, 19).
- L2 The alphabet (4, 20): letter names A–Z, "what comes after", vowels, order drag-drop, capital/small match.
- L2 First words (4, 18): word↔picture, first sounds, read aloud cat/dog/"a red hat" (self-report), counting, review rocket.

Letter-sound coverage: 19 letters (Jolly-Phonics-like groups). **j, q, v, w, x, y, z never get a
sound lesson**, yet Reading Start CVC items use jet, jam, fox, box, six.

**English: Reading Start (L3–5)** — phonics
- L3 Short vowels (3, 18) · CVC words (4, 20; blend, word families, change-one-letter, "Write the word: c, a, t" typing) · Little stories (4 lessons, 3 stories of ~7 sentences + MC).
- L4 sh/ch/th (4, 24) · Sight words 1 (the, and, here, for, see, come, make, not, can, find) · Sight words 2 (they, what, was, but, with, been, had, from, then, does) — 20 sight words total, 3–4 per lesson.
- L5 ai/ay · ee/ea · oa/ow · igh · magic e (a-e, i-e, o-e) · ar/or/er/ir/ur — each 3–4 lessons, most with a short story.

**English: Everyday (L6–7)** — survival/functional English
- L6 Hello and goodbye · In the classroom · Numbers and time (11–20, tens to 100, clock) · Days and months · My day.
- L7 Food and drink · Shopping (prices) · My body and health (doctor) · Around Athens (places, directions) · Weather · Sport and hobbies.

**English: Sentences & Grammar (L8–10)** — to be, pronouns, a/an & plurals, adjectives &
comparatives, prepositions, present simple, present progressive, questions, past simple, reading
(3 passages).

Skill share (approx., by topic): numeracy topics 2 of 42 (Numbers 1–10, Numbers and time ≈ 48 items,
~6 % of lesson items) plus scattered counting items; **numbers are not dominant in lessons but are
25 % of the level-1 placement pool**. Phonics/decoding ≈ 18 topics; vocabulary/functional ≈ 13;
grammar 10.

**Pacing / progression rules**
- No locking: every course and topic open (`content.md:27`); recommendation only.
- No mastery gate, no pass mark, no spaced repetition / review scheduling (grep for spaced/review/
  mastery in `helpers/learning`, `helpers/gamification` finds nothing). Review exists only as
  hand-written "Review rocket" lessons and repeated items (e.g. "Remember? Tap the cat.").
- Within First Steps, one 6-letter group = 3–4 lessons ≈ 19–25 items ≈ 3–4 items per letter
  sound, then the next group.
- XP: quiz 50; games `correct×10+50` + bonus; level-based multiplier 1.0–2.0;
  `XP_PER_LEVEL=500`, 7 levels Rookie→Legend (`helpers/gamification/_xp.py:9-13`); first completion
  only. Levels unlock avatar items (Face System). Golden potion doubles next lesson's XP.
- `completed_lesson_ids` has no timestamps (`learner-journey.md:402`).

---

## 5. Minigames (`docs/learning/lesson-activities.md:484-511`)

All calm (no timer, no loss). Rocket, Word Storm ("Lantern Sky"), Garden Grow, Potion Workshop
serve **multiple-choice questions only** (6 per lesson); Match Up serves one `match` question
(4–8 pairs). Game pages auto-speak the question via `GameKit.speakQuestion`
(e.g. `rocket.jx:514`) plus a speaker button. 60 of 159 lessons are games; they reuse the same
tap-one-of-three skill as the quiz.

---

## 6. Worksheets (bucket)

- `gs://integrated-worksheets/content/worksheets/manifest.json`: **111 entries** — 42 markdown
  sheets + 69 PDFs (70 PDF objects in `gs://integrated-worksheets/worksheets/`).
- By course: Reading Start 65 (53 PDF: 20 sight-word sheets `01_the.pdf`…`20_does.pdf`, 32
  `phonics2-lesson-01…32` (ai/ay…ir/ur), `cvc-reading-texts.pdf`), Sentences & Grammar 21 (16
  `grammar-book-*.pdf` + test), Everyday 15, First Steps 10.
- Levels: 1:4, 2:6, 3:4, 4:23, 5:38, 6:9, 7:6, 8:10, 9:7, 10:4 — **only 10 sheets for levels 1–2**,
  where most learners start.
- Tags: writing 93, reading 66, phonics 45, spelling 43, tracing 23, sight-words 22, grammar 22,
  vocabulary 18, speaking 14, listening 10, numbers 4.
- Markdown sheets mirror topics 1:1 and include a "For the volunteer" box, e.g.
  `first-steps-03-numbers-1-to-10.md`: trace & write 1–10, count & draw, "Say it in English".
- Teachers assign/print sheets to a pair (`docs/features/worksheets.md`); learner sees them on the
  dashboard. **Worksheets are the only place handwriting/tracing exists — offline, paper.**
- AI assistant (`docs/features/ai-assistant.md`) is a teacher tool for roster/data operations; it
  does not generate learner content.

---

## 7. Languages and audio

**UI languages:** `NATIVE_LANGS` = en, ar, tr, es, fr, uk, fa, ps, so, rhg, ti, sw, el
(`helpers/i18n.py:11`); RTL for ar/fa/ps. In every non-English file ~**160 of 311 `learner.*` keys
are still identical to English** (untranslated placeholders). No Urdu, Kurdish, Dari-specific,
Lingala, Bengali, Wolof etc. **Lesson content itself is never translated** — prompts such as
"Listen and tap" / "Which letter does sun start with?" are English strings in `questions.json`;
there is no home-language instruction audio.

**Survey (gate before placement)**: `templates/pages/learner/survey.jx` — text form (full name, age,
personality "Logical & Analytical", hobbies, languages limited to English, Arabic, Greek, Spanish,
French, German, Chinese, Italian, tech interests "Digital Marketing"…); **no read-aloud**
(0 ReadAloud/AudioButton uses in survey, map-intro, dashboard, subjects, topics, overview).

**Audio (critical finding):**
- All read-aloud is meant to be pre-generated ElevenLabs MP3 named by text hash
  (`helpers/audio_cache.py`, `content.md:261-284`); fallback = browser `speechSynthesis`,
  `lang='en-US'`, rate 0.85 (`templates/components/read_aloud.jx`).
- Production release log, every deploy since at least 2026-12-05 (latest 2026-12-20 10:25 UTC):
  **"Audio: ready for 0 of 1990 spoken texts."** The bucket's `audio/` holds 205 MP3s (5.7 MiB,
  dated 2026-11-08) that match none of the current texts (names depend on text + voice).
- The `integrated-release` job has `TTS_ENABLED=true` but **no `ELEVEN_API_KEY`** env var (the
  service has it; the job does not), so the batch can never generate (inference from env names).
- Consequence (from code, not browser-verified): every placement "listening" item gets a 404 on
  auto-play → `onError` shows the **written English sentence** instead of the big speaker
  (`map.jx:122-135`); speech only happens if the learner taps the small speaker, then via the
  device's robot voice — and nothing at all on devices without an English TTS voice. In the quiz,
  audio is never automatic. So pre-literate learners are, in practice, shown written instructions.

---

## 8. Learner analytics

- Dev DB not reachable in this session (`DATABASE_URL` unset); PostHog needs a secret → **no
  numbers on drop-off, accuracy or placement distribution were obtained.**
- Structural limits even with access: placement keeps only the final level (history deleted,
  ADR 0002); `completed_lesson_ids` has no timestamps; answer logs are deleted at completion.
  Item-level difficulty would have to come from PostHog events (`game_answer {first_try}`,
  `quiz_show_hint`, `cta_clicked quiz_check_answer`, `read_aloud_fallback`).
- `read_aloud_fallback` in PostHog should currently fire on ~every play (see 7) — worth checking.

---

## 9. Observations / gaps (auditor's opinions, labelled)

1. **OBS — Audio pipeline is broken in prod** (0/1990 clips). The design depends on audio for
   pre-literate learners; today they get English text + optional robot voice. Highest-impact fix.
2. **OBS — Instructions assume reading English.** Every prompt/stem is written English; no
   home-language audio/instructions; survey and onboarding are text forms with no audio.
3. **OBS — Placement conflates two constructs.** Level 1 tests English oral vocabulary
   (cat, hand, colours, counting), level 2+ tests letter–sound knowledge. A learner literate in
   Arabic/Farsi but new to English, or a fluent English speaker who can't read, both land wrongly.
   No item tests print concepts, home-language literacy, Latin-script familiarity, or oral English
   beyond single nouns. 25 % of L1 pool is numeracy, unrelated to literacy placement.
4. **OBS — Placement noise.** 3-option MC everywhere (33 % guessing), result kept from 10–20
   items, start at level 2 (a non-reader's first item is "Which letter does sun start with?").
5. **OBS — No production modalities in-app.** No tracing/handwriting, no speaking (repeat/read
   aloud are self-report or unchecked), no spelling by tapping letter tiles; typing items expect a
   Latin keyboard (12 % of items are typed/dragged), typing a letter before the alphabet topic.
6. **OBS — Narrow interaction range.** ~80 % of items are "tap 1 of 3"; all 4 non-Match games are
   MC re-skins. Picture/image types exist in schema but unused; all images are emoji (culturally
   neutral but ambiguous: 🎩 "hat", 🟤 "brown", 🐥 "chick").
7. **OBS — Pacing too fast at the bottom.** ~3–4 items per letter sound, 6 new letters per topic,
   no mastery threshold, no spaced review; lessons complete even with 0 first-try correct;
   alphabet names introduced after sounds in the same level; 7 letters never taught as sounds but
   used later. Sight words: 20 total, 3–4 per lesson with ~1 practice item each.
8. **OBS — Decodability.** Early "stories" use untaught words (is, has, boy, happy) — not strictly
   decodable for the taught sequence.
9. **OBS — Little oral-language/functional content for beginners.** Survival English (greetings,
   classroom, health, directions) only starts at level 6, i.e. after learners can read; level 1–2
   learners get no "my name is", no classroom commands. No Greek at all despite living in Greece.
10. **OBS — Bottom of the funnel is thinnest offline too:** 10 worksheets for levels 1–2 vs 61 for
    levels 4–5.
11. **OBS — Drag-and-drop has no touch fallback** in `quiz.jx` (HTML5 DnD only); verify on the
    phones/tablets learners use.
12. **OBS — UI translations ~50 % placeholder** for learner screens in every language; missing
    major learner languages (Urdu, Kurdish, Lingala, Bengali…); survey language list lacks
    Farsi/Dari/Pashto/Urdu entirely.

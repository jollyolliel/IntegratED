# Learning content — `questions.json`

**The repo holds only a small dev sample** (2 courses, every question type and
game, a few worksheets). The real curriculum is proprietary and lives in the
bucket's `content/` folder: `questions.json`, `worksheets/manifest.json` and
`worksheets/*.md` (the PDFs are in `worksheets/`).
Every environment reads its bucket's copy (`helpers/content_source.py`): the dev
bucket's is the sample from `seed/files/content/`, and `flask release` refuses to
run if production's is missing. To edit the real content, copy `content/` down,
edit, validate with `flask import-questions --prune` against a dev database, then
`gsutil cp` it back before deploying. To run the curriculum tests, put the full
copy in a folder (`questions.json` plus `worksheets/` with the PDFs) and set
`CURRICULUM_DIR` to it.

The rest of this page describes the file format, which both copies share. It is
loaded by `helpers/content/` — automatically into an empty dev database,
in production by `flask release` at every deploy (with `--prune`), and on demand
with `flask import-questions` (add `--sound` to generate the ElevenLabs audio:
see "Audio" below). Importing never generates audio itself.

## The model

A learner sees **courses** (each a `Subject` → topics → lessons → questions).
The placement test measures one **placement scale**, for example `"English"`,
levels 1…N. Each course on that scale declares the **band** of scale levels it
serves. The learner's level picks the course whose band holds it, then the
starting topic inside that course. Every course and topic stays open to every
learner; the result is only a suggestion. The design is in ADR 0016.

A course with no band is not on any scale. It works as before: nothing
recommends it unless its own placement questions name it (the older shape,
below).

## Shape

The file is a JSON list. Each entry is a course or the one `"Map Test"`
entry, in any order.

```json
[
  {
    "name": "English: First Steps",
    "icon": "seedling",
    "description": "Sounds, letters and first words.",
    "placement": { "scale": "English", "min_level": 1, "max_level": 2 },
    "topics": [
      {
        "title": "Letter sounds", "icon": "ear-listen", "description": "Hear each letter.",
        "overview_markdown": "### Listen and tap", "level": 1,
        "lessons": [
          {
            "title": "A, B, C", "icon": "music", "description": "Three sounds", "game_type": null,
            "questions": [
              { "content_type": "multiple_choice", "question_prompt": "Which letter says /b/?",
                "question_text": "Which letter says /b/?", "options": ["b", "d", "p"], "answer": "b",
                "question_sound": true }
            ]
          }
        ]
      },
      {
        "title": "First words", "icon": "book-open", "description": "Read short words.",
        "overview_markdown": "### Read it", "level": 2,
        "lessons": [
          {
            "title": "Cat and dog", "icon": "paw", "description": "Match words to pictures", "game_type": "match_up",
            "questions": [
              { "content_type": "match", "question_prompt": "Match",
                "match_pairs": [ { "left": "cat", "right": "🐱" }, { "left": "dog", "right": "🐶" } ] }
            ]
          }
        ]
      }
    ]
  },
  {
    "name": "English: Everyday",
    "icon": "comments",
    "description": "Talk about yourself and your day.",
    "placement": { "scale": "English", "min_level": 3, "max_level": 4 },
    "topics": [
      { "title": "My name is…", "icon": "id-card", "description": "Introduce yourself.",
        "overview_markdown": "### Hello", "level": 3, "lessons": [ "…" ] },
      { "title": "At the shop", "icon": "basket-shopping", "description": "Ask for things.",
        "overview_markdown": "### Shopping", "level": 4, "lessons": [ "…" ] }
    ]
  },
  {
    "name": "Map Test",
    "questions": [
      { "subject_name": "English", "level": 1, "content_type": "multiple_choice",
        "question_prompt": "Tap the cat", "question_text": "Tap the cat", "options": ["🐱", "🐶", "🐟"],
        "answer": "🐱", "question_sound": true },
      { "subject_name": "English", "level": 2, "content_type": "multiple_choice",
        "question_prompt": "Which word is cat?", "question_text": "Which word is cat?",
        "options": ["cat", "cot", "cut"], "answer": "cat", "question_sound": true },
      { "subject_name": "English", "level": 3, "content_type": "multiple_choice",
        "question_prompt": "Choose the greeting", "question_text": "Which one do you say when you meet someone?",
        "options": ["Hello", "Table", "Blue"], "answer": "Hello" },
      { "subject_name": "English", "level": 4, "content_type": "open_answer",
        "question_prompt": "Finish the sentence", "question_text": "I would like two ___, please. (apple)",
        "answer": "apples" }
    ]
  }
]
```

This worked example is shortened. A real file needs many more placement
questions per level (see below), and real lessons in place of `"…"`.

### Courses

- `name` (unique, at most 50 characters), `icon`, `description`, `topics`.
- `placement` (optional) puts the course on a scale: `scale` is the name the
  placement questions use as `subject_name`, and `min_level` / `max_level`
  are the inclusive band of scale levels it serves.
- **Name courses with "English" in the name** (for example "English: First
  Steps"). Staff worksheet suggestions (`get_recommended_worksheets`) match a
  learner's course to a worksheet's subject by name, and any name containing
  "english", "grammar", "language" or "greek" counts as language, like the
  worksheet library. A name such as "Phonics" matches only worksheets whose
  subject is literally "Phonics". Topic titles then rank worksheets by shared
  words of 3 letters or more, so a topic called "Greetings" finds a worksheet
  whose title or topic says "greetings".

### Topics

- `title` (unique within its course, at most 150 characters), `icon`,
  `description`, `overview_markdown`, `level`, `lessons`.
- In a course **with a band**, `level` is a level on the placement scale, is
  required, and must lie inside the band. Several topics may share one
  level, and they run in file order. A learner placed at level L starts at the
  first topic of the highest topic level at or below L.
- In a course **without a band**, `level` ranks topics inside the course
  (1 = easiest). It defaults to the topic's position in the list.
- Optional **skill tags** tie a topic to the skills profile (ADR 0018):
  `skills` (registry ids from `helpers/learning/_skills.py`), `targets`
  (the letters or sight words it teaches, each one listed by one of its
  skills) and `strand` (`oral`, `print`, `code` or `num`; defaults to the
  strand of its first skill). A topic with no tags is in no strand: never a
  start, never a skip. See "Tagging production topics" below.
- A lesson question may carry `skill` (a registry id) and, for a letter or
  sight word, `target` (one of that skill's targets). Finishing the lesson
  folds each tagged question's first-try result into the learner's stored
  profile (`helpers/learning/_lesson_evidence.py`): a letter becomes `likely`
  after one right answer and `known` after right answers on two different
  days, and drops back after two later misses; a skill becomes `secure` after
  two days at 80% or more over five answers. Untagged questions change nothing.

#### Tagging production topics

The production `questions.json` lives in the bucket, so the tags are a content
change, not a code one. The importer, schema and tests are in place; until a
topic is tagged the dashboard keeps recommending from the placement level.

| Production topic(s) | strand | skills | targets |
|---|---|---|---|
| First Steps L1 "Look and listen", "Colours" | oral | `en.oral.vocab_core` | none |
| First Steps L1 "Numbers 1 to 10" | num | `num.numerals_1digit`, `en.num.number_words` | none |
| First Steps L1 "Letter shapes" | print | `print.letter_shapes` | none |
| First Steps L2 "Sounds s,a,t,p,i,n" / "m,d,g,o,c,k" / "e,u,r,h,b,f,l" | code | `en.code.letter_sounds` | the letters in the title |
| First Steps L2 "First words"; Reading Start L3 "Short vowels", "CVC words" | code | `en.code.decoding_cvc` | none |
| First Steps L2 "The alphabet" (letter names, not assessed) | code | none | none; leave untagged |
| Reading Start L3 "Little stories" | code | `en.read.sentences` | none |
| Reading Start L4 "sh/ch/th" | code | `en.code.decoding_digraphs` | none |
| Reading Start L4 "Sight words 1", "Sight words 2" | code | `en.code.sight_words` | the ten words of each |
| Reading Start L5 vowel topics | code | `en.code.decoding_long_vowels` | none |
| Everyday L6 "Hello and goodbye", "In the classroom", "My day" | oral | `en.oral.listening_sentences`, `en.oral.speaking` | none |
| Everyday L6 "Numbers and time", "Days and months" | num | `en.num.number_words`, `num.time_dates` | none |
| Everyday L7 "Shopping" / "Food and drink" | num / oral | `num.money` / `en.oral.domains` | none |
| Everyday L7 "My body and health", "Around Athens", "Weather", "Sport and hobbies" | oral | `en.oral.domains` | none |
| Sentences and Grammar L8 / L9 / L10 | code | `en.grammar.basic` / `en.grammar.present` / `en.grammar.past` | none |

The path has no oral survival topics at levels 1 and 2 and none that teaches
j, q, v, w, x, y, z as sounds: those letters show on the profile card as "No
lesson yet: practise with your helper" until content adds them.

### Lessons

- `title` (unique within its topic, at most 150 characters), `icon`,
  `description`, `questions`, optional `overview_markdown`.
- `game_type`: `null` (quiz), `rocket`, `word_storm`, `match_up`,
  `garden_grow`, `potion_workshop`. Anything else fails the import.

### Placement questions (`"Map Test"`)

These feed the legacy staircase only. A file that has dropped them keeps its
course bands by declaring the scale on the `"Skills Check"` entry:
`"projects_to": {"scale": "English", "levels": 10}`. The importer then makes
`English` a hidden placement scale with that many levels, and the band checks
run against it. Do not remove the Map Test entry while any learner is still on
the legacy engine (retire it only after four weeks at `SKILLS_CHECK_MODE=on`
and a prune dry run that lists only the intended removals).

- `subject_name` (the scale), `level` (whole number from 1), `content_type`,
  `question_prompt`, `question_text`, `answer`, and `options` for multiple
  choice. Every question is read aloud (see "Audio"); `question_sound: true`
  only matters for `audio_only` below.
- `audio_only: true` makes a listening question: the learner gets a big
  speaker and the options but none of the question's words (`question_text`
  is what the voice says, e.g. "Select the word book."). It needs
  `question_sound: true` and `multiple_choice`. Every level 1 and 2 question
  is one, since those learners cannot read the prompt; higher levels mix them
  in as listening checks. If its audio cannot be played,
  the page shows the written question instead, so a learner is never left
  with a question they can neither hear nor read.
- An emoji inside `question_text` is drawn large on the placement page.
- Only **`multiple_choice`** and **`open_answer`** work here: the placement
  page shows nothing else. Both are graded by exact match on `answer`,
  ignoring case and outer spaces. The learner never sees right or wrong.
- A `subject_name` that is never a course's `name` becomes a hidden
  placement-only subject (`map_test_only`). If it *is* a course's name, that
  course is its own scale, which is the older shape. It must then have no
  banded courses on it, and its topics' `level`s line up with its placement
  levels.

### Skills check items (`"Skills Check"`)

One top-level entry, `{"name": "Skills Check", "items": [...]}`, holds the item bank of the
diagnostic skills check (ADR 0018). It is not a course and has no levels: each item belongs to a
skill of the registry in `helpers/learning/_skills.py` and is stored in `skills_check_items`, keyed
by its `item_key` (`^[a-z0-9][a-z0-9._-]{2,79}$`, unique, stable: renaming a key deletes the old
item under `--prune`).

| Field | Notes |
|---|---|
| `item_key`, `skill`, `difficulty` (1-3), `content_type` | `multiple_choice`, `tutor_check`, `word_build`, or `open_answer` (grammar skills only). |
| `prompt` / `prompt_ipa` / `prompt_audio` | What the learner hears. `prompt`: text read aloud, voiced like any spoken text. `prompt_ipa`: a bare sound written in IPA symbols without slashes (`s`), voiced by ElevenLabs as the symbols between slashes, `/s/` (`ipa_speech`; the form ElevenLabs documents for `eleven_v4` and `eleven_v3`, so `ELEVEN_MODEL_ID` must be one of those). `prompt_audio`: a recorded bucket key under `content/audio/`, which wins over `prompt_ipa`. Letter-sound items need `prompt_ipa` or `prompt_audio`: TTS says a letter's name ("ess"), not its sound. **Whether IPA voicing sounds right is unverified**: a person must listen to all 26 letters and the blending words before relying on it (see Audio below). |
| `tutor_text` | What the tutor says or does. Required on every item. |
| `options`, `answer` | Exactly 4 options (2 for `print.concepts`, `num.quantity`), each with a unique `value` and exactly one of `image` (bucket key, needs `alt`) or `glyph`. `answer` is one of the values. |
| `target`, `domain` | `target` (a letter, sight word...) is required for set skills; `domain` for oral skills. |
| `practice` | Every skill needs a practice item (unscored); the rest are scored. |
| `criterion`, `stimulus`, `tiles` | `tutor_check` needs a `criterion`; `word_build` tiles must spell the answer. |

A skill with fewer scored items than `POOL_MINIMUMS` in `helpers/content/_skills_items.py` imports
with a warning, never an error. Photos live under `content/images/skills/` and are served to
learners at `/learner/content-file/<key>` (only that folder and `content/audio/`).

### How many placement questions per level

The test asks every learner 10 to 20 questions (`MIN_QUESTIONS`,
`MAX_QUESTIONS` in `helpers/learning/_placement_test.py`). Between them, the courses
cover a few placement levels, and the test probes around a learner's level
until it has asked 10. So each level needs a deep pool. A simulation over
20,000 learners shows what the test draws:

| Level | Questions to write | Why |
|---|---|---|
| 1 | **12 or more** | A learner who knows nothing answers 9 level-1 questions; unsure learners near the floor use up to 10. |
| 2 | **8 or more** | The first question is at level 2; a learner who lands at level 1 or 2 also answers level-2 questions. |
| every higher level | **6 or more** | A learner whose result sits at a level answers about 5 questions there; a level they pass on the way up takes 2. |

- Keep a scale to **10 levels or fewer**. A learner climbs one level per 2
  correct answers, starting at level 2, so a learner who gets everything
  right reaches the top of a 10-level scale in 18 questions. On a 12-level
  scale the 20-question cap stops them first.
- Running short does no harm to the test: when a level runs out, the test
  borrows a question from the level next to it, and when both are dry it
  settles early with fewer than 10 questions. It never loops.

## Question types

What the grader actually distinguishes (`grade` in
`helpers/learning/_validators.py`); the list the importer accepts is `CONTENT_TYPES` in
`helpers/content/_schema.py`:

| `content_type` | Learner does | Required fields |
|---|---|---|
| `multiple_choice`, `text_comprehension_multiple_choice`, `text_comprehension_picture`, `text_comprehension_image_selection` | picks one option | `options`, `answer` (must be one of the options) |
| `text_comprehension_fill_blank` | types into `{input}` in `question_text` | `fill_blank_options` = accepted answers (or `answer`) |
| `text_comprehension_drag_drop` | drags chips into several `{input}` blanks | `fill_blank_options` in blank order, `word_bank` = chips incl. decoys |
| `text_comprehension_word_selection` | taps words in the passage | `word_selection_correct_words` |
| `vocabulary_audio`, `text_comprehension_read_word` | taps words to hear them / reads; always counted correct | `word_bank` |
| `open_answer` | free text | `answer` |
| `match` | pairs left with right (Match Up) | `match_pairs: [{left, right}]` |

Every type but `match` also needs `question_text`. `question_subtext` adds a
second instruction line. **`text_group`** is import-only: it wraps several
questions (never another `text_group`) under one shared `context_text` /
`context_image`, which is copied onto each of them. Every question, option,
word-bank word and Match Up item is read aloud (see "Audio"); the
`question_sound` and `option_sound` flags no longer change that.

## Writing for the games

- Garden Grow, Potion Workshop, Rocket and Word Storm use multiple-choice
  questions only, and show options on seed packets, bottles or bubbles — keep
  options to a word or two. Such a lesson with no multiple-choice question
  fails the import.
- Potion Workshop brews pairs of questions, so 4 or 6 questions per lesson fit
  best; phrase prompts as ingredients ("Add the colour of the sky").
- Match Up takes one `match` question per lesson with 4–8 pairs; a
  `match_up` lesson without one fails the import.
- Write for a reader who may not read yet: short prompts, picture-friendly
  words, audio wherever possible.

## Validation — the import fails loudly

Before writing anything the importer checks the whole file and, on any
problem, writes nothing and lists every problem with where it is
(`English: First Steps > Letter sounds > A, B, C > question 2: unknown
content_type 'fill_gap'`). `flask import-questions` exits 1. It refuses:

- a missing required key, an unknown `content_type` or `game_type`, the
  retired `gamified` flag (use `"game_type": "rocket"`), a `text_group` inside
  a `text_group`, a choice question whose `answer` isn't among its `options`,
  and a type missing its required fields;
- a placement question of a type other than `multiple_choice` /
  `open_answer`, and a scale with a level that has no questions
  (levels must run 1, 2, … with no gap);
- bands that overlap, leave a scale level in no course's band, go past the
  scale's highest level, have `min_level` above `max_level`, or name a scale
  with no placement questions; a banded course with no topics; a topic
  without a level or outside its course's band; a topic tag that names an
  unknown skill, a target none of its skills lists, targets without skills or
  a strand that is not one of the four; and a scale that has
  courses on it but is itself a course.

## How the importer behaves

- **It upserts by natural key.** Subject by name, topic by (title, course),
  lesson by (title, topic), question by (`question_text`, lesson), a `match`
  question by (lesson, prompt), a placement question by (scale, level,
  `question_text`). Renaming any of these creates a second copy, and the old
  one stays until you prune.
- **On re-import only some fields refresh**: a course's band and whether a
  subject is placement-only, a topic's `level` and skill tags (a tag removed
  from the file is cleared), a lesson's `game_type`, and
  every field of a question or placement question. A course's, topic's or
  lesson's icon, description and overview keep their first-imported values.
- Without `--prune` nothing is ever deleted.
- A second import of an unchanged file writes nothing (a `text_group` keeps
  the group id its questions already share).

## Audio

Every read-aloud plays pre-generated ElevenLabs audio (`helpers/audio_cache.py`).
A file is named by its words: `/audio/<md5 of "text:voice">.mp3` (`audio_url`), in
the bucket's `audio/` folder (`instance/bucket/audio/` in dev, GCS in
production). A request serves the stored file or is a 404; it never calls
ElevenLabs. On a 404 the page uses the browser's `speechSynthesis` (or, for a
listening question, shows its written words).

The files are made in one batch for every text the app can read aloud
(`spoken_texts`): question text, options, word banks and Match Up items,
placement questions and options, the landing demo, and the game lines in
`SPOKEN_UI_KEYS` in every language. Text is voiced in its spoken form: markup
dropped, a blank (`___`, `{input}`) said as "blank". The batch runs at the end
of every `flask release` when that job has `TTS_ENABLED=true` and
`ELEVEN_API_KEY`, or by hand with `flask import-questions --sound`. It skips
files that exist, gives up after three failures in a row, and never fails a
deploy. New or edited words use the browser's voice until it runs; so does a
new `ELEVEN_VOICE_ID`, which changes every name.

The API sends `question_sound_url` for each question (a cacheable GET). A
page that only has the words (a tapped option, a tile, a game line) asks
`POST /api/audio` with the words in the body (`{"text": …}`, or `{"ipa": "s"}`
for a bare sound) when someone is signed in, and `GET /audio/speak?text=…`,
which redirects to the file, when not (the landing demo). Both end at the same
bucket file and neither calls ElevenLabs: a missing file is a 404. The POST
exists so the words stay out of URLs and logs and so any role is checked; the
GET `/audio/<file>` stays because an `<audio src>` cannot POST and the browser
caches it for good. The browser side is one helper, `window.ReadAloud`
(`components/read_aloud.jx`): it keeps the bytes of each POST, so a text is
fetched once per page, and `/api/audio` has its own 240 per minute limit.

### The audio manifest

`audio_manifest()` (`helpers/audio_cache.py`) is the one list of everything the
app can speak or play: each entry has a `kind` (`speech`, `ipa`, or a recorded
`clip`), its bucket key and the sources that need it (`lessons`, `placement`,
`skills_check`, `landing_demo`, `interface`). The batch, `flask audio-status`
and the production readiness guard (90% of the `skills_check` source) all read
it. `flask audio-status [--source …] [--strict]` prints what is present and
missing; `flask release` ends with the gap count. Recorded clips cannot be
generated: someone uploads them. A new `ReadAloud.play` / `GameKit.speak` call
must be added to `SPEAKING_CALLS` in `tests/unit/test_audio_manifest.py`, which
fails until the text it speaks is in the manifest.

In production the web service has no `ELEVEN_API_KEY`, and the release job
reportedly has none either, so the bucket is nearly empty: `flask audio-status`
shows the size of that gap, and the skills check serves the classic test until
it is closed. Giving the release job the key and `TTS_ENABLED=true` is an ops
step.

## Retiring old content — `--prune`

`flask import-questions --prune` is a **dry run**. It validates the file and
prints everything in the database that the file no longer contains: courses
with their topic, lesson and question counts, topics, lessons, questions and
placement questions. It also prints what learners would lose. It writes
nothing.

`flask import-questions --prune --apply` imports the file and removes all of
that in one transaction (all or nothing). For each learner it:

- drops removed lessons and topics from `completed_lesson_ids` /
  `completed_topic_ids`. XP already earned is kept, and a new lesson can't
  inherit a removed lesson's "done";
- drops removed scales from `subject_levels`. A learner whose only result was
  on a removed scale becomes *deferred*: the dashboard asks them to take the
  new placement test;
- deletes learning sessions on removed lessons, in-progress quizzes whose
  lesson lost questions, and every placement test in progress if any
  placement question was removed. Those learners restart that activity.

In production every deploy does this: `flask release` takes a forced
backup, prints the plan to the job log, then applies it
([../operations/database.md](../operations/database.md)). So before
deploying a file that renames or drops content, run
`flask import-questions --prune` against a dev database holding the previous
file's content and read the list. Anything you meant to keep that appears
there was renamed; fix the file rather than pruning.

A new table that points at content (a subject, topic, lesson, question or
placement question) needs a line in `plan_prune`.

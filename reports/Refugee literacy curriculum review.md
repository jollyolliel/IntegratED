# Rebuild IntegratED's foundations around sound, strands and tutors

IntegratED's learning content needs fixing at the bottom rung more than anywhere else, and the first problem is probably not pedagogy at all. Production logs show **0 of 1,990 spoken texts with audio ready at deploy**. If that holds in the browser, pre-literate teenagers are being handed written English instructions. Beyond that, the content has four weaknesses. About 80% of items are "tap one of three". There are no production tasks: no letter tiles, no tracing, no tutor-checked speaking. The placement test mixes oral English, letter knowledge and numeracy into one 10–20 item staircase, where a guesser has a one-in-three chance on every item. And the path brings in letters faster than the evidence supports, with no mastery gate and no spaced review. The research points one way. Effective apps for non-readers pair a slow, systematic sound-to-letter sequence with heavy audio, production tasks and **a defined job for an adult**: GraphoGame averages g ≈ 0 overall but **g = 0.48 when adults stay involved** ([McTigue et al.](https://consensus.app/papers/details/w:46d04a3c-a188-4856-abf1-2ae1bb8dbca4/?utm_source=claude_desktop)). Every IntegratED learner has a tutor, so the cheapest high-value change is to give that tutor things to mark. The audience is mostly boys aged 15–17 who will age out of shelters at 18. So the path should also start with oral survival language in an adult register and put numbers where they are used (prices, times, phone numbers). Whether the target language should be English, Greek, or English with Greek survival words is an open decision for the programme, not a technical one. This document is a plan. No code has been changed.

*Method and limits.* App claims come from a read-only audit of the repo (deployed commit `3837a4c`) and the production content file `gs://integrated-worksheets/content/questions.json`. Research claims come from four research notes. No learner analytics were available: the dev database was unset in that session and PostHog needs a secret key. So nothing here is based on observed drop-off or accuracy. Several primary hosts were blocked during research (onebillion.org, inee.org, norad.no, pdf.usaid.gov, asercentre.org, rm.coe.int, literacy.language.ca, the EEF and SNF sites). Claims taken from search snippets of those pages are marked *(snippet)*. Effort estimates and schema designs are the author's inferences and are labelled that way.

## Before anything else: production audio is probably silent (unverified in a browser)

The design assumes every prompt is spoken. Read-aloud is meant to be pre-generated ElevenLabs MP3s, named by a hash of the text (`helpers/audio_cache.py`, `docs/learning/content.md:261-284`). The fallback is the browser's `speechSynthesis` at `en-US`, rate 0.85 (`templates/components/read_aloud.jx`). The production release job has logged **"Audio: ready for 0 of 1990 spoken texts"** on every deploy since at least 2026-12-05, most recently 2026-12-20 10:25 UTC. The bucket's `audio/` folder holds 205 MP3s dated 2026-11-08, and none of them match current texts. The likely cause is that the `integrated-release` job has `TTS_ENABLED=true` but no `ELEVEN_API_KEY` variable, while the service has one. That is an inference from environment variable names: the secret values were not read.

If the inference is right, the effect follows from the code. Each placement "listening" item gets a 404 on auto-play, and `onError` replaces the big speaker with **the written English sentence** (`templates/pages/learner/map.jx:122-135`). Speech then only happens if the learner taps a small speaker button, in the device's robot voice. On a phone with no English voice installed there is no sound at all. In quizzes, audio never plays automatically (`quiz.jx:275-279`). **None of this has been checked in a real browser.** Before anything else, two checks are needed. First, load `/learner/map` on a production-like build and watch the network tab for 404s on the MP3s. Second, query PostHog for `read_aloud_fallback`, which should be firing on almost every play if the diagnosis is right. The fix is an operations task: give the release job the key, or generate audio some other way. The read-only account used for the audit cannot do this. Every recommendation below assumes audio works. Without it, the most carefully sequenced curriculum still asks non-readers to read.

## Part 1 — Missing question types: production, blending and tutor-marked items

### What exists today

The schema accepts eleven `content_type`s (`CONTENT_TYPES` in `helpers/content/_schema.py`). Grading lives in `helpers/learning/_validators.py:118-144` and quiz rendering in `templates/pages/learner/learning/quiz.jx:395-500`. In practice they collapse into a few interactions:

- **Choose one.** Four "choice" types (`multiple_choice`, `text_comprehension_multiple_choice`, `_picture`, `_image_selection`) behave identically.
- **Typing.** `text_comprehension_fill_blank` and `open_answer` take free keyboard input.
- **Drag.** `text_comprehension_drag_drop` uses HTML5 drag-and-drop with **no touch or pointer fallback in the code**.
- **Tap words.** `text_comprehension_word_selection` asks the learner to tap matching words in a passage.
- **Pair.** `match` is used only in Match Up.
- **Always-correct items.** `vocabulary_audio` ("tap each word to hear it") and `text_comprehension_read_word` (the learner taps "I read it" after reading to the volunteer) can't be failed.

Item counts in production:

- **543 `multiple_choice` items**, against 63 fill-blanks, 33 drag-drops and 22 open answers at top level.
- **0 uses of `context_image`.** Every picture is an emoji.
- All four non-Match minigames serve only multiple-choice questions (`docs/learning/lesson-activities.md:484-511`).
- The placement page accepts only `multiple_choice` and `open_answer` (`PLACEMENT_CONTENT_TYPES`).

Measured against the research catalogue of about 23 mechanics used by effective non-reader apps, IntegratED covers listen-and-tap pictures, letter recognition, initial-sound identification and matching. It lacks **every production task** and **every book-level task**. "Motor skills" and low "language demand" were among the six features shared by the two Global Learning XPRIZE winners ([Huntington et al. 2023](https://consensus.app/papers/details/w:909c87ae-66a7-43f5-9bf3-0180579c8ec1/?utm_source=claude_desktop)).

### Recommended additions, ranked

The ranking weighs evidence, fit with the tutor model, and cost. Effort is a rough inference: low means days, medium about 1–3 weeks, high more than 3 weeks. Schema notes describe how each type would fit the current pattern. Each needs a new name in `CONTENT_TYPES`, a branch in `grade()`, a renderer in `quiz.jx`, and, if it should run in games, game support. All of these designs are inferences.

| Rank | Type | Skill trained | Evidence strength | Schema fit (inference) | Effort |
|---|---|---|---|---|---|
| 1 | **Tutor-marked oral item** | Saying sounds, naming pictures, reading words aloud | Strong indirect: adult-involvement moderator g = 0.48 ([McTigue](https://consensus.app/papers/details/w:46d04a3c-a188-4856-abf1-2ae1bb8dbca4/?utm_source=claude_desktop)); EGRA and ASER examiner-scored format | New `tutor_check`: `question_text` plus optional `context_text`/`context_image`; tutor taps ✓/✗; graded on the tutor's tap. Replaces the self-reported `read_word` | Low |
| 2 | **Blending** ("/c/…/a/…/t/: which picture?") | Phoneme blending, the core decoding skill | Strong: letter-sound plus blending is the most effective combination ([Vanden Bempt et al. 2021](https://consensus.app/papers/details/w:9c817320-1ec7-40c4-8c25-8df472899175/?utm_source=claude_desktop)) | A `multiple_choice` with picture options plus a new optional `prompt_audio` key pointing at recorded, segmented phoneme clips. Hash-of-text TTS is unlikely to say isolated phonemes cleanly (inference) | Low to medium (mostly audio production) |
| 3 | **Word building from letter tiles** (hear a word, drag or tap 3–4 tiles into slots) | Encoding and spelling; reverse blending | Moderate: common in XPRIZE apps; spelling outcomes in the word-reading meta-analysis ([Verhoeven et al. 2022](https://consensus.app/papers/details/w:0ae65632-3b85-41db-af9b-1fe7789bb0ef/?utm_source=claude_desktop)) | New `word_build`: `tiles[]` (taught letters plus decoys), `answer`; graded on exact order. Needs pointer events, which also fixes drag-drop on phones | Medium |
| 4 | **Narrated read-along book** with word highlighting that fades over time, plus picture comprehension questions | Concepts of print, vocabulary, fluency, comprehension | Moderate: e-books are an effective category ([Verhoeven et al. 2020](https://consensus.app/papers/details/w:8a6203cc-45d1-4751-8724-70960a6ad236/?utm_source=claude_desktop)); onecourse's core reading strand moves from audio, to highlighted audio, to no audio ([onebillion](https://onebillion.org/onecourse/reading) *(snippet)*) | Extend `text_group` with `narration_audio` and per-word timestamps; children stay as MC with picture options | Medium |
| 5 | **Finger tracing** of letters and digits | Letter formation and recognition; motor skill | Moderate and mixed: motor skills were a winner feature ([Huntington](https://consensus.app/papers/details/w:909c87ae-66a7-43f5-9bf3-0180579c8ec1/?utm_source=claude_desktop)), but stylus-on-glass was the *least* effective writing tool and paper was best ([Mayer et al. 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC6987467)) | New `trace`: `glyph`, stroke paths, tolerance; graded on path coverage or always correct. Pair each one with a tutor-marked paper copy | High |
| 6 | **Restricted-keyboard dictation** (hear a word, type it on a keyboard of taught letters only) | Spelling for later stages | Weaker: typing is worse than handwriting for *learning* letters ([Mayer 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC6987467)) but fine for practising known words | Add an optional `keyboard: [letters]` to `open_answer`/`fill_blank` and render a custom keypad instead of the OS keyboard | Low to medium |
| 7 | **Sort into two bins** (letter vs number, starts with /s/ vs /m/, coins) | Letter–number discrimination (a LASLLIAM 1 descriptor), phoneme categories | Framework-aligned: "Can distinguish numerical from alphabetical information" ([LAMI LASLLIAM tool](https://repository.um.edu.mo/bitstream/10692/113832/1/LAMI%20LASLLIAM%20Assessment%20Tools%20LLAT.pdf)) | New `sort`: `bins[2]`, `items[{value, bin}]`; tap an item, then tap a bin, so no drag is needed | Low to medium |
| 8 | **Syllable tap / odd-one-out rhyme** | Syllabic and onset/rhyme awareness | Moderate: a gamified phonological-awareness intervention produced gains ([Gomes et al. 2026](https://consensus.app/papers/details/w:8a919bf3-a710-46c6-99ed-6b9a90317512/?utm_source=claude_desktop)); LESLLA learners find syllables easiest ([Morand 2026](https://consensus.app/papers/details/w:1e72a1bc-748e-474b-afcc-9dcb26063635/)) | Rhyme already fits `multiple_choice`. Syllable counting needs a new `tap_count` with `answer: int` | Low |
| 9 | **Own-name and sign recognition** | Personally relevant sight words (LASLLIAM level 1: copy a personally relevant word) ([CoE samples](https://rm.coe.int/multilingual-samples-at-the-four-laslliam-levels/1680b57aae)) | Framework-aligned | MC with a runtime token (e.g. `{learner_name}`) substituted at render time. Signs need real `context_image` photos | Low to medium |
| 10 | **Functional numeracy manipulatives** (make €2.50 from coins; which costs more; read a clock or bus number) | Written-number reading in real contexts | Moderate: quantity comparison and arithmetic with manipulatives produced gains in a Tanzanian app RCT ([Lee et al. 2020](https://consensus.app/papers/details/w:3f0924e2-9d8e-4804-b423-e2172682b58c/?utm_source=claude_desktop)) | Comparison fits MC with photo options. Coin-making reuses `sort`/`tap_count` | Medium |

The top three belong together. Blending and tile-building are the two halves of decoding and encoding. The tutor-marked item turns the existing "Read it to your volunteer, then tap I read it" self-report into something that can actually be failed and therefore tracked. It also feeds tutor judgement into mastery decisions. The adult-involvement finding is the main reason to rank it first. In GraphoGame's meta-analysis, adult interaction was the *only* significant moderator ([McTigue et al.](https://consensus.app/papers/details/w:46d04a3c-a188-4856-abf1-2ae1bb8dbca4/?utm_source=claude_desktop)). Computer-supported literacy also worked better when built into a wider learning system ([Verhoeven et al. 2020](https://consensus.app/papers/details/w:8a6203cc-45d1-4751-8724-70960a6ad236/?utm_source=claude_desktop)).

Not every gain needs a new type. **Photographic `context_image` and picture options already exist in the schema but are unused.** Replacing ambiguous emoji (the audit cites 🎩 for "hat", 🟤 for "brown", 🐥 for "chick") with photos is purely a content job. Making audio play automatically on every quiz prompt, as the game pages already do with `GameKit.speakQuestion`, is a small renderer change. That one change matters more than any new type, because the onecourse model relies on spoken, demonstrated instructions rather than written ones ([onebillion](https://onebillion.org/onecourse/reading) *(snippet)*).

Expect modest effects. Across 72 studies, digital early-reading interventions average **g = 0.37**, and game elements and adaptivity made "little difference" ([Vanbecelaere et al. 2023](https://consensus.app/papers/details/w:52c8e0e0-15f8-4165-a7cc-27621db40851/?utm_source=claude_desktop)). Effects also shrink at higher levels: trained sub-word skills move more than comprehension (transfer g = 0.21) ([Verhoeven et al. 2022](https://consensus.app/papers/details/w:0ae65632-3b85-41db-af9b-1fe7789bb0ef/?utm_source=claude_desktop)). New types are worth building for the skills they train, not as engagement features. A further point, inferred from the effective dose: the studies that found effects used about 30 minutes a day for 8 weeks ([Pitchford 2015](https://consensus.app/papers/details/w:7d9d8355-47d1-4d5a-b6a4-5aa5d9d9ce66/?utm_source=claude_desktop)) or about 22 hours of play (Feed the Monster, [Norad](https://www.norad.no/en/front/about-norad/news/2018/positive-evaluation-findings-for-eduapp4syria/) *(secondary)*). A weekly tutoring session is far below that, so anything a learner can do alone between sessions adds dose.

### Types to avoid or postpone

**Automatic speech recognition** is the worst cost-to-value trade for this audience. ASR accuracy "drops considerably" for children and non-native speakers: in one non-native corpus, word accuracy was about 72% on passages and about 50% on word lists. Standard ASR also tends to smooth over learner errors, which are exactly what a reading tutor needs to catch ([arXiv 2306.16710](https://arxiv.org/pdf/2306.16710v1.pdf); [arXiv 2406.03235](https://arxiv.org/html/2406.03235v1)). How the browser Web Speech API performs on accented teenage speech was not researched. Tutor-marked items deliver the oral-production benefit without that risk. A "record and let the tutor listen" option is a later, optional step. **Free handwriting recognition** (RoboTutor's approach) is high effort for little gain over a tutor ticking a paper copy. **Free-play modes** add nothing: "Free Play is not a key pedagogical feature" of the winning apps ([Huntington et al. 2023](https://consensus.app/papers/details/w:909c87ae-66a7-43f5-9bf3-0180579c8ec1/?utm_source=claude_desktop)). **More MC-reskin minigames** should also stop. Sixty of 159 lessons are already games that train the same tap-one-of-three skill. **Unrestricted OS-keyboard typing for beginners** should be removed. The audit found "Type the first letter of dog" at level 2, before the alphabet topic. Typing a letter on a full Latin keyboard before learning the letter is backwards ([Mayer 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC6987467)).

## Part 2a — Redesigning the map test: four strands, block routing, no reading

### What the current test gets wrong

The staircase in `helpers/learning/_placement.py` and `_placement_test.py` works like this:

- It starts at **level 2** (`START_LEVEL`).
- It climbs after 2 correct answers in a row, drops after any miss, and runs **10–20 items**.
- It keeps a single number, `Learner.subject_levels = {"English": L}`, and deletes the session history under ADR 0002.
- Every multiple-choice item has **3 options, so guessing scores 33%**.

That has several consequences:

- A non-reader's first question is "Which letter does sun start with?".
- **Level 1 is 25% numeracy and 19% colours, with no letters at all.** Level 2 switches to letter knowledge.
- Oral English, Latin-script knowledge and number skills are blended into one scale. A teen who speaks English but cannot read, or one who reads Arabic but not Latin script, gets a misleading single number.

The research argues against this structure. Every major tool for learners at this level is **oral, hierarchical and split into strands**:

- EGRA and EGMA are separate instruments ([RTI EGRA Toolkit](https://shared.rti.org/node/257); [INEE EGMA](https://inee.org/resources/early-grade-math-assessment-egma-toolkit)).
- BEST Plus measures oral skill apart from BEST Literacy ([CAL](https://www.cal.org/?p=13953)).
- LASLLIAM gives the written code ("technical literacy") its own scale, separate from communicative language ([LASLLIAM guide](https://rm.coe.int/laslliam-reference-guide-eng/48802ec1c0)).

### Proposed design

The proposal copies the ASER ladder with BEST Plus-style locators ([ASER 2024 tasks](https://asercentre.org/wp-content/uploads/2022/12/ASER-2024-assessment-tasks.pdf) *(snippet)*; [CAL BEST Plus FAQ](https://www.cal.org/?p=20902)). It has five parts.

**Stage 0: tutor-run intake.** Three questions using icons and audio, tapped by the tutor:

- Home language.
- "Can you read in any language?", with script samples shown as pictures (Arabic, Latin, Persian, Cyrillic).
- Years of schooling: none, fewer than 2, 2 or more.

The answers set where each strand starts. Learners literate in another script need script transfer, not concepts of print, and they progress faster ([LESLLA Netherlands & Flanders](https://leslla.squarespace.com/netherlands)).

**Practice items.** Two practice items with feedback come before scored items, as in EGMA ([Levante math measure](https://researcher.levante-network.org/measures/direct-child-measures/executive-function/math/math)).

**Four strands**, each placed separately:

| Strand | Items (bottom to top) | Options | Reading needed |
|---|---|---|---|
| A. Oral English | Hear a word, tap a photo; then hear a one-step instruction, tap the scene; then hear a short phrase ("my name is…"), tap the matching picture | 4 photos | None |
| B. Print and letter-sound | Letter vs number; find your own name; hear /m/, tap the letter; tell b from d | 4 (2-option items use 7 of 8) | None |
| C. Decoding | Hear a CVC word, tap the written word; written word to photo; a sentence only if word level is passed | 4 | Yes, but this is the construct being tested |
| D. Functional numeracy (optional, separate) | Hear "seven", tap 7; which is more; read a price; read a clock or bus number; multi-digit recognition | 4 (2-option "which is more" uses 7 of 8) | Numerals only |

**Routing and stop rules.** These are inferences from ASER and EGRA, not validated for this population:

- **Locator:** each strand opens with a 3-item locator at its middle level. Two or more correct moves the learner up to a 5-item block; one or fewer moves them down.
- **Block pass mark:** 4 of 5. With 4 options, a pure guesser reaches 4 of 5 about 1.6% of the time; with 3 options, about 4.5%. A two-option item needs 7 of 8 to be as guess-resistant.
- **Placement:** the strand stops when a block fails just above one that passed, and the passed level becomes the placement. A floor failure gives "start at the beginning". A ceiling pass gives "strand complete".
- **Early stop:** 3 misses in a row in any strand stop that strand and record "not yet". This echoes EGRA's stop-if-the-first-line-is-wrong rule ([South African EGRA guide](https://sasoldbeedustream.co.za/pluginfile.php/63258/mod_resource/content/0/English%20EGRA_Teacher%20guide%2019%20JULY%202019.pdf)).
- **Low first probes:** connected text is never the first probe. Zero scores on connected-text subtasks are so common internationally that reports give them their own category ([AFLEARN](https://www.datafirst.uct.ac.za/sites/default/files/media/documents/dfru_uct_ac_za/2872/aflearn-report-paper1.pdf)).
- **Length:** roughly 8–13 items per strand, about 30–40 in total, or 10–15 minutes. That matches BEST Plus's 5–15 minutes ([CAL FAQ](https://www.cal.org/?p=20902)). Strand D can wait until a second sitting.
- **Err low:** start each learner one level below the estimated boundary, and let fast mastery skip them ahead. Placing too high costs more than placing too low.

**Delivery for non-readers:**

- Every item auto-plays audio and has a replay button.
- Options are pictures, with no text before Strand C.
- No timer: response time can be logged silently.
- No right/wrong signal during the test (already the case).
- End screens are positive: "You're starting here!"

This fits trauma-informed guidance on predictability and reduced pressure ([IRC Healing Classrooms](https://www.rescue.org/node/9548); [Harvard REACH](https://www.reach.gse.harvard.edu/blogs/welcoming-communities/series/my-digital-dreamkeeper-using-technology-enhanced-learning-and-human-centred-design-to-support-refugee-learners-wellbeing)). Refugee-background children show anxiety rates around 54% in a 2024 review ([PMC11098281](https://pmc.ncbi.nlm.nih.gov/articles/PMC11098281/)).

**Fit with existing code (inference).** The staircase already runs **one track per placement scale**. Map questions carry a `subject_name`, and `_placement_test.py` divides `MIN_QUESTIONS` across scales. `subject_levels` is already a dict keyed by scale, so the strands can begin as new scales in the "Map Test" entry. Moving from 2-in-a-row climbing to block routing changes `_placement.py`. Supporting picture-only options and the new `sort` type means widening `PLACEMENT_CONTENT_TYPES`. `get_recommended_start` would need to combine the strand results into a starting point; for example, Strand A low with Strand B high suggests a literate newcomer, who should get oral English plus script transfer. **The item pool also needs to roughly double**: from 108 items, many of them 9–11 per level, to at least 10–15 per level per strand. Otherwise blocks repeat items or borrow from neighbouring levels. Full IRT adaptive testing is not realistic yet: EuLeApp calibrated a 183-item pool on 307 children ([Frontiers 2025](https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2025.1522740/full)). Calibration later would need per-item response logs, which ADR 0002 currently deletes. That is a decision for the team (see open questions).

## Part 2b — Re-pacing the path: oral first, sounds slower, numbers functional

### Numbers are over-weighted in placement, not in lessons

The audit settles the "too much on numbers?" question with numbers:

- **Lessons:** numeracy is about 6% of items (Numbers 1–10 plus Numbers and time, about 48 items).
- **Placement:** numeracy is **25% of the level-1 pool**, alongside 3 colour items, and level 1 has no letters.

Lessons, then, aren't number-heavy. The placement test is, and it is testing the wrong numbers. Oral adults are often strong at verbal counting and handling cash but weak at reading multi-digit numerals. In one study, only 12 of 80 could pick out a number from a written list of similar multi-digit numbers ([FinDev Gateway / CGAP](https://www.findevgateway.org/paper/2017/01/oral-financial-numeracy-hypothesis-and-exploratory-test)). Applying that to refugee teens is an inference, but it suggests "count the stars" and "tap the number four" mostly confirm what teens already know. Practitioner guidance is to weave numbers in from day one *because* learners need them for shopping and transport ([CAL digest](https://cal.org/caela/esl_resources/digests/Ciancone.html)). It targets time, calendars and money ([VALRC](https://issuu.com/valrc/docs/june_2023-final/s/26705844)). The recommendation:

- Take numeracy out of the literacy placement and give it its own strand (Strand D).
- Swap "Numbers 1 to 10" counting for **functional written numbers**: euro prices, phone numbers, clock times and appointment cards, dates of birth, bus and metro numbers.
- Keep numbers a minority strand set in themes, not cut entirely.

### Survival language arrives about five levels too late

Greetings, classroom phrases, health and directions begin at **level 6** ("English: Everyday"), after learners can read. Levels 1–2 teach nursery nouns (cat, dog, duck, cow), colours and counting, with no "my name is" and no classroom instructions. Every framework's bottom rung includes oral survival language and following one-step spoken instructions:

- LASLLIAM level 1 is "Discovering literacy" ([LASLLIAM guide](https://danskogproever.dk/media/3m3dg3ir/laslliam-literacy-and-second-language-learning.pdf) *(search extract)*).
- Maryland's Beginning Literacy level expects learners to follow one-step spoken directions ([Maryland standards](https://www.dllr.state.md.us/gedmd/cs/eslcslevel.pdf)).
- The systematic review of classroom research names **oral skills development** and contextualised phonics as the evidence-backed pair ([Piccinin & Dal Maso 2021](https://consensus.app/papers/details/w:63306d6e-0461-482f-9e6b-e185ffd1a881/)).

Literacy learners also improve orally faster than in reading, and often take twice as long per benchmark ([CLB literacy guide](https://literacy.language.ca/section-8-eal-esl-literacy-and-the-clb/) *(search extract)*). So run an **oral survival strand from lesson one**, alongside phonics. It needs no reading: photo plus audio, with tutor-marked "say it" items. Content should cover:

- name, age, country
- "I don't understand / again please"
- body and "it hurts here"
- food, transport, shop and money
- shelter and school words
- help phrases

These lessons should use photos of teens and adults and Athens settings. The nursery register (baby animals, toys) is wrong for 15–17-year-olds and risks feeling patronising (an inference from WIDA's call for adolescent-appropriate initial literacy ([WIDA](https://wida.wisc.edu/sites/default/files/resource/FocusOn-SLIFE.pdf))). Adolescent SLIFE made significant gains with materials tied to their lives and interests ([Montero et al. 2014 via Switchboard](https://www.switchboardta.org/evidence/exploring-early-reading-instructional-strategies-to-advance-the-print-literacy-development-of-adolescent-slife/)).

### Letter sounds: half the current rate, every letter taught, decodable only

**What the path does now.** First Steps teaches 19 letter-sounds in groups of 6–7 per topic, with about 3–4 items per sound before moving on. **j, q, v, w, x, y, z never get a sound lesson**, yet Reading Start uses jet, jam, fox, box and six. Letter names A–Z come *after* sounds but in the same level. Early "stories" use untaught words (is, has, boy, happy).

**What the research supports:**

- Teach sounds, not names, a few at a time, starting with a set that makes words (s a t p, then i n m d…). Practitioners warn specifically against giving the whole alphabet with names but not sounds ([Vinogradov, LESLLA](https://lesllasp.journals.publicknowledgeproject.org/index.php/lesllasp/article/download/6082/4984); [Cochrane et al. 2022](https://consensus.app/papers/details/w:27e03769-b900-4287-929b-c2dd4b94ea29/)).
- Fewer, more consistent correspondences give better returns per hour ([Rognan et al. 2026](https://consensus.app/papers/details/w:f3d8f1a2-47b5-4afa-9585-fc2c55fab95a/); [Shapiro & Solity 2015](https://consensus.app/papers/details/w:c88e41a3-5da0-4f8e-bc4b-a9670272a6bf/)).
- UK programmes introduce **2–4 new letter-sounds a week**, but in *daily* lessons for native-speaking 4–5-year-olds ([Letters and Sounds](https://assets.publishing.service.gov.uk/media/5a7aa7b6e5274a34770e630c/Letters_and_Sounds_-_DFES-00281-2007.pdf); [Rocket Phonics](https://www.hachettelearning.com/phonics/rocket-phonics/systematic-synthetic-phonics)).

Scaled to 1–3 tutored sessions a week while oral English is also new, that gives the target below (an inference):

- **1–2 new sounds per session, at most 3–4 per week**, in sets of four.
- Blending into CVC words from the *first* set: "sat, pat, tap".
- Every letter used in later content taught first.
- Stories rewritten to be decodable from taught letters plus explicitly taught sight words.
- Letter names postponed until sounds are secure.

The phonics evidence is debated in degree ([Bowers 2020](https://consensus.app/papers/details/w:7c07e8dc-211f-4a72-9588-0a2bb5fe20b9/); [Castles et al. 2018](https://consensus.app/papers/details/w:266ce30d-2f4a-409e-89cf-35db354525e2/)). LESLLA researchers still agree that print-naive L2 learners need explicit code teaching, because literacy "is not acquired spontaneously" ([Kurvers et al. 2026](https://consensus.app/papers/details/w:81b8b2aa-b9d2-4a49-be34-789a6c553d43/)). That teaching should be balanced with meaning-focused work ([Maynard et al. 2024](https://consensus.app/papers/details/w:c02dbe16-362e-4cce-877d-f0334a84c540/)), which the oral strand and narrated books supply.

Year-one targets should be realistic. Dutch LESLLA adults needed **400–1,200+ hours** to reach basic reading, and only about 12% reached A1 after more than 1,200 hours ([Kurvers, LESLLA](https://lesllasp.journals.publicknowledgeproject.org/index.php/lesllasp/article/download/6191/5040/17824)). Teens have more plasticity than adults, but a programme logging perhaps 50–100 hours a year should aim for LASLLIAM 1–2: letters and sounds, own name, a few dozen words, CVC decoding. Sentence reading within weeks is not a realistic target (inference).

### Mastery, spaced review and return after absence

**Current rules.** The path has no pass mark, no mastery gate and no spaced review: grep finds nothing for spaced, review or mastery in `helpers/learning` or `helpers/gamification`. **A lesson with zero first-try correct answers still completes and earns full XP** (`docs/learning/lesson-activities.md:456-473`).

**What the evidence supports:**

- **Mastery criteria of 80–90% correct** ([Slavin 1987](https://Www.Gwern.net/doc/psychology/1987-slavin.pdf)), with mastery-learning effects around d = 0.58 ([Evidence for Learning](https://www.evidenceforlearning.org.au/the-toolkits/the-teaching-and-learning-toolkit/australasian-research-summaries/mastery-learning)).
- **Spaced retrieval over massed practice.** Practice testing and distributed practice are the only two techniques Dunlosky rated "high utility" ([APS](https://www.psychologicalscience.org/news/releases/which-study-strategies-make-the-grade.html)).
- The clearest single result for this app: first graders taught letter-sounds with spacing scored **72% vs 38%** at post-test, even though they did *worse* during training (56% vs 74%) ([Kryzanowski & Carnine 1980](https://consensus.app/papers/details/w:a36cb030-16f9-4023-9c02-e98afab0e3e2/?utm_source=claude_desktop)). Same-session accuracy, which is all the app records, overstates learning.

**Proposed rules** (inference from these findings):

- **Mastery:** a node counts as mastered at ≥80% first-try correct across two sessions on different days, or on a tutor-marked check.
- **Session mix:** about 20–30% new items and 70–80% interleaved review.
- **Review intervals:** the next session, then about three sessions later, then about two weeks. Expanding versus equal spacing matters less than spacing at all ([Leonard et al. 2024](https://consensus.app/papers/details/w:8bfa3ceb-5f39-4f44-bf87-420ee80414d5/?utm_source=claude_desktop)).
- **Skip ahead:** a learner scoring ≥90% first-try on a new node can test out of the next one.
- **Return after absence:** after a gap of more than about two weeks, a 5–8 item check of mastered items comes before any new content. Failed nodes drop back to "review" without resetting the path.

Absences are certain. Residents arrive at any time and age out at 18 ([EUAA](https://dip.euaa.europa.eu/node/10680)), and refugee SLIFE dropout at secondary level is reported at 75% or more ([WIDA](https://wida.wisc.edu/sites/default/files/resource/FocusOn-SLIFE.pdf)).

**Data prerequisite:** `completed_lesson_ids` has no timestamps (`docs/learning/learner-journey.md:402`) and answer logs are deleted at completion. Spacing and absence detection need per-node "last practised" and "mastery state" fields. Content volume matters too. EIDU's effect faded after midline, which its authors put down to running out of suitable content ([Major et al. 2026](https://consensus.app/papers/details/w:36a75d2b-0685-4a7a-8bb7-acf7307703f9/?utm_source=claude_desktop)). A review engine with only about 3–4 items per letter will cycle the same items, and only 10 of 111 worksheets serve levels 1–2.

### Gamification: reward mastery, not completion

The current design is already calm, with no timers and no loss states in games, and that should stay. The XP rule is the problem: XP rewards finishing a lesson, not learning from it. Gamification has small-to-moderate average benefits, g = .49 cognitive ([Sailer & Homner 2019](https://consensus.app/papers/details/w:10b59e28-10fd-47e6-94d6-f2ab1292b61a/?utm_source=claude_desktop)). But leaderboards, badges, competition and points are the elements most often linked to harm, including "gaming the system" ([Almeida et al. 2022](https://consensus.app/papers/details/w:d1d34831-e508-40d5-b6bc-db0549abcf1b/?utm_source=claude_desktop)). Recommendations:

- Tie XP and avatar unlocks to **first-try accuracy and mastered nodes**.
- Give smaller XP for review, so learners have a reason to do it.
- Never add loss-framed daily streaks. Session frequency is set by the programme, not the child, so prefer counters that never reset.
- Keep rewards personal or tutor-pair cooperative rather than ranked.

### English vs Greek is a programme decision

The app teaches **English only**. No Greek appears in courses, placement or worksheets, although learners live in Athens. In Greece, Greek is what gets a learner into school and through daily life:

- DYEP reception classes give 15 hours a week of intensive Greek ([Erasmus thesis](https://thesis.eur.nl/pub/70878/eobs_60378.pdf) *(snippet)*).
- UNICEF's non-formal programme made Greek its "primary focus" because it is vital for formal schooling ([UNICEF ACE brief](https://migrant-integration.ec.europa.eu/system/files/2024-05/%CE%91CE%20Brief%20ENGL.pdf.pdf) *(snippet)*).

English, on the other hand, is portable, motivating, and reportedly used as a lingua franca by young refugees in Thessaloniki ([Univ. Luxembourg preprint](https://orbilu.uni.lu/bitstream/10993/63420/1/Mapping%20policy_Preprint.pdf) *(snippet; attribution uncertain)*). It is also the language ACS volunteers and the existing content use. Greek spelling is far more regular than English, so decoding could come faster in Greek. That is a general transparency effect ([Malessa 2018](https://consensus.app/papers/details/w:5f9652b5-5e9f-4d58-b14c-b14840d52f0d/)); no Greek-specific LESLLA study was found.

The options are:

1. **English only, as now.**
2. **English literacy plus a Greek oral survival strand.** Cheap, because oral items need no script, and bilingual ACS tutors can mark them.
3. **A full Greek literacy track as an alternative path.**

Because starting two new scripts at once is heavy for a true non-reader (an inference, not sourced), the defensible middle ground is option 2, with letter-level literacy in one script at a time. The choice depends on facts only The HOME Project has: which language residents learn at school, and how many plan to move on.

## Prioritised roadmap

| Horizon | Item | Why first | Owner / note |
|---|---|---|---|
| **Now (days)** | Check audio in a real browser and PostHog `read_aloud_fallback`, then fix release-job audio generation | Everything else depends on sound | Ops: needs deploy and secret rights the audit account lacks |
| Quick win | Auto-play prompt audio in quizzes, as games already do | Takes the reading demand out of instructions | Small change to `quiz.jx` |
| Quick win | Start placement at level 1, move the 4 numeracy items out of the L1 pool, add a 4th option to placement MC | Removes the worst misplacement and cuts guessing from 33% to 25% | Content plus `START_LEVEL` |
| Quick win | Replace `read_word` self-report with a tutor-marked `tutor_check` item | Puts the strongest moderator (adult involvement) to work | New content type |
| Quick win | Add sound lessons for j q v w x y z; make early stories decodable; remove typing items before the alphabet | Fixes sequence errors the audit found | Content only |
| Quick win | Pointer/touch support for drag-drop | Drag items may not work on learners' phones (unverified) | `quiz.jx` |
| Medium (weeks) | Oral survival strand in First Steps, with photos and a teen register | Survival language currently starts at level 6 | Content plus photo `context_image` |
| Medium | Blending items with recorded phoneme audio; letter-tile `word_build` | The core decode and encode pair | New type plus audio recording |
| Medium | Mastery state, timestamps, spaced review queue, return-after-absence check | Same-session accuracy overstates learning | Model change; touches ADR 0002 and `completed_lesson_ids` |
| Medium | Strand-based placement (A–C, D optional) with block routing and stop rules; double the pool | One blended level misplaces common learner profiles | `_placement.py`, pool authoring |
| Medium | Re-base XP on first-try accuracy and mastery | Stops rewarding completion with zero learning | `helpers/gamification/_xp.py` |
| Larger | Narrated read-along books with highlighting that fades | Concepts of print and comprehension | Word-timestamp audio |
| Larger | Finger tracing paired with tutor-marked paper copies; more level 1–2 worksheets (currently 10) | Motor skills; offline practice | Canvas work plus worksheets |
| Larger | Home-language instruction audio (Dari/Pashto, Arabic, Urdu…); finish the roughly 50% untranslated learner UI | Instructions are English-only | Translators; audio |
| Larger | Greek oral strand or Greek track, depending on the programme decision | Language of school in Greece | Programme decision first |
| Larger | Tutor "today's plan" card per learner from mastery data | TaRL-style structure for untrained volunteers ([J-PAL](https://www.povertyactionlab.org/print/pdf/node/4537)) | Builds on mastery data |

## Open questions for the programme team

The programme team needs to answer these before the larger work starts:

1. **Target language.** Which language do HOME residents learn at school, and roughly what share expect to stay in Greece? That decides between English only, English plus Greek oral, or a Greek track.
2. **Learner profile.** What is the real mix of home languages, years of schooling and literacy in another script? Intake data would set the Stage 0 defaults and the order of home-language audio.
3. **Dose.** How often and for how long do pairs actually meet, and do learners use the app between sessions? The pacing above assumes 1–3 sessions a week.
4. **Data retention.** Will the team relax ADR 0002 enough to keep anonymised per-item placement responses and per-node timestamps? Spaced review and any later item calibration depend on it.
5. **Tutor role.** Are volunteers willing and briefed to mark oral items and paper tracing? Tutor-marked types only work if tutors trust them and use them consistently.
6. **Devices.** What do learners use (shared tablets, own phones, shelter computers)? This decides touch drag, tracing, and whether an offline English voice exists.
7. **Analytics.** Can someone with access pull PostHog `game_answer {first_try}`, `quiz_show_hint` and the placement distribution? This review had no learner data, so its claims about pace rest on research, not on observed IntegratED learners.

## Conclusion

The main finding is that IntegratED's weak point is the floor of the curriculum, not its range. The upper courses (digraphs, grammar, survival themes) are reasonably built. The learner the programme exists for (an unschooled 16-year-old who speaks no English and has never held a pencil) meets a test pitched above him, instructions he cannot read, and probably no sound. He then moves through letters at a pace designed for English-speaking five-year-olds in daily lessons, with completion counted as success. The research suggests the remedy is less about more game mechanics and more about structure. Evidence-based apps for this population show small effects. Their gains come from sequence, audio, spaced retrieval and adult involvement, and IntegratED already has the adult, in every session.

So the most useful reframing is to treat the app as the volunteer's script and scorekeeper, not as a self-contained tutor. Tutor-marked items, strand-based placement and mastery tracking all serve that role. They turn untrained school students into the structured, level-matched instruction that made volunteer-led Teaching at the Right Level work, and that made unstructured volunteer help fail ([J-PAL](https://www.povertyactionlab.org/print/pdf/node/4537)). The English-vs-Greek decision sits outside the codebase. It will shape the path more than any technical change listed here.

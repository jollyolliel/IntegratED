# IntegratED learning content: full research findings

*Comprehensive reference for the refugee-literacy curriculum review. Compiled 2026-12-20. No code was changed.*

This document collects everything found during the review: the audit of the current app, the research evidence (with every number and citation kept), the gap analysis, all recommendations, and the limits of the evidence. The shorter synthesis is `reports/Refugee literacy curriculum review.md`. The detailed implementation plan for a diagnostic, multi-strand placement ("map") test is in `reports/Map test diagnostic profile handoff.md`, written in parallel.

**How to read the labels**

| Label | Meaning |
|---|---|
| *(snippet)* | Taken from a search-result extract; the source page itself could not be fetched. Check the original before quoting. |
| *(secondary)* | Taken from a summary or write-up of the source, not the source itself. |
| *(unverified)* | The figure was seen but its wording or context could not be confirmed. |
| **Inference** | The author's reasoning from the evidence, not a sourced finding. |
| **OBS** | An auditor's opinion about the app, based on reading the code and content. |

Sources for each section are in the five research notes in `research_notes/Refugee literacy curriculum review/`: `current_app_content.md` (app audit), `literacy_curricula_and_sequence.md`, `app_activity_types.md`, `refugee_pedagogy_and_pacing.md`, `placement_and_mastery.md`.

---

## Contents

1. Executive summary
2. The audience
3. Full audit of the current app
4. Research findings by theme
5. Gap analysis
6. Recommendations
7. Prioritised roadmap and open questions
8. Evidence quality and limits
9. Reference list

---

## 1. Executive summary

**Who the app is for.** The learners are residents of The HOME Project's shelters in Athens: mostly boys aged 13–18. Nationally, about 92% of unaccompanied minors in Greece are boys and only about 12–13% are under 15 ([EUAA DIP Sept 2025](https://dip.euaa.europa.eu/node/10680); [Dec 2025](https://dip.euaa.europa.eu/node/10486)). Many have little or no schooling; among Afghan and Iraqi children in Greece, more than a third had never attended school ([Save the Children](https://www.savethechildren.net/node/1565)). They join at any time and leave at 18. They are adolescents, not young children, and most cannot yet read in any language.

**The most urgent problem is probably not pedagogy but sound.** Every production deploy since at least 2026-12-05 has logged "Audio: ready for 0 of 1990 spoken texts". If this holds in the browser, placement "listening" items show written English text instead of playing audio, and quiz audio only plays if the learner taps a small button, using the device's robot voice (or nothing). This has not been checked in a real browser. It must be checked and fixed first; everything else assumes working audio.

**What the app does today.** Four English courses (42 topics, 159 lessons, about 770 items plus 106 inside story groups) and a 108-item placement pool. About 80% of items are "tap one of three". There is no in-app production: no tracing, no letter tiles, no checked speaking. All images are emoji. The placement test is a single 10–20 item staircase starting at level 2, with a 33% guess rate per item, mixing oral vocabulary, letter knowledge and numeracy into one number. The path teaches 19 letter-sounds at about 3–4 items each, never teaches j q v w x y z as sounds, has no mastery gate, no spaced review, and awards full XP for a lesson with zero first-try correct answers. Survival English starts at level 6, after learners can read. No Greek is taught.

**What the research says.**
- Every framework for this level (LASLLIAM, CLB, UK ESOL, ACSF, NRS) puts a literacy band below ordinary beginner level. Its bottom rung is tiny and concrete: oral survival language, one-step spoken instructions, telling letters from numbers, own name, pen control.
- The sequence with the most support: oral vocabulary throughout; explicit, systematic, contextualised phonics (letter *sounds*, a few at a time, starting with a word-making set like s a t p i n); blending from the first set; a few personally relevant sight words; numbers taught functionally.
- Progress is slow and that is normal. Dutch adults needed 400–1,200+ hours for basic reading; about 12% reached A1 after more than 1,200 hours.
- Digital literacy apps have small-to-moderate effects (g ≈ 0.2–0.5). Game elements and adaptivity make "little difference". GraphoGame averages g ≈ 0 but **g = 0.48 when adults stay involved**. IntegratED has an adult in every session; that is its biggest structural advantage.
- Strong mechanics missing from IntegratED: blending, word-building from letter tiles, tutor-marked oral items, narrated read-along books, tracing.
- All good placement tools for this level are oral, hierarchical and split into separate strands (oral language, letters/decoding, numeracy), with simple thresholds such as ASER's 4 of 5 and early-stop rules.
- Mastery criteria of 80–90%, spaced retrieval and cumulative review have strong evidence. Spaced letter-sound practice gave 72% vs 38% at post-test, despite looking worse during training.
- Gamification helps a little on average, but points, badges, leaderboards and competition are the elements most often linked to harm.

**What to do, in order.** (1) Verify and fix production audio. (2) Quick wins: auto-play quiz audio; start placement at level 1 and take numeracy out of the level-1 pool; add a fourth option; replace the self-reported "I read it" with a tutor-marked item; teach the missing letter-sounds; make early stories decodable; remove typing before the alphabet; add touch support for drag. (3) Medium: an oral survival strand from lesson one, in a teen register with photos; blending and letter tiles; mastery state with spaced review and a return-after-absence check; a multi-strand diagnostic placement test (see the handoff file); XP tied to first-try accuracy and mastery. (4) Larger: narrated books, tracing with paper copies, home-language instruction audio, and a Greek strand or track once the programme decides.

**The one decision outside the code.** English, English plus Greek oral survival language, or a Greek literacy track. Greek is the language of school and daily life in Greece; English is portable, motivating and the volunteers' language. Only The HOME Project knows which language residents learn at school and how many plan to move on.

---

## 2. The audience

### 2.1 The HOME Project

| Fact | Figure | Source |
|---|---|---|
| One shelter in Kypseli, Athens | 24 boys aged 13–18 | [SNF](https://www.snf.org/en/news-stories/stories/a-better-tomorrow-for-unaccompanied-teenagers-in-greece/) *(snippet)* |
| Three newer Athens shelters (with Movement On The Ground) | 16 children aged 13–18 each | [Greek Reporter](https://greekreporter.com/?p=613826) |
| Number of shelters | 14, two for girls and young mothers with children ([Greek Reporter](https://greekreporter.com/?p=612262)) vs 11 in an earlier piece ([Greek Reporter](https://greekreporter.com/?p=613826)); sources conflict | as cited |
| Funding note | Dutch government backed Greek UAM shelters with EUR 3–4 million | [Government of the Netherlands](https://www.government.nl/themes/migration-and-travel/asylum-policy/tackling-the-refugee-problem/support-to-greece-for-unaccompanied-minors) |
| Schooling (2018) | HOME described as privately funded; residents "all attend Greek schools" | [Greek Reporter 2018](https://greekreporter.com/2018/03/14/children-fleeing-war-find-new-home-in-greece/) (old; may be out of date) |

No current HOME Project figures on nationality mix, length of stay or school enrolment were found. Its website and annual reports were not reached.

### 2.2 Unaccompanied minors in Greece

- **Sept 2025 (Greek Ministry data):** about 1,989 unaccompanied minors (UAM) in Greece, **92% boys**, **12.1% under 15** ([EUAA DIP](https://dip.euaa.europa.eu/node/10680)).
- **Dec 2025:** 13.1% under 15; 1,243 in accommodation centres, 205 in semi-independent living ([EUAA DIP](https://dip.euaa.europa.eu/node/10486)).
- So roughly 87–88% are aged 15 or older.
- **Arrivals 2025:** 89% of unaccompanied children arriving in Bulgaria, Cyprus, Greece, Italy and Malta were aged 15–17. Greece had 3,007 unaccompanied children among 9,978 child arrivals. Top nationalities in the region were Egypt, Eritrea, Somalia, Bangladesh and Ethiopia (a regional, not Greece-only, breakdown) ([UNHCR/UNICEF/IOM 2025](https://www.unicef.org/eca/media/44151/file/2025%20Migrant%20and%20Refugee%20Children%20in%20Europe_UNHCR_UNICEF_IOM.pdf)).
- **Afghanistan** was the top nationality among the 24,057 beneficiaries of UNICEF's All Children in Education (ACE) programme up to early 2024 ([UNICEF ACE brief](https://migrant-integration.ec.europa.eu/system/files/2024-05/%CE%91CE%20Brief%20ENGL.pdf.pdf) *(snippet)*).
- No Greece-only nationality breakdown for UAM in 2025 was found.

### 2.3 Schooling and literacy

- Children from Afghanistan and Iraq had the lowest education levels; **more than a third had never attended school** ([Save the Children / Greek Council for Refugees](https://www.savethechildren.net/node/1565)).
- 2017 UNICEF figures: about **29%** of school-age refugee and migrant children in Greece were enrolled in formal education. Among unaccompanied and separated children in shelters, **44% attended school and 56% were out of school** ([UNICEF Greece](https://www.unicef.org/greece/en/media/greece-back-school-refugee-migrant-children)). Save the Children later said fewer than one-third were enrolled and attending even before COVID-19 ([Save the Children](https://www.savethechildren.net/node/1565)).
- Many older minors fall into "educational limbo" because compulsory schooling doesn't reach them ([Panteion study](https://migrant-integration.ec.europa.eu/system/files/2023-03/Panteion_Research%20Study%20on%20Homeless%20UAC.pdf), student work).
- Little is known about refugees' educational backgrounds, especially in numeracy ([ZDM 2020](https://link.springer.com/doi/10.1007/s11858-019-01111-2)).
- No source quantifies how often refugee children in Greece are literate in their first language. That would come from HOME's intake data.

### 2.4 Ageing out at 18

- An IRC report on UAM turning 18 in Greece finds the core problem is the lack of continuity between child-protection and adult systems ([IRC 2026](https://www.rescue.org/sites/default/files/2026-09/IRC%20Transition%20of%20UAC%20to%20adulthood%202026%20final.pdf)).
- The Helios Junior programme links former UAM residence rights to education ([Council of Europe](https://www.coe.int/en/web/youth-peace-dialogue/-/helios-junior-programme-greek-ministry-of-migration-and-asylum)).

### 2.5 The Greek education context

- **DYEP** are afternoon reception classes in public schools near refugee accommodation, for students with little or no Greek: **15 hours a week of intensive Greek** as a foreign language. Legal basis: Law 4415/2016 Art. 38 and Ministerial Decision 131024/D1/8-8-2016 ([Erasmus thesis](https://thesis.eur.nl/pub/70878/eobs_60378.pdf); [MDPI Languages 7(2):82](https://www.mdpi.com/2226-471X/7/2/82)) *(snippet)*.
- Researchers flag a need for new Greek-as-a-foreign-language materials and intercultural teacher training; schools must assess refugee students' Greek for placement ([MDPI Languages 7(2):82](https://www.mdpi.com/2226-471X/7/2/82)).
- Greek reception classes (ZEP/DYEP) give intensive support but access has been uneven; Human Rights Watch calls the options limited in scope ([HRW](https://hrw.org/node/320357)).
- **UNICEF ACE** (Sept 2021–Feb 2024) reached **24,057** refugee and migrant children aged 4–17 with non-formal education including Greek, English, maths and science. **Greek is the primary focus** because it is vital to joining formal classrooms. Non-formal classes were especially valuable for secondary-age and unaccompanied minors; children rated them positively, and language was the common obstacle in formal classes ([UNICEF ACE brief](https://migrant-integration.ec.europa.eu/system/files/2024-05/%CE%91CE%20Brief%20ENGL.pdf.pdf) *(snippet)*; [EC Home Affairs ACE](https://home-affairs.ec.europa.eu/projects/greece-all-children-education-ace_en); [UNHCR Greece](https://unhcr.org/gr/en?p=18083)).
- Young refugees in Thessaloniki, when offered an interpreter, often chose to continue in English, a sign of English as a youth lingua franca ([Univ. Luxembourg preprint](https://orbilu.uni.lu/bitstream/10993/63420/1/Mapping%20policy_Preprint.pdf) *(snippet; attribution within the result uncertain)*).

### 2.6 What this means (inference)

- The audience is mostly **15–17-year-old boys with a short horizon**. Content should be adolescent or adult in register: real photos, real tasks (phone, bus, clinic, papers, work). Nursery themes (toys, baby animals) risk feeling patronising.
- Learners join and leave at any time, so the app needs a quick entry assessment and short self-contained units, not a long fixed sequence.
- Home languages vary (Dari/Pashto, Urdu, Arabic, Bengali, Somali, Tigrinya and others), which matters for home-language audio.
- Some learners will be literate in another script (Arabic, Persian) and will need script transfer rather than literacy from scratch.

---

## 3. Full audit of the current app

*Source: read-only audit on 2026-12-20 of the repo (deployed commit `3837a4c`), the production content file `gs://integrated-worksheets/content/questions.json` (381 KB), the worksheet manifest and files, `gcloud run services/jobs describe`, and release-job logs. The repo copy `seed/files/content/questions.json` is only a small dev sample; the real curriculum is the bucket copy (`docs/learning/content.md:3-13`).*

### 3.1 Content model and size

Hierarchy: `Subject` (shown as "Course") → `Topic` → `Lesson` → `Question`. A lesson is either a quiz (`game_type: null`) or one minigame (`docs/learning/README.md`, `docs/learning/content.md:21-142`).

| Entry | English placement band | Topics | Lessons | Items* |
|---|---|---|---|---|
| Map Test (placement pool) | – | – | – | 108 placement questions |
| English: First Steps | levels 1–2 | 9 | 33 | ~178 |
| English: Reading Start | levels 3–5 | 12 | 45 | ~224 |
| English: Everyday | levels 6–7 | 11 | 41 | ~187 |
| English: Sentences & Grammar | levels 8–10 | 10 | 40 | ~181 |
| **Total courses** | | **42** | **159** | **~770 top-level entries** |

*Top-level entries per lesson; `text_group` wrappers hold 106 further child questions.

**Lesson modes:** quiz 99, match_up 21, word_storm 11, rocket 11, garden_grow 9, potion_workshop 8. So 60 of 159 lessons are games.

**Item counts by `content_type`** (top level / inside text groups):

| content_type | Top level | In text_groups |
|---|---|---|
| multiple_choice | 543 | – |
| text_comprehension_multiple_choice | 0 | 72 |
| text_comprehension_fill_blank | 63 | 9 |
| vocabulary_audio | 37 | – |
| text_comprehension_drag_drop | 33 | 3 |
| text_comprehension_read_word | 27 | 4 |
| text_group | 23 | – |
| open_answer | 22 | 4 |
| match | 21 | – |
| text_comprehension_word_selection | 1 | 14 |
| text_comprehension_picture | **0** | – |
| text_comprehension_image_selection | **0** | – |

`context_image` (real images) is used **0 times**: every picture in the curriculum is an emoji.

**Language taught: English only.** No Greek anywhere in courses, placement or worksheets. Greek appears only as a survey language option and as UI translation `el`.

### 3.2 Question types

Accepted types are in `CONTENT_TYPES` (`helpers/content/_schema.py:37-54`). Grading is in `helpers/learning/_validators.py:118-144`. Quiz rendering is in `templates/pages/learner/learning/quiz.jx:395-500`. All interaction is **tap, drag or keyboard typing**. There is no tracing, handwriting, drawing, recording, speech recognition, or "listen to a sentence and build it" type.

**Fields common to every type:** `content_type`; `question_prompt` (header, e.g. "Listen and tap"); `question_text` (the stem, always **shown as English text**); optional `question_subtext`; `question_sound`/`option_sound` (flags now ignored, `content.md:206-211`); optional `context_text`/`context_image` (via `text_group`).

| Type | Required schema fields | Real interaction (code) | Grading | Audio / pictures / home language |
|---|---|---|---|---|
| `multiple_choice` (also `text_comprehension_multiple_choice`, `_picture`, `_image_selection`, which behave identically) | `options[]`, `answer` ∈ options | Tap one card (`MCOptions.render`, `quiz.jx:637-641`). A wrong tap clears the selection; learner retries until right | Exact match, case-blind (`_validators.py:33-45`) | Speaker button reads `question_text` on tap only (`quiz.jx:275-279`); no auto-play in quiz. Options are emoji or English words. No option read-aloud found in `components/mc_options.jx` |
| `vocabulary_audio` | `word_bank[]` | Row of word chips; tap a chip to hear it (`quiz.jx:592-607`); "Continue" | Always correct (`_validators.py:121-123`) | The only "listen and repeat" activity; repeating is unchecked (no mic) |
| `text_comprehension_read_word` | `options: ["I read it"]` | Shows a word or phrase; subtext "Read it to your volunteer, then tap I read it." | Always correct | Self-report; depends on a volunteer being present |
| `text_comprehension_fill_blank` | `question_text` with `{input}`, `fill_blank_options[]` (accepted answers) | Inline `<input type=text>`: **keyboard typing** (`quiz.jx:445-447`) | Any accepted answer, exact (`_validators.py:63-77`) | Answer offered as a hint after the 3rd wrong try (`helpers/learning/_run.py`) |
| `open_answer` | `answer` (+ optional extras in `fill_blank_options`) | Free text box: typing (`quiz.jx:649-655`) | Exact match | Hint after 3 wrong |
| `text_comprehension_drag_drop` | `{input}` blanks, `fill_blank_options[]` in order, `word_bank[]` (with decoys) | HTML5 drag of chips into blanks (`quiz.jx:448-466, 569-631`). **No touch or pointer fallback in the code** (grep for touch/pointer finds nothing) | All blanks right | – |
| `text_comprehension_word_selection` | `word_selection_correct_words[]`, usually `context_text` | Tap every matching word in a passage | All and only correct words; partial credit shown (`_validators.py:80-100`) | – |
| `match` | `match_pairs[{left,right}]` (4–8) | Only in the Match Up game: tap a word, then its partner; builds a train | Per pair (`POST /api/match-up/<id>/pair`) | Items read aloud via GameKit |
| `text_group` (import-only wrapper) | `context_text`/`context_image`, `questions[]` | Shared passage or emoji row shown beside each child question | – | Used for stories and "look and count" |

**Real examples from the production file (verbatim):**

- MC, listening with picture options: `{"question_prompt":"Listen and tap","question_text":"Tap the cat.","options":["🐱","🐶","🐟"],"answer":"🐱"}` (First Steps > Look and listen > Animals).
- MC, phonics: "Which letter does sun start with?", options `["a","s","t"]` (First Steps > Sounds s,a,t,p,i,n).
- vocabulary_audio: "Tap each word to hear it. Say it after me.", word_bank `cat, dog, fish, bird, cow, duck`.
- read_word: `question_text:"sat"`, subtext "Read it to your volunteer, then tap I read it."
- fill_blank: `"{input}ig 🐷"`, accepted `["p"]`, subtext "What sound does pig start with?"
- open_answer: "Type the first letter of dog." → `d` (First Steps, level 2: typing a letter before the alphabet topic).
- drag_drop: `"1, 2, 3, {input}, 5, 6, {input}, 8"`, fill `["4","7"]`, bank `["7","2","9","4"]`.
- word_selection: "Tap every b.", context `"b   d   b   p   b   q   d"`.
- match: `cat=🐱, dog=🐶, book=📖, bag=🎒, sun=☀️, apple=🍎`.
- text_group story (Reading Start L3): "Sam is a boy. Sam has a cat. The cat is big. The cat is on a mat. Sam can pat the cat…" + MC "What does Sam have?".

**Quiz rules** (`docs/learning/lesson-activities.md:456-473`): every question must eventually be answered correctly to finish (unlimited retries). Score = first-try correct. **No pass threshold**: a lesson with 0 first-try correct still completes and earns full XP. Replays are allowed and earn nothing.

### 3.3 The placement ("map") test

Code: `helpers/learning/_placement.py`, `helpers/learning/_placement_test.py`; page `templates/pages/learner/map.jx`; API `routes/api/map_test.py`.

**Algorithm**

- One staircase per placement scale; only "English" exists.
- Start at **level 2** (`START_LEVEL`).
- Climb a level after **2 correct in a row** (`CONFIRM=2`); step down one level after any wrong answer. At level 1, two misses in a row settle at the floor (`FLOOR_MISSES=2`).
- Settles when bracketed (pass L, fail L+1) or when floor or ceiling is reached, **and** at least 10 answers are given.
- Length **10–20 questions** (`MIN_QUESTIONS`, `MAX_QUESTIONS` in `_placement_test.py`).
- Questions are picked at random from the pool at the target level; a level that runs dry borrows from a neighbour.
- The learner never sees right or wrong.
- Only `multiple_choice` and `open_answer` are allowed (`PLACEMENT_CONTENT_TYPES`).
- All MC items have **3 options, so guessing scores 33%**. With 2-in-a-row to climb, a pure guesser climbs a level with p ≈ 0.11 per pair.

**Result.** Only `Learner.subject_levels = {"English": L}` is kept; the session and per-item history are deleted (ADR 0002). `get_recommended_start` maps L to the course whose band holds it and the first topic at the highest topic level ≤ L (`docs/learning/learner-journey.md:369-390`). All courses and topics stay open; the result is a suggestion. Learners can defer ("I'll do this later").

**Pool: 108 questions on 10 levels** (16, 12, 11, 11, 11, 10, 10, 9, 9, 9).

- Audio-only ("listening", no words shown while the clip plays): all of L1–L2, 7 of 11 at L3, 2 at L4, 2 at L5, 1 at L6, 1 at L7.
- Open answer (typing): one each at L6–L10.

| Level (items) | Skills tested |
|---|---|
| 1 (16) | Spoken English noun → emoji: cat, dog, fish, apple, bus, book, sun, ball, hand (9); colours red/blue/green (3); counting "two stars", "three apples" (2); numeral recognition "number four/one" (2). **4 of 16 = 25% numeracy; 3 of 16 colours; 0 letters.** |
| 2 (12) | Initial letter of a spoken word (5: sun, dog, moon, pig, fish); initial-sound picture match (3); letter names G, M (2); visual letter match "Find b" (1); alphabet order "after A" (1) |
| 3 (11) | Spoken word → choose written CVC (6, including book, frog); word ↔ emoji reading (3); one-sentence comprehension (1); rhyme (1) |
| 4 (11) | Digraph words ship/fish/bath/chick; sight-word cloze (the, what, and, was); listening cloud/spoon; sentence → picture |
| 5 (11) | Long vowels and r-controlled (rain, goat, tree, kite, light, star); two two-sentence comprehension items; "same sound as play"; listening night/wheel |
| 6 (10) | Greetings, "How are you?", numeral twelve, telling time, days, classroom instruction, "say it again please", preposition *at*, type "name" |
| 7 (10) | Bakery, €2.50, headache, umbrella, turn-left arrow, fruit, "like playing", museum, type "apples" |
| 8 (9) | to be, pronouns, plurals, a/an, opposites, prepositions, there is/are, type "children" |
| 9 (9) | present simple vs progressive, do/does, question words, type "watches" |
| 10 (9) | past simple, a 3-sentence passage with 2 questions, type "walked" |

Every question text is English, e.g. L1 "Tap the hand." `['👃','👂','✋']`; L2 "Which letter does moon start with?" `['m','d','n']`. Because the test starts at level 2, a non-reader's first item is a letter question.

### 3.4 The learning path

Order is topic `level`, then file order. Lessons have about 6 items each (games exactly 6 MC; Match Up 6 pairs).

**English: First Steps (levels 1–2): "Listen, look and tap"**

| Level | Topic | Lessons, items | Content |
|---|---|---|---|
| 1 | Look and listen | 4, 21 | 12 nouns (animals, school objects): listen and tap emoji; match; Lantern Sky |
| 1 | Colours | 4, 19 | 9 colours |
| 1 | Numbers 1 to 10 | 4, 24 | Counting emoji sets, numeral recognition, number order drag-drop; Potion and Rocket games |
| 1 | Letter shapes | 3, 13 | Visual discrimination b/d/p/q, m/n/w, u/n/v; capital ↔ small match |
| 2 | Sounds s,a,t,p,i,n | 4, 25 | Initial sound → letter, picture with same initial sound, first CVC words (sat, pin), typing the first letter |
| 2 | Sounds m,d,g,o,c,k | 3, 19 | |
| 2 | Sounds e,u,r,h,b,f,l | 3, 19 | |
| 2 | The alphabet | 4, 20 | Letter names A–Z, "what comes after", vowels, order drag-drop, capital/small match |
| 2 | First words | 4, 18 | Word ↔ picture, first sounds, read aloud cat/dog/"a red hat" (self-report), counting, review rocket |

**Letter-sound coverage:** 19 letters in Jolly-Phonics-like groups. **j, q, v, w, x, y, z never get a sound lesson**, yet Reading Start CVC items use jet, jam, fox, box and six.

**English: Reading Start (levels 3–5): phonics**

- L3: Short vowels (3 lessons, 18 items); CVC words (4, 20: blend, word families, change-one-letter, "Write the word: c, a, t" typing); Little stories (4 lessons, 3 stories of about 7 sentences + MC).
- L4: sh/ch/th (4, 24); Sight words 1 (the, and, here, for, see, come, make, not, can, find); Sight words 2 (they, what, was, but, with, been, had, from, then, does). **20 sight words total, 3–4 per lesson**, about one practice item each.
- L5: ai/ay, ee/ea, oa/ow, igh, magic e (a-e, i-e, o-e), ar/or/er/ir/ur: each 3–4 lessons, most with a short story.

**English: Everyday (levels 6–7): survival/functional English**

- L6: Hello and goodbye; In the classroom; Numbers and time (11–20, tens to 100, clock); Days and months; My day.
- L7: Food and drink; Shopping (prices); My body and health (doctor); Around Athens (places, directions); Weather; Sport and hobbies.

**English: Sentences & Grammar (levels 8–10):** to be, pronouns, a/an and plurals, adjectives and comparatives, prepositions, present simple, present progressive, questions, past simple, reading (3 passages).

**Skill share (approximate, by topic):** numeracy 2 of 42 topics (Numbers 1–10 and Numbers and time, about 48 items, **~6% of lesson items**) plus scattered counting items; phonics/decoding about 18 topics; vocabulary/functional about 13; grammar 10. **Numbers are not dominant in lessons, but they are 25% of the level-1 placement pool.**

**Pacing and progression rules**

- No locking: every course and topic is open (`content.md:27`); the placement result is only a recommendation.
- No mastery gate, no pass mark, no spaced repetition or review scheduling. Grep for spaced/review/mastery in `helpers/learning` and `helpers/gamification` finds nothing. Review exists only as hand-written "Review rocket" lessons and repeated items (e.g. "Remember? Tap the cat.").
- In First Steps, one 6–7-letter group = 3–4 lessons ≈ 19–25 items ≈ **3–4 items per letter-sound**, then the next group.
- Letter names A–Z come after sounds but in the same level.
- Early "stories" use untaught words (is, has, boy, happy), so they are not decodable from the taught sequence.
- `completed_lesson_ids` has no timestamps (`learner-journey.md:402`); answer logs are deleted at completion.

**XP and rewards** (`helpers/gamification/_xp.py:9-13`): quiz 50 XP; games `correct×10+50` plus bonus; level-based multiplier 1.0–2.0; `XP_PER_LEVEL=500`; 7 levels Rookie → Legend; first completion only. Levels unlock avatar items (Face System). A golden potion doubles the next lesson's XP.

### 3.5 Minigames

From `docs/learning/lesson-activities.md:484-511`:

- All calm: no timer, no loss state.
- Rocket, Word Storm ("Lantern Sky"), Garden Grow and Potion Workshop serve **multiple-choice questions only** (6 per lesson).
- Match Up serves one `match` question (4–8 pairs).
- Game pages auto-speak the question via `GameKit.speakQuestion` (e.g. `rocket.jx:514`) plus a speaker button. This is the one place prompts are spoken automatically.
- 60 of 159 lessons are games, and they reuse the same tap-one-of-three skill as the quiz.

### 3.6 Worksheets

- `gs://integrated-worksheets/content/worksheets/manifest.json`: **111 entries**: 42 markdown sheets + 69 PDFs (70 PDF objects in `gs://integrated-worksheets/worksheets/`).
- By course: Reading Start 65 (53 PDF: 20 sight-word sheets `01_the.pdf`…`20_does.pdf`, 32 `phonics2-lesson-01…32` (ai/ay…ir/ur), `cvc-reading-texts.pdf`); Sentences & Grammar 21 (16 `grammar-book-*.pdf` + test); Everyday 15; First Steps 10.
- By level: 1:4, 2:6, 3:4, 4:23, 5:38, 6:9, 7:6, 8:10, 9:7, 10:4. **Only 10 sheets for levels 1–2**, where most learners start, against 61 for levels 4–5.
- Tags: writing 93, reading 66, phonics 45, spelling 43, tracing 23, sight-words 22, grammar 22, vocabulary 18, speaking 14, listening 10, numbers 4.
- Markdown sheets mirror topics 1:1 and include a "For the volunteer" box, e.g. `first-steps-03-numbers-1-to-10.md`: trace and write 1–10, count and draw, "Say it in English".
- Teachers assign and print sheets to a pair (`docs/features/worksheets.md`); learners see them on the dashboard.
- **Worksheets are the only place handwriting or tracing exists, and it is offline, on paper.**
- The AI assistant (`docs/features/ai-assistant.md`) is a teacher tool for roster and data operations; it does not generate learner content.

### 3.7 Languages and translations

- **UI languages:** `NATIVE_LANGS` = en, ar, tr, es, fr, uk, fa, ps, so, rhg, ti, sw, el (`helpers/i18n.py:11`); RTL for ar, fa, ps.
- In every non-English file, about **160 of 311 `learner.*` keys are still identical to English** (untranslated placeholders), so roughly half of learner screens are untranslated.
- Missing major learner languages: Urdu, Kurdish, Lingala, Bengali, Wolof and others; no Dari-specific file.
- **Lesson content is never translated.** Prompts such as "Listen and tap" or "Which letter does sun start with?" are English strings in `questions.json`. There is no home-language instruction audio.
- **Survey (gate before placement):** `templates/pages/learner/survey.jx` is a text form (full name, age, personality "Logical & Analytical", hobbies, languages limited to English, Arabic, Greek, Spanish, French, German, Chinese, Italian, tech interests such as "Digital Marketing"). The language list lacks Farsi, Dari, Pashto and Urdu. **No read-aloud**: 0 ReadAloud/AudioButton uses in survey, map intro, dashboard, subjects, topics or overview.

### 3.8 The production audio problem (critical; not verified in a browser)

**Design.** All read-aloud is meant to be pre-generated ElevenLabs MP3s named by a hash of the text (`helpers/audio_cache.py`, `docs/learning/content.md:261-284`). Fallback is the browser's `speechSynthesis`, `lang='en-US'`, rate 0.85 (`templates/components/read_aloud.jx`).

**What the logs show.**
- Production release log, every deploy since at least 2026-12-05 (latest 2026-12-20 10:25 UTC): **"Audio: ready for 0 of 1990 spoken texts."**
- The bucket's `audio/` folder holds 205 MP3s (5.7 MiB, dated 2026-11-08) that match none of the current texts (names depend on text and voice).

**Likely cause (inference from environment variable names; secret values were not read).** The `integrated-release` job has `TTS_ENABLED=true` but **no `ELEVEN_API_KEY`** variable. The service has the key; the job does not. So the batch can never generate audio.

**Effect, from the code, not checked in a browser.**
- Every placement "listening" item gets a 404 on auto-play. `onError` then replaces the big speaker with **the written English sentence** (`templates/pages/learner/map.jx:122-135`).
- Speech only happens if the learner taps the small speaker button, using the device's robot voice. On a device with no English TTS voice, there is no sound at all.
- In quizzes, audio never plays automatically (`quiz.jx:275-279`).
- So pre-literate learners are, in practice, shown written instructions.

**How to confirm.** (1) Load `/learner/map` on a production-like build and watch the network tab for MP3 404s. (2) Query PostHog for `read_aloud_fallback`, which should be firing on nearly every play if the diagnosis is right.

**Fix.** An operations task: give the release job the key, or generate audio another way. The read-only account used for the audit cannot do this.

### 3.9 Learner analytics

- The dev database was not reachable (`DATABASE_URL` unset in that session) and PostHog needs a secret key. **No numbers on drop-off, accuracy or placement distribution were obtained.**
- Structural limits even with access: placement keeps only the final level (history deleted under ADR 0002); `completed_lesson_ids` has no timestamps; answer logs are deleted at completion.
- Item-level difficulty would have to come from PostHog events: `game_answer {first_try}`, `quiz_show_hint`, `cta_clicked quiz_check_answer`, `read_aloud_fallback`.

### 3.10 Auditor's observations (OBS)

1. **Audio pipeline broken in production** (0/1990 clips). Highest-impact fix.
2. **Instructions assume reading English.** Every prompt is written English; no home-language audio; survey and onboarding are text forms with no audio.
3. **Placement conflates constructs.** Level 1 tests oral English vocabulary; level 2+ tests letter–sound knowledge. A learner literate in Arabic or Farsi but new to English, or a fluent English speaker who can't read, both land wrongly. No item tests print concepts, home-language literacy, Latin-script familiarity, or oral English beyond single nouns. 25% of the L1 pool is numeracy.
4. **Placement noise.** 3-option MC everywhere (33% guessing), result kept from 10–20 items, start at level 2.
5. **No production modalities in-app.** No tracing, no checked speaking (repeat and read-aloud are self-report or unchecked), no spelling with letter tiles. Typing items expect a Latin keyboard (12% of items are typed or dragged), including typing a letter before the alphabet topic.
6. **Narrow interaction range.** About 80% of items are "tap 1 of 3"; all 4 non-Match games are MC reskins. Picture and image types exist in the schema but are unused. All images are emoji, which are culturally neutral but ambiguous (🎩 "hat", 🟤 "brown", 🐥 "chick").
7. **Pacing too fast at the bottom.** About 3–4 items per letter-sound, 6 new letters per topic, no mastery threshold, no spaced review; lessons complete with 0 first-try correct; letter names after sounds in the same level; 7 letters never taught as sounds but used later. Sight words: 20 total, 3–4 per lesson, about 1 practice item each.
8. **Decodability.** Early stories use untaught words (is, has, boy, happy).
9. **Little oral or functional content for beginners.** Survival English starts at level 6, after learners can read. Levels 1–2 have no "my name is", no classroom commands. No Greek.
10. **Thin bottom offline too:** 10 worksheets for levels 1–2 vs 61 for levels 4–5.
11. **Drag-and-drop has no touch fallback** in `quiz.jx`; check on learners' devices.
12. **UI translations about 50% placeholder**; major learner languages missing; survey language list lacks Farsi, Dari, Pashto and Urdu.

---

## 4. Research findings by theme

### 4.1 Literacy frameworks and their lowest-level descriptors

**Common pattern.** Every major framework puts a separate literacy band *below* ordinary beginner level. At the bottom, targets are tiny and concrete. Reading sentences or answering written comprehension questions is not expected until the top of these bands.

Note: rm.coe.int (LASLLIAM) and literacy.language.ca (CLB) were blocked, so descriptor wording comes from search extracts and secondary copies. Verify before quoting in the product.

| Framework | Structure of the literacy band | Lowest-level descriptors found | Sources |
|---|---|---|---|
| **Council of Europe LASLLIAM (2022)** | Four levels (LASLLIAM 1–4) for non- and low-literate adult migrants, up to A1. LASLLIAM 3 partly overlaps CEFR Pre-A1, LASLLIAM 4 partly overlaps A1, so levels 1–2 sit below Pre-A1. Covers spoken and written communicative activities, strategies, technical literacy and digital skills. Technical literacy is split into Language and Print Awareness, Reading, Writing, and is a separate scale from communicative language | Level 1 heading: "Discovering literacy, getting acquainted with written language". Overall written: "Can write a personally relevant word by copying." LAMI assessment-tool Level 1 (not the official scale): "Can distinguish numerical from alphabetical information by recognizing some numbers and letters". Reading scale reportedly includes distinguishing letter cases and decoding a new short word; Writing includes copying from a model and spelling by sound *(secondary, guide pp. 44–45; verify)*. Descriptors empirically validated and piloted | [CoE LASLLIAM page](https://www.coe.int/en/web/language-policy/literacy-and-second-language-learning-for-the-linguistic-integration-of-adult-migrants-laslliam-); [Reference guide](https://rm.coe.int/laslliam-reference-guide-eng/48802ec1c0); [Danish-hosted copy](https://danskogproever.dk/media/3m3dg3ir/laslliam-literacy-and-second-language-learning.pdf); [NLL copy](https://nll.org/wp-content/uploads/2022/09/the-laslliams-referensguide-pre-a1.pdf); [Multilingual samples](https://rm.coe.int/multilingual-samples-at-the-four-laslliam-levels/1680b57aae); [LAMI tools](https://repository.um.edu.mo/bitstream/10692/113832/1/LAMI%20LASLLIAM%20Assessment%20Tools%20LLAT.pdf); [GitHub discussion](https://github.com/k2htet/timo/issues/2); [Validation](https://rm.coe.int/report-on-laslliam-quantitative-validation/1680b2ee2a); [Piloting](https://rm.coe.int/report-on-laslliam-piloting/1680b2ee29); [Survey page](https://uk.surveymonkey.com/r/LASLLIAM); [CoE overview](https://rm.coe.int/0900001680a72698) |
| **Canadian Language Benchmarks, ESL for Literacy Learners** | Foundation L (for learners who haven't met CLB 1L), then CLB 1L–4L, parallel to CLB Stage I | Progression **Letters → Words → Sentence frames → Sentences → Paragraphs**. Sounds of English taught intensively from Foundation L to 2L. Literacy learners often take **twice as long** per benchmark and progress faster in listening/speaking than reading/writing. Recommended literacy class size 8–10, Foundation L ideally separate | [CLB Section 6](https://literacy.language.ca/section-6-literacy-skills-for-eal-esl-literacy-learners/); [Section 8](https://literacy.language.ca/section-8-eal-esl-literacy-and-the-clb/) *(search extract)* |
| **UK ESOL (Pre-Entry / Entry 1)** | "Pre-Entry" is widely used but under-defined; the Adult ESOL Core Curriculum folds it into Entry 1. A formal Pre-Entry qualification with Reading & Writing (Ascentis, Aug 2025) exists for learners "not ready for Entry 1" | Local Pre-Entry listening descriptor: "unable to comprehend most spoken language including simple narratives, statements, questions and single step instructions" | [New to ESOL Guidance 2019](https://management-ui.excellencegateway.org.uk/sites/default/files/New_to_ESOL_Guidance_Aug_2019.pdf); [Trafford descriptors](https://democratic.trafford.gov.uk:443/documents/s2538/Agenda%20Item%203%20-%20Appendix%20B%20-%20ESOL%20Level%20descriptors.pdf); [Ascentis spec](https://www.ascentis.co.uk/wp-content/uploads/2025/10/Pre-Entry-Level-Award-in-ILSOL-Specification-August-2025.pdf) |
| **Australia ACSF Pre Level 1 (2017)** | Two stages (1A, 1B) sharing one set of indicators, with performance features and sample activities per stage. Queensland's EAL/D Bandscales add pre-levels for school-age learners | Indicator wording not visible in searches | [DEWR ACSF Pre Level 1](https://www.dewr.gov.au/download/7109/acsf-prelevel-1-2017/11126/document/pdf); [QLD Bandscales](https://education.qld.gov.au/student/Documents/bandscales-eald-learners.pdf) |
| **US NRS Educational Functioning Levels** | Beginning ESL Literacy (EFL 1; CASAS ≤180) | Learners "may have little or no comprehension of how print corresponds to spoken language and may have difficulty using a writing instrument". Oregon: no or minimal reading in any language; may recognise letters, numbers and a few words such as their own name. Maryland: Beginning Literacy learners can follow very simple one-step spoken directions | [CAL NRS descriptors](https://www.cal.org/caela/tools/program_development/elltoolkit/practool/174.htm); [Oregon](https://webarchive.library.unt.edu/eot2008/20080917153710/http://www.oregon.gov/CCWD/ABE/PDF/ESLReading08.pdf); [Maryland](https://www.dllr.state.md.us/gedmd/cs/eslcslevel.pdf) |
| **Swiss practice** | Adult literacy in three levels: Alpha 1 (word), Alpha 2 (sentence), Alpha 3 (text) | – | [Morand 2026](https://consensus.app/papers/details/w:1e72a1bc-748e-474b-afcc-9dcb26063635/) |

**Inference: the common bottom rung.** (a) Oral survival language and following one-step instructions; (b) telling letters from numbers; (c) recognising and copying one's own name and a handful of personally relevant words; (d) pencil control. An app that starts pre-literate learners with written MC, sentence reading or number drills beyond functional need is pitched above LASLLIAM 1 / Foundation L. The CLB and Swiss progressions give a usable unit structure. Spoken skills should be tracked separately from reading and writing.

### 4.2 Scope and sequence

**Explicit code teaching is necessary.**
- Literacy "is not acquired spontaneously". LESLLA learners need explicit, stepwise attention to the link between written signs and sounds, because unlike L1 child beginners they cannot build on existing sound and meaning representations of L2 words ([Kurvers et al. 2026](https://consensus.app/papers/details/w:81b8b2aa-b9d2-4a49-be34-789a6c553d43/)).
- Systematic review of classroom research with low-literate adult L2 learners: experimental studies are scarce, but the evidence highlights **contextualised phonics** and **oral skills development**, most effective when learners' cultural identities and native languages are emphasised ([Piccinin & Dal Maso 2021](https://consensus.app/papers/details/w:63306d6e-0461-482f-9e6b-e185ffd1a881/)).
- Adults without print literacy generally lack phonemic awareness and phonics; recommended: meaningful contexts plus explicit teaching of sound patterns, syllables and word families ("balancing top and bottom") ([Vinogradov, LESLLA Proceedings](https://lesllasp.journals.publicknowledgeproject.org/index.php/lesllasp/article/download/6082/4984); [Vinogradov 2009 handout](http://ccsfintervention.pbworks.com/f/Vinogradov-balancing%20top%20&%20bottom.pdf)).
- Emergent adolescent and adult readers need instruction that is contextualised *and* explicit, focused on phonemic awareness, phonics and word recognition (Bigelow & Vinogradov, [LESLLA 2009 Banff Proceedings](https://static1.squarespace.com/static/529bcb8ae4b0e021fe8b58ef/t/6090dfeb6d5652532f76257c/1620107246409/2009-Banff-Proceedings.pdf)).
- Structured-literacy methods produced measurable, sustained decoding and fluency growth in three LESLLA case studies over hundreds of hours, though learners stayed below L1 benchmarks ([Christenson 2026](https://consensus.app/papers/details/w:3be1b70d-3dac-4b6f-a413-10c30e313b80/), case studies).
- Counterpoint: a Quebec action-research study found LESLLA classes overwhelmingly code-focused and argues for adding meaning-focused activities ([Maynard et al. 2024](https://consensus.app/papers/details/w:c02dbe16-362e-4cce-877d-f0334a84c540/)).

**Letter sounds, not names; a few at a time.**
- "Many teachers give LESLLA students the whole alphabet at once and teach the letter names but not the letter sounds." ([Vinogradov](https://lesllasp.journals.publicknowledgeproject.org/index.php/lesllasp/article/download/6082/4984))
- A 2025 case study: a learner could name every letter but did not know all letter sounds and still could not sound out unknown words ([LESLLA Proceedings 2025](https://lesllasp.journals.publicknowledgeproject.org/index.php/lesllasp/article/download/11401/11462)).
- Beginners "cannot be expected to cope with the whole alphabet" at once. Letters and Sounds began with **s, a, t, p, i, n**; the sequence traces to 1960s Orton–Gillingham work (Cox 1967) and its phonetic rationale "needs updating" ([Cochrane et al. 2022](https://consensus.app/papers/details/w:27e03769-b900-4287-929b-c2dd4b94ea29/)).
- More grapheme–phoneme correspondences (GPCs) decode more words but with diminishing returns per hour; large GPC sets add ambiguity that hurts learning ([Rognan et al. 2026](https://consensus.app/papers/details/w:f3d8f1a2-47b5-4afa-9585-fc2c55fab95a/)).
- A simpler programme teaching only the most consistent mappings plus frequent sight words (ERR) was as effective as Letters and Sounds, and better for children with poor phonological awareness ([Shapiro & Solity 2015](https://consensus.app/papers/details/w:c88e41a3-5da0-4f8e-bc4b-a9670272a6bf/)).
- Teach with grapheme–phoneme units; picture mnemonics; articulation for segmentation; read new words aloud in text; showing spellings of new vocabulary helps memory ([Ehri 2022](https://consensus.app/papers/details/w:f0e9469a-cf08-42de-9ebf-3c94a2cc56ee/); [Ehri 2020](https://consensus.app/papers/details/w:d2d44f12-8c6a-4395-b169-41ae20c208fc/)).
- Typical staged sequence for young EAL beginners: letter sounds → blending/segmenting → digraphs → decodable text alongside; continuant sounds first for blending (practitioner account) ([Verma 2026](https://consensus.app/papers/details/w:8a82778c-4ffc-4e7f-aac6-ad50b19d2a4d/)).
- The phonics evidence is contested in degree: [Bowers 2020](https://consensus.app/papers/details/w:7c07e8dc-211f-4a72-9588-0a2bb5fe20b9/) argues meta-analyses don't show systematic phonics beats alternatives; [Wyse & Bradbury 2022](https://consensus.app/papers/details/w:74866bee-36f0-46a1-8e5e-d3cf62329ad5/) favour contextualised instruction; [Castles et al. 2018](https://consensus.app/papers/details/w:266ce30d-2f4a-409e-89cf-35db354525e2/) explain why phonics is central in English but call for going beyond it.

**Phonological awareness.**
- Swiss LESLLA learners (n = 58) identified **syllables** most accurately; vowels and consonants were similar; age was the only significant predictor (older worse) ([Morand 2026](https://consensus.app/papers/details/w:1e72a1bc-748e-474b-afcc-9dcb26063635/)).
- Vinogradov's graded activities start with beginning and ending sounds before multiple letter-sounds; sorting, counting and blending tasks ([handout](http://ccsfintervention.pbworks.com/f/Vinogradov-balancing%20top%20&%20bottom.pdf)).

**Literacy affects oral L2 processing.**
- Low alphabetic literacy significantly affects adolescents' processing of oral L2 input (e.g. noticing recasts); participants were Somali adolescents and young adults (Tarone, Bigelow & Hansen 2009, *classic*; [LINGUIST List](https://linguistlist.org/issues/20/2319/); [Cambridge SSLA review](https://cambridge.org/core/journals/studies-in-second-language-acquisition/article/literacy-and-second-language-oracy-elaine-tarone-martha-bigelow-and-kit-hansen-oxford-oxford-university-press-2009-pp-xi-141/8DA96D1EA21CD5CDAD0ED74FBA8A1877)).
- Kurvers et al. recommend multisensory, technology-enhanced integration and "refocusing on literacy first" ([Kurvers et al. 2023](https://consensus.app/papers/details/w:4e558ce9-1b72-4fa7-8a24-596f76938d5d/)).

**Digital and blended.**
- Blended learning can help LESLLA learners but needs deliberate design, strong teacher conduct and centre policy; digital inequality is a real barrier ([Jehoul et al. 2025](https://consensus.app/papers/details/w:9b4a66e4-d605-40ad-98bb-5802dff82601/)).
- DigLin is cited as a technology environment for the very first decoding steps ([Malessa 2018](https://consensus.app/papers/details/w:5f9652b5-5e9f-4d58-b14c-b14840d52f0d/)).

**Inference: a defensible app sequence.**
1. Oral vocabulary for concrete, personally relevant words, picture + audio, no text.
2. Print concepts and letter-vs-number discrimination.
3. Own name and a few survival sight words (recognise, then copy or trace).
4. Letter **sounds** in small sets (s a t p i n, then m d g o c k…), each immediately used in
5. blending and segmenting CVC words built only from taught letters.
6. Sentence frames ("I am ___", "My name is ___").
7. Short decodable sentences.

Oral work continues in parallel throughout. Question types implied: audio-to-picture matching, sound-to-letter matching, beginning/ending sound identification, blending, tracing/copying, letter tiles, letter-vs-number sorting, own-name recognition, environmental signs.

### 4.3 Hours and pace

| Finding | Figure | Source |
|---|---|---|
| Netherlands, ~230 LESLLA learners | Only **~12%** reached Level C (≈ A1) after **>1,200** hours; after an average **950** hours most were at or below literacy level A; a small fast group reached A1 in ~800 hours | [Kurvers, LESLLA Proceedings](https://lesllasp.journals.publicknowledgeproject.org/index.php/lesllasp/article/download/6191/5040/17824); [Kurvers synthesis](https://www.researchgate.net/publication/271625687_Emerging_literacy_in_adult_second-language_learners_A_synthesis_of_research_findings_in_the_Netherlands) *(search extract; older data, likely pre-2010)* |
| Time to very basic reading | **400–1,200+ hours** | same |
| Flemish curriculum | Ten 60-hour modules (~600 hours) to A1; few true non-literates reach A1 in writing | [LESLLA Netherlands & Flanders](https://leslla.squarespace.com/netherlands) |
| Second-script learners | Need fewer hours at every stage | same |
| Intensity | Longer tracks (800–1,000 h) had more learners with little or no gain than shorter tracks (≤600 h); more hours per week went with less growth (correlational, may reflect selection) | Kurvers sources above |
| Unschooled vs schooled | Unschooled progress more slowly and reach lower levels, but tailored, contextualised teaching strongly predicts success | [Kurvers et al. 2023](https://consensus.app/papers/details/w:4e558ce9-1b72-4fa7-8a24-596f76938d5d/) |
| Adults vs children | Slower, more effortful reading development (fMRI: VWFA), reduced plasticity | [Christenson 2026](https://consensus.app/papers/details/w:3be1b70d-3dac-4b6f-a413-10c30e313b80/) |
| US adult ESL (general, not literacy-only) | Most who advanced had ≥50 hours; average 50–149 hours (~100) per level; half of non-advancers attended <50 hours | [National Academies 2012](https://www.nationalacademies.org/read/13242/chapter/10) |
| Condelli et al. 2010 IES evaluation | Treatment learners averaged 79 hours, comparison ~72 | [National Academies 2012](https://www.nationalacademies.org/read/13242/chapter/10) *(search extract)* |
| What Works Study (AIR 2006, *older classic*) | 40+ programmes, 75 classes; reported findings (link to everyday life, L1 for clarification, varied modalities) could not be verified from the fetched text | [AIR report](https://air.org/sites/default/files/2023-06/What-Works-Study-for-Adult-ESL-Literacy-Students-Final-Report-2006.pdf) |
| CLB / NorQuest | Literacy learners often take twice as long per benchmark; learners with 0–7 years' schooling progress ~**1.4 CLB levels per 1,000 hours** | [CLB Section 8](https://literacy.language.ca/section-8-eal-esl-literacy-and-the-clb/); [NorQuest](https://www.norquest.ca/NorquestCollege/media/pdf/about/resources/english-as-a-second-language/esl-intensive-3-7-curriculum-framework.pdf) |
| Adolescent refugee SLIFE (14–21) | Guided reading with leveled, relevant informational texts gave significant vocabulary and reading gains; a secondary summary reports ~**8 reading levels in one semester** (11 students, one class) | [Montero, Newmaster & Ledger 2014 via Switchboard](https://www.switchboardta.org/evidence/exploring-early-reading-instructional-strategies-to-advance-the-print-literacy-development-of-adolescent-slife/) |
| Young-EAL phonics programme | 55–60 min lessons ~3x/week in groups of 4–6 (practitioner description) | [Verma 2026](https://consensus.app/papers/details/w:8a82778c-4ffc-4e7f-aac6-ad50b19d2a4d/) |
| Pre-literate progress | "Extremely slow"; don't assume they staircase up (NZ TEC) *(snippet)*; small steps like pre-school children (Young-Scholten & Naeb 2010) *(snippet)*; early stages take time (Klein 2013) *(snippet)* | [LESLLA](https://lesllasp.journals.publicknowledgeproject.org/index.php/lesllasp/article/download/6088/4990/17684); [LESLLA](https://lesllasp.journals.publicknowledgeproject.org/index.php/lesllasp/article/download/5572/4489/15485); [Klein 2013](https://zenodo.org/records/8022570/files/LESLLASP_2013_Klein.pdf) |
| Measurement bias | Standard reading assessments are biased towards literate learners and miss LESLLA progress | [Day 2024 PhD, Sunderland](https://sure.sunderland.ac.uk/id/eprint/19916/1/Rim%20Day%20w17044955%20PhD%20Thesis%20final%20submission.pdf) |
| Different acquisition | Pre- and low-literate learners may acquire L2s differently | [Tarone & Bigelow](https://vtechworks.lib.vt.edu/server/api/core/bitstreams/6a8fd428-d265-4bce-83d0-50e1a8de1a18/content) *(snippet)* |

**Inference.** A volunteer-tutored programme meeting perhaps 1–3 hours a week might log about 50–100 hours a year. Year one should therefore target LASLLIAM 1–2 / Foundation L–1L: letters and sounds, own name, a few dozen words, CVC decoding. Sentence reading within weeks is too fast. Teens have more plasticity than adults, so they should move faster than the adult hour figures, but the sequence still holds. **Gap:** no quantitative benchmark (hours to decoding, words per week) exists for adolescent pre-literate L2 learners; this is a real gap in the literature, not only a search limit.

### 4.4 Home language

- Phonics and oral-skills teaching worked best when learners' cultural identities and native languages were emphasised ([Piccinin & Dal Maso 2021](https://consensus.app/papers/details/w:63306d6e-0461-482f-9e6b-e185ffd1a881/)).
- US state SLIFE guidance: individualised literacy plans letting students keep developing the home language (Massachusetts); home-language resources for foundational skills where possible (California); build on SLIFE's stronger oral skills ([MA DESE](https://www.doe.mass.edu/ele/slife/literature-review.pdf); [CDE](https://www.cde.ca.gov/sp/ml/documents/supportingslife.pdf); [WIDA](https://wida.wisc.edu/sites/default/files/resource/FocusOn-SLIFE.pdf)).
- Second-script learners progress faster than non-literate learners ([LESLLA Netherlands & Flanders](https://leslla.squarespace.com/netherlands)).
- Not being literate in one's first language has considerable implications for learning to read in a second ([Benseman 2012](https://ako.ac.nz/assets/Knowledge-centre/RHPF-N51-Adult-refugee-learners-with-limited-literacy/RESEARCH-REPORT-Adult-Refugee-Learners-with-Limited-Literacy-Needs-and-Effective-Responses.pdf)).
- **Inference:** with mixed home languages and little L1 literacy, the realistic lever is oral home-language support: instruction audio, glosses, and tutor or peer explanation. Learners literate in Arabic script should be routed differently (script transfer, not concepts of print). Arabic, Farsi and Urdu scripts run right-to-left and are largely consonantal, so these learners may need explicit left-to-right and vowel-letter attention (inference, unsourced).
- **Gap:** no controlled study compares L1-literacy-first with L2-literacy-first for refugee children in mixed-L1 settings.

### 4.5 Children and teens vs adults

- Age is the one significant negative predictor of phonological awareness in LESLLA learners ([Morand 2026](https://consensus.app/papers/details/w:1e72a1bc-748e-474b-afcc-9dcb26063635/)).
- Adults show slower, more effortful reading development ([Christenson 2026](https://consensus.app/papers/details/w:3be1b70d-3dac-4b6f-a413-10c30e313b80/)).
- Adolescent SLIFE gained significantly with leveled texts tied to their life and interests ([Montero et al. 2014](https://www.switchboardta.org/evidence/exploring-early-reading-instructional-strategies-to-advance-the-print-literacy-development-of-adolescent-slife/)).
- The predictable sequence of literacy components seen in children does not apply neatly to youth, because oral language develops at the same time; a Nova Scotia pilot used Lexia and UFLI phonics ([Nova Scotia IURN 2025](https://www.ednet.ns.ca/sites/default/files/docs/iurn_presentation_2025_mirza.pdf)).
- WIDA calls for initial literacy instruction appropriate for adolescents ([WIDA](https://wida.wisc.edu/sites/default/files/resource/FocusOn-SLIFE.pdf)).
- **Inference:** avoid infantilising imagery and voice; use teen-relevant themes (phones, football, food, transport, school, identity).

### 4.6 Refugee and trauma-informed pedagogy

- IRC Healing Classrooms aims for a secure, predictable setting. Simple routines (daily greetings, fixed start rituals) build predictability and a sense of control ("Kontrollüberzeugung") ([IRC](https://www.rescue.org/node/9548); [IRC DE](https://www.rescue.org/de/artikel/kontrollueberzeugung)). It centres on trust, relationships, and safe, welcoming classrooms ([IRC UK](https://www.rescue.org/uk/irc-uks-healing-classrooms); [tip sheet](https://www.rescue.org/uk/resource/classroom-strategy-tip-sheet)).
- Systematic review: refugee children often struggle with working memory and attention, but school programmes show no clear academic benefit, and designs are weak. Anxiety around **54%** among refugee-background children and adolescents ([PMC11098281](https://pmc.ncbi.nlm.nih.gov/articles/PMC11098281/)).
- Yale-led study of Syrian refugee and Jordanian adolescents: **household poverty, not war-trauma exposure**, was linked to working memory; participants were about three years past the war, and more recent trauma might matter more ([Yale Jackson](https://jackson.yale.edu/news/study-poverty-not-trauma-affects-cognitive-function-in-refugee-youth/); [Yale MacMillan/NPR](https://macmillan.yale.edu/crh/stories/nprs-goats-and-soda-teen-refugees-brain-may-be-disrupted-more-poverty-past-trauma)).
- Slow-paced, asynchronous interaction can feel safer than fast, high-pressure live classes; learner control over what they share is a design feature ([Harvard REACH](https://www.reach.gse.harvard.edu/blogs/welcoming-communities/series/my-digital-dreamkeeper-using-technology-enhanced-learning-and-human-centred-design-to-support-refugee-learners-wellbeing)).
- EdTech for refugee-background students should be trauma-informed, strength-based, culturally responsive, usable and accessible ([MDPI Educ Sci 15(11):1473](https://www.mdpi.com/2227-7102/15/11/1473)).
- Stress and trauma impair concentration, memory and organisation: allow extra time, reduce processing demands, give structure; many refugee children "find comfort in predictability" ([Gloucestershire CC, citing Rae 2023](https://www.gloucestershire.gov.uk/media/qulbp3jo/day-2.pdf); [UVA Youth-Nex](https://youthnexblog.education.virginia.edu/); [EdNC](https://www.ednc.org/?p=117426)).
- Socio-emotional needs run through SLIFE guidance as a precondition for literacy work ([WIDA](https://wida.wisc.edu/sites/default/files/resource/FocusOn-SLIFE.pdf)).

**Inferences for app design** (no empirical studies on timers, leaderboards or error-feedback styles for traumatised refugee learners exist):
- Same session shape every time: greeting, warm-up review, one new chunk, game, goodbye. Short and stoppable without loss. About 5–10 minutes per activity is practitioner convention, unsourced here.
- No countdown timers in learning or placement; speed games opt-in only.
- No "Game over", red X with buzzers, or lost lives. A wrong answer triggers a gentle re-model (replay audio, show the answer, retry).
- No public leaderboards; prefer personal progress and cooperative goals.
- Frame placement as a game ("let's see where to start"), stop early, never show a score.

### 4.7 SLIFE content priorities

- WIDA: focused adolescent-appropriate initial literacy, academic skills to close gaps, integrated content and language ([WIDA](https://wida.wisc.edu/sites/default/files/resource/FocusOn-SLIFE.pdf)).
- California CDE: literacy *and* numeracy, targeted small-group support, home-language resources ([CDE](https://www.cde.ca.gov/sp/ml/documents/supportingslife.pdf)).
- Drop-out ("disappearance") of refugee SLIFE at secondary level reported at **75% or higher** (Gunderson, cited by [WIDA](https://wida.wisc.edu/sites/default/files/resource/FocusOn-SLIFE.pdf); also via [MA DESE review](https://www.doe.mass.edu/ele/slife/literature-review.pdf) *(snippet; exact page not verified)*).
- Multiliteracy pedagogies plus mentorship and counselling; limited research on this group ([core.ac.uk Ontario paper](https://core.ac.uk/download/323559137.pdf)). A Cambridge *Language Teaching* review covers effective SLIFE policies ([Cambridge](https://www.cambridge.org/core/journals/language-teaching/article/supporting-students-with-limited-or-interrupted-formal-education-slife-effective-policies-practices-and-programs/23E8E4FA6C20C0715E3BA8FD7E156D84), not read in full).
- A teacher reports some arriving refugee students make "six years' progress in literacy in two years" (anecdotal) ([EdNC](https://www.ednc.org/?p=117426)).

**Inference: first vocabulary domains.** Greetings and self-introduction (name, age, country); body and health ("I am sick", "it hurts here"); food; shelter-life words; transport; shops and money; time and days; school words; feelings; help and emergency phrases. Every short unit should give a usable win ("one phrase you can use today") because drop-out is high. **Gap:** no sourced "first 100 functional words" list for adolescent refugees, and no systematic review specific to adolescent pre-literate refugees.

### 4.8 Greek vs English

| Consideration | Evidence |
|---|---|
| Greek is the language of school | DYEP: 15 h/week intensive Greek *(snippet)*; UNICEF ACE made Greek the primary focus *(snippet)*; schools assess Greek for placement (section 2.5) |
| English is a youth lingua franca | Thessaloniki interviewees often chose English over an interpreter *(snippet; attribution uncertain)* |
| Orthography | Greek spelling is far more regular than English, so decoding may come faster. General transparency effect supported ([Malessa 2018](https://consensus.app/papers/details/w:5f9652b5-5e9f-4d58-b14c-b14840d52f0d/), Finnish); digital reading effects numerically stronger in languages with simpler syllable structure ([Pasqualotto et al. 2025](https://consensus.app/papers/details/w:100f5d28-cb90-4582-bd08-0e9f07b80ae5/?utm_source=claude_desktop)). No Greek-specific LESLLA study found |
| Two scripts at once | Starting Greek and Latin letters together is heavy for a true non-reader (inference, unsourced). Oral vocabulary in both is cheap |
| Tutors | ACS tutors are Greek–English bilingual and can support both (inference from programme context) |
| Onward movement | No data on what share of UAM in Greece plan to move on, or how that relates to language choice |
| HOME policy | Unknown whether shelters teach Greek, English, or both; 2018 article says residents attend Greek schools |

Gaps: no official DYEP curriculum retrieved; no Greek-target literacy curriculum for refugee children found; no evidence on letter order for Greek.

### 4.9 Numeracy

- Practitioners: build numeracy into literacy classes from day one because learners need numbers for shopping and transport ([CAL digest, Ciancone](https://cal.org/caela/esl_resources/digests/Ciancone.html)).
- Functional targets: telling time, calendars, money; hands-on money charts ([VALRC](https://issuu.com/valrc/docs/june_2023-final/s/26705844)).
- Numeracy-level learners: build automaticity (counting on and back, skip counting, comparing), start from goals such as counting money ([TERC](https://terc.edu/adultnumeracycenter/?p=1542)).
- Manitoba adult EAL numeracy: read and write numerals to 100, skip counting, relate learners' other number systems to English ([Manitoba](https://www.edu.gov.mb.ca/k12/cur/eal/lal-numeracy/sy/phase1a.pdf)).
- **Oral numeracy:** Matthews' study of 80 oral adults (Tanzania, Cambodia) found strengths in counting large amounts of physical cash but difficulty decoding multi-digit strings. **Only 12 of 80** could identify a number in a written list of similar multi-digit numbers; many struggled with how many zeros to write and where ([FinDev Gateway](https://www.findevgateway.org/paper/2017/01/oral-financial-numeracy-hypothesis-and-exploratory-test); [CGAP: A Multi-Digit Divide?](https://cgap.org/node/2644)). Verbal numeracy differs from reading and writing numbers ([CGAP: Financial Innumeracy](https://cgap.org/node/3445)).
- Numeracy is a neglected field in adult and vulnerable-learner education ([PMC7131969](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7131969/)).
- **Inference:** placement should separate oral number knowledge (hear "seven", tap 7; count objects) from written-numeral reading (multi-digit, place value). Many teens will pass the first and fail the second. High-value content: euro coins, notes and prices; phone numbers; clock times and appointments; days, months, dates of birth; ages; bus, metro, floor and room numbers. Numeracy should be a smaller, functional strand woven into themes. Money and time overlap with literacy ("€2.50", "10:30"). Transfer from oral adults to refugee teens is an inference. Arabic-Indic numerals differ from Western digits.
- **Gaps:** no LESLLA-specific numeracy curriculum; no recommended literacy-to-numeracy time ratio; no refugee-adolescent study of oral vs written number knowledge.

### 4.10 Peer and volunteer tutoring

- EEF: peer tutoring averages about **+6 months'** additional progress a year; higher for secondary (+7) than primary (+5) ([EEF](https://educationendowmentfoundation.org.uk/education-evidence/teaching-learning-toolkit/peer-tutoring) *(snippet)*). An earlier revision after new RCTs moved the estimate to about +5 months, and some EEF trials were null ([TES 2015](https://www.tes.com/news/peer-tutoring-ineffective-and-can-be-detrimental-research-finds); [EEF blog](https://educationendowmentfoundation.org.uk/news/blog-peer-tutoring-interpreting-new-evidence)). EEF updates strands annually since May 2025, so the figure may differ now ([EEF update](https://educationendowmentfoundation.org.uk/news/updates-ten-strands-toolkit)).
- PALS-UK structured peer reading: second efficacy trial found +2 months in reading ([EEF PALS-UK](https://educationendowmentfoundation.org.uk/projects-and-evaluation/promising-programmes/pals-uk)).
- Pratham's Teaching at the Right Level (TaRL): six randomised evaluations across seven Indian states, **0.07–0.70 SD**, with the lowest performers gaining most ([J-PAL case study](https://www.povertyactionlab.org/case-study/teaching-right-level-improve-learning) *(snippet)*).
- Volunteer-led reading camps: children reading only letters at baseline were 3.5 percentage points more likely to read words or paragraphs, and 3.3 points more likely to read stories. In Chile, college-student volunteers led small groups of grade-4 students for 90 minutes a day ([J-PAL TaRL](https://www.povertyactionlab.org/print/pdf/node/4537)).
- TaRL in school without dedicated time showed **no impact**; a dedicated daily hour plus mentoring gave +0.15 SD in Hindi (same source).
- **Inference: what to copy from TaRL.** Quick oral assessment at the start of each block; assign by level, not age; a small set of repeatable routines needing no training; frequent re-assessment; protected time. App scaffolding for tutors: a "today's plan" card per learner (3–4 activities, each with a one-line script), "what to praise" and "what to do if stuck" prompts, and a short end-of-session log feeding the next session. ACS students tutoring teens is near-peer tutoring; the +7 months figure comes from tutees in their own schools, not pre-literate refugees.
- **Gap:** no effect sizes for peer or volunteer tutoring of refugee or L2 pre-literate adolescents.

### 4.11 Evidence from literacy apps

**Meta-analyses (what to expect)**

| Study | Scope | Effect | Notes |
|---|---|---|---|
| [Verhoeven et al. 2020](https://consensus.app/papers/details/w:8a6203cc-45d1-4751-8724-70960a6ad236/?utm_source=claude_desktop) | Preschool/kindergarten computer-supported literacy; 59 studies, 6,786 children | 0.28 (95% CI 0.21–0.35) | Larger when part of an integrated classroom system; smaller in RCTs and vs active controls. PA-plus-letter training and e-books effective categories |
| [Verhoeven et al. 2022](https://consensus.app/papers/details/w:0ae65632-3b85-41db-af9b-1fe7789bb0ef/?utm_source=claude_desktop) | Primary computer-assisted word reading; 67 studies, 10,734 children | g = 0.36; transfer to comprehension 0.21 | Larger on sub-word outcomes; smaller vs active control |
| [Vanbecelaere et al. 2023](https://consensus.app/papers/details/w:52c8e0e0-15f8-4165-a7cc-27621db40851/?utm_source=claude_desktop) | Tier-1 digital early reading; 72 studies, 60,890 participants | g = 0.37 | "Game elements, adaptivity and whether the intervention was well integrated made little difference" |
| [Pasqualotto et al. 2025](https://consensus.app/papers/details/w:100f5d28-cb90-4582-bd08-0e9f07b80ae5/?utm_source=claude_desktop) | Digital reading interventions | g = 0.43 poor readers; 0.26 general | Numerically stronger in languages with simpler syllable structure |
| [Dorris et al. 2024](https://consensus.app/papers/details/w:176a777f-9811-4fec-b530-de919c9152ec/?utm_source=claude_desktop) | Campbell review, RCTs of mobile devices in primary; 18 studies, 11,126 pupils | d = 0.24 | Most studies "some concerns" or high risk of bias |

**Individual apps**

| App | Setting and design | Results | Sources |
|---|---|---|---|
| **onebillion / onecourse** (XPRIZE co-winner) | Malawi RCTs | 318 children, 8 weeks × ~30 min/day: maths app beat face-to-face practice and a non-maths tablet control (Std 2–3); Std 3 gains transferred to paper tests. Early RCTs: 0.63 maths (8 wk), 0.42 literacy (14 wk). 8-month RCT: 0.34 literacy, 0.15–0.29 early maths. 2-year RCT (COVID-interrupted) larger, final numbers unconfirmed (draft). Sponsor-produced. Boys and girls learned equally; standard teaching had a maths gender gap. Working memory predicted progress in a 13-month programme | [Pitchford 2015](https://consensus.app/papers/details/w:7d9d8355-47d1-4d5a-b6a4-5aa5d9d9ce66/?utm_source=claude_desktop); [Imagine Worldwide summary](https://www.imagineworldwide.org/wp-content/uploads/Imagine_Research-Summary_Dec2024_V4.pdf); [8-month report](https://www.imagineworldwide.org/wp-content/uploads/An-8-month-RTC-in-Malawi_Final-Report_Jan-2020.pdf); [Pitchford et al. 2019](https://consensus.app/papers/details/w:47051e41-87b4-415b-bce8-7023a7423730/?utm_source=claude_desktop); [Bardack et al. 2023](https://consensus.app/papers/details/w:864cc013-7490-403a-bc6f-eed82414fdb7/?utm_source=claude_desktop) |
| **Global Learning XPRIZE** (Tanzania, 15 months) | Kitkit School (Enuma) and onebillion split the prize, $5M each; Kitkit had the highest gains per XPRIZE. Scale ~2,700 children / ~170 villages (GitHub) vs 2,500 tablets / 141 villages (XPRIZE) | ~30% could read a complete sentence at the end (press, not peer-reviewed). Comparative study of 5 finalists (2,041 children, 172 villages): six shared winner features: **autonomous learning, motor skills, task structure, engagement, language demand, personalisation**. "Free Play is not a key pedagogical feature." Kitkit company study in Turkana, Kenya (240 children): literacy up to 45%, numeracy up to 37% (company-run) | [XPRIZE report](https://annualreport.xprize.org/prizes/global-learning); [TechCrunch 15 May 2019](https://techcrunch.com/2019/05/15/xprize-names-two-grand-prize-winners-in-15-million-global-learning-challenge); [TechCrunch 16 May 2019](https://techcrunch.com/2019/05/16/global-learning-xprize-splits-10m-purse-for-best-teaching-app-for-disadvantaged-kids); [GitHub blog](https://github.blog/open-source/xprize-awards-prize-for-open-source-scalable-education-software/); [Huntington et al. 2023](https://consensus.app/papers/details/w:909c87ae-66a7-43f5-9bf3-0180579c8ec1/?utm_source=claude_desktop); [EdSurge 2019](https://edsurge.com/news/2019-05-15-the-5-year-15-million-global-learning-xprize-competition-is-over-here-s-who-won) |
| **RoboTutor** (CMU, finalist) | Speech and handwriting recognition plus ML adaptation; hundreds of activities; reuses a few game templates (bubble-pop, race car) for dozens of activities; descends from Project LISTEN | No separate outcome figures in the notes | [EDUCAUSE 2017](https://er.educause.edu/blogs/2017/11/k20-series-robotutor-team-aims-to-help-250-million-children-in-developing-countries); [CMU news](https://www.cmu.edu/news/stories/archives/2017/june/robotutor-advances-in-global-learning-xprize.html) |
| **Feed the Monster / Antura and the Letters** (EduApp4Syria) | Quasi-experimental, children with little or no schooling, Azraq camp, Jordan; run by INTEGRATED International and NYU CREATE | "Small, but positive" impact on literacy and psychosocial wellbeing; evidence "weak but encouraging". FTM: ~22 hours of play ≈ 30 hours of improved early-grade reading instruction; girls scored higher; minimal adult intervention. Antura: younger children changed more on every subtest; camp mobility main threat; one write-up cites letter-sound knowledge +34% vs 0 in control (unverified). Children said the games made them happy. No IRC-specific FTM evaluation found | [INEE listing](https://inee.org/es/node/277872); [Save the Children FTM report](https://resourcecentre.savethechildren.net/pdf/feed-the-monster-ie-report-2018.pdf/); [Norad 2018](https://www.norad.no/en/front/about-norad/news/2018/positive-evaluation-findings-for-eduapp4syria/) *(secondary)*; [EduApp4Syria summary](https://inee.org/sites/default/files/resources/EduApp4Syria-IE-Summary-2018_0.pdf) *(secondary)*; [Antura report](https://inee.org/sites/default/files/resources/Antura-IE-Report-2018_0.pdf) *(secondary)* |
| **GraphoGame** | Meta-analysis, 28 studies (19 word reading) | Overall g = −0.02; adult interaction the **only significant moderator**, high-interaction studies **g = 0.48**. Flemish pre-reader version (12 weeks, 88 at-risk kindergarteners) improved trained skills (letters, decoding) but didn't transfer; letter-sound plus blending the most effective recipe. Zambia positive letter-sound results; best Lusaka arm exposed teachers and pupils together | [McTigue et al. 2019/2020](https://consensus.app/papers/details/w:46d04a3c-a188-4856-abf1-2ae1bb8dbca4/?utm_source=claude_desktop); [Vanden Bempt et al. 2021](https://consensus.app/papers/details/w:9c817320-1ec7-40c4-8c25-8df472899175/?utm_source=claude_desktop); [Springer ETR&D 2014](https://link.springer.com/article/10.1007/s11423-014-9342-9); [ERIC](https://files.eric.ed.gov/fulltext/EJ1251185.pdf) |
| **EIDU** (Kenya) | RCT, 1,955 children aged 4–6, 291 pre-primary schools; smartphone content sequenced to teachers' structured lesson plans; teachers use judgement | 0.534 SD over 13 months (numeracy 0.450, literacy 0.449). Effect fell after midline, attributed to "potential exhaustion of appropriate DPL content" | [Major et al. 2026](https://consensus.app/papers/details/w:36a75d2b-0685-4a7a-8bb7-acf7307703f9/?utm_source=claude_desktop); [EdTech Hub midline](https://edtechhub.org/2023/08/15/emerging-findings-from-a-randomised-controlled-trial-involving-pre-primary-learners-and-eidu) |
| **Can't Wait to Learn** (War Child) | Uganda cRCT 2022, 15 schools, 754 children (ITT) | Literacy d = 0.32, numeracy d = 0.25 (p < .001) vs education as usual. From a War Child presentation; peer-reviewed paper not located | [ISRCTN11460734](https://www.isrctn.com/ISRCTN11460734); [War Child KIX](https://www.warchild.net/news/war-child-x-kix-major-research-project-produces-new-learnings-for-the-sector/); [War Child peer-review news](https://www.warchild.net/news/cant-wait-to-learn-improving-our-impact-through-peer-reviewed-research/) |
| **Tanzania numeracy app** | RCT, 122 Standard 1 children, 46 daily sessions | Significant gains in quantity discrimination, addition, subtraction; regrouping and missing-number stayed too hard; play logs showed game choices | [Lee et al. 2020](https://consensus.app/papers/details/w:3f0924e2-9d8e-4804-b423-e2172682b58c/?utm_source=claude_desktop) |
| Duolingo ABC, Khan Academy Kids, Ustad Mobile, Chimple, CCI | – | No independent rigorous evaluation found; treat claims as marketing | – |

**Inferences.**
- Effects are consistently 0.2–0.5 SD. The best apps combine a structured sequence (sounds → blending → words → books) with heavy audio and adaptive practice; no single question type explains the gains.
- GraphoGame's adult moderator and Verhoeven 2020's "integrated" moderator both say: give the tutor a defined job.
- EIDU's midline drop means content volume per level matters.
- Effective doses were ~22 hours (FTM) to 30 min/day for 8+ weeks (onecourse). Weekly tutoring alone is far below this; between-session use adds dose.

### 4.12 Activity-type catalogue

Effective non-reader apps rely on about 15 recurring mechanics, nearly all "hear an audio prompt, then act by touch". The kinds most often missing from tap-to-choose apps are **production tasks** (tracing, tiles, saying aloud) and **book-level tasks** (narrated books with fading highlighting).

Supporting findings:
- onecourse units include tracing letters and numbers and writing simple words with a "duster" to erase. The reading strand runs from picture books read aloud, to highlighted text with audio, to reading without audio. A guide character demonstrates each new activity with "short, simple and clear" spoken instructions or a pointing hand ([onebillion](https://onebillion.org/onecourse/reading) *(snippet)*).
- 147 kindergartners, 7 weeks, 16 letters: pencil on paper gave better letter recognition than typing; **stylus on tablet was "least favorable"** ([Mayer et al. 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC6987467)).
- A gamified PA game (24 small-group sessions) gave gains in syllabic, onset/rhyme and phonemic awareness ([Gomes et al. 2026](https://consensus.app/papers/details/w:8a919bf3-a710-46c6-99ed-6b9a90317512/?utm_source=claude_desktop)).
- ASR "drops considerably" for children and non-native speakers: ~72% word accuracy on passages and ~50% on word lists in one non-native corpus; ASR "smooths over" learner errors ([arXiv 2306.16710](https://arxiv.org/pdf/2306.16710v1.pdf); [arXiv 2406.03235](https://arxiv.org/html/2406.03235v1); [Zechner BEA4](https://www.cs.rochester.edu/~tetreaul/bea4/Zechner-BEA4.pdf)).

| # | Interaction type | Skill trained | Input | Needs reading? | Evidence | Web effort | In IntegratED today? |
|---|---|---|---|---|---|---|---|
| 1 | Listen and tap the picture | Oral vocabulary | Tap | No | Core of all winners | Low; good audio per item | Yes (MC, emoji) |
| 2 | Listen and tap the letter | Grapheme–phoneme correspondence | Tap | No | Strongest sub-word evidence (GraphoGame trained skills; Verhoeven 2022) | Low; similar-sounding/looking distractors | Yes |
| 3 | See a letter, pick its sound | GPC recall | Tap audio buttons | No | As above | Low | No (no audio options) |
| 4 | Phoneme isolation ("which starts with /m/?") | Phonemic awareness | Tap | No | PA + letter training effective (Verhoeven 2020) | Low | Yes |
| 5 | Syllable counting/clapping | Syllabic awareness | Repeated tap | No | PA meta-analyses; Gomes 2026 | Low | No |
| 6 | Rhyme / odd-one-out | Onset/rhyme awareness | Tap | No | Gomes 2026; Verhoeven 2020 | Low; language-specific | One placement item |
| 7 | Blending ("/c/ /a/ /t/: which picture?") | Phoneme blending | Tap | No | Letter-sound + blending most effective (Vanden Bempt 2021) | Low–medium; segmented-phoneme audio | No (only written "blend" items) |
| 8 | Word building from letter tiles | Encoding, spelling | Drag/tap | No | Common in XPRIZE apps; Verhoeven 2022 spelling | Medium; pointer events; 3–4 tiles first | No |
| 9 | Dictation with on-screen keyboard | Spelling | Typing | No, but needs a keyboard | Typing weaker than handwriting for letter learning (Mayer 2020); fine later | Medium; restricted custom keyboard | Partly (OS keyboard typing) |
| 10 | Finger tracing letters/digits | Formation, recognition, motor | Path on canvas | No | Motor a winner feature (Huntington 2023); stylus weaker than paper (Mayer 2020) | Medium–high; pair with paper | No (paper worksheets only) |
| 11 | Free writing, recognised | Production from memory | Draw | No | RoboTutor | High; tutor marking simpler | No |
| 12 | Read aloud with speech recognition | Oral reading | Mic | No | ASR ~50–72% for accented child speech | High, risky | No |
| 13 | Read-along book with fading highlighting | Print concepts, vocabulary, fluency, comprehension | Listen, tap words | No at first | onecourse core; e-books effective (Verhoeven 2020) | Medium; word timestamps | No |
| 14 | Comprehension question after a story (audio question, picture answers) | Comprehension | Tap | No | Transfer 0.21 (Verhoeven 2022) | Low once books exist | Partly (text stories, written questions) |
| 15 | Sentence/word ordering | Syntax | Drag | Partly | Weak | Medium | Partly (drag-drop cloze) |
| 16 | Memory/pairs | Retrieval | Tap | No | Little direct evidence | Low | Yes (Match Up) |
| 17 | Sorting/categorising | Phoneme or quantity classes | Drag | No | Indirect; LASLLIAM 1 letter vs number | Medium (tap-tap avoids drag) | No |
| 18 | Counting objects with audio count-up | Cardinality | Tap | No | onecourse maths; Lee 2020 | Low | Partly (count emoji, no count-up) |
| 19 | Subitising | Quick quantity recognition | Tap | No | Lee 2020 | Low | No |
| 20 | Quantity comparison | Number sense | Tap | No | Significant gains (Lee 2020) | Low | No |
| 21 | Number line placement | Magnitude | Drag | No | Missing-number hard (Lee 2020) | Medium | No |
| 22 | Arithmetic with manipulatives | Add/subtract | Drag + tap | No | Lee 2020; Pitchford 2015 | Medium | No |
| 23 | Tutor-marked oral item | Oral production, naming, reading aloud | Tutor taps ✓/✗ | No | Adult moderator g = 0.48 (McTigue) | Low; no ASR | No (self-report "I read it" only) |

The "In IntegratED today?" column is the author's mapping from the audit.

**Inference (activity note's ranking for a tap-heavy app):** (1) blending and phoneme isolation; (2) letter tiles; (3) finger tracing with paper practice; (4) narrated books with picture questions; (5) tutor-marked oral items instead of ASR; (6) restricted-keyboard dictation later. The synthesis report re-ranks these for IntegratED and puts tutor-marked items first (section 6.1). Typing should not replace tracing or handwriting for initial letter learning.

### 4.13 Design principles for non-readers

- Audio-first instructions from a demonstrating guide, pointing hand, minimal language demand ([onebillion](https://onebillion.org/onecourse/reading) *(snippet)*; [Huntington 2023](https://consensus.app/papers/details/w:909c87ae-66a7-43f5-9bf3-0180579c8ec1/?utm_source=claude_desktop)).
- Short, single-skill units; task structure; personalisation; autonomy. Not free play.
- Game elements and adaptivity add little ([Vanbecelaere 2023](https://consensus.app/papers/details/w:52c8e0e0-15f8-4165-a7cc-27621db40851/?utm_source=claude_desktop)).
- Structured adult involvement is the strongest amplifier ([McTigue](https://consensus.app/papers/details/w:46d04a3c-a188-4856-abf1-2ae1bb8dbca4/?utm_source=claude_desktop); [ERIC Lusaka](https://files.eric.ed.gov/fulltext/EJ1251185.pdf); [Major et al. 2026](https://consensus.app/papers/details/w:36a75d2b-0685-4a7a-8bb7-acf7307703f9/?utm_source=claude_desktop)).
- Working memory predicts who stalls; those learners need extra tutor support ([Bardack 2023](https://consensus.app/papers/details/w:864cc013-7490-403a-bc6f-eed82414fdb7/?utm_source=claude_desktop)).
- **Inference:** every prompt should have an audio field and a demo, never rely on on-screen text. Paired activities give the tutor a role: tutor marks naming or reading; tutor dictates and the learner builds; paired read-aloud of narrated books; paper tracing alongside screen tracing. Spend effort on sequence and enough distinct items per level, not rewards and animations.
- **Gaps:** no rigorous comparison of feedback styles (immediate correction vs retry, attempts before showing the answer) for non-reader apps; no evidence specific to children learning in a second or third language (e.g. Dari speakers learning English or Greek).

### 4.14 Assessment tools

| Tool | Structure | Thresholds and stop rules | Timing | Sources |
|---|---|---|---|---|
| **EGRA** (RTI/USAID, Toolkit 2nd ed. 2016) | One-on-one, oral; subtasks from letters/sounds up to connected text; annex on subtask selection and stop rules | South African adaptation of letter-sound subtask: if the learner pauses >3 s the examiner says the sound and marks it wrong; **if every letter in the first line is wrong, stop and record zero** (3 s figure may differ from RTI wording) | Letter sounds timed to 1 minute | [Wits/UNESCO Chair](https://www.wits.ac.za/media/wits-university/faculties-and-schools/humanities/research-entities/unesco-chair/egra-subtask-design.pdf); [RTI Toolkit](https://shared.rti.org/node/257); [SA EGRA guide](https://sasoldbeedustream.co.za/pluginfile.php/63258/mod_resource/content/0/English%20EGRA_Teacher%20guide%2019%20JULY%202019.pdf) |
| EGRA findings | Receptive tasks can hit floor/ceiling; modest correlation with oral reading fluency. "Zero-word" indicator: share of Grade 2–3 who can't read one word; PASEC proxy ≤5 wpm ranges 3% (Burundi) to 47% (Guinea). Zero scores on connected text common enough for their own reporting category | – | – | [AFLEARN](https://www.datafirst.uct.ac.za/sites/default/files/media/documents/dfru_uct_ac_za/2872/aflearn-report-paper1.pdf); [UNESCO Bangkok NEQMAP](https://neqmap.bangkok.unesco.org/wp-content/uploads/2019/08/232419eng.pdf) |
| **EGMA** | Separate maths battery: number identification, number discrimination (which of two is bigger, after **practice items with feedback**), missing number (3-number pattern) | Examiner moves on if stuck 5 s; Core EGMA appears to discontinue after **4 successive errors** *(unverified; garbled source)* | Number identification 60 s; each standard subtask timed | [Core EGMA 2014](https://www.scribd.com/document/600701781/Core-EGMA-March-2014); [Levante](https://researcher.levante-network.org/measures/direct-child-measures/executive-function/math/math); [INEE EGMA](https://inee.org/resources/early-grade-math-assessment-egma-toolkit) |
| **ASER** (and TaRL/ICAN/UWEZO levels approach) | One-on-one, progressive: letters → words → paragraph → Grade 2 story; placed at highest comfortable level | Letter = ≥**4 of 5**; word = ≥4 of 5; paragraph = fluent "like sentences", ≤3 mistakes; story = same on longer text, slow reading allowed (2024: ≤3 mistakes for whole story). **Routing: start at paragraph; pass → story; fail → words → letters** | Not found | [World Bank Banerji deck](https://www.worldbank.org/content/dam/Worldbank/Event/education/Rukmini%20Banerji.pdf); [ASER 2022 tasks](https://img.asercentre.org/docs/ASER%202022%20report%20pdfs/All%20India%20documents/About%20the%20survey/ASER_2022_AssessmentTasks.pdf); [ASER 2024 tasks](https://asercentre.org/wp-content/uploads/2022/12/ASER-2024-assessment-tasks.pdf) *(snippet)* |
| **BEST Plus 2.0** (CAL) | Oral, face-to-face, computer-adaptive; **locator items**, then software-selected items at ability; no question repeats; SPLs 0–10, all six NRS levels; adults 16+ not in secondary school. Separate BEST Literacy test | Adaptive | **5–15 min**, average 6–8 (FAQ); other CAL pages 3–20; older CAELA 5–20 | [CAL FAQ](https://www.cal.org/?p=20902); [CAL BEST Plus](https://www.cal.org/?p=13953); [CAELA](https://www.cal.org/caela/tools/program_development/elltoolkit/practool/158.htm) |
| **LASLLIAM** | Reference scales, not a test; separate technical-literacy and digital scales; learner can sit at different levels on each; validated can-do descriptors at four levels; piloted assessment tools | – | – | see 4.1 |
| **Read Write Inc.** | Groups children using an assessment key and grid; start point by current group; sound knowledge first, then storybook passages | – | – | [RWI guidance](https://cdn.oxfordowl.co.uk/2023/08/16/09/01/29/a70c7800-74a9-4219-a240-aea0f66ee90c/rwi_RPhO_Assessment%20guidance.pdf) |
| Concepts of print | "Show me a letter, a word, a space": standard non-reading probe | – | – | [Reading Rockets](https://www.readingrockets.org/article/early-reading-assessment-guiding-tool-instruction) |

**Common pattern:** every tool for this level is one-on-one, oral, hierarchical and **split into strands** (EGRA vs EGMA; BEST Plus vs BEST Literacy; LASLLIAM's separate written-code scale). The subtasks that discriminate among non-readers are receptive and oral: oral vocabulary, listening comprehension, letter-sound identification, number identification, quantity discrimination. Connected text only produces zeros.

**Inference:** bottom-end order for IntegratED: oral vocabulary and listening (picture choice with audio) → letter-sound identification → word reading via picture-word match → a short sentence only if word level succeeds. Numeracy: number identification → quantity discrimination → missing number → single-digit add/subtract with pictures. ASER-style 4-of-5 thresholds fit an app better than EGRA's 60-second timing. Early stop after 3–4 misses per strand. Optional tutor-scored mode for oral production, like EGRA/ASER examiner sheets.

**Gaps:** exact RTI 2nd-edition stop rules, timings and order (pdf.usaid.gov blocked); no detail on ICAN, UWEZO, CASAS/BEST Literacy procedures or Cambridge Pre A1 Starters; per-subtask zero-score tables unreadable; ASER time per child not found; no study comparing self-administered audio/picture placement with tutor-administered oral placement for pre-literate children.

### 4.15 Adaptive testing and guess rates

- CAT versions of the MacArthur-Bates CDI recovered child abilities "very well with little bias across ages"; a **25-item CAT correlated >.94** with full forms; fixed short forms are less efficient because many items sit far from the child's level ([PMC9567402](https://pmc.ncbi.nlm.nih.gov/articles/PMC9567402)).
- EuLeApp© (2025): adaptive early-literacy test, **307** German kindergartners aged ~4–7, **183-item** pool; the 4-parameter logistic IRT model (with guessing and slipping parameters) fitted best ([Frontiers 2025](https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2025.1522740/full)).
- BEST Plus: locators then adaptive items, 5–15 min ([CAL FAQ](https://www.cal.org/?p=20902)).
- Star Early Literacy (Florida K-2): blueprint-driven CAT that can drop below grade, same item count per student ([FLDOE FAQ](https://cdn.fldoe.org/file/20102/K2CompAdaptTestFAQ.pdf)).
- IES is funding a tablet storybook CAT (CASA) for at-risk preschoolers ([IES CASA](https://ies.ed.gov/use-work/awards/computer-adaptive-storybook-assessment-casa)).

**Guess-rate arithmetic (inference, not sourced findings):**

| Options per item | Chance per item | P(≥4 of 5 by guessing) | Note |
|---|---|---|---|
| 2 | 50% | ≈19% | Needs ~7 of 8 (≈3.5% by chance) |
| 3 | 33% | ≈4.5% | Current IntegratED |
| 4 | 25% | ≈1.6% | Recommended |

Current staircase: a pure guesser climbs a level with p ≈ 0.11 per pair of items (audit).

**Inference: suggested shape.** Per strand, a 3-item locator at mid level; ≥2 correct routes up to a 5-item block (pass = 4/5), ≤1 routes down. Stop when a level fails just above one that passed (placement = the passed level), when the floor fails ("start at the beginning"), or the top passes ("strand complete"). 4–6 items per level per strand is the practical minimum (ASER uses 5). Three strands at 8–13 items ≈ 30–40 items ≈ 10–15 minutes, about BEST Plus length. Early stop after 3 consecutive misses. Err low: start one level below the estimated boundary. Full IRT needs a calibrated pool (EuLeApp: 183 items, 300+ children), so use rule-based branching first and calibrate later from logged responses. **Gaps:** no source on multistage routing for young children or pre-literate adults, or on reliability of very short (<15 item) branching tests in this population; Wainer's CAT primer not retrieved.

### 4.16 Mastery, spacing and retrieval

**Mastery.**
- Mastery criterion "usually in the range of **80–90%** correct" ([Slavin 1987](https://Www.Gwern.net/doc/psychology/1987-slavin.pdf)).
- Kulik, Kulik & Bangert-Drowns (1990), 108 controlled evaluations: mastery programmes improve exam performance (~0.52 SD per a secondary summary, unverified); they cite Guskey & Gates' average 0.78 SD ([Kulik et al. 1990](https://typeset.io/pdf/effectiveness-of-mastery-learning-programs-a-meta-analysis-45bgwh1byb.pdf)).
- Guskey & Gates: bigger effects at elementary (0.94) than high school (0.72) or college (0.65) ([Rouhani 2017, Harvard DASH](https://dash.harvard.edu/bitstream/handle/1/33797239/ROUHANI-QUALIFYINGPAPER-2017.pdf?sequence=1)).
- 49 mastery-testing studies: effect depends on how strict the criterion is (no per-threshold figures) ([Sage DOI 10.2190/FG7X-7Q9V-JX8M-RDJP](https://sage.cnpereading.com/doi/10.2190/FG7X-7Q9V-JX8M-RDJP)).
- Hattie: 9 pre-1990 meta-analyses, **d = 0.58** ([Evidence for Learning](https://www.evidenceforlearning.org.au/the-toolkits/the-teaching-and-learning-toolkit/australasian-research-summaries/mastery-learning)).

**Retrieval and spacing.**
- Dunlosky et al. (2013): only **practice testing** and **distributed practice** rated "high utility" of 10 techniques; interleaving "moderate"; rereading and highlighting "low" ([APS](https://www.psychologicalscience.org/news/releases/which-study-strategies-make-the-grade.html); [UNB copy](https://www.unb.ca/fredericton/cetl/_assets/documents/teaching-tips/instructional-methods/effectivelearningtechniquescogedpsychology.pdf)).
- Cepeda et al. (2006): the best gap grows with the retention interval; rule of thumb gap ≈ 10–20% of retention interval (secondary; Cepeda 2008 ~20% for some conditions; later work says a fixed ratio isn't clearly supported) ([PubMed 16719566](https://pubmed.ncbi.nlm.nih.gov/16719566/); [Cepeda 2009](https://home.cs.colorado.edu/~mozer/Research/Selected%20Publications/reprints/Cepedaetal2009.pdf)).
- **Letter-sounds, first graders (classic, 1980):** spaced items scored **72% vs 38%** at post-test, though *lower* during training (**56% vs 74%**) ([Kryzanowski & Carnine 1980](https://consensus.app/papers/details/w:a36cb030-16f9-4023-9c02-e98afab0e3e2/?utm_source=claude_desktop)).
- Grade 3–4 children recognised novel written words better with spaced than massed practice ([Wegener et al. 2021](https://consensus.app/papers/details/w:7b2cad94-7947-434c-8cd7-ea61e90e7336/?utm_source=claude_desktop)).
- Preschoolers (typical and language-disordered): spaced retrieval beat immediate retrieval at 1 week; immediate retrieval raised in-session accuracy but decayed ([Haebig et al. 2019](https://consensus.app/papers/details/w:7ea0532e-0022-4ff4-a052-be247a4c3cdd/?utm_source=claude_desktop); [Leonard et al. 2022](https://consensus.app/papers/details/w:4e692108-c5f7-4e12-817e-c40d39215435/?utm_source=claude_desktop)).
- Four studies: repeated spaced retrieval gave higher recall; words retained as well at 1 week as at 5 minutes ([Leonard et al. 2021](https://consensus.app/papers/details/w:6139a8b1-da7d-404f-9bab-331ae13e6d52/?utm_source=claude_desktop)).
- Expanding vs equal spacing: expanding helped early, outcomes converged ([Leonard et al. 2024](https://consensus.app/papers/details/w:8bfa3ceb-5f39-4f44-bf87-420ee80414d5/?utm_source=claude_desktop)).
- 2025 systematic review, 75 experiments: spacing, retrieval practice and encoding enrichment benefit children and adolescents of all ages ([Espinha Cadavid et al. 2025](https://consensus.app/papers/details/w:8c261456-29db-4eaa-a9a7-64990ac94448/?utm_source=claude_desktop)).

**Pace of new letter-sounds (UK synthetic phonics).**
- Letters and Sounds Phase 2: one set a week (s a t p / i n m d / g o c k / ck e u r / h b f ff l ll ss), ~4 new GPCs a week over ~5–6 weeks for 19+ correspondences. DfE now says the 2007 handbook is not a full SSP programme ([Letters and Sounds](https://assets.publishing.service.gov.uk/media/5a7aa7b6e5274a34770e630c/Letters_and_Sounds_-_DFES-00281-2007.pdf); [GOV.UK validated list](https://www.gov.uk/government/publications/choosing-a-phonics-teaching-programme/list-of-phonics-teaching-programmes)).
- Twinkl Level 2: 4 new sounds a week; Rocket Phonics (validated): **2 a week** ([Twinkl](https://www.twinkl.com/teaching-wiki/level-2-phonics); [Rocket Phonics](https://www.hachettelearning.com/phonics/rocket-phonics/systematic-synthetic-phonics)).
- These assume **daily** 20–30-minute lessons for 4–5-year-olds who already speak English; no statutory pace ([GOV.UK](https://gov.uk/government/publications/choosing-a-phonics-teaching-programme)).

**Inferences.** Mastery = ≥80–90% across at least two sessions on different days. New-item rate ~1–2 letter-sounds per session, at most 3–4 a week, in word-making sets. Session mix ~20–30% new, 70–80% review. Intervals: 1 session, 3 sessions, ~2 weeks. Return after >2 weeks: 5–8 item check, failed nodes back to review without reset. ≥90% first-try lets a learner test out of the next node. **Gaps:** Kulik's breakdown by criterion level not accessible; no optimal GPC rate for teens or L2 learners; no evidence on handling absences in literacy apps; no spacing counts for adult emergent readers; no evidence-based "new items per session" number for LESLLA learners.

### 4.17 Gamification

| Study | Finding |
|---|---|
| [Sailer & Homner 2019](https://consensus.app/papers/details/w:10b59e28-10fd-47e6-94d6-f2ab1292b61a/?utm_source=claude_desktop) | g = .49 cognitive, .36 motivational, .25 behavioural; game fiction and competition combined with collaboration moderated positively |
| [Huang et al. 2020](https://consensus.app/papers/details/w:70b84e7d-7d14-41bf-ad88-7e7d790deba4/?utm_source=claude_desktop) | g = .464 overall (30 studies, N = 3,083); effects differ by element |
| [Li et al. 2024](https://consensus.app/papers/details/w:5bf74d58-665c-4349-80bd-1a85bcc04dba/?utm_source=claude_desktop) | Intrinsic motivation g = .257; perceived competence g = .277; lack of competence and autonomy main barriers |
| [Almeida et al. 2022](https://consensus.app/papers/details/w:d1d34831-e508-40d5-b6bc-db0549abcf1b/?utm_source=claude_desktop) | 87 papers with negative effects: **badges, leaderboards, competition and points** most blamed; no effect, worse performance, motivational problems, gaming the system |
| [Toda et al. 2018](https://consensus.app/papers/details/w:0f158639-fb1f-4116-87f7-87b7d3590357/?utm_source=claude_desktop) | "Loss of performance" most common negative effect; leaderboards most cited |
| [Ratinho et al. 2026](https://consensus.app/papers/details/w:6b1e824a-4d15-4921-952b-55c61288e15b/?utm_source=claude_desktop) | Maths gamification g = .383 on motivation; limit competition, prioritise personal progress and cooperation |
| [Coelho et al. 2025](https://consensus.app/papers/details/w:92c1600b-336a-4b00-a4bd-bd7b1cc7f361/?utm_source=claude_desktop) | RCT: badges alone raised cognitive load vs integrated game elements |
| [Zhang & Hasim 2023](https://consensus.app/papers/details/w:16745274-1e0d-4d89-aabd-e6abe0040866/?utm_source=claude_desktop) | EFL/ESL: short-lived effects; competition can harm |

**Inference.** Keep XP and avatars as personal progress markers; no public leaderboards. Attendance is set by the programme, so loss-framed streaks punish children for things outside their control; use counters that never reset. No visible timers; log latency silently. Frame placement as "finding your starting point" with positive end screens. **Gap:** no gamification study with refugee, traumatised or pre-literate learners.

---

## 5. Gap analysis

Severity is the author's judgement: **Critical** (blocks learning for the target learner), **High**, **Medium**, **Low**.

| Area | What the app does | What research recommends | Severity |
|---|---|---|---|
| Audio | 0 of 1,990 clips generated; listening items likely show written English; quiz audio only on tap (unverified in browser) | Audio-first, spoken and demonstrated instructions (onecourse; low language demand, Huntington 2023) | **Critical** |
| Instruction language | All prompts written English; no home-language audio; survey has no read-aloud; ~50% of learner UI untranslated | Home-language support where possible (Piccinin & Dal Maso; CDE; WIDA) | High |
| Placement structure | One blended scale; L1 = vocabulary + colours + numeracy, L2+ = letters | Separate strands: oral language, print/letters, decoding, numeracy (EGRA/EGMA, BEST Plus, LASLLIAM) | High |
| Placement start and noise | Starts at L2 (letter item first); 3 options (33% guess); climb on 2-in-a-row; 10–20 items | Start low; ASER-style 4-of-5 blocks with 4 options (~1.6% guess); early stop; practice items | High |
| Placement intake | Text survey; no question on prior literacy or script | Ask about home language, literacy in any script, years of schooling (LASLLIAM distinctions; LESLLA second-script finding) | Medium |
| Production tasks | None in-app; tracing only on paper worksheets; read-aloud self-reported | Tiles, tracing, tutor-marked oral items (XPRIZE motor skills; adult moderator g = 0.48) | High |
| Blending | Only written-word "blend" items | Audio blending with segmented phonemes; letter-sound + blending is the best recipe (Vanden Bempt 2021) | High |
| Book-level tasks | Three written "little stories" at L3 with written questions | Narrated books with fading highlighting and picture questions (onecourse; Verhoeven 2020) | Medium |
| Interaction range | ~80% tap 1 of 3; all non-Match games MC reskins | Range of mechanics; but game elements add little on their own (Vanbecelaere 2023) | Medium |
| Images | All emoji; 0 `context_image` uses; some ambiguous | Clear photos, adolescent-appropriate | Medium |
| Oral survival language | Starts at level 6, after reading | From day one, in parallel with phonics (frameworks' bottom rung; Piccinin & Dal Maso; CLB) | High |
| Register | Nursery nouns, baby animals, colours | Teen- and adult-appropriate themes and photos (WIDA; Montero 2014) | Medium |
| Letter-sound sequence | 19 sounds; j q v w x y z never taught but used later; names in same level | Every letter taught before use; sounds before names; small word-making sets (Vinogradov; Cochrane 2022) | High |
| Letter-sound pace | 6–7 new sounds per topic, ~3–4 items each | ~1–2 per session, ≤3–4 a week at IntegratED's contact time (inference from UK paces) | High |
| Decodability | Early stories use untaught words | Decodable text from taught letters + taught sight words | Medium |
| Typing | OS-keyboard typing from L2, before the alphabet | Handwriting/tracing first; restricted keyboard later (Mayer 2020) | Medium |
| Mastery | No pass mark; 0 first-try still completes with full XP | 80–90% criterion (Slavin); mastery d = 0.58 | High |
| Spaced review | None; only hand-written review lessons | Spaced, interleaved retrieval (Dunlosky; Kryzanowski & Carnine 72% vs 38%) | High |
| Absence handling | None; no timestamps | Review check on return; never punish absence | Medium |
| Content volume at the bottom | ~3–4 items per letter; 10 worksheets for L1–2 | Enough distinct items per level (EIDU midline drop) | Medium |
| Numeracy | ~6% of lessons; 25% of L1 placement; counting 1–10 | Functional written numbers (prices, phone, time); separate placement strand (Matthews 12/80) | Medium |
| Tutor role | Tutor needed only for self-reported "I read it" | Defined tutor job: marking, dictating, paired reading, today's plan (McTigue; TaRL) | High |
| Gamification | Calm games, no timers (good); XP for completion | Reward accuracy/mastery; no leaderboards or loss streaks (Almeida 2022) | Medium |
| Touch drag | HTML5 drag only, no pointer fallback | Must work on touch devices | Medium (unverified on devices) |
| Target language | English only | Greek is the language of school in Greece; decision for programme | Programme decision |
| Data | Placement history deleted; no timestamps; no analytics access | Per-node timestamps and mastery state; per-item logs for calibration | Medium (blocks spacing and calibration) |

---

## 6. Recommendations

Effort estimates are the author's inferences: **low** = days, **medium** = about 1–3 weeks, **high** = more than 3 weeks. Schema designs are inferences. Each new type needs a name in `CONTENT_TYPES` (`helpers/content/_schema.py`), a branch in `grade()` (`helpers/learning/_validators.py`), a renderer in `quiz.jx`, and game support if it should run in minigames.

### 6.0 Precondition: fix and verify audio

Load `/learner/map` on a production-like build and check the network tab for MP3 404s; query PostHog for `read_aloud_fallback`. Then give the `integrated-release` job the ElevenLabs key or generate audio another way. Needs deploy and secret rights the audit account lacks. Every other recommendation assumes audio works.

### 6.1 Missing question types (ranked)

| Rank | Type | Skill | Evidence | Schema fit (inference) | Effort |
|---|---|---|---|---|---|
| 1 | **Tutor-marked oral item** (`tutor_check`) | Saying sounds, naming pictures, reading words aloud | Strong indirect: adult moderator g = 0.48 ([McTigue](https://consensus.app/papers/details/w:46d04a3c-a188-4856-abf1-2ae1bb8dbca4/?utm_source=claude_desktop)); EGRA/ASER examiner-scored format | `question_text` + optional `context_text`/`context_image`; tutor taps ✓/✗; graded on the tap. Replaces self-reported `read_word` | Low |
| 2 | **Blending** ("/c/…/a/…/t/: which picture?") | Phoneme blending | Strong ([Vanden Bempt 2021](https://consensus.app/papers/details/w:9c817320-1ec7-40c4-8c25-8df472899175/?utm_source=claude_desktop)) | MC with picture options + new optional `prompt_audio` pointing at recorded segmented phoneme clips (hash-of-text TTS unlikely to say isolated phonemes cleanly) | Low–medium (mostly audio) |
| 3 | **Word building from letter tiles** (`word_build`) | Encoding, spelling | Moderate: XPRIZE apps; spelling outcomes ([Verhoeven 2022](https://consensus.app/papers/details/w:0ae65632-3b85-41db-af9b-1fe7789bb0ef/?utm_source=claude_desktop)) | `tiles[]` (taught letters + decoys), `answer`; exact order. Needs pointer events, which also fixes drag-drop on phones | Medium |
| 4 | **Narrated read-along book** with fading highlighting + picture questions | Print concepts, vocabulary, fluency, comprehension | Moderate: e-books effective ([Verhoeven 2020](https://consensus.app/papers/details/w:8a6203cc-45d1-4751-8724-70960a6ad236/?utm_source=claude_desktop)); onecourse core strand *(snippet)* | Extend `text_group` with `narration_audio` and per-word timestamps; children stay MC with picture options | Medium |
| 5 | **Finger tracing** (`trace`) | Letter/digit formation, motor | Mixed: motor a winner feature ([Huntington](https://consensus.app/papers/details/w:909c87ae-66a7-43f5-9bf3-0180579c8ec1/?utm_source=claude_desktop)); stylus least effective, paper best ([Mayer 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC6987467)) | `glyph`, stroke paths, tolerance; path coverage or always correct. Pair each with a tutor-marked paper copy | High |
| 6 | **Restricted-keyboard dictation** | Spelling, later stages | Weaker: typing worse than handwriting for learning letters ([Mayer 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC6987467)) | Optional `keyboard: [letters]` on `open_answer`/`fill_blank`; custom keypad | Low–medium |
| 7 | **Sort into two bins** (`sort`) | Letter vs number (LASLLIAM 1), phoneme categories, coins | Framework-aligned ([LAMI tool](https://repository.um.edu.mo/bitstream/10692/113832/1/LAMI%20LASLLIAM%20Assessment%20Tools%20LLAT.pdf)) | `bins[2]`, `items[{value, bin}]`; tap item then bin (no drag) | Low–medium |
| 8 | **Syllable tap / rhyme odd-one-out** | Syllabic, onset/rhyme | Moderate ([Gomes 2026](https://consensus.app/papers/details/w:8a919bf3-a710-46c6-99ed-6b9a90317512/?utm_source=claude_desktop)); syllables easiest for LESLLA ([Morand 2026](https://consensus.app/papers/details/w:1e72a1bc-748e-474b-afcc-9dcb26063635/)) | Rhyme fits MC; syllables need `tap_count` with `answer: int` | Low |
| 9 | **Own-name and sign recognition** | Personally relevant sight words (LASLLIAM 1) | Framework-aligned ([CoE samples](https://rm.coe.int/multilingual-samples-at-the-four-laslliam-levels/1680b57aae)) | MC with runtime token (e.g. `{learner_name}`); signs need real photos | Low–medium |
| 10 | **Functional numeracy manipulatives** (make €2.50; which costs more; clock; bus number) | Written numbers in context | Moderate ([Lee 2020](https://consensus.app/papers/details/w:3f0924e2-9d8e-4804-b423-e2172682b58c/?utm_source=claude_desktop)) | Comparison as MC with photos; coins reuse `sort`/`tap_count` | Medium |

**Why tutor-marked items rank first.** Adult interaction was the *only* significant moderator in GraphoGame's meta-analysis, and integrated systems did better in Verhoeven 2020. Every IntegratED learner has a tutor. The item turns an unfailable self-report into something that can be failed, tracked and fed into mastery.

**No-new-type gains.**
- Use photographic `context_image` and picture options, which already exist but are unused. Replace ambiguous emoji (🎩, 🟤, 🐥). Content work only.
- Auto-play prompt audio on every quiz item, as games already do with `GameKit.speakQuestion`. A small renderer change that matters more than any new type.

**Expect modest effects.** Digital early reading averages g = 0.37, and game elements make little difference; transfer to comprehension is 0.21. Build types for the skills they train. Effective doses were ~30 min/day for 8 weeks or ~22 hours, so anything learners can do alone between sessions adds dose (inference).

**Avoid or postpone.**
- **Automatic speech recognition:** worst cost-to-value (~50–72% accuracy, smooths over errors). Browser Web Speech API on accented teen speech was not researched. A "record for the tutor" option is a later, optional step.
- **Free handwriting recognition:** high effort, little gain over a tutor ticking a paper copy.
- **Free-play modes:** "not a key pedagogical feature".
- **More MC-reskin minigames:** 60 of 159 lessons already train the same skill.
- **Unrestricted OS-keyboard typing for beginners:** remove "Type the first letter of dog" and similar items before the alphabet.

### 6.2 Placement test (brief)

The full design is in **`reports/Map test diagnostic profile handoff.md`**, which turns the test into a diagnostic profile rather than a single score. The research-backed principles it should follow:

- Separate strands placed independently (at minimum oral English, print and letter-sound, decoding, functional numeracy), because every reference tool splits them and learners sit at different levels on each.
- Tutor-run intake first: home language, literacy in any script (script samples as pictures), years of schooling. Sets each strand's start; literate-in-another-script learners need script transfer.
- Two practice items with feedback before scored items (EGMA).
- Block routing: 3-item locator, 5-item blocks, pass 4 of 5 with 4 options; 7 of 8 for two-option items.
- Early stop after 3 consecutive misses per strand; connected text never the first probe; err low.
- Audio auto-play with replay, picture options with no text before decoding, no timer (latency logged silently), no right/wrong signal, positive end screens.
- Roughly 30–40 items, 10–15 minutes; numeracy can be a second sitting.
- Quick fixes before the redesign: start at level 1; move the 4 numeracy items out of the level-1 pool; add a fourth option.
- Fit with code (inference): the staircase already runs one track per placement scale and `subject_levels` is a dict keyed by scale, so strands can start as new scales; block routing changes `_placement.py`; `PLACEMENT_CONTENT_TYPES` must widen; `get_recommended_start` must combine strands. The pool must roughly double (to 10–15 items per level per strand). Item calibration later needs per-item logs, which ADR 0002 currently deletes.

### 6.3 Pacing and focus changes

**Numbers.** Take numeracy out of the literacy placement and give it its own strand. Replace "Numbers 1 to 10" counting with functional written numbers: euro prices, phone numbers, clock times and appointment cards, dates of birth, bus and metro numbers. Keep numbers a minority strand woven into themes, not cut.

**Oral survival strand from lesson one.** Photo + audio, tutor-marked "say it" items, no reading. Content: name, age, country; "I don't understand / again please"; body and "it hurts here"; food, transport, shop and money; shelter and school words; help phrases. Photos of teens and adults in Athens settings. Replace nursery register.

**Letter-sounds.**
- 1–2 new sounds per session, at most 3–4 a week, in sets of four.
- Blending into CVC words from the first set ("sat, pat, tap").
- Add sound lessons for j, q, v, w, x, y, z; teach every letter before it appears in content.
- Rewrite early stories to be decodable from taught letters plus explicitly taught sight words.
- Postpone letter names until sounds are secure.
- Balance with meaning-focused work (oral strand, narrated books), per Maynard et al. 2024.

**Realistic year-one targets.** At perhaps 50–100 hours a year: LASLLIAM 1–2 (letters and sounds, own name, a few dozen words, CVC decoding). Not sentence reading within weeks.

**Mastery and review (inference from the evidence).**
- Mastered = ≥80% first-try correct across two sessions on different days, or a tutor-marked check.
- Session mix: ~20–30% new, ~70–80% interleaved review.
- Intervals: next session, ~3 sessions later, ~2 weeks.
- Skip ahead: ≥90% first-try on a new node tests out of the next.
- Return after >~2 weeks: 5–8 item check of mastered items before new content; failed nodes drop to review without resetting the path; "welcome back", never shame.
- Data prerequisite: per-node "last practised" and "mastery state"; `completed_lesson_ids` currently has no timestamps.
- Content prerequisite: more items per letter (currently ~3–4) and more level 1–2 worksheets (currently 10 of 111), or review will cycle the same items.

**Session shape (inference).** Same every time: greeting, warm-up review, one new chunk, game, goodbye; stoppable with progress saved mid-lesson.

**Tutor support (inference, TaRL).** A "today's plan" card per learner from mastery data: 3–4 activities with one-line scripts, "what to praise", "what to do if stuck", and a short end-of-session log.

### 6.4 Gamification

- Keep the calm design: no timers, no loss states.
- Tie XP and avatar unlocks to **first-try accuracy and mastered nodes**, not completion (`helpers/gamification/_xp.py`).
- Give smaller XP for review so learners have a reason to do it.
- Never add loss-framed daily streaks; use counters that never reset.
- Keep rewards personal or tutor-pair cooperative, never ranked.
- No visible timers in practice or placement; speed games opt-in.

### 6.5 English vs Greek options

| Option | What it means | Pros | Cons |
|---|---|---|---|
| 1. English only (now) | No change | No new content; volunteers and content already English | Misses the language of school, DYEP and daily life in Greece |
| 2. English literacy + Greek oral survival strand | Oral Greek items (photo + audio, tutor-marked), letter-level literacy in English only | Cheap (no script); bilingual ACS tutors can mark; one script at a time | Two oral languages at once; Greek audio needed |
| 3. Full Greek literacy track as an alternative path | Separate Greek course and placement | Greek spelling is regular, so decoding may come faster (general transparency effect); serves school | Largest effort; no Greek-specific LESLLA evidence or letter order found |

**Defensible middle ground (inference): option 2**, with letter-level literacy in one script at a time. The choice rests on facts only The HOME Project has: which language residents learn at school and how many plan to move on.

---

## 7. Prioritised roadmap and open questions

### 7.1 Roadmap

| Horizon | Item | Why | Owner / note |
|---|---|---|---|
| **Now (days)** | Verify audio in a real browser and PostHog `read_aloud_fallback`; fix release-job audio generation | Everything depends on sound | Ops; needs deploy and secret rights |
| Quick win | Auto-play prompt audio in quizzes | Removes reading demand from instructions | Small `quiz.jx` change |
| Quick win | Start placement at level 1; move 4 numeracy items out of L1; add a fourth MC option | Removes the worst misplacement; guessing 33% → 25% | Content + `START_LEVEL` |
| Quick win | Replace `read_word` with tutor-marked `tutor_check` | Uses the strongest moderator | New content type |
| Quick win | Sound lessons for j q v w x y z; decodable early stories; remove typing before the alphabet | Fixes audit sequence errors | Content only |
| Quick win | Pointer/touch support for drag-drop | Drag may not work on phones (unverified) | `quiz.jx` |
| Quick win | Replace ambiguous emoji with photos via existing `context_image` | Clarity; adolescent register | Content only |
| Medium (weeks) | Oral survival strand in First Steps, teen register, photos | Survival language now starts at level 6 | Content + photos |
| Medium | Blending with recorded phoneme audio; `word_build` tiles | Core decode/encode pair | New types + audio recording |
| Medium | Mastery state, timestamps, spaced review queue, return-after-absence check | Same-session accuracy overstates learning | Model change; touches ADR 0002 and `completed_lesson_ids` |
| Medium | Diagnostic multi-strand placement per the handoff file; double the pool | One blended level misplaces common profiles | `_placement.py`, pool authoring |
| Medium | XP based on first-try accuracy and mastery | Stops rewarding zero-learning completion | `helpers/gamification/_xp.py` |
| Larger | Narrated read-along books with fading highlighting | Print concepts, comprehension | Word-timestamp audio |
| Larger | Finger tracing with tutor-marked paper copies; more level 1–2 worksheets | Motor skills; offline practice | Canvas + worksheets |
| Larger | Home-language instruction audio (Dari/Pashto, Arabic, Urdu…); finish ~50% untranslated learner UI; add missing survey languages | Instructions are English-only | Translators, audio |
| Larger | Greek oral strand or Greek track | Language of school in Greece | Programme decision first |
| Larger | Tutor "today's plan" card per learner | TaRL-style structure for untrained volunteers | Builds on mastery data |

### 7.2 Open questions for the programme team

1. **Target language.** Which language do HOME residents learn at school, and what share expect to stay in Greece?
2. **Learner profile.** Real mix of home languages, years of schooling and literacy in another script? Sets intake defaults and the order of home-language audio.
3. **Dose.** How often and how long do pairs meet, and do learners use the app between sessions? Pacing assumes 1–3 sessions a week.
4. **Data retention.** Will ADR 0002 be relaxed to keep anonymised per-item placement responses and per-node timestamps? Spaced review and any calibration depend on it.
5. **Tutor role.** Are volunteers willing and briefed to mark oral items and paper tracing consistently?
6. **Devices.** Shared tablets, own phones, shelter computers? Decides touch drag, tracing, and whether an offline English (or Greek) voice exists.
7. **Analytics.** Can someone with access pull PostHog `game_answer {first_try}`, `quiz_show_hint`, `read_aloud_fallback` and the placement distribution?
8. **HOME policy and data.** Current nationality mix, length of stay, school enrolment, and whether shelters already run Greek or English lessons.

---

## 8. Evidence quality and limits

### 8.1 Blocked hosts

Direct fetches failed for: onebillion.org, inee.org, norad.no, pdf.usaid.gov, asercentre.org, rm.coe.int, literacy.language.ca, snf.org, asylumineurope.org, educationendowmentfoundation.org.uk, povertyactionlab.org, migrant-integration.ec.europa.eu. Allowing pdf.usaid.gov and asercentre.org would let someone verify EGRA/ASER details.

### 8.2 Figures resting on snippets or secondary sources

| Figure | Status |
|---|---|
| LASLLIAM descriptor wording (beyond the lines quoted); reading/writing scale contents | Search extracts and secondary summary; verify against primary guide |
| CLB literacy progression, "twice as long", class size | Search extract |
| Feed the Monster 22 h ≈ 30 h; girls > boys; Antura +34% letter-sound | Secondary (Norad, INEE summaries); Antura figure unverified |
| onecourse reading strand and guide character | Search summary |
| onecourse 2-year RCT | Draft; final numbers not confirmed; sponsor-produced |
| Can't Wait to Learn d = 0.32 / 0.25 | War Child presentation; peer-reviewed paper not located |
| XPRIZE "30% read a sentence"; trial scale | Press report; sources conflict on scale |
| Kitkit Turkana 45% / 37% | Company-run |
| ASER 2024 thresholds and routing | Snippet of blocked PDF (2022 tasks document read) |
| EGRA 3-second rule | South African adaptation; RTI wording unverified |
| EGMA 4-successive-errors discontinue | Unverified, garbled source |
| Kulik 1990 ~0.52 SD | Secondary summary |
| Cepeda 10–20% rule | Secondary; later work questions a fixed ratio |
| EEF peer tutoring +5/+6/+7 months | Snippet; figure may have changed since May 2025 updates |
| J-PAL TaRL 0.07–0.70 SD | Snippet |
| SNF shelter (24 boys) | Snippet |
| DYEP 15 h/week; UNICEF ACE "primary focus" | Snippets |
| English as Thessaloniki lingua franca | Snippet; attribution uncertain |
| SLIFE ≥75% disappearance | WIDA citing Gunderson; MA DESE page not verified |
| Kurvers Dutch hours | Search extract; older data, likely pre-2010 |
| Montero ~8 reading levels | Secondary summary; 11 students |
| What Works Study findings | Not verified from fetched text |

### 8.3 Gaps in the literature itself (not just search limits)

- No quantitative benchmark for hours to decoding or words per week for **adolescent** pre-literate L2 learners.
- No evidence-based new-items-per-session figure for LESLLA learners; UK phonics paces are for native-speaking 4–5-year-olds.
- No empirical studies on timers, leaderboards or feedback styles for traumatised refugee learners; no gamification study with this group.
- No systematic review for adolescent pre-literate refugees specifically.
- No study of peer or volunteer tutors teaching initial literacy to refugee children.
- No Greek-target LESLLA study or Greek letter order; no DYEP curriculum retrieved.
- No study of oral vs written number knowledge in refugee adolescents; no literacy-to-numeracy ratio.
- No controlled comparison of L1-literacy-first vs L2-literacy-first in mixed-L1 settings.
- No study of multistage routing or very short branching tests in this population; no comparison of self-administered vs tutor-administered placement.
- No RCT isolating tracing apps vs no tracing.
- No evidence on handling forgetting after absences in literacy apps.
- No independent evaluations of Duolingo ABC, Khan Academy Kids, Ustad Mobile, Chimple or CCI.
- Not researched in this pass: browser Web Speech API accuracy on accented teen speech; handwriting stroke sequence.

### 8.4 No learner analytics

No learner data was available: the dev database was unset and PostHog needed a secret key. Even with access, placement history is deleted (ADR 0002), lesson completions have no timestamps, and answer logs are deleted at completion. **Every claim about pace or difficulty in this document rests on research, not on observed IntegratED learners.** The audio diagnosis is inferred from logs and code and has not been checked in a browser.

### 8.5 Inferences

Effort estimates, schema designs, the pacing numbers for IntegratED (1–2 sounds per session, intervals, mastery rule), the placement shape, the severity ratings and the audience implications are the author's inferences from the cited evidence, labelled as such throughout.

---

## 9. Reference list

Deduplicated, grouped by theme. URLs as given in the research notes. *(s)* = snippet or secondary only.

### Audience and Greek context
- SNF, A better tomorrow for unaccompanied teenagers in Greece *(s)*: https://www.snf.org/en/news-stories/stories/a-better-tomorrow-for-unaccompanied-teenagers-in-greece/
- Greek Reporter (shelters with Movement On The Ground): https://greekreporter.com/?p=613826
- Greek Reporter (14 shelters): https://greekreporter.com/?p=612262
- Greek Reporter 2018, Children fleeing war find new home in Greece: https://greekreporter.com/2018/03/14/children-fleeing-war-find-new-home-in-greece/
- Government of the Netherlands, support to Greece for unaccompanied minors: https://www.government.nl/themes/migration-and-travel/asylum-policy/tackling-the-refugee-problem/support-to-greece-for-unaccompanied-minors
- EUAA DIP, Sept 2025: https://dip.euaa.europa.eu/node/10680
- EUAA DIP, Dec 2025: https://dip.euaa.europa.eu/node/10486
- UNHCR/UNICEF/IOM 2025, Migrant and Refugee Children in Europe: https://www.unicef.org/eca/media/44151/file/2025%20Migrant%20and%20Refugee%20Children%20in%20Europe_UNHCR_UNICEF_IOM.pdf
- Save the Children: https://www.savethechildren.net/node/1565
- UNICEF ACE brief *(s)*: https://migrant-integration.ec.europa.eu/system/files/2024-05/%CE%91CE%20Brief%20ENGL.pdf.pdf
- EC Home Affairs, Greece All Children in Education: https://home-affairs.ec.europa.eu/projects/greece-all-children-education-ace_en
- UNHCR Greece: https://unhcr.org/gr/en?p=18083
- UNICEF Greece, back to school: https://www.unicef.org/greece/en/media/greece-back-school-refugee-migrant-children
- Panteion study on homeless UAC: https://migrant-integration.ec.europa.eu/system/files/2023-03/Panteion_Research%20Study%20on%20Homeless%20UAC.pdf
- IRC 2026, Transition of UAC to adulthood: https://www.rescue.org/sites/default/files/2026-09/IRC%20Transition%20of%20UAC%20to%20adulthood%202026%20final.pdf
- Council of Europe, Helios Junior: https://www.coe.int/en/web/youth-peace-dialogue/-/helios-junior-programme-greek-ministry-of-migration-and-asylum
- Erasmus thesis (DYEP) *(s)*: https://thesis.eur.nl/pub/70878/eobs_60378.pdf
- MDPI Languages 7(2):82: https://www.mdpi.com/2226-471X/7/2/82
- Human Rights Watch: https://hrw.org/node/320357
- Univ. Luxembourg, Mapping policy preprint *(s)*: https://orbilu.uni.lu/bitstream/10993/63420/1/Mapping%20policy_Preprint.pdf

### Frameworks
- Council of Europe LASLLIAM page: https://www.coe.int/en/web/language-policy/literacy-and-second-language-learning-for-the-linguistic-integration-of-adult-migrants-laslliam-
- LASLLIAM reference guide (EN): https://rm.coe.int/laslliam-reference-guide-eng/48802ec1c0
- LASLLIAM guide, Danish-hosted copy: https://danskogproever.dk/media/3m3dg3ir/laslliam-literacy-and-second-language-learning.pdf
- LASLLIAM guide, NLL copy: https://nll.org/wp-content/uploads/2022/09/the-laslliams-referensguide-pre-a1.pdf
- CoE multilingual samples at the four LASLLIAM levels: https://rm.coe.int/multilingual-samples-at-the-four-laslliam-levels/1680b57aae
- CoE overview: https://rm.coe.int/0900001680a72698
- LASLLIAM quantitative validation report: https://rm.coe.int/report-on-laslliam-quantitative-validation/1680b2ee2a
- LASLLIAM piloting report: https://rm.coe.int/report-on-laslliam-piloting/1680b2ee29
- LASLLIAM survey page: https://uk.surveymonkey.com/r/LASLLIAM
- LAMI LASLLIAM Assessment Tools: https://repository.um.edu.mo/bitstream/10692/113832/1/LAMI%20LASLLIAM%20Assessment%20Tools%20LLAT.pdf
- GitHub discussion of LASLLIAM descriptors *(s)*: https://github.com/k2htet/timo/issues/2
- CLB literacy guide, Section 6 *(s)*: https://literacy.language.ca/section-6-literacy-skills-for-eal-esl-literacy-learners/
- CLB literacy guide, Section 8 *(s)*: https://literacy.language.ca/section-8-eal-esl-literacy-and-the-clb/
- NorQuest ESL framework: https://www.norquest.ca/NorquestCollege/media/pdf/about/resources/english-as-a-second-language/esl-intensive-3-7-curriculum-framework.pdf
- New to ESOL Guidance, Aug 2019: https://management-ui.excellencegateway.org.uk/sites/default/files/New_to_ESOL_Guidance_Aug_2019.pdf
- Trafford ESOL level descriptors: https://democratic.trafford.gov.uk:443/documents/s2538/Agenda%20Item%203%20-%20Appendix%20B%20-%20ESOL%20Level%20descriptors.pdf
- Ascentis Pre-Entry ILSOL spec: https://www.ascentis.co.uk/wp-content/uploads/2025/10/Pre-Entry-Level-Award-in-ILSOL-Specification-August-2025.pdf
- DEWR ACSF Pre Level 1 2017: https://www.dewr.gov.au/download/7109/acsf-prelevel-1-2017/11126/document/pdf
- QLD EAL/D Bandscales: https://education.qld.gov.au/student/Documents/bandscales-eald-learners.pdf
- CAL NRS ESL functioning level descriptors: https://www.cal.org/caela/tools/program_development/elltoolkit/practool/174.htm
- Oregon ESL Reading EFL: https://webarchive.library.unt.edu/eot2008/20080917153710/http://www.oregon.gov/CCWD/ABE/PDF/ESLReading08.pdf
- Maryland ESL standards by level: https://www.dllr.state.md.us/gedmd/cs/eslcslevel.pdf

### LESLLA, sequence and pace
- Kurvers et al. 2026, First Time Literacy Acquisition in a Second Language by Adults: https://consensus.app/papers/details/w:81b8b2aa-b9d2-4a49-be34-789a6c553d43/
- Kurvers et al. 2023, Footprints for the Future: https://consensus.app/papers/details/w:4e558ce9-1b72-4fa7-8a24-596f76938d5d/
- Kurvers, LESLLA Proceedings (Dutch hours) *(s)*: https://lesllasp.journals.publicknowledgeproject.org/index.php/lesllasp/article/download/6191/5040/17824
- Kurvers synthesis, Netherlands *(s)*: https://www.researchgate.net/publication/271625687_Emerging_literacy_in_adult_second-language_learners_A_synthesis_of_research_findings_in_the_Netherlands
- LESLLA Netherlands & Flanders: https://leslla.squarespace.com/netherlands
- Piccinin & Dal Maso 2021: https://consensus.app/papers/details/w:63306d6e-0461-482f-9e6b-e185ffd1a881/
- Vinogradov, LESLLA Proceedings: https://lesllasp.journals.publicknowledgeproject.org/index.php/lesllasp/article/download/6082/4984
- Vinogradov 2009 handout: http://ccsfintervention.pbworks.com/f/Vinogradov-balancing%20top%20&%20bottom.pdf
- LESLLA 2009 Banff Proceedings: https://static1.squarespace.com/static/529bcb8ae4b0e021fe8b58ef/t/6090dfeb6d5652532f76257c/1620107246409/2009-Banff-Proceedings.pdf
- LESLLA Proceedings 2025 case study: https://lesllasp.journals.publicknowledgeproject.org/index.php/lesllasp/article/download/11401/11462
- LESLLA Proceedings (NZ TEC) *(s)*: https://lesllasp.journals.publicknowledgeproject.org/index.php/lesllasp/article/download/6088/4990/17684
- LESLLA Proceedings (Young-Scholten & Naeb) *(s)*: https://lesllasp.journals.publicknowledgeproject.org/index.php/lesllasp/article/download/5572/4489/15485
- Klein 2013, LESLLA *(s)*: https://zenodo.org/records/8022570/files/LESLLASP_2013_Klein.pdf
- Christenson 2026: https://consensus.app/papers/details/w:3be1b70d-3dac-4b6f-a413-10c30e313b80/
- Maynard et al. 2024: https://consensus.app/papers/details/w:c02dbe16-362e-4cce-877d-f0334a84c540/
- Morand 2026: https://consensus.app/papers/details/w:1e72a1bc-748e-474b-afcc-9dcb26063635/
- Cochrane et al. 2022: https://consensus.app/papers/details/w:27e03769-b900-4287-929b-c2dd4b94ea29/
- Rognan et al. 2026: https://consensus.app/papers/details/w:f3d8f1a2-47b5-4afa-9585-fc2c55fab95a/
- Shapiro & Solity 2015: https://consensus.app/papers/details/w:c88e41a3-5da0-4f8e-bc4b-a9670272a6bf/
- Ehri 2022: https://consensus.app/papers/details/w:f0e9469a-cf08-42de-9ebf-3c94a2cc56ee/
- Ehri 2020: https://consensus.app/papers/details/w:d2d44f12-8c6a-4395-b169-41ae20c208fc/
- Verma 2026: https://consensus.app/papers/details/w:8a82778c-4ffc-4e7f-aac6-ad50b19d2a4d/
- Bowers 2020: https://consensus.app/papers/details/w:7c07e8dc-211f-4a72-9588-0a2bb5fe20b9/
- Wyse & Bradbury 2022: https://consensus.app/papers/details/w:74866bee-36f0-46a1-8e5e-d3cf62329ad5/
- Castles et al. 2018: https://consensus.app/papers/details/w:266ce30d-2f4a-409e-89cf-35db354525e2/
- Tarone, Bigelow & Hansen 2009, LINGUIST List review: https://linguistlist.org/issues/20/2319/
- Tarone, Bigelow & Hansen 2009, Cambridge SSLA review: https://cambridge.org/core/journals/studies-in-second-language-acquisition/article/literacy-and-second-language-oracy-elaine-tarone-martha-bigelow-and-kit-hansen-oxford-oxford-university-press-2009-pp-xi-141/8DA96D1EA21CD5CDAD0ED74FBA8A1877
- Tarone & Bigelow, vtechworks *(s)*: https://vtechworks.lib.vt.edu/server/api/core/bitstreams/6a8fd428-d265-4bce-83d0-50e1a8de1a18/content
- Jehoul et al. 2025: https://consensus.app/papers/details/w:9b4a66e4-d605-40ad-98bb-5802dff82601/
- Malessa 2018: https://consensus.app/papers/details/w:5f9652b5-5e9f-4d58-b14c-b14840d52f0d/
- National Academies 2012, Improving Adult Literacy Instruction: https://www.nationalacademies.org/read/13242/chapter/10
- AIR 2006, What Works Study for Adult ESL Literacy Students: https://air.org/sites/default/files/2023-06/What-Works-Study-for-Adult-ESL-Literacy-Students-Final-Report-2006.pdf
- Day 2024 PhD, Univ. Sunderland: https://sure.sunderland.ac.uk/id/eprint/19916/1/Rim%20Day%20w17044955%20PhD%20Thesis%20final%20submission.pdf
- Letters and Sounds DFES-00281-2007: https://assets.publishing.service.gov.uk/media/5a7aa7b6e5274a34770e630c/Letters_and_Sounds_-_DFES-00281-2007.pdf
- GOV.UK validated SSP list: https://www.gov.uk/government/publications/choosing-a-phonics-teaching-programme/list-of-phonics-teaching-programmes
- GOV.UK choosing a phonics programme: https://gov.uk/government/publications/choosing-a-phonics-teaching-programme
- Twinkl Level 2 phonics: https://www.twinkl.com/teaching-wiki/level-2-phonics
- Hachette Rocket Phonics: https://www.hachettelearning.com/phonics/rocket-phonics/systematic-synthetic-phonics

### SLIFE, refugee and trauma-informed pedagogy
- WIDA FocusOn SLIFE: https://wida.wisc.edu/sites/default/files/resource/FocusOn-SLIFE.pdf
- MA DESE SLIFE literature review: https://www.doe.mass.edu/ele/slife/literature-review.pdf
- CDE Supporting SLIFE: https://www.cde.ca.gov/sp/ml/documents/supportingslife.pdf
- Montero, Newmaster & Ledger 2014 (Switchboard summary): https://www.switchboardta.org/evidence/exploring-early-reading-instructional-strategies-to-advance-the-print-literacy-development-of-adolescent-slife/
- Nova Scotia IURN 2025 (Mirza): https://www.ednet.ns.ca/sites/default/files/docs/iurn_presentation_2025_mirza.pdf
- Benseman 2012, Ako Aotearoa: https://ako.ac.nz/assets/Knowledge-centre/RHPF-N51-Adult-refugee-learners-with-limited-literacy/RESEARCH-REPORT-Adult-Refugee-Learners-with-Limited-Literacy-Needs-and-Effective-Responses.pdf
- Ontario paper (core.ac.uk): https://core.ac.uk/download/323559137.pdf
- Cambridge Language Teaching SLIFE review: https://www.cambridge.org/core/journals/language-teaching/article/supporting-students-with-limited-or-interrupted-formal-education-slife-effective-policies-practices-and-programs/23E8E4FA6C20C0715E3BA8FD7E156D84
- EdNC: https://www.ednc.org/?p=117426
- IRC Healing Classrooms: https://www.rescue.org/node/9548
- IRC DE, Kontrollüberzeugung: https://www.rescue.org/de/artikel/kontrollueberzeugung
- IRC UK Healing Classrooms: https://www.rescue.org/uk/irc-uks-healing-classrooms
- IRC classroom strategy tip sheet: https://www.rescue.org/uk/resource/classroom-strategy-tip-sheet
- PMC11098281 (school-based programmes; anxiety ~54%): https://pmc.ncbi.nlm.nih.gov/articles/PMC11098281/
- Yale Jackson, poverty not trauma: https://jackson.yale.edu/news/study-poverty-not-trauma-affects-cognitive-function-in-refugee-youth/
- Yale MacMillan / NPR: https://macmillan.yale.edu/crh/stories/nprs-goats-and-soda-teen-refugees-brain-may-be-disrupted-more-poverty-past-trauma
- Harvard REACH, My Digital Dreamkeeper: https://www.reach.gse.harvard.edu/blogs/welcoming-communities/series/my-digital-dreamkeeper-using-technology-enhanced-learning-and-human-centred-design-to-support-refugee-learners-wellbeing
- MDPI Education Sciences 15(11):1473: https://www.mdpi.com/2227-7102/15/11/1473
- Gloucestershire CC trauma guidance: https://www.gloucestershire.gov.uk/media/qulbp3jo/day-2.pdf
- UVA Youth-Nex blog: https://youthnexblog.education.virginia.edu/

### Numeracy
- CAL digest (Ciancone): https://cal.org/caela/esl_resources/digests/Ciancone.html
- VALRC, Integrating Numeracy into Adult ESOL: https://issuu.com/valrc/docs/june_2023-final/s/26705844
- TERC Adult Numeracy Center: https://terc.edu/adultnumeracycenter/?p=1542
- Manitoba LAL Numeracy: https://www.edu.gov.mb.ca/k12/cur/eal/lal-numeracy/sy/phase1a.pdf
- Refugees and numeracy, ZDM 2020: https://link.springer.com/doi/10.1007/s11858-019-01111-2
- Oral financial numeracy (FinDev Gateway): https://www.findevgateway.org/paper/2017/01/oral-financial-numeracy-hypothesis-and-exploratory-test
- CGAP, A Multi-Digit Divide?: https://cgap.org/node/2644
- CGAP, Financial Innumeracy: https://cgap.org/node/3445
- PMC7131969: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7131969/

### Peer and volunteer tutoring
- EEF Peer tutoring *(s)*: https://educationendowmentfoundation.org.uk/education-evidence/teaching-learning-toolkit/peer-tutoring
- TES 2015: https://www.tes.com/news/peer-tutoring-ineffective-and-can-be-detrimental-research-finds
- EEF blog, peer tutoring: https://educationendowmentfoundation.org.uk/news/blog-peer-tutoring-interpreting-new-evidence
- EEF toolkit update: https://educationendowmentfoundation.org.uk/news/updates-ten-strands-toolkit
- EEF PALS-UK: https://educationendowmentfoundation.org.uk/projects-and-evaluation/promising-programmes/pals-uk
- J-PAL TaRL case study *(s)*: https://www.povertyactionlab.org/case-study/teaching-right-level-improve-learning
- J-PAL TaRL (print): https://www.povertyactionlab.org/print/pdf/node/4537

### Literacy apps and activity types
- Verhoeven et al. 2020: https://consensus.app/papers/details/w:8a6203cc-45d1-4751-8724-70960a6ad236/?utm_source=claude_desktop
- Verhoeven et al. 2022: https://consensus.app/papers/details/w:0ae65632-3b85-41db-af9b-1fe7789bb0ef/?utm_source=claude_desktop
- Vanbecelaere et al. 2023: https://consensus.app/papers/details/w:52c8e0e0-15f8-4165-a7cc-27621db40851/?utm_source=claude_desktop
- Pasqualotto et al. 2025: https://consensus.app/papers/details/w:100f5d28-cb90-4582-bd08-0e9f07b80ae5/?utm_source=claude_desktop
- Dorris et al. 2024: https://consensus.app/papers/details/w:176a777f-9811-4fec-b530-de919c9152ec/?utm_source=claude_desktop
- Pitchford 2015: https://consensus.app/papers/details/w:7d9d8355-47d1-4d5a-b6a4-5aa5d9d9ce66/?utm_source=claude_desktop
- Imagine Worldwide research summary: https://www.imagineworldwide.org/wp-content/uploads/Imagine_Research-Summary_Dec2024_V4.pdf
- Imagine Worldwide 8-month RCT report: https://www.imagineworldwide.org/wp-content/uploads/An-8-month-RTC-in-Malawi_Final-Report_Jan-2020.pdf
- Pitchford et al. 2019: https://consensus.app/papers/details/w:47051e41-87b4-415b-bce8-7023a7423730/?utm_source=claude_desktop
- Bardack et al. 2023: https://consensus.app/papers/details/w:864cc013-7490-403a-bc6f-eed82414fdb7/?utm_source=claude_desktop
- XPRIZE annual report: https://annualreport.xprize.org/prizes/global-learning
- TechCrunch 15 May 2019: https://techcrunch.com/2019/05/15/xprize-names-two-grand-prize-winners-in-15-million-global-learning-challenge
- TechCrunch 16 May 2019: https://techcrunch.com/2019/05/16/global-learning-xprize-splits-10m-purse-for-best-teaching-app-for-disadvantaged-kids
- GitHub blog, XPRIZE: https://github.blog/open-source/xprize-awards-prize-for-open-source-scalable-education-software/
- Huntington et al. 2023: https://consensus.app/papers/details/w:909c87ae-66a7-43f5-9bf3-0180579c8ec1/?utm_source=claude_desktop
- EdSurge 2019: https://edsurge.com/news/2019-05-15-the-5-year-15-million-global-learning-xprize-competition-is-over-here-s-who-won
- EDUCAUSE Review 2017, RoboTutor: https://er.educause.edu/blogs/2017/11/k20-series-robotutor-team-aims-to-help-250-million-children-in-developing-countries
- CMU news, RoboTutor: https://www.cmu.edu/news/stories/archives/2017/june/robotutor-advances-in-global-learning-xprize.html
- INEE listing, FTM evaluation: https://inee.org/es/node/277872
- Save the Children FTM report: https://resourcecentre.savethechildren.net/pdf/feed-the-monster-ie-report-2018.pdf/
- Norad 2018, EduApp4Syria *(s)*: https://www.norad.no/en/front/about-norad/news/2018/positive-evaluation-findings-for-eduapp4syria/
- EduApp4Syria IE summary *(s)*: https://inee.org/sites/default/files/resources/EduApp4Syria-IE-Summary-2018_0.pdf
- Antura IE report *(s)*: https://inee.org/sites/default/files/resources/Antura-IE-Report-2018_0.pdf
- McTigue et al. 2019/2020: https://consensus.app/papers/details/w:46d04a3c-a188-4856-abf1-2ae1bb8dbca4/?utm_source=claude_desktop
- Vanden Bempt et al. 2021: https://consensus.app/papers/details/w:9c817320-1ec7-40c4-8c25-8df472899175/?utm_source=claude_desktop
- Springer ETR&D 2014 (GraphoGame Zambia): https://link.springer.com/article/10.1007/s11423-014-9342-9
- ERIC EJ1251185 (GraphoGame Lusaka): https://files.eric.ed.gov/fulltext/EJ1251185.pdf
- Major et al. 2026 (EIDU): https://consensus.app/papers/details/w:36a75d2b-0685-4a7a-8bb7-acf7307703f9/?utm_source=claude_desktop
- EdTech Hub EIDU midline: https://edtechhub.org/2023/08/15/emerging-findings-from-a-randomised-controlled-trial-involving-pre-primary-learners-and-eidu
- ISRCTN11460734 (Can't Wait to Learn): https://www.isrctn.com/ISRCTN11460734
- War Child KIX news: https://www.warchild.net/news/war-child-x-kix-major-research-project-produces-new-learnings-for-the-sector/
- War Child peer-review news: https://www.warchild.net/news/cant-wait-to-learn-improving-our-impact-through-peer-reviewed-research/
- Lee et al. 2020: https://consensus.app/papers/details/w:3f0924e2-9d8e-4804-b423-e2172682b58c/?utm_source=claude_desktop
- onebillion, onecourse reading *(s)*: https://onebillion.org/onecourse/reading
- Mayer et al. 2020: https://pmc.ncbi.nlm.nih.gov/articles/PMC6987467
- Gomes et al. 2026: https://consensus.app/papers/details/w:8a919bf3-a710-46c6-99ed-6b9a90317512/?utm_source=claude_desktop
- arXiv 2306.16710: https://arxiv.org/pdf/2306.16710v1.pdf
- arXiv 2406.03235: https://arxiv.org/html/2406.03235v1
- Zechner, BEA4: https://www.cs.rochester.edu/~tetreaul/bea4/Zechner-BEA4.pdf

### Assessment and adaptive testing
- Wits/UNESCO Chair, EGRA subtask design: https://www.wits.ac.za/media/wits-university/faculties-and-schools/humanities/research-entities/unesco-chair/egra-subtask-design.pdf
- RTI EGRA Toolkit 2nd ed.: https://shared.rti.org/node/257
- English EGRA Teacher guide, 2019 (South Africa): https://sasoldbeedustream.co.za/pluginfile.php/63258/mod_resource/content/0/English%20EGRA_Teacher%20guide%2019%20JULY%202019.pdf
- AFLEARN report paper 1: https://www.datafirst.uct.ac.za/sites/default/files/media/documents/dfru_uct_ac_za/2872/aflearn-report-paper1.pdf
- UNESCO Bangkok NEQMAP: https://neqmap.bangkok.unesco.org/wp-content/uploads/2019/08/232419eng.pdf
- Core EGMA March 2014 (Scribd): https://www.scribd.com/document/600701781/Core-EGMA-March-2014
- Levante math measure: https://researcher.levante-network.org/measures/direct-child-measures/executive-function/math/math
- INEE EGMA Toolkit: https://inee.org/resources/early-grade-math-assessment-egma-toolkit
- World Bank, Banerji ASER deck: https://www.worldbank.org/content/dam/Worldbank/Event/education/Rukmini%20Banerji.pdf
- ASER 2022 assessment tasks: https://img.asercentre.org/docs/ASER%202022%20report%20pdfs/All%20India%20documents/About%20the%20survey/ASER_2022_AssessmentTasks.pdf
- ASER 2024 assessment tasks *(s)*: https://asercentre.org/wp-content/uploads/2022/12/ASER-2024-assessment-tasks.pdf
- CAL BEST Plus 2.0 FAQ: https://www.cal.org/?p=20902
- CAL BEST Plus 2.0: https://www.cal.org/?p=13953
- CAELA tests of oral proficiency: https://www.cal.org/caela/tools/program_development/elltoolkit/practool/158.htm
- RWI assessment guidance: https://cdn.oxfordowl.co.uk/2023/08/16/09/01/29/a70c7800-74a9-4219-a240-aea0f66ee90c/rwi_RPhO_Assessment%20guidance.pdf
- Reading Rockets, early reading assessment: https://www.readingrockets.org/article/early-reading-assessment-guiding-tool-instruction
- PMC9567402 (CDI-CAT): https://pmc.ncbi.nlm.nih.gov/articles/PMC9567402
- Frontiers in Psychology 2025 (EuLeApp): https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2025.1522740/full
- FLDOE K-2 CAT FAQ: https://cdn.fldoe.org/file/20102/K2CompAdaptTestFAQ.pdf
- IES CASA: https://ies.ed.gov/use-work/awards/computer-adaptive-storybook-assessment-casa

### Mastery, spacing and retrieval
- Slavin 1987: https://Www.Gwern.net/doc/psychology/1987-slavin.pdf
- Kulik et al. 1990: https://typeset.io/pdf/effectiveness-of-mastery-learning-programs-a-meta-analysis-45bgwh1byb.pdf
- Rouhani 2017, Harvard DASH: https://dash.harvard.edu/bitstream/handle/1/33797239/ROUHANI-QUALIFYINGPAPER-2017.pdf?sequence=1
- Mastery-testing meta-analysis (Sage DOI 10.2190/FG7X-7Q9V-JX8M-RDJP): https://sage.cnpereading.com/doi/10.2190/FG7X-7Q9V-JX8M-RDJP
- Evidence for Learning, Mastery learning: https://www.evidenceforlearning.org.au/the-toolkits/the-teaching-and-learning-toolkit/australasian-research-summaries/mastery-learning
- APS, Dunlosky et al. 2013: https://www.psychologicalscience.org/news/releases/which-study-strategies-make-the-grade.html
- Dunlosky et al. 2013 (UNB copy): https://www.unb.ca/fredericton/cetl/_assets/documents/teaching-tips/instructional-methods/effectivelearningtechniquescogedpsychology.pdf
- Cepeda et al. 2006 (PubMed 16719566): https://pubmed.ncbi.nlm.nih.gov/16719566/
- Cepeda et al. 2009 reprint: https://home.cs.colorado.edu/~mozer/Research/Selected%20Publications/reprints/Cepedaetal2009.pdf
- Kryzanowski & Carnine 1980: https://consensus.app/papers/details/w:a36cb030-16f9-4023-9c02-e98afab0e3e2/?utm_source=claude_desktop
- Wegener et al. 2021: https://consensus.app/papers/details/w:7b2cad94-7947-434c-8cd7-ea61e90e7336/?utm_source=claude_desktop
- Haebig et al. 2019: https://consensus.app/papers/details/w:7ea0532e-0022-4ff4-a052-be247a4c3cdd/?utm_source=claude_desktop
- Leonard et al. 2021: https://consensus.app/papers/details/w:6139a8b1-da7d-404f-9bab-331ae13e6d52/?utm_source=claude_desktop
- Leonard et al. 2022: https://consensus.app/papers/details/w:4e692108-c5f7-4e12-817e-c40d39215435/?utm_source=claude_desktop
- Leonard et al. 2024: https://consensus.app/papers/details/w:8bfa3ceb-5f39-4f44-bf87-420ee80414d5/?utm_source=claude_desktop
- Espinha Cadavid et al. 2025: https://consensus.app/papers/details/w:8c261456-29db-4eaa-a9a7-64990ac94448/?utm_source=claude_desktop

### Gamification
- Sailer & Homner 2019: https://consensus.app/papers/details/w:10b59e28-10fd-47e6-94d6-f2ab1292b61a/?utm_source=claude_desktop
- Huang et al. 2020: https://consensus.app/papers/details/w:70b84e7d-7d14-41bf-ad88-7e7d790deba4/?utm_source=claude_desktop
- Li et al. 2024: https://consensus.app/papers/details/w:5bf74d58-665c-4349-80bd-1a85bcc04dba/?utm_source=claude_desktop
- Almeida et al. 2022: https://consensus.app/papers/details/w:d1d34831-e508-40d5-b6bc-db0549abcf1b/?utm_source=claude_desktop
- Toda et al. 2018: https://consensus.app/papers/details/w:0f158639-fb1f-4116-87f7-87b7d3590357/?utm_source=claude_desktop
- Ratinho et al. 2026: https://consensus.app/papers/details/w:6b1e824a-4d15-4921-952b-55c61288e15b/?utm_source=claude_desktop
- Coelho et al. 2025: https://consensus.app/papers/details/w:92c1600b-336a-4b00-a4bd-bd7b1cc7f361/?utm_source=claude_desktop
- Zhang & Hasim 2023: https://consensus.app/papers/details/w:16745274-1e0d-4d89-aabd-e6abe0040866/?utm_source=claude_desktop

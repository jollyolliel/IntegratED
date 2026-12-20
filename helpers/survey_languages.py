"""The languages the learner and volunteer surveys offer, and the translation key of each name.

The stored value is the English name: matching compares those strings exactly
(`helpers/matching.py`), and saved surveys already hold them, so a name here is never changed. The
label shown is the translation, in the user's UI language. Both surveys read this one list, so a
learner and a volunteer can always tick the same language.
"""

#: Stored value -> translation key of its name. Order is the order on the form.
SURVEY_LANGUAGES: dict[str, str] = {
    "English": "learner.survey.language_english",
    "Arabic": "learner.survey.language_arabic",
    "Farsi": "learner.survey.language_farsi",
    "Dari": "learner.survey.language_dari",
    "Pashto": "learner.survey.language_pashto",
    "Urdu": "learner.survey.language_urdu",
    "Greek": "learner.survey.language_greek",
    "Spanish": "learner.survey.language_spanish",
    "French": "learner.survey.language_french",
    "German": "learner.survey.language_german",
    "Chinese": "learner.survey.language_chinese",
    "Italian": "learner.survey.language_italian",
}

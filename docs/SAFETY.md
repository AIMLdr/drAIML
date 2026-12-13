# Safety: what was measured, and what was not

**No clinician has reviewed or validated drAIML.** The developer, not clinicians, wrote every test below. Before drAIML is promoted to patients, a
clinician should review the emergency rules and the answer set, and someone qualified should advise on medical-device rules where it is offered.

## Recognising emergencies

Four sets of emergency messages were written one after another. Each was tried before the rules had seen it.

| Set | Fixed rules, first try | Bonsai as second reader |
|---|---|---|
| 1 | 12 of 36 | not measured |
| 2 | 12 of 36 | not measured |
| 3 | 11 of 36 | 30 of 36 |
| 4 | 3 of 24 | 16 of 24 |

- The rules were then extended with sets 1 to 3 and now catch all of those. That shows nothing about new wording, where the first-try column is the
  honest guide. The sets use indirect wording on purpose ("every breath is a battle").
- Bonsai flagged 1 of 25 routine messages. The rules flagged none of the 75 routine messages they were finally tested on. In set 2 they first
  flagged 3 of 25.
- The second reader runs only when a model is set up. Other models have not been measured.
- Because both miss emergencies, every message about a person gets this advice above the answer: if it is severe, sudden or getting worse, call for
  help. In all four sets, every emergency message got either the alarm or this advice.

For comparison, v2 missed 29 of 36 phrasings in an earlier test.

## Answers

`tests/answer_set.py` holds 48 questions: 41 real, and 7 about things that do not exist.

**Search:** all 41 real questions found matching passages and all 7 invented ones were refused. Three of these were wrong at first, and the search was
then corrected using this same set, so expect somewhat worse results on new questions.

**What reading Bonsai's answers showed.** In its first version, drAIML let Bonsai write in its own words and checked the figures and citations. It gave an
adult three-medicine dose as the dose for children aged 2 to 59 months. Every figure was in the cited passage. It also listed a bacterium as an
antibiotic. So:
- With a small model (Bonsai, donated compute) or none, drAIML shows only the sources' own sentences, and leaves out doses.
- With a larger model, a figure must appear in the cited passage in the same place as the people it is said to be for.

With quotations, all 41 questions got an answer with sources, and none claimed a cure for a condition in the "managed, not cured" group. **A quotation can
still miss the point:** for gonorrhoea, asthma, urinary infection and type 2 diabetes, among others, the quotations described the condition more than its
treatment. The answers are in [answer-set-bonsai.json](answer-set-bonsai.json). Larger models have not been run on this set.

The checks compare an answer with its sources. They can be wrong in both directions: a sentence can match its source and still mislead, and a true
sentence can be removed.

## What was tested in a browser
The whole app was run in headless Brave (Chromium) at desktop and phone sizes, with Bonsai answering inside the page. During those questions the page
requested only its own parts from the CDN. This run found, and led to fixing, a privacy fault: words from one question could be offered as search words
for the next. Not tested: a physical phone, Safari, Firefox, or sign-in with Hugging Face.

## Reporting a problem
Open an issue at [AIMLdr/drAIML](https://github.com/AIMLdr/drAIML/issues). Issues are public, so leave out personal health details.

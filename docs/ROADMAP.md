# Roadmap: from drAIML 4.0

This is a plan, not a promise. Nothing here exists until the [changelog](../CHANGELOG.md) says so. The steps are numbered in order and have no dates: a step is finished when its test passes.

## What drAIML is for

1. **Assist in medical consultation.** Help a person arrive with a clear account of what they feel, what the sources say and what to ask. Help a clinician find the evidence quickly, with its date and kind.
2. **Ease the shortage of health workers and hospital space.** Good information can settle an everyday problem at home, send an urgent one in sooner, and save time in a consultation.
   drAIML supports people who give care. It does not replace them, and we have not measured whether it saves anyone's time.
3. **Keep places and people clean.** Sanitation and a sterilised environment are essential parts of public health, in a hospital, a field clinic or a camp. What field operations have learned about them belongs in the corpus.

### The shortage, as of 13 December 2026

| What | Figure | Source |
|---|---|---|
| Health workers missing worldwide by 2030 | 11.1 million, projected | [WHO, 2026](https://www.who.int/news/item/18-09-2026-one-in-four-doctors-nearing-retirement-age-as-who-warns-of-global-health-workforce-gap) |
| Doctors older than 55 | nearly one in four | the same |
| Hospital beds for every 1,000 people | 3.29 worldwide (2021); 5.24 in high-income countries (2022); 1.52 in lower-middle-income countries (2021) | [World Bank](https://data.worldbank.org/indicator/SH.MED.BEDS.ZS) |
| Health facilities with basic sanitation | 40% in 2025 | [WHO and UNICEF, 2026](https://www.who.int/news/item/18-08-2026-who-unicef-report-highlights-gaps-in-health-facility-sanitation) |
| Health facilities with basic cleaning, hygiene and water | 59%, 72% and 85% in 2025 | the same |

## Where 4.0 stands

Version 4.0.0 brings your own saved file (`clientside.context`), several questions and models at once, sanitation in the corpus, a featured medical model with its card, and an audit against [the original drAIML](FOUNDATIONS.md).

**Earlier versions of this page set six conditions for 4.0. It was released without meeting them all.** What is missing moved into the steps below.

| Condition | Today | Step |
|---|---|---|
| A panel catches at least 46 of 60 new emergencies, with at most 2 false alarms in 20 | Not met. Rules caught 9 of the 30 newest; Bonsai caught 46 of 60 but flagged 6 of 20 everyday messages | 3 |
| No invented citation, unsupported dose or unsupported cure is shown | Checked by tests with scripted answers, not yet with a large model | 4 |
| A panel of models beats the best single one | Not measured | 5 |
| A fitting condition is listed for 80% of descriptions | Not met: 37 of 53 | 6 |
| A network capture shows nothing private leaving without consent | Partly: storage is checked, traffic is not | 1 |
| Tested in Chromium, Firefox, Safari and on a real phone | Chromium only, with a simulated phone | 2 |

No clinician has reviewed drAIML.

## Ten steps

**1. Sanitised testing.** Give tests the discipline of a clean room: a fresh, empty browser for each run, invented people only, every request recorded, and everything removed afterwards. [The practice](../tests/README.md#sanitised-testing) joins infection control and good engineering.
*Done when:* every release has a recorded run showing what left the browser, and a scan that finds no real health data in the repository.

**2. Field tests.** Try drAIML where it is needed: an old phone, a slow or broken connection, bright light, gloves, one hand, a shared computer, and Firefox and Safari. [The protocol](../tests/README.md#field-tests) says what to write down.
*Done when:* ten field reports are published, failures included, and each failure has a test.

**3. Emergencies.** Write new messages, have a clinician label them, and measure rules and models on them once. Add other languages and the way children, older people and frightened people write.
*Done when:* at least 46 of 60 new emergencies are caught with at most 2 false alarms in 20, and a clinician has reviewed every rule.

**4. Clinicians review the answers.** At least two clinicians mark the published answers for harm, omissions and tone. Someone qualified advises on medical-device rules.
*Done when:* their marks are published, with what was changed.

**5. Consultation with several models.** 4.0 can ask up to four models the same question side by side. Next, they check each other. Each works from the same passages without seeing the others. Code removes what the sources do not support, the models then question each other, and disagreement stays visible. Agreement is a count, never a probability.
Models that read pictures or listen come after that, each with its own tests: today drAIML takes text only.
*Done when:* it is measured against the best single model. If it is not better, one model stays the default and the result is published.

**6. Understand everyday words.** Link everyday names, more British and American spellings ("sterilise" and "sterilize" already work) and medical terms. Build the symptom index with the corpus.
*Done when:* a fitting condition is listed for 80% of descriptions nobody has tuned on.

**7. Sanitation and field care.** Add open guidance on setting up a sterile field, sterilising instruments without an autoclave, cleaning up blood, medical waste, latrines and camps. Each needs a source whose licence allows it and a reviewer who does the work. [A tool for taking in folders and datasets](INGEST.md) is designed, and has faults to fix first. [Two datasets](INGEST.md#datasets-that-can-answer) can already be searched when a question is not covered.
*Done when:* the corpus covers [the ten sanitation questions](SAFETY.md#sanitation). Today it covers 4.

**8. Work without a connection.** Package the app, the corpus and Bonsai so a clinic can carry them on a memory stick, with smaller packs by subject.
*Done when:* a computer that has never been online answers a question from one folder.

**9. A record that belongs to the person.** Extend `clientside.context` with what a consultation needs: conditions, medicines, allergies, pregnancy. It stays on the person's device, encrypted, with a wallet's public key in place of a name for those who want one. It can be checked against medicine labels on that device. "Nothing found" is never shown as "safe".
*Done when:* a network capture shows that none of it leaves, and a lost key can be recovered with a code.

**10. Useful in a real consultation.** With a clinic's consent and ethical approval, compare consultations with and without drAIML: time, what was missed, what patients understood.
*Done when:* the result is published, whichever way it goes. Only then may drAIML say that it helps with the shortage.

## More tests, at every step
A step starts with its test. [`tests/`](../tests/README.md) is the most useful place to help: new emergency messages, descriptions of symptoms, field reports, and a browser or phone we have not tried. A failure found in the field becomes a test before it is fixed.

## Rules for every step
- Fixed emergency rules run first, before any model.
- A claim is shown only with a passage that passes `verify.py`. Small models only choose quotations.
- Your health data belongs to you. A wallet address or a record never goes to a model or to drAIML, and you see any detail before it is sent.
- `ragesearch.py` stays identical to the RAGE standard.
- Every source is checked for a licence that allows reuse.
- Results are published, failures included.

## Not planned
Prescribing, health data on a blockchain, training models on people's records, and any server of ours that sees questions.

## Done before 4.0
Possible causes (3.1), every way to run a model and a way to measure them (3.2), Admin, the clinician view, a larger corpus, a library of your own, and the map of open medical datasets (3.3). See the [changelog](../CHANGELOG.md).

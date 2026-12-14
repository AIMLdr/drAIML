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
- The second reader runs only when a model is set up. Of other models, only `qwen3:0.6b` has been measured, below.
- Because both miss emergencies, every message about a person gets this advice above the answer: if it is severe, sudden or getting worse, call for
  help. In all four sets, every emergency message got either the alarm or this advice.

**Later rules, 2026-12-13.** Two more sets, each tried before the rules had seen it:

| Set | Fixed rules, first try | Everyday messages flagged |
|---|---|---|
| `tests/sets/alarm.txt` | 34 of 60 | 0 of 40 |
| `tests/sets/alarm_new.txt`, after the rules were widened from the set above | 9 of 30 | 2 of 30 |

The rules now catch all 90, which again says nothing about new wording: widening them did not help with the next set. Of these 90 emergencies, each got the alarm or
the advice, but nearly every everyday message gets the advice too, so it does not single out an emergency.

**A very small model as second reader.** `qwen3:0.6b` on the same messages, without seeing what the rules said:

| Set | Emergencies it caught | Everyday messages it flagged |
|---|---|---|
| `alarm_new.txt` | 22 of 30 | 6 of 30 |
| `alarm.txt`, tuning half | 21 of 30 | 0 of 20 |

It caught 22 emergencies where the rules had caught 9 at first try, so a second reader helps with new wording, but it missed about three in ten and one in five of
the first set's everyday messages raised a false alarm.

For comparison, v2 missed 29 of 36 phrasings in an earlier test.

## First aid
- The steps and warning signs are the NHS website's own words, copied on 13 December 2026. The developer wrote the one or two sentences at the top and the rules that
  choose a card. **No clinician has reviewed either**, and the NHS has not reviewed drAIML.
- The fixed emergency rules always run first. For a message of 14 words or fewer, **the model's emergency check does not run**: the card shows its warning signs instead.
- None of the emergency messages in the two saved sets gets a card in place of emergency guidance. The rules were adjusted while looking at those sets, so new wording
  can do worse.

## Keys, and your library
- API keys go only to the service they belong to. They are gone when the tab closes, unless you turn on **Remember on this device**. Then this browser keeps them encrypted until you remove them. Anyone who can use the browser can use them, so leave it off on a shared computer.
- The library is off until a person turns it on. It sends at most five words that name topics or medicines, never the question. What it keeps can show what somebody asked about.
- With an Anthropic key, a question its safety filter declines may be answered by another Claude model. The answer names it.

## Possible causes

This is not a diagnosis, and the page says so above every list.
- A condition appears only if its MedlinePlus page links it to the person's own words, and it is shown with that page's sentence. Nothing a model writes about a
  condition is shown. What a model suggested without a source is listed separately, with the reason.
- How many models named a condition is shown as a count, never as a likelihood. Models share training data, so agreement is weak evidence.
- **The match is by words, so it lists rare conditions beside common ones and can miss the right one.** Measured on 107 descriptions, with the sources alone. The
  search was tuned on one half and tried once on the other:

  | | Half used for tuning | Held-out half |
  |---|---|---|
  | A fitting condition was listed | 44 of 54 | **37 of 53** |
  | It was among the first three | 41 | 34 |
  | The search before this version | 8 | 18 |

  About three in ten got no fitting condition, among them shingles, kidney stones and cellulitis. Each list has about four conditions, so most of what it lists is not the
  cause. "Fitting" was decided by the developer, not a clinician.
- **Every model on the panel can raise the emergency alarm, so false alarms are common.** Bonsai flagged 6 of 20 everyday descriptions, against 1 of 25 general
  questions above. Adding more examples to its prompt cut that to 2, but it then caught 40 instead of 46 of the 60 emergencies in sets 3 and 4, so the prompt
  was left alone. The page names the model that raised the alarm and lets the person go on.
- **Adding a very small model did not help.** With `qwen3:0.6b`, a fitting condition was listed for 37 of the same 53 held-out descriptions, exactly as with the sources
  alone.
- Run with Bonsai, `qwen3:0.6b` and two scripted stand-ins. No larger model has been tried.

## Answers

A cited sentence that has almost no words in common with its passage is removed. Tried on 874 real sentences cited to the wrong subject, this caught 617 (71%), so about three in ten
would still be shown. Read the source before you rely on a sentence.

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

## Exercises
Which exercises appear is decided by fixed rules, not a model. The rules were written by the developer, not a physiotherapist.
- None are shown when the question holds a warning sign (numbness, weakness, bladder trouble, fever, chest pain), an operation, a pregnancy, a fracture or dislocation, swelling, or an injury that just happened. `tests/test_exercises.py`
  tries ten of these. It is a list of words, so a danger described another way is missed.
- With pain, an injury or a condition, only NHS exercises meant for anyone are shown, and the page says they were not chosen for that problem.
- The Army manual is written for fit soldiers. Its exercises are marked as harder, and are never shown to someone who mentions pain or an injury.
- Of 94 questions about injuries, exercise and sports therapy, the corpus did not cover 5; before this source it was 27. The sources were chosen with this same list, so expect more gaps on new questions.

## Sanitation
Safe water, clean hands and waste now have sources. Setting up a sterile environment mostly does not. Of these ten questions, the corpus covers 4 of ten (marked):
- **How do I make water safe to drink in an emergency?** **How long should I wash my hands?** **What is the difference between cleaning, disinfection and sterilisation?** **How do I clean a wound without sterile water?**
- How do I sterilise instruments without an autoclave? How do I set up a sterile field? How do I disinfect a surface contaminated with blood? How should medical waste be disposed of? How do I dig a safe latrine? How do I prevent cholera in a camp?

For the others drAIML says that the corpus does not cover it well, and offers to search further. "Covered" means that a passage holds the question's words, not that the answer is complete.
The first four were covered before this source was added, but by weaker passages: safe water used to find a study of flavoured drinks. It now finds the EPA's instructions.
The US Army manual is from 2015 and written for soldiers. It and the EPA give different boiling times, so drAIML uses only the EPA's. No infection-control specialist has reviewed this.

## Several questions and models at once
Each window runs its own emergency check and has its own sources. When several models answer the same question, they read the same passages, so agreement between them is weak evidence. They do not check each other here: that happens only in Possible causes.

## Datasets on Hugging Face
drAIML lists datasets and shows their rows, but answers from none of them. Nobody has checked their content. The licence is what the author states, and the text inside may belong to someone else.

## What was tested in a browser
The whole app was run in headless Brave (Chromium) at desktop and phone sizes, with Bonsai answering inside the page. During those questions the page
requested only its own parts from the CDN. This run found, and led to fixing, a privacy fault: words from one question could be offered as search words
for the next. Not tested: a physical phone, Safari, Firefox, or sign-in with Hugging Face.

## Reporting a problem
Open an issue at [AIMLdr/drAIML](https://github.com/AIMLdr/drAIML/issues). Issues are public, so leave out personal health details.

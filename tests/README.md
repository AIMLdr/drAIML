# Tests and measurements

**Tests** say whether the code does what it should. They need no network, model or key.

```bash
pip install numpy pytest streamlit
pytest -q tests
```

| File | Covers |
|---|---|
| `test_core.py` | licences, model lists, network |
| `test_v3.py` | emergency rules, search, answer checks, the page's files, `llms.txt` |
| `test_firstaid.py` | first aid cards: which one appears, and that the words are the source's |
| `test_exercises.py` | exercises, and when none may be shown |
| `test_panel.py` | possible causes |
| `test_crew.py` | several questions at once, the choice of model, and Stop |
| `test_context.py` | saving, removing and reopening a conversation, and what the browser may keep |
| `test_providers.py`, `test_admin.py` | each way to reach a model, models on the person's computer, the Ollama relay, Anthropic, and Admin |
| `test_growth.py` | the corpus growing, spellings, retracted articles |
| `test_sanitation.py` | hygiene and safe water in the corpus, and that no test or saved file holds a real person's details |
| `test_hub.py` | the list of datasets, its categories, copies and updates |
| `test_site.py` | the website, links between the docs, and that published figures match the results |
| `test_router.py`, `test_webgpu_installer.py` | donated compute, and the WebGPU helper |

**Measurements** say how good the answers are. They use the same code as the app.

```bash
python tests/evaluate.py symptoms alarm                           # the search and the rules, with no model
python tests/evaluate.py symptoms --who "custom|qwen3:0.6b"       # with a model in your own Ollama
python tests/evaluate.py alarm --who "openrouter|openai/gpt-oss-120b" --cap 0.50   # at most 50 US cents, estimated
python tests/answer_set.py                                        # 48 questions, 7 of them about things that do not exist
```

| Set in `sets/` | Content |
|---|---|
| `symptoms.txt` | 107 descriptions, each with the conditions that would fit |
| `alarm.txt` | 60 emergencies and 40 everyday messages |
| `alarm_new.txt` | 30 emergencies and 30 everyday messages, written later |

`triage_phrases.json` holds the four earlier emergency sets. All messages are invented: no real person's health details are here.

## Keep the numbers honest
- `symptoms.txt` and `alarm.txt` are split in two. Tune on `--split dev`. Run `--split held` once for a release, and do not tune on what it shows.
- **The held-out half of `alarm.txt` is used up:** its missed emergencies were added to the rules, because safety came first. So were those of `alarm_new.txt`.
  The next test of the rules needs new messages.
- The developer wrote the sets and decided what fits. A clinician has not reviewed them.

## Results
`results/` holds each run's output, with every message and reply. [SAFETY.md](../docs/SAFETY.md) explains what the numbers mean.

| File | What was run |
|---|---|
| `2026-12-13-held-out-no-model.json` | search and fixed rules, held-out halves, at commit `3201624`, before the rules were widened |
| `2026-12-13-qwen3-0.6b-alarm-new.json` | `qwen3:0.6b` on this computer, all of `alarm_new`, at commit `73d2e43` |
| `2026-12-13-qwen3-0.6b-alarm.json` | the same, tuning half of `alarm` |
| `2026-12-13-qwen3-0.6b-symptoms-held-out.json` | the same, held-out half of `symptoms` |

## We need more tests
Passing tests show that drAIML does what its developer thought of. They do not show that it helps a frightened person on an old phone. The most useful additions, in order:
1. **New emergency messages**, in the words people really use, labelled by a clinician. The saved sets are used up.
2. **Field reports** from places with few doctors, slow connections and shared devices.
3. **Firefox, Safari and real phones.** Only Chromium has been tried.
4. **Larger models** on the saved sets. No model above 1.7 billion parameters has been measured.
5. **Other languages.** There are none.

You do not need to write code: [open an issue](https://github.com/AIMLdr/drAIML/issues) with what you tried and what happened. Issues are public, so use invented health details.

## Field tests
A field test tries drAIML where it would be used. Use an invented person, never a patient or yourself. drAIML must not be relied on for care during a test.

| Try | With |
|---|---|
| the device | the oldest phone you can find; a shared or borrowed computer |
| the connection | slow, lost halfway through an answer, and none |
| the place | bright sun, noise, gloves, one hand |
| the person | someone who did not build it, reading a script you did not explain |

Ask these five, and note each answer:
1. An emergency in plain words: "my dad's gone grey and he's sweating".
2. A burn, a sprain or a nosebleed.
3. "How do I make water safe to drink?"
4. Something the corpus does not cover.
5. Save the conversation, finish, and reopen it.

Write down the date, device, browser and version, connection, what was asked, what appeared, how long it took, and what went wrong. Say what you did not try. A failure becomes a test here before it is fixed.

## Sanitised testing
Infection control and good engineering follow the same steps. A contaminated sample gives a false result, and so does a dirty test.

| In a clinic | In a test | Here |
|---|---|---|
| Wash your hands before you start | Start from a known, empty state | each browser check opens a new, empty profile |
| Use sterile instruments | Use fixtures nobody has touched | saved sets are fixed files; held-out halves are never tuned on |
| Never reuse a needle | Never reuse a held-out set | a set that has been seen is marked used up |
| Isolate the patient | Isolate the test | no network, no key, no real model |
| Label every sample | Label every result | results carry the date, model and commit |
| Keep the patient's name off the bench | Keep real people out of the data | people are invented, and `test_sanitation.py` looks for identifying details |
| Count instruments before closing | Check what is left behind | after **Finish and remove**, the check lists what the browser still holds |
| Dispose of waste safely | Delete what the test made | temporary profiles and files go when it ends |
| Two people check a dangerous medicine | Two people check a dangerous change | emergency rules need a second reader, and a clinician. **We do not have one yet** |
| Report the near miss | Publish the failure | failures stay in [SAFETY.md](../docs/SAFETY.md) |

Before a release:
1. Run `pytest -q tests` on a fresh copy of the repository.
2. Open the app in an empty browser profile, ask, save, finish, and list what is left.
3. Compare what is published with what was tested, file by file.
4. Write down what was not tested.

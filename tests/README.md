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
| `test_panel.py` | possible causes |
| `test_providers.py` | each way to reach a model, models on the person's computer, and the Ollama relay |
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

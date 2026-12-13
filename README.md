---
title: drAIML
emoji: ⚕️
colorFrom: green
colorTo: blue
sdk: static
app_file: index.html
pinned: true
license: mit
short_description: Open medicine from an open corpus, with sources
custom_headers:
  cross-origin-embedder-policy: credentialless
  cross-origin-opener-policy: same-origin
  cross-origin-resource-policy: cross-origin
hf_oauth: true
hf_oauth_scopes:
  - inference-api
tags:
  - medical
  - healthcare
  - streamlit
  - stlite
  - rag
  - browseml
  - webassembly
models:
  - prism-ml/Bonsai-1.7B-gguf
---

# drAIML 3: open medicine from an open corpus

Ask a health question. drAIML searches openly licensed medical sources, answers from what it finds, and shows every source. When it finds nothing,
it says so and offers to look further. It runs in your browser, with no drAIML server behind it.

**[Open drAIML](https://huggingface.co/spaces/PYTHAI/drAIML)** or read **[how to use it](docs/USAGE.md)**.

**drAIML is information, not a diagnosis. No clinician has validated it. In an emergency call your local emergency number.**

![An answer in drAIML: each source named above its own highlighted sentences](docs/screenshots/answer.png)

| First page | On a phone | Emergency |
|---|---|---|
| ![The question box with three example questions](docs/screenshots/home.png) | ![An answer on a phone](docs/screenshots/answer-phone.png) | ![Emergency guidance in place of an answer](docs/screenshots/emergency-phone.png) |

## What it does
1. **Emergency check.** Fixed rules read your words first. If you write about a person, the model also says whether it could be an emergency.
   Either one stops the answer and shows emergency guidance. [This check misses some emergencies](docs/SAFETY.md).
2. **RAGE search.** The Retrieval Augmented Generative Engine searches MedlinePlus, FDA drug labels and open-access research by several methods and
   fuses them by rank.
3. **Gaps.** If the corpus does not cover the question, drAIML offers to search Europe PMC and openFDA, sending only words you approve. Reported gaps
   feed the next corpus build.
4. **Answer and check.** Small models, such as Bonsai, only choose sentences: you read the sources' own words, highlighted under the name of each source.
   Larger models write, and code then removes invented citations, figures the source does not contain, unsupported cures, and unsupported advice to
   change a medicine. You see what was removed.

**"Cure"** appears only when a cited source describes one.

## What is in it
- **Corpus:** 18,357 passages from 6,614 documents: MedlinePlus, FDA drug labels and openly licensed research, covering 1,917 medicines.
- **Models and datasets:** a checked shortlist of 70 models and 61 datasets, and a directory of 9,990 open medical models and 11,446 open medical
  datasets on Hugging Face, read on 2026-12-13. About 19,000 more state no licence and are left out.

**Open medicine** shows which medicines have approved US generics, and which US patents are listed.

## Use it
- **Online:** [huggingface.co/spaces/PYTHAI/drAIML](https://huggingface.co/spaces/PYTHAI/drAIML). Nothing to install.
- **On your computer:** it needs Python 3 and no packages.
  ```bash
  git clone https://github.com/AIMLdr/drAIML
  cd drAIML
  python3 serve.py    # then open http://127.0.0.1:8501
  ```

1. Type a question, or press an example.
2. Accept the agreement to let Bonsai run in your browser (248 MB, downloaded once), or press **Not now** to read the sources' own words without it.
3. Read the highlighted sentences. The full passages are under **Sources**.

[docs/USAGE.md](docs/USAGE.md) covers the other models and where each one sends your question, the RAGEbar, and how to rebuild the corpus.
[docs/SAFETY.md](docs/SAFETY.md) says what was measured and what was not.

## Where things are
| | |
|---|---|
| `app/draiml/` | triage, RAGE search, ingest, verification, engines |
| `app/views/` | the pages |
| `corpus/` | the corpus, built by `scripts/corpus.py` |
| `directory/` | every open medical model and dataset found on Hugging Face |
| `rage/` | the RAGEbar and the in-page search |
| `browseml/` | the engine that runs Bonsai in the browser |
| `router/`, `webgpu/` | donated compute, and the WebGPU helper |
| `index.html`, `ui.css`, `fonts/` | the page around the app, and its look |
| `drAIMLfoundations.zip` | the original drAIML, archived unchanged from commit `ce5af60` |

Code: [MIT](LICENSE). Other people's work and the corpus's sources: [THIRD_PARTY.md](THIRD_PARTY.md). Changes: [CHANGELOG.md](CHANGELOG.md).

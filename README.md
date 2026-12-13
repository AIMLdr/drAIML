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

# drAIML: open medicine from an open corpus

Ask a health question and read what openly licensed medicine says about it, in the sources' own words, with every source named. When drAIML finds
nothing, it says so. It runs in your browser, and with its default model your question stays on your device.

### [Open drAIML](https://huggingface.co/spaces/PYTHAI/drAIML)

[How to use it](docs/USAGE.md) · [Safety results](docs/SAFETY.md) · [Models and datasets](docs/MODELS_AND_DATASETS.md) · [Changes](CHANGELOG.md)

> **Information, not a diagnosis.** No clinician has reviewed drAIML, and its emergency check misses cases. In an emergency, call your local emergency
> number.

![An answer in drAIML: each source named above its own highlighted sentences](docs/screenshots/answer.png)

## Use it
- **Online:** [huggingface.co/spaces/PYTHAI/drAIML](https://huggingface.co/spaces/PYTHAI/drAIML). Nothing to install.
- **On your computer:** it needs Python 3 and no packages.
  ```bash
  git clone https://github.com/AIMLdr/drAIML
  cd drAIML
  python3 serve.py    # then open http://127.0.0.1:8501
  ```

1. Type a question, or press an example.
2. Accept the agreement to let Bonsai run in your browser (248 MB, downloaded once), or press **Not now** to read the search's own quotations.
3. Read the highlighted sentences. The full passages are under **Sources**.

**Possible causes** lets several models look at what you feel, each on its own, and then question each other. You see only conditions that a source links
to your words, in that source's words. It is a list to raise with a clinician, not a diagnosis.

![Possible causes: each condition with the models that named it and the source's own sentence](docs/screenshots/causes.png)

[docs/USAGE.md](docs/USAGE.md) covers the other models, where each one sends your question, and how to rebuild the corpus.

| First page | On a phone | Emergency |
|---|---|---|
| ![The question box with three example questions](docs/screenshots/home.png) | ![An answer on a phone](docs/screenshots/answer-phone.png) | ![Emergency guidance in place of an answer](docs/screenshots/emergency-phone.png) |

## How an answer is made
1. **Emergency check.** Fixed rules read your words. If you write about a person, the model also says whether it could be an emergency. Either one
   stops the answer and shows emergency guidance.
2. **Search.** RAGE, the Retrieval Augmented Generative Engine, searches the corpus by several methods and fuses them by rank.
3. **Gap.** If the corpus does not cover the question, drAIML offers to search Europe PMC and openFDA, sending only words you approve. Gaps that people
   report are searched for in the next corpus build.
4. **Answer.** Small models such as Bonsai only choose sentences, and you read the source's own words. Larger models write, and code removes invented
   citations, figures the source does not contain, unsupported cures, and unsupported advice to change a medicine. You see what was removed.

**"Cure"** appears only when a cited source describes one. **Open medicine**, a separate page, shows which medicines have approved US generics and which
US patents are listed.

## What building it taught us
- **A correct citation does not make an answer safe.** Bonsai gave an adult three-medicine dose as the dose for children aged 2 to 59 months, and every
  figure was in the passage it cited. That is why small models now only quote, and doses are left out.
- **Emergency rules look better than they are.** On messages they had never seen, fixed rules caught 38 of 132. Once extended with the first three sets,
  they caught all of those, which proves nothing about the next message. Only first tries count.
- **A small model helps as a second reader.** Asked only whether a message could be an emergency, Bonsai caught 46 of 60. It still missed 14, so every
  message about a person also gets advice on when to call for help.
- **One character can hide an emergency.** Version 2 missed "I can’t breathe" when it was typed with a phone's curly apostrophe.
- **Public is not the same as open.** The crawl set aside 13,265 medical models and 5,898 datasets that state no licence, and 2,226 models built on a
  base model that is not open.
- **Tests did not replace a real browser.** The first browser run found words from one question offered as search words for the next. That is fixed.

Methods, numbers and limits: [docs/SAFETY.md](docs/SAFETY.md).

## Where answers come from
18,357 passages from 6,614 documents, built on 2026-12-13.

| Source | Passages | What it gives | Licence |
|---|---|---|---|
| [MedlinePlus](https://medlineplus.gov), US National Library of Medicine | 2,023 | conditions in plain language | US public domain |
| [openFDA drug labels](https://open.fda.gov/apis/drug/label/) | 9,574 | uses, warnings, interactions | CC0 |
| [Europe PMC](https://europepmc.org) open-access abstracts | 6,760 | reviews, trials, guidelines | CC BY, CC BY-SA or CC0, checked for each article |
| [FDA Orange Book](https://www.fda.gov/drugs/drug-approvals-and-databases/approved-drug-products-therapeutic-equivalence-evaluations-orange-book) | (lookup) | generics and listed patents | US government work |

Two limits to know: the corpus is in English, and half of it is US drug labels, so it leans towards medicines and US practice. The files are in
[`corpus/`](corpus), and each passage carries its own source, licence and link.

## Open medical datasets
drAIML lists these for people who build medical AI. **It does not answer from them.**

| For | Datasets |
|---|---|
| Testing safety | [openai/healthbench](https://huggingface.co/datasets/openai/healthbench), [super-dainiu/MedicalAgentsBench](https://huggingface.co/datasets/super-dainiu/MedicalAgentsBench) |
| Testing search | [R2MED/PMC-Clinical](https://huggingface.co/datasets/R2MED/PMC-Clinical), [rag-datasets/rag-mini-bioasq](https://huggingface.co/datasets/rag-datasets/rag-mini-bioasq) |
| Questions from research | [qiaojin/PubMedQA](https://huggingface.co/datasets/qiaojin/PubMedQA), [serhanayberkkilic/physiotherapy-evidence-qa](https://huggingface.co/datasets/serhanayberkkilic/physiotherapy-evidence-qa) |
| Trials and medicines | [TrialPanorama/TrialPanorama-database](https://huggingface.co/datasets/TrialPanorama/TrialPanorama-database), [everycure/drug-list](https://huggingface.co/datasets/everycure/drug-list) |
| Rare diseases | [chenxz/RareBench](https://huggingface.co/datasets/chenxz/RareBench) |
| Medical text | [HiTZ/Multilingual-Medical-Corpus](https://huggingface.co/datasets/HiTZ/Multilingual-Medical-Corpus), [ncbi/Open-Patients](https://huggingface.co/datasets/ncbi/Open-Patients) |

- **[The shortlist](docs/MODELS_AND_DATASETS.md):** 61 datasets and 70 models, each with its link and licence.
- **The directory:** 11,446 datasets and 9,990 models, searchable in the app under **Models and datasets**.
- **[PYTHAI/drAIML-evidence](https://huggingface.co/datasets/PYTHAI/drAIML-evidence):** version 2's evidence, kept for reference. Version 3 does not use it.

## PYTHAI and the projects behind drAIML
drAIML is made by [PYTHAI](https://pythai.net) and [Professor Codephreak](https://github.com/Professor-Codephreak).

| Project | Its part in drAIML |
|---|---|
| [RAGE](https://rage.pythai.net) and [RAGEbar](https://github.com/GATERAGE/ragebar) | the search, and the search bar on every page |
| [browseML](https://github.com/browseML/browseML) and [bankML](https://github.com/cryptoAGI/bankml) | run Bonsai inside the browser |
| [Bonsai-1.7B](https://huggingface.co/prism-ml/Bonsai-1.7B-gguf) by Prism ML | the default model |
| [DeltaVerse](https://deltaverse.pythai.net) | hosts drAIML.dmind, where people donate computing power |
| [SHAMBA LUV](https://luv.pythai.net) | the token donors earn |

Also from PYTHAI: [mindX](https://mindx.pythai.net), [AgenticPlace](https://agenticplace.pythai.net), and more on
[Hugging Face](https://huggingface.co/PYTHAI).

## What comes next
[The roadmap to version 4](docs/ROADMAP.md): several models consulting on every question, every way to run them, a private record named by a public key, and a
larger corpus.

## Help improve it
- **Clinicians:** review the [emergency rules](app/draiml/redflags.json) and the [answers](docs/answer-set-bonsai.json). This is what drAIML needs most.
- **Anyone:** [report a wrong answer or a gap](https://github.com/AIMLdr/drAIML/issues). Issues are public, so leave out personal health details.
- **Developers:** see [Maintain it](docs/USAGE.md#maintain-it).

| Folder | What is in it |
|---|---|
| `app/` | the pages, emergency check, search, answer checks |
| `corpus/`, `directory/` | the corpus, and the list of open medical models and datasets |
| `index.html`, `ui.css`, `fonts/`, `rage/` | the page around the app, its look, and the RAGEbar |
| `browseml/`, `router/`, `webgpu/` | Bonsai's engine, donated compute, and the WebGPU helper |
| `scripts/`, `tests/` | builders and tests |
| [`drAIMLfoundations.zip`](drAIMLfoundations.zip) | the original drAIML, archived unchanged from commit `ce5af60` |

Code: [MIT](LICENSE). Other people's work: [THIRD_PARTY.md](THIRD_PARTY.md).

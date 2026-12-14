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

drAIML helps with medical consultation: for people where care is far away or full, and for the clinicians who look after them.

Ask a health question and read what openly licensed medicine says about it, in the sources' own words, with every source named. When drAIML finds
nothing, it says so. With its default model, your question stays in your browser.

### [Open drAIML](https://huggingface.co/spaces/PYTHAI/drAIML)

Website: [draiml.pythai.net](https://draiml.pythai.net)

> **Information, not a diagnosis.** No clinician has reviewed drAIML, and its emergency check misses cases. In an emergency, call your local emergency
> number.

**Your health data belongs to you.** Handle your personal health data responsibly. drAIML does not want to know your name. [How it is handled](docs/PRIVACY.md)

![An answer in drAIML: each source named above its own highlighted sentences](docs/screenshots/answer.png)

## Start
1. [Open it](https://huggingface.co/spaces/PYTHAI/drAIML). There is nothing to install and no account to make.
2. Type a question, such as "What cures scabies?"
3. drAIML offers to download Bonsai, a small model that runs in your browser (248 MB, once). Accept, or press **Not now** to read what the search found.
4. Read the highlighted sentences. The full passages are under **Sources**.

To run it on your own computer, see [Installation](docs/INSTALLATION.md).

## What it can do
- **Answer a question** from 27,528 passages of open medicine.
- **Say what to do now** for 46 everyday problems, such as a sprain, a burn or a nosebleed, and when to get help.
- **Show exercises step by step**, for physiotherapy, sport and everyday fitness, beside what the studies say about an injury.
- **List possible causes** of what you feel, to raise with a clinician. Several models can look at it, each on its own, and then question each other.
- **Look up a medicine**: its label, its approved US generics and its listed US patents.
- **Warn you** when your words sound like an emergency.
- **Answer several questions at once.** Ask from any answer's window, and choose which model replies, or ask up to four models the same question.
- **Let you keep it, and clear it.** Save a consultation to your own device as `clientside.context`, remove it from the browser, and reopen it later.

| Possible causes | On a phone | Emergency |
|---|---|---|
| ![Possible causes, each with the source's own sentence](docs/screenshots/causes.png) | ![An answer on a phone](docs/screenshots/answer-phone.png) | ![Emergency guidance in place of an answer](docs/screenshots/emergency-phone.png) |

## Read more

| If you want to | Read |
|---|---|
| use drAIML, or choose another model | [Usage](docs/USAGE.md) |
| run it on your computer | [Installation](docs/INSTALLATION.md) |
| use larger or medical models | [Featured medical model](docs/FEATUREDMEDICALMODEL.md), [Ollama](docs/OLLAMA.md), [Hugging Face](docs/HUGGINGFACE.md) |
| know what happens to what you type | [Your health data](docs/PRIVACY.md) |
| know how far to trust it | [Safety results](docs/SAFETY.md) |
| know how it works, or change it | [Technical](docs/TECHNICAL.md) |
| use it from a program or an AI agent | [llms.txt](llms.txt) |
| see what is planned, or what changed | [Roadmap](docs/ROADMAP.md), [Changes](CHANGELOG.md) |
| compare it with the first drAIML | [Foundations](docs/FOUNDATIONS.md) |
| see the organization's other work | [Organization](docs/ORGANIZATION.md) |

## Where answers come from

| Source | Passages | What it gives | Licence |
|---|---|---|---|
| [MedlinePlus](https://medlineplus.gov), US National Library of Medicine | 2,023 | conditions in plain language | US public domain |
| [NHS website](https://www.nhs.uk) | 7,014 | health topics, first aid, exercises, and when to get help | Open Government Licence v3.0 |
| [openFDA drug labels](https://open.fda.gov/apis/drug/label/) | 9,574 | uses, warnings, interactions | CC0 |
| [Europe PMC](https://europepmc.org) open-access abstracts | 8,696 | reviews, trials, guidelines | CC BY, CC BY-SA or CC0, checked for each article |
| [US Army fitness manual](https://armypubs.army.mil/epubs/DR_pubs/DR_a/ARN45013-ATP_7-22.02-001-WEB-4.pdf), ATP 7-22.02 | 203 | strength, stretching and running drills, for fit adults | US public domain |
| [US EPA](https://www.epa.gov/ground-water-and-drinking-water/emergency-disinfection-drinking-water) | 5 | making water safe in an emergency | US public domain |
| [US Army hygiene manual](https://armypubs.army.mil/epubs/DR_pubs/DR_a/pdf/web/tc4_02x3.pdf), TC 4-02.3 | 13 | hand washing, waste, pests and clean living spaces in the field | US public domain |
| [FDA Orange Book](https://www.fda.gov/drugs/drug-approvals-and-databases/approved-drug-products-therapeutic-equivalence-evaluations-orange-book) | (lookup) | generics and listed patents | US government work |

The corpus is in English, and a third of it is US drug labels, so it leans towards medicines and US practice.

## What building it taught us
- **A correct citation does not make an answer safe.** Bonsai gave an adult three-medicine dose as the dose for children aged 2 to 59 months, and every
  figure was in the passage it cited. Small models now only quote, and doses are left out.
- **Emergency rules look better than they are.** On messages they had never seen, fixed rules caught 81 of 222. Adding the missed ones to the rules did not
  help with the next set.
- **A small model helps as a second reader, but is not enough.** Asked only whether a message could be an emergency, Bonsai caught 46 of 60.
- **Public is not the same as open.** We set aside 13,279 public medical models and 5,904 datasets that state no licence.

## Open medical datasets
drAIML lists these for people who build medical AI. **It answers only from [two it has checked](docs/INGEST.md#datasets-that-can-answer)**, when its own corpus does not cover a question.

| For | Datasets |
|---|---|
| Testing safety | [openai/healthbench](https://huggingface.co/datasets/openai/healthbench), [super-dainiu/MedicalAgentsBench](https://huggingface.co/datasets/super-dainiu/MedicalAgentsBench) |
| Testing search | [R2MED/PMC-Clinical](https://huggingface.co/datasets/R2MED/PMC-Clinical), [rag-datasets/rag-mini-bioasq](https://huggingface.co/datasets/rag-datasets/rag-mini-bioasq) |
| Questions from research | [qiaojin/PubMedQA](https://huggingface.co/datasets/qiaojin/PubMedQA), [serhanayberkkilic/physiotherapy-evidence-qa](https://huggingface.co/datasets/serhanayberkkilic/physiotherapy-evidence-qa) |
| Trials and medicines | [TrialPanorama/TrialPanorama-database](https://huggingface.co/datasets/TrialPanorama/TrialPanorama-database), [everycure/drug-list](https://huggingface.co/datasets/everycure/drug-list) |
| Rare diseases | [chenxz/RareBench](https://huggingface.co/datasets/chenxz/RareBench) |
| Medical text | [HiTZ/Multilingual-Medical-Corpus](https://huggingface.co/datasets/HiTZ/Multilingual-Medical-Corpus), [ncbi/Open-Patients](https://huggingface.co/datasets/ncbi/Open-Patients) |

- **[The shortlist](docs/MODELS_AND_DATASETS.md):** 61 datasets and 70 models, each with its link and licence.
- **The directory:** 11,478 datasets and 10,001 models on 14 December 2026, searchable in the app under **Models and datasets**. The app asks Hugging Face for datasets added or changed since, and searches inside most of them. [The map](directory/README.md) sorts the datasets by subject.
- **[PYTHAI/drAIML-evidence](https://huggingface.co/datasets/PYTHAI/drAIML-evidence):** version 2's evidence, kept for reference. Later versions do not use it.

## PYTHAI and the projects behind drAIML
drAIML is made by [PYTHAI](https://pythai.net) and [Professor Codephreak](https://github.com/Professor-Codephreak).

| Project | Its part in drAIML |
|---|---|
| [RAGE](https://rage.pythai.net) and [RAGEbar](https://github.com/GATERAGE/ragebar) | the search, and the search bar on every page |
| [browseML](https://github.com/browseML/browseML) and [bankML](https://github.com/cryptoAGI/bankml) | run Bonsai inside the browser |
| [Bonsai-1.7B](https://huggingface.co/prism-ml/Bonsai-1.7B-gguf) by Prism ML | the default model |
| [DeltaVerse](https://deltaverse.pythai.net) | hosts drAIML.dmind, where people donate computing power |
| [SHAMBA LUV](https://luv.pythai.net) | the token donors earn |

All of it, on GitHub and Hugging Face: [the organization](docs/ORGANIZATION.md). Also from PYTHAI: [mindX](https://mindx.pythai.net), [AgenticPlace](https://agenticplace.pythai.net), and more on
[Hugging Face](https://huggingface.co/PYTHAI).

## Help improve it
- **Clinicians:** review the [emergency rules](app/draiml/redflags.json) and the [answers](docs/answer-set-bonsai.json). This is what drAIML needs most.
- **Anyone:** [report a wrong answer or a gap](https://github.com/AIMLdr/drAIML/issues). Issues are public, so leave out personal health details.
- **Anyone with a phone:** do a [field test](tests/README.md#field-tests). An old phone or a bad connection is just right.
- **Developers:** start with [Technical](docs/TECHNICAL.md) and [the tests](tests/README.md).

The original drAIML is kept unchanged in [`drAIMLfoundations.zip`](drAIMLfoundations.zip). Code: [MIT](LICENSE). Other people's work:
[THIRD_PARTY.md](THIRD_PARTY.md).

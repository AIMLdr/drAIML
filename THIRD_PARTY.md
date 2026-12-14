# Third-party work in drAIML

| What | Where | Licence |
|---|---|---|
| RAGE search (`ragesearch.py`), unchanged | `app/draiml/ragesearch.py` | Apache-2.0, [GATERAGE/ragebar](https://github.com/GATERAGE/ragebar) |
| RAGEbar 1.1.0, modified (changes are listed at the top of the file) | `rage/ragebar.js`, `rage/ragebar.css` | Apache-2.0, `rage/LICENSE-APACHE` |
| browseML / bankML engine | `browseml/` | MIT or Apache-2.0 |
| Bonsai-1.7B, downloaded by the visitor | [prism-ml](https://huggingface.co/prism-ml/Bonsai-1.7B-gguf) | Apache-2.0, see `browseml/BONSAI-NOTICE.txt` |
| Atkinson Hyperlegible Next typeface | `fonts/` | SIL Open Font License 1.1, `fonts/OFL.txt` |
| Question field, adapted from [ultimate-input-field](https://github.com/Professor-Codephreak/ultimate-input-field) | `field.js` | MIT, Professor Codephreak |
| stlite, loaded from a CDN | `index.html` | Apache-2.0 |

## The corpus

Each passage carries its own source, licence and link.

| Source | Terms |
|---|---|
| [MedlinePlus](https://medlineplus.gov) health topic summaries, US National Library of Medicine | US public domain. Attribution is requested. NLM does not endorse drAIML. No licensed encyclopaedia text or images are included. |
| [NHS website](https://www.nhs.uk), health topics, first aid and self-care pages | [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Information from the NHS website is licensed under the Open Government Licence v3.0. Copied as at 13 December 2026; each card links to its page. No pictures or logos are included. The NHS does not endorse drAIML. |
| [openFDA](https://open.fda.gov/license) drug labels | CC0. FDA does not endorse drAIML. Do not rely on openFDA to make decisions about medical care. |
| [FDA Orange Book](https://www.fda.gov/drugs/drug-approvals-and-databases/approved-drug-products-therapeutic-equivalence-evaluations-orange-book) | US government work |
| [Europe PMC](https://europepmc.org) abstracts of open-access articles | CC BY, CC BY-SA or CC0, checked for each article. Authors keep their copyright; each passage names its article. |
| [US EPA](https://www.epa.gov/ground-water-and-drinking-water/emergency-disinfection-drinking-water), emergency disinfection of drinking water | US government work. EPA does not endorse drAIML. |
| US Army [ATP 7-22.02](https://armypubs.army.mil/epubs/DR_pubs/DR_a/ARN45013-ATP_7-22.02-001-WEB-4.pdf) and [TC 4-02.3](https://armypubs.army.mil/epubs/DR_pubs/DR_a/pdf/web/tc4_02x3.pdf) | US government works, approved for public release. The Army does not endorse drAIML. |

The WHO Model List of Essential Medicines is CC BY-NC-SA, so drAIML links to it and copies nothing.

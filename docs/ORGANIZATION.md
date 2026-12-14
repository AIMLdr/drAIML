# The drAIML organization

Everything public, on [GitHub](https://github.com/AIMLdr) and [Hugging Face](https://huggingface.co/PYTHAI). Read on 13 December 2026.

## drAIML

| What | Where |
|---|---|
| Use it | [the app](https://huggingface.co/spaces/PYTHAI/drAIML), [the website](https://draiml.pythai.net) |
| Source code | [AIMLdr/drAIML](https://github.com/AIMLdr/drAIML) |
| Corpus | [its files](../corpus/), searched by the app |
| Map of open medical datasets | [directory](../directory/README.md) |
| Version 2's evidence, kept for reference | [PYTHAI/drAIML-evidence](https://huggingface.co/datasets/PYTHAI/drAIML-evidence) |

## AIMLdr on GitHub
Tools for keeping the computers that run open models healthy.

| Repository | What it does | Licence |
|---|---|---|
| [system.agent](https://github.com/AIMLdr/system.agent) | watches a computer, says what is wrong, and repairs what you allow | see its LICENSE |
| [diagnostic](https://github.com/AIMLdr/diagnostic) | diagnostic tools | MIT |
| [UBN2cameraMD](https://github.com/AIMLdr/UBN2cameraMD) | tests for cameras and video drivers on Ubuntu and Debian | see its LICENSE |
| [llamalert](https://github.com/AIMLdr/llamalert) | emails you when a model uses too much memory | see its LICENSE |
| [doubletap](https://github.com/AIMLdr/doubletap) | finds and stops a stuck Ollama | see its LICENSE |
| [portkiller](https://github.com/AIMLdr/portkiller) | frees ports left open by development servers | MIT |
| [ollamaCPUoptimizer](https://github.com/AIMLdr/ollamaCPUoptimizer) | settings for Ollama without a graphics card | none stated |
| [.github](https://github.com/AIMLdr/.github) | the organization's landing page | none stated |

Copies of other people's work: [md-embed](https://github.com/AIMLdr/md-embed) (Markdown into a vector database; no licence stated; [what we learned from it](INGEST.md)), [examplemvp](https://github.com/AIMLdr/examplemvp) (Apache-2.0) and [template](https://github.com/AIMLdr/template) (MIT).

Where no licence is stated, you may read the code but have no permission to reuse it.

## PYTHAI on Hugging Face
drAIML is published by PYTHAI. There is no separate AIMLdr account there.

| What | Links |
|---|---|
| Used by drAIML | [browseML](https://huggingface.co/spaces/PYTHAI/browseML) and [bankML](https://huggingface.co/spaces/PYTHAI/bankml), which run Bonsai in a browser |
| Other Spaces | [mindX](https://huggingface.co/spaces/PYTHAI/mindX), [savante](https://huggingface.co/spaces/PYTHAI/savante), [minaiml](https://huggingface.co/spaces/PYTHAI/minaiml), [bankML-UIF](https://huggingface.co/spaces/PYTHAI/bankML-UIF) |
| Datasets | [all of them](https://huggingface.co/PYTHAI/datasets) |
| Models | [all of them](https://huggingface.co/PYTHAI/models). Those ending in `-fork` are copies of other makers' models. None is a medical model |

## The open medical datasets drAIML maps
[All 11,478 dataset repositories](../directory/datasets/README.md) on Hugging Face that state an open licence and are about medicine, with their publishers, in 24 groups. They belong to their publishers, not to this organization. drAIML does not answer from them.

It is [updated from the Hub](TECHNICAL.md#maintain-it), and the app's **Models and datasets** page searches it, together with the open medical models.

## Projects drAIML is built on
[RAGE](https://rage.pythai.net) and [RAGEbar](https://github.com/GATERAGE/ragebar) for search, [browseML](https://github.com/browseML/browseML) and [bankML](https://github.com/cryptoAGI/bankml) for the model, [repomapper](https://github.com/cryptoAGI/repomapper) for the map of datasets, and [DeltaVerse](https://deltaverse.pythai.net) for donated compute. Their licences are in [THIRD_PARTY.md](../THIRD_PARTY.md).

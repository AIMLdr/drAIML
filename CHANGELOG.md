# Changelog

## Unreleased
- README rewritten: what building drAIML taught us, where answers come from, dataset links, and the PYTHAI projects behind it. The About page has the same.
- `docs/MODELS_AND_DATASETS.md`: every shortlisted model and dataset with its link and licence, written by `scripts/make_lists.py`.

## 3.0.0 (2026-12-12)

Built on v2.0.0 (Space `PYTHAI/drAIML`, commit `308911d`).

**Safety**
- v2's emergency check missed 29 of 36 test phrasings, among them "I can’t breathe" typed with a curly apostrophe. New rules, advice above every
  answer about a person, and the model as a second reader before it answers. Measured results are in [docs/SAFETY.md](docs/SAFETY.md).
- An emergency stops the consultation: no model is asked.
- v2's "Hippocratic review" scored dangerous advice as low risk. It is replaced by checks that remove unsupported figures, cures, citations and
  medicine changes before an answer is shown.
- Small models no longer write medical text: drAIML shows the sources' own sentences and leaves out doses.

**Interface**
- The question box comes first. Pages are in one top bar, and engine settings are behind "Answered by".
- Quoted answers look like a marked-up leaflet: each source is named above its own sentences, which are highlighted.
- Quotations from the search appear while Bonsai is still reading.
- Set in Atkinson Hyperlegible Next, a typeface for readers with low vision. Emergency numbers can be tapped on a phone.
- A question that names its own subject no longer borrows words from the question before it.

**Corpus**
- Exam questions, AI-written cases and text of unclear origin are gone. Answers come from MedlinePlus, FDA labels and openly licensed research.
- `scripts/corpus.py` builds it. Gaps reported from consultations become searches in the next build.
- When the corpus has no answer, drAIML offers a live search of Europe PMC and openFDA with words the person approves.

**RAGE**
- Search is the `ragesearch/1` standard: several methods fused by rank. The RAGEbar searches the corpus from every page, inside the browser.

**New pages**
- Open medicine: generics and listed US patents. Corpus: sources, licences, search. Models and datasets: a checked shortlist and a list of every open
  medical model and dataset found on Hugging Face.

**Changed**
- Bonsai in this browser is the default. Every engine says where the question goes. Donated compute is marked as not private.

**Removed**
- The side-by-side second opinion, the live dataset preview, and v1's unused reasoning modules. v1 is complete in `drAIMLfoundations.zip`.

## 2.0.0
Streamlit in the browser, Bonsai through browseML, donated compute. On Hugging Face.

## 1.0
The original app, in `drAIMLfoundations.zip`.

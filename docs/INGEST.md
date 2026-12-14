# Taking in new material: folders, datasets and packs

A plan for step 7 and 8 of [the roadmap](ROADMAP.md). **None of this is in drAIML 4.0.** A prototype exists, and an independent check found faults that must be fixed first.

## What it is for
Today `scripts/corpus.py` grows the corpus from named medical sources. It cannot take in a folder of Markdown, a CSV or a Hugging Face dataset. The idea is one small tool that can, used two ways:
- **On its own:** `feed.py update` reads what changed, and `feed.py find "words"` searches it.
- **In the RAGEbar:** each collection is a **pack** that a person chooses to search. Packs stay separate from the medical corpus.

Like [repomapper](https://github.com/cryptoAGI/repomapper) with repositories, it first asks whether anything has changed and reads only what did. It records what is new, changed and gone.

## Why not md-embed
[md-embed](https://github.com/AIMLdr/md-embed) is our copy of another author's tool for putting Markdown into a vector database. We read it and ran it with stand-ins for its database.

| Finding | Why it matters here |
|---|---|
| Its author states no licence | we may read it, not reuse it |
| It treats addresses with the same last part as duplicates | of the corpus's 9,493 addresses, 527 would be lost: 109 pages ending in `/treatment/` become one |
| It removes lines with a © and text above the first chosen heading | that is where credits and introductions are |
| It adds every row again on each run | withdrawn advice would stay searchable |
| It asks questions as it runs, and needs a vector database | it cannot run unattended or in a browser |

So the prototype is new code. Nothing was copied. If its author adds a licence, this can be looked at again.

## What the prototype showed
- Reading 13 documents took 38 ms. Reading them again took 10 ms and opened none.
- Between two versions of an open list of 1,934 medicines it found 1 new and 5 changed.
- In the RAGEbar's search it answered in 7 ms. This ran outside a browser. No browser or phone was tried.

## What must be fixed first
1. **It can lose who a dose is for.** Under "Children", then "Dose", it kept only "Dose". A search for children returned the adult dose. Every passage must carry all its headings.
2. **Text whose licence has closed must go at once.** The guard against accidental loss kept it.
3. **An unclear licence must mean no.** "All rights reserved" in some places was missed.
4. **Personal data must be looked for.** A row with an email address and an identity number was accepted.
5. **A pack must match its fingerprint** before it is shown.
6. One bad file must not stop the others, and emptied files must count as lost.

## Rules
- A dataset answers only after someone has checked where its text comes from and why the licence covers it. [Two have been](#datasets-that-can-answer).
- A person writes down why the licence covers the text itself, not only the dataset's label.
- Vectors are not needed: word search answers in milliseconds. If they are added, two models' vectors are never mixed.

## For a large model
"Opus" is read here as a large model such as Claude Opus: the tool can print passages with their source, for a model to cite. The whole corpus is far too large for one prompt, so search still chooses. If you came for [OPUS](https://opus.nlpl.eu), the collection of translated texts, that belongs to other languages, and is not planned here yet.

## Datasets that can answer
When the corpus does not cover a question and the person agrees to search, drAIML also searches these from the browser. What it finds joins the corpus for that visit, and the person's library if it is on.

| Dataset | What it is | Why it may be used |
|---|---|---|
| [lavita/MedQuAD](https://huggingface.co/datasets/lavita/MedQuAD) | Questions and answers from US National Institutes of Health pages, 2019. Shown as an official health page, with its address | This copy states no licence. [The original](https://github.com/abachaa/MedQuAD) is CC BY 4.0. Its makers removed answers MedlinePlus has under copyright; those rows are empty here and are skipped |
| [gamino/wiki_medical_terms](https://huggingface.co/datasets/gamino/wiki_medical_terms) | Medical articles of English Wikipedia, date unknown. Shown as an encyclopedia article that clinicians have not checked | The copy is labelled GPL-3.0. The text is Wikipedia's, which is CC BY-SA |

If neither has an answer, drAIML names up to five other datasets on the subject, with links, and does not answer from them. Text written by a model, patients' notes and conversations are never used.

To add one: list it in `app/draiml/shelf.py` with its licence and the reason the licence covers the text, write how its rows are read, and add a test.

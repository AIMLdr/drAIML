# How drAIML works

drAIML is a folder of files with no server of its own. [stlite](https://github.com/whitphx/stlite) runs Streamlit and Python in the visitor's browser,
where the corpus is searched and the answers are checked.

```
index.html  the page: loads Python, passes it app/, draws the question field and windows
  app/      pages, emergency rules, search, checks        (Python, in the browser)
  corpus/   27,528 passages and their search index        (files)
  a model   Bonsai in the browser, or the one you choose  (optional)
```

## How an answer is made
1. **Emergency check.** Fixed rules read your words. If you write about a person, the model also says whether it could be an emergency. Either one
   stops the answer and shows emergency guidance.
2. **First aid.** A short, practical message about one of 46 everyday problems gets its first aid card at once: no model and no search. A longer one goes through the
   model's emergency check first. A detail such as breathlessness, pregnancy or diabetes skips the card and goes on to the search.
3. **Search.** RAGE, the Retrieval Augmented Generative Engine, searches the corpus by several methods and fuses them by rank.
4. **Gap.** If the corpus does not cover the question, drAIML offers to search Europe PMC, openFDA and the open datasets of `shelf.py`, sending only words you approve. Gaps that people
   report are searched for in the next corpus build.
5. **Answer.** Small models such as Bonsai only choose sentences, and you read the source's own words. Larger models write, and code removes invented
   citations, citations to a passage about something else, figures the source does not contain, unsupported cures, and unsupported advice to change a medicine. You see what was removed.

**"Cure"** appears only when a cited source describes one. **Open medicine**, a separate page, shows which medicines have approved US generics and which
US patents are listed.

Nothing a model writes is shown before step 5's checks.

## Possible causes
[`council.py`](../app/draiml/council.py) runs the steps and [`panel.py`](../app/draiml/panel.py) judges the results.
1. The emergency rules run, then every model is asked whether this could be an emergency. Any of them can stop the process.
2. The search and each model suggest conditions without seeing each other's.
3. A condition stays only if its MedlinePlus page has a symptom sentence that matches the person's words. That sentence is what they read.
4. Models larger than 4 billion parameters see the joint list without names, and say which conditions do not fit.
5. The page shows who named a condition and who doubts it. It is a count, never a probability.

## The code

| File in `app/draiml/` | What it does |
|---|---|
| `safety.py`, `redflags.json` | emergency rules; the page's RAGEbar uses the same file |
| `rag.py`, `ragesearch.py` | search, and whether the corpus covers a question |
| `consult.py` | builds what a model is given, and decides what may be shown |
| `verify.py` | removes claims the sources do not support; picks quotations for small models |
| `firstaid.py` | chooses the first aid card and the question to ask; the cards are in `app/data/firstaid.json` |
| `exercises.py` | the physiotherapy skill: which whole exercises to show, and when to show none |
| `council.py`, `panel.py` | several models, and possible causes |
| `engines.py`, `claude.py` | every way to reach a model, its price, and where the question goes; Anthropic has a protocol of its own |
| `shelf.py` | open datasets searched from the browser, each with the reason its licence covers the text |
| `pace.py`, `remember.py` | a pace that free plans allow; keys kept on the device when asked |
| `chooser.py` | the model, keys and settings that Admin changes and the consultation uses |
| `library.py` | which subjects a person's own library grows on, and what is sent |
| `context.py` | writes, locks and reopens `clientside.context`, and refuses a damaged or altered file |
| `local.py` | finds models on the person's computer, says what is missing, and gives Ollama room for the sources |
| `bonsai.py` | talks to the model in the browser |
| `medicines.py`, `catalogue.py` | medicine lookup; open models and datasets |
| `hub.py` | Hugging Face: what counts as medical and open, what changed since the list was made, and searching inside a dataset. `scripts/build_directory.py` uses the same rules |
| `ingest.py`, `licences.py`, `gaps.py` | reading sources, the licence gate, and unanswered questions |

| Elsewhere | What is in it |
|---|---|
| `app/views/` | one file for each page |
| `index.html`, `ui.css`, `field.js`, `windows.js` | the frame, its look, the question field, the answer windows |
| `rage/` | the RAGEbar; it searches the same index in JavaScript |
| `admin.js` | the header's model button and Admin button |
| `library.js` | keeps a person's library in the browser's Cache Storage |
| `browseml/`, `bonsai.js`, `desk.js`, `webgpu/` | Bonsai's engine, its strip and controls, and the WebGPU helper |
| `router/`, `dmind.js`, `donate.js` | [donated compute](../router/README.md) |
| `serve.py` | the local file server, and the relay to Ollama cloud |
| `site/` | the website, [draiml.pythai.net](https://draiml.pythai.net) |
| `scripts/` | builders for the corpus and the lists |
| `tests/` | [tests and measurements](../tests/README.md) |

Rules to keep:
- `ragesearch.py` is a copy of the [RAGE search standard](https://github.com/GATERAGE/ragebar). Change it there, not here.
- Patterns in `redflags.json` must work in both Python and JavaScript.
- After any change under `app/`, run `python scripts/make_manifest.py`, or browsers may not load the new file.

## Models on the person's computer
- **Finding them:** choosing "This computer" asks the usual ports of Ollama, llama.cpp, vLLM and LM Studio. A server that refuses the page looks like one that is
  not running, so `local.py` asks once more in a way that only shows whether something answers.
- **Inside huggingface.co** browsers keep the app from the person's computer, and it links to its own address instead.
- **Ollama** is called through its own `/api/chat`, not the OpenAI-style address, because only that one lets drAIML set how much the model reads (`num_ctx`). It asks for
  4,096 to 65,536 tokens in a few steps, since Ollama loads the model again whenever this changes.

## Several questions at once
`app/draiml/crew.py` runs each question as its own task inside one Streamlit run, so each has its own window and its own model. `field.js` sends a question either through Streamlit's own box, with the window and model between two invisible characters, or, during a run, over the page's message port (`spawn`). A model that is not set up is never asked, whatever the message says. `engines.or_stop` races every model against **Stop**. Answers are stored in the order they were asked.

## Two colour schemes
`data-reader` on the page is `patient` (green) or `clinician` (blue). Both are sets of the same variables in `ui.css`, light and dark; a test checks their contrast.

## The website
`site/` is plain files with no build step. A push to `main` that changes it publishes it through GitHub Pages (`.github/workflows/site.yml`). Its figures come from
[SAFETY.md](SAFETY.md), and `tests/test_site.py` checks that they still agree.
Its menu is written by `python scripts/site_menu.py` from the corpus, the dataset map and the docs. Run it after any of those change. It uses no script in the page.

## The corpus
It grows without starting again: `scripts/corpus.py grow nhs` adds or refreshes one source, `add "search words"` looks for one subject, `prune` takes out retracted articles, and `verify` checks every licence
and the hash. `scripts/nhs.py fetch` copies the NHS pages first.

**Sanitation.** `scripts/sanitation.py fetch` copies the US EPA page on safe water. The US Army hygiene manual has to be downloaded by hand, because its site asks programs to stay away. `grow sanitation` puts both in, and `grow cleanstudies` asks Europe PMC about hygiene, sterilising, waste and safe water.

**Physiotherapy and sport.** `scripts/exercises.py fetch` copies the NHS exercise pages and the US Army manual ATP 7-22.02 (needs `pdftotext`), `grow exercises` puts them in, and `grow sports` asks Europe PMC about some 100 injuries and
methods. Everyday names such as "jumper's knee" are added as other names of an article, never to its text. Left out: NIAMS, whose site turns AI crawlers away, and Rx3, which states no terms of reuse.

**The list of datasets stays current in the browser.** The saved list carries the time it was checked. The page asks the Hub, newest change first, for each medical tag and word, and stops at that time: 34 requests, about 1.5 seconds.
With the list set back to 30 November it recovered all 11,478 datasets. Datasets that closed or lost their open licence are dropped.

**The list is a map, made the way [repomapper](https://github.com/cryptoAGI/repomapper) maps an account.** repomapper maps everything one account owns; this maps one subject across every account, so it keeps its own crawler and page.
- `scripts/vendor/repomapper/` holds repomapper's Hub client and bottleneck, unchanged: one call at a time, spaced, with part of the rate limit left unspent. `--mode` is repomapper's.
- `app/data/dataset_map.json` sorts each dataset into one category: publisher first, then name, then topics. The page uses the same rules for datasets that are new today. After changing it, run `build_directory.py map`.
- A dataset missing from the Hub's lists is asked for by name before it is dropped, and recorded as gone or private, or renamed. If more than one in twenty is missing, the update stops and changes nothing.
- A copy is known by its first commit, "Duplicate from owner/name", which the Hub's copy button writes. Only datasets that share a name are asked, so a copy under a new name is missed.
- It writes [directory/README.md](../directory/README.md), the map to read, and `directory/changes.json`, what each update found.

| File in `corpus/` | Content |
|---|---|
| `passages.json.gz` | `sources` (name and licence), and `passages`: lists of text, source number, reference, address, title, grade, date, section, citation, other names |
| `bm25.npz` | the search index, as NumPy arrays |
| `medicines.json.gz` | generics and listed patents |
| `meta.json` | counts, licences, build date, and a hash of the passages |

Search is `ragesearch/1`: BM25 and title matches, joined by rank. There are no embeddings, so wording matters. A source enters the corpus only if
`licences.py` accepts its licence; text marked non-commercial or no-derivatives is refused.

## Maintain it
```bash
pip install numpy pytest streamlit pyyaml huggingface_hub
python scripts/corpus.py build            # rebuild the corpus; --topics 25 for a quick trial
python scripts/corpus.py gaps --issues    # collect gaps reported on GitHub, for the next build
python scripts/firstaid.py                # copy the first aid pages again; it stops if one has changed its layout
python scripts/corpus.py grow firstaid    # then put those cards in the corpus
python scripts/corpus.py verify           # check the files against their hashes
python scripts/build_catalogue.py         # recheck the shortlist in scripts/catalogue.yaml
python scripts/make_lists.py              # rewrite docs/MODELS_AND_DATASETS.md from the shortlist
python scripts/exercises.py fetch         # copy the exercise pages and the manual; then: corpus.py grow exercises sports
python scripts/build_directory.py update  # bring the list up to date; --refresh reads everything again, `map` only sorts it again
python scripts/make_manifest.py           # after any change under app/
pytest -q tests
python tests/evaluate.py symptoms alarm   # measure the search and the rules
```

## Privacy and security
- There is no drAIML server for consultations, no record and no analytics. A chat ends with the tab.
- Bonsai's questions stay in the browser. Every other choice sends the question where the page says.
- The relay in `serve.py` answers only its own page on this computer, passes on two kinds of request, and neither stores nor logs them.
- Keys are held in the tab's memory and sent only to the service they belong to. If the person asks, `remember.js` keeps them in IndexedDB, sealed with an AES-GCM key that the browser will not export.
- `pace.py` holds back questions to services: one at a time and under the smallest known allowance (**Casual**), or up to four at once (**Steady**). "Too many requests" is asked again at most twice, after the time the service names. Nothing is retried once words have arrived.

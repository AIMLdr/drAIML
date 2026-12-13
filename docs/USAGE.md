# Using drAIML 3

## Run it
- **Online:** [huggingface.co/spaces/PYTHAI/drAIML](https://huggingface.co/spaces/PYTHAI/drAIML)
- **On your computer:** `python3 serve.py`, then open http://127.0.0.1:8501. It needs no packages. The browser downloads Streamlit's parts on the first visit.

## Ask
1. Pick who answers under **Answered by**. **Bonsai** runs in your browser: 248 MB, downloaded once after you accept the agreement.
2. Type a question, or press an example. Choose whether the answer is for a patient or a clinician; clinicians also see how the search ranked each source.
3. With Bonsai, the search's own quotations appear first. The choice may change when Bonsai has finished reading, which can take minutes the first time.
   Each source is named above its highlighted sentences. The full passages are under **Sources**.
4. If the corpus has no answer, drAIML shows the words it would search for. Change them if you like, then press **Search**.

The question field shows how many sources match as you type; **Matching sources** lists them. On a computer, **Undock** lets you move and resize it (arrow keys
move it too, Escape docks it). Enter asks, Shift+Enter starts a new line, and the up arrow brings back earlier questions.

Each answer has its own window. **Fold** closes it to its title, **Full screen** opens it for reading, and Escape returns. **Copy**, **Save as text** and
**Listen** are under it. The bar shows how many passages were found and which were used. Without a model you still get the evidence.

## Possible causes
1. Choose **Possible causes** and describe what you feel, where, and for how long. Leave out anything that identifies you.
2. Choose up to four models under **Models on the panel**. Bonsai is there already. Under **Add models**, choose a service, enter its key if it asks for one, and
   press the button that lists its models. With no model, the sources answer alone.
3. Each condition shows which models named it, which doubt it, your own words that match, and the source's sentence. Use **Add or correct a detail** to look again.

This is a list to raise with a clinician, not a diagnosis. Any model can raise the emergency alarm, and small ones often do so wrongly: the page says
which one did. See [SAFETY.md](SAFETY.md#possible-causes) for what was measured. With Bonsai it takes one to three minutes on an older computer.

## Who answers, and where your question goes

| Choice | Your question goes to |
|---|---|
| Bonsai | nowhere: it stays in your browser |
| drAIML.dmind, donated compute | another visitor's computer. Not private. |
| This computer or your own address | the address shown. **Find models on this computer** looks for Ollama, llama.cpp and vLLM. |
| Hugging Face, Groq, Together, OpenRouter | that company, under your account or key |
| OpenAI | OpenAI, under your key. Its models are not open. |
| Ollama cloud | ollama.com, under your key |

Keys stay in the tab and are forgotten when it closes. The page shows a price when the service gives one; the service bills you, not drAIML.

**Ollama on your computer, from the online version.** Ollama must allow the page first: stop it, then run
`OLLAMA_ORIGINS=https://pythai-draiml.static.hf.space ollama serve`. If you run drAIML yourself with `serve.py`, nothing needs setting.

**Ollama cloud, two ways.** ollama.com does not accept calls from web pages, so either:
- run `ollama signin` and use the `cloud` models in your own Ollama, or
- run drAIML with `python3 serve.py`, choose **Ollama cloud** and enter a key. `serve.py` passes the request on from your computer. The online version cannot do this.

## Look things up
- **RAGEbar** (top of every page): searches the corpus as you type, in your browser.
- **Open medicine:** a condition or medicine, its generics, listed US patents, label text and studies.
- **Models and datasets:** a shortlist checked against the Hub, and the full list of open medical repositories.

## Maintain it
```bash
pip install numpy pytest pyyaml huggingface_hub
python scripts/corpus.py build            # rebuild the corpus; --topics 25 for a quick trial
python scripts/corpus.py gaps --issues    # collect gaps reported on GitHub, for the next build
python scripts/corpus.py verify           # check the files against their hashes
python scripts/build_catalogue.py         # recheck the shortlist in scripts/catalogue.yaml
python scripts/make_lists.py              # rewrite docs/MODELS_AND_DATASETS.md from the shortlist
python scripts/build_directory.py         # list every open medical model and dataset
python scripts/make_manifest.py           # after any change under app/
pytest -q tests
python tests/evaluate.py symptoms alarm   # measure the search and the rules; --who adds a model, --help explains
```

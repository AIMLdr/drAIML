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

**Copy answer** and **Save as text** are under each answer. Without a model you still get the evidence.

## Who answers, and where your question goes

| Choice | Your question goes to |
|---|---|
| Bonsai | nowhere: it stays in your browser |
| drAIML.dmind, donated compute | another visitor's computer. Not private. |
| Hugging Face, Groq, Together | that company, under your account or key |
| Your endpoint | the address you enter. Ollama models ending in `cloud` run on ollama.com. |

For Ollama: `OLLAMA_ORIGINS=https://pythai-draiml.static.hf.space ollama serve`, then address `http://localhost:11434/v1`.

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
```

# Installing drAIML

**You may not need to.** [drAIML online](https://huggingface.co/spaces/PYTHAI/drAIML) is the same app, and with Bonsai it also keeps your question in your
browser. Install it to use Ollama cloud with a key, to use local models without changing their settings, or to change drAIML.

## Run it on your computer
You need Python 3.9 or newer (tested with 3.12), a current browser, and an internet connection for the first visit. There are no packages to install.

```bash
git clone https://github.com/AIMLdr/drAIML
cd drAIML
python3 serve.py
```

Open http://127.0.0.1:8501. On Windows, type `py serve.py`. For another port: `python3 serve.py --port 9000`. Stop it with Ctrl+C.

Only your own computer can reach it. The first visit downloads Streamlit's parts from a public CDN. Bonsai (248 MB) downloads from Hugging Face only after you
agree to it.

**Without Git:** [download the ZIP](https://github.com/AIMLdr/drAIML/archive/refs/heads/main.zip), unpack it, and run `python3 serve.py` in its folder. Opening
`index.html` as a file does not work.

## Use a model on your computer
1. Start a server with at least one model, for example [Ollama](https://ollama.com/download) with `ollama pull qwen3:8b`. llama.cpp (port 8080),
   vLLM (port 8000) and LM Studio (port 1234) are found too.
2. In drAIML, open **Answered by**, choose **This computer, or your own address**, and press **Find models on this computer**.

With `serve.py` on its usual port, Ollama needs no settings. With the online version, Ollama must allow the page first. Stop it, then start it like this:

```bash
OLLAMA_ORIGINS=https://pythai-draiml.static.hf.space ollama serve
```

This lets that page use your Ollama while it runs. Models of up to 4 billion parameters choose the sources' sentences; larger ones write, and are checked.

## Use Ollama cloud
ollama.com does not accept calls from web pages, so there are two ways:
- **Through your own Ollama:** run `ollama signin`, then choose a model whose name ends in `cloud`. Your question goes to ollama.com.
- **Through `serve.py`:** choose **Ollama cloud** and enter a key. `serve.py` passes the question on from your computer, and stores nothing.

## Use a hosted service
Choose Hugging Face, Groq, Together, OpenRouter or OpenAI under **Answered by** and enter your key. Hugging Face also has a sign-in on the online version.
[Usage](USAGE.md#who-answers-and-where-your-question-goes) shows where each choice sends your question.

## Put it on your own site
Any host that serves files over HTTPS will do: copy the folder. For Bonsai to use more than one processor core, send these headers:

```
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: credentialless
```

On a Hugging Face static Space, the header of [README.md](../README.md) sets them. Keep the emergency numbers and the notices in place.

## Work on it
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install numpy pytest streamlit pyyaml huggingface_hub
pytest -q tests
```
[Technical](TECHNICAL.md) explains the code.

## Remove it
Delete the folder. To remove Bonsai, press **What Bonsai uses on this computer** under **Answered by**, then **Remove from this browser**, or clear the site's data in your browser.

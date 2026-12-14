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
1. Start a server with at least one model: [Ollama](OLLAMA.md), llama.cpp (port 8080), vLLM (port 8000) or LM Studio (port 1234).
2. In drAIML, open **Admin**, then **Model**, and choose **On a computer of yours**. It looks for models, and says what is missing if there are none.
3. For another address or a key, fill in **Another address, or a key** there.

With `serve.py` on its usual port, Ollama needs no settings. The online version needs [permission from Ollama](OLLAMA.md#on-your-computer) first. Models of up to
4 billion parameters choose the sources' sentences; larger ones write, and are checked.

## Use Ollama cloud
Larger models on ollama.com, through your own Ollama or with a key. It needs an account with credit: see [Ollama cloud](OLLAMA.md#ollama-cloud).

## Use a hosted service
Press **Admin** at the top of the page, open **API keys**, choose the service, enter your key and press **Check**. Checking is free. **Answer with it** then uses that service.

- **Hugging Face:** sign in on the online version, or use a token: see [Hugging Face](HUGGINGFACE.md).
- **Mistral AI:** make a key at [console.mistral.ai](https://console.mistral.ai/api-keys), and enter it. In Mistral's free mode,
  what you send [may be used for training](https://help.mistral.ai/en/articles/455207-can-i-opt-out-of-my-input-or-output-data-being-used-for-training) unless you switch that off in its Admin panel.
- **Together AI:** make a key at [api.together.ai](https://api.together.ai/settings/api-keys), and enter it. New accounts
  [do not store questions](https://docs.together.ai/docs/privacy-and-security). Models marked "passed to another company" need a setting that turns storage on, so choose another.
- **Anthropic (Claude):** make a key at [platform.claude.com](https://platform.claude.com/settings/keys). If Anthropic's safety filter declines a question by mistake, another Claude
  model may answer it in the same request, at that model's price. The answer says when that happened.
- **OpenAI:** make a key at [platform.openai.com](https://platform.openai.com/api-keys).
- **xAI (Grok):** make a key at [console.x.ai](https://console.x.ai). Tested with scripted replies, not yet with a real key.
- **Groq and OpenRouter:** the key list links to each one's page.

Anthropic's, OpenAI's and xAI's models are closed: nobody outside the company can inspect them. A claude.ai or ChatGPT subscription is separate from the key's account and its credit.

**To keep your keys for next time,** turn on **Remember on this device** above the list.

**Free plans.** drAIML starts at a casual pace: one question at a time to each service, fewer than the limits we know of, and a short wait when the service says it is busy. OpenRouter's free models allow 50 questions a day; Groq publishes 1,000 a day for a model. One answer can take two questions, because the model is first asked whether this is an emergency. With a paid plan, choose **Steady** in **Admin**, under **Answers**. These numbers were read on 13 December 2026 and change.

For any of these, **List … models** shows what your key can use. If a model stops because it used its whole length thinking, raise **Longest answer** in **Admin**, under **Answers**.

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
Delete the folder. To remove Bonsai, open **Admin**, then **Bonsai on this computer**, and press **Remove from this browser**. To remove your library, press **Delete the whole library** under **Your library and storage**, or clear the site's data in your browser.

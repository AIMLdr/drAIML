# Using drAIML with Ollama

[Ollama](https://ollama.com) runs AI models on your own computer. It can also pass questions to larger models on ollama.com. drAIML works with both.

| | On your computer | Ollama cloud |
|---|---|---|
| Your question goes to | nowhere: it stays on your computer | ollama.com |
| Cost | free | paid, per use or by plan |
| You need | room for the model on disk and in memory | an Ollama account with credit |

Not sure? Bonsai runs in the browser and needs none of this.

## On your computer

**1. Install Ollama** from [ollama.com/download](https://ollama.com/download).

**2. Get a model.** In a terminal:

```bash
ollama pull qwen3:8b
```

| Model | Download | In drAIML it |
|---|---|---|
| [`qwen3:4b`](https://ollama.com/library/qwen3) | 2.5 GB | chooses sentences from the sources |
| [`qwen3:8b`](https://ollama.com/library/qwen3) | 5.2 GB | writes an answer, which is checked against the sources |
| [`qwen3:14b`](https://ollama.com/library/qwen3) | 9.3 GB | the same |

It needs more free memory than its download size. These are examples, not models we have tested for medical use. There are more in
[Ollama's library](https://ollama.com/library), and medical ones [on Hugging Face](HUGGINGFACE.md#medical-models-on-your-computer).

**3. Let drAIML use it.** If you run drAIML with `python3 serve.py` on its usual port, skip this step. The online version needs permission once:

<details open><summary><b>Linux</b></summary>

The installer keeps Ollama running in the background, so change its settings. Run `sudo systemctl edit ollama.service`, add these lines, and save:

```ini
[Service]
Environment="OLLAMA_ORIGINS=https://pythai-draiml.static.hf.space"
```

Then run `sudo systemctl restart ollama`.
</details>

<details><summary><b>macOS</b></summary>

Run this, then quit Ollama and open it again. Repeat it after you restart your Mac.

```bash
launchctl setenv OLLAMA_ORIGINS "https://pythai-draiml.static.hf.space"
```
</details>

<details><summary><b>Windows</b></summary>

1. Quit Ollama from the taskbar.
2. Search Settings for *environment variables* and choose **Edit environment variables for your account**.
3. Add `OLLAMA_ORIGINS` with the value `https://pythai-draiml.static.hf.space`.
4. Start Ollama again.
</details>

This lets that one page use your Ollama. To undo it, remove the setting and restart Ollama. If `OLLAMA_ORIGINS` is already set, put a comma between the addresses.

**4. Choose it in drAIML.** Online, use [drAIML in its own tab](https://pythai-draiml.static.hf.space/): inside the huggingface.co page, browsers do not let it reach
your computer. Open **Admin**, then **Model**, and choose **On a computer of yours**. drAIML looks for your models, picks one that should fit, and
shows its size. If something is missing, it says what, with the steps for your system. After a change, press **Find models on this computer**.

If your browser asks whether the page may reach devices on your network, allow it. Safari does not allow this from the online version, so run `serve.py` there.

**What to expect:** the first answer is slowest, because the model has to load. The search's own quotations are on the page meanwhile. drAIML asks Ollama for enough
room to read all the sources (8,192 tokens or more, where Ollama's usual limit is 4,096 on most computers), so a model uses more memory than its download size.

## Ollama cloud

Cloud models need credit. Without it you see "402 Payment Required". [Plans and prices](https://ollama.com/pricing) are on Ollama's site, and your own use is in
[your settings](https://ollama.com/settings). There are two ways to connect, because ollama.com does not accept questions straight from a web page.

**Through your own Ollama.** This works with the online version too, after steps 1 and 3 above.

```bash
ollama signin
ollama pull gpt-oss:120b-cloud
```

The second line adds the model to your list without downloading it. Then follow step 4 and choose a name that ends in `cloud`. See all
[cloud models](https://ollama.com/search?c=cloud).

**With a key, and no Ollama installed.** [Run drAIML on your computer](INSTALLATION.md#run-it-on-your-computer), and create a key at
[ollama.com/settings/keys](https://ollama.com/settings/keys). In **Admin**, under **Model**, choose **A service, with your own key** and **Ollama cloud**, enter the key and press **List Ollama cloud's models**.
`serve.py` passes your question on and stores nothing. The key is forgotten when you close the tab.

**Privacy:** your question leaves your computer. Ollama says it does not store prompts or train on them: see its [cloud FAQ](https://docs.ollama.com/cloud/faq).
Leave out anything that identifies a person.

## When something goes wrong

| You see | Do this |
|---|---|
| "No model server answered", but Ollama is running | Open http://localhost:11434. If it says "Ollama is running", your browser may be blocking the page: allow it to reach your network. |
| "Browsers do not let drAIML reach your computer from inside another site" | Open [drAIML in its own tab](https://pythai-draiml.static.hf.space/). |
| "does not allow this page yet" | Do step 3, then press **Find models on this computer**. |
| "is not on this computer yet" | Run the `ollama pull` line it shows. |
| "it used its whole length thinking" | Raise **Longest answer** in **Admin**, under **Answers**, or choose another model. |
| "requires more system memory" | Close other programs, or choose a smaller model. |
| "address already in use" after `ollama serve` | Ollama is already running. Change its settings as in step 3 instead. |
| "has no model to chat with" | Run `ollama pull` as in step 2. |
| 402 Payment Required | Add credit or a plan at [ollama.com/pricing](https://ollama.com/pricing), or use a model on your computer. |
| 401 | Run `ollama signin` again, or check the key. |
| Answers are very slow | The model may be too big for your memory. Try a smaller one. |

## Ollama's own pages
[Documentation](https://docs.ollama.com) · [Cloud](https://docs.ollama.com/cloud) · [Settings on each system](https://docs.ollama.com/faq#how-do-i-configure-ollama-server) ·
[Allowing web pages](https://docs.ollama.com/faq#how-can-i-allow-additional-web-origins-to-access-ollama) · [Turning cloud features off](https://docs.ollama.com/faq#how-do-i-disable-ollama-cloud-features)

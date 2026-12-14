# Featured medical models

Open medical models you can run on your own computer with drAIML, so your question stays there.

**Featured does not mean tested or approved.** It means: medical, openly licensed all the way to its base model, small enough for a good home computer, and documented.

| | Model | Size | Licence | Card |
|---|---|---|---|---|
| 1 | II-Medical-8B, by Intelligent Internet | 5 GB | Apache-2.0 | [our card](models/II-Medical-8B.md), [theirs](https://huggingface.co/Intelligent-Internet/II-Medical-8B) |

## 1. II-Medical-8B

```bash
ollama pull hf.co/mradermacher/II-Medical-8B-GGUF:Q4_K_M
```

1. [Install Ollama](OLLAMA.md), then run the line above. You need about 5 GB of disk, and 8 GB of memory or more.
2. Open drAIML, press **Admin**, then **Model**, and choose **On a computer of yours**.
3. Choose **II-Medical-8B** in the list, and ask your question.

Its makers say it is **not suitable for medical use**. drAIML checks what it writes against the sources and removes what they do not support, but no check finds everything. We have not tested it: the computer drAIML is built on has too little memory. If you run [the measurements](../tests/README.md) with it, please [send us the result](https://github.com/AIMLdr/drAIML/issues).

## Run your own drAIML

**On your computer**, with nothing to install but Python:

```bash
git clone https://github.com/AIMLdr/drAIML
cd drAIML
python3 serve.py
```

**On Hugging Face**, your own copy that others can open:
1. [Duplicate the Space](https://huggingface.co/spaces/PYTHAI/drAIML?duplicate=true). You need a free account.
2. Choose a name, and whether it is public or private.
3. Open your copy. It is a static page: it runs in each visitor's browser and needs no paid hardware.

Or copy its files with Git:

```bash
git clone https://huggingface.co/spaces/PYTHAI/drAIML
```

From a page on Hugging Face, a browser may block access to a model on your computer. Use the copy's own address, or run `serve.py`. [Ollama's settings](OLLAMA.md#on-your-computer) have the details.

## Keep health data clean
With this model on your own computer, your question goes nowhere else. Then:
1. **Leave out** names and dates of birth, even here.
2. **Save** the conversation to your device as `clientside.context`, with a passphrase if others use the computer.
3. **Finish and remove** takes it out of the browser.
4. **Reopen** the file when you need it again.

Ollama can keep things drAIML cannot remove: a question typed into `ollama run` goes into its history file, `~/.ollama/history`. Questions asked through drAIML do not use that file. See [Your health data](PRIVACY.md).

## Suggest a model
[Open an issue](https://github.com/AIMLdr/drAIML/issues) with its link. It needs a stated open licence, a base model that is open too, and a card that says what it was trained on. More models are in [the shortlist](MODELS_AND_DATASETS.md).

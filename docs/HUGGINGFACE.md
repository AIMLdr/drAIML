# Using drAIML with Hugging Face

[Hugging Face](https://huggingface.co) hosts open models, and [drAIML itself](https://huggingface.co/spaces/PYTHAI/drAIML). drAIML can use it in two ways:

| | Hosted models | Medical models on your computer |
|---|---|---|
| Your question goes to | Hugging Face, then the company that runs the model | nowhere: it stays on your computer |
| Cost | paid, per use | free |
| You need | an account with credit | [Ollama](OLLAMA.md), and room for the model |

Using drAIML with Bonsai needs no account.

## Hosted models

**1. Get an account** at [huggingface.co/join](https://huggingface.co/join), and check that it has credit. PRO accounts include some each month. Free accounts have to
buy it first. See [pricing](https://huggingface.co/docs/inference-providers/pricing) and [your billing page](https://huggingface.co/settings/billing).

**2. Connect it**, in one of two ways:

- **Sign in** (online version only): press **Sign in with Hugging Face** at the top of the page. It asks for permission to run models on your account.
- **Use a token** (works everywhere):
  [create one here](https://huggingface.co/settings/tokens/new?ownUserPermissions=inference.serverless.write&tokenType=fineGrained). Keep only
  **Make calls to Inference Providers** ticked. In **Admin**, under **Model**, choose **A service, with your own key** and **Hugging Face**, and paste it.

**3. Choose a model** in the same place. The list shows models that are running now, have an open licence, and suit this use. To start, try `openai/gpt-oss-120b`.

**To disconnect:** a sign-in stays in this browser until you press **Sign out** or it expires. You can also remove drAIML in
[connected applications](https://huggingface.co/settings/connected-applications). A token is forgotten when you close the tab, and you can delete it in
[your tokens](https://huggingface.co/settings/tokens).

**Privacy:** your question leaves your computer. Hugging Face says it does not store questions or answers, and each company that runs a model has
[its own policy](https://huggingface.co/docs/inference-providers/security). You can choose which companies are used in
[your settings](https://huggingface.co/settings/inference-providers). Leave out anything that identifies a person.

## Medical models on your computer

When we checked on 13 December 2026, no open medical model on [our shortlist](MODELS_AND_DATASETS.md) was running at these companies. You can run many of them
yourself with [Ollama](OLLAMA.md), straight from Hugging Face:

```bash
ollama pull hf.co/mradermacher/II-Medical-8B-GGUF:Q4_K_M
```

That is II-Medical-8B, our [featured medical model](FEATUREDMEDICALMODEL.md), a 5 GB download. [Its card](models/II-Medical-8B.md) has the details. Then press **Find models on this computer** in drAIML. For
others, open **Models and datasets** in drAIML: under each is the line to run and a **Use via Ollama** button.

"Medical" in a model's name does not make it safe. We have not tested these models, and drAIML checks their answers against the sources as it does for any other.

## When something goes wrong

| You see | Do this |
|---|---|
| 401 | Sign in again, or check the token. |
| 402 | Your account is out of credit: see [billing](https://huggingface.co/settings/billing). |
| 403 | The token may lack **Make calls to Inference Providers**. Create a new one with the link in step 2. |
| 404 | Nobody is running that model now. Choose another. |
| 429 or 503 | It is busy. Wait a minute, or choose another model. |
| No sign-in button | You are running drAIML yourself. Use a token. |

## Hugging Face's own pages
[Inference Providers](https://huggingface.co/docs/inference-providers/index) · [Models running now](https://huggingface.co/inference/models) ·
[Tokens](https://huggingface.co/docs/hub/security-tokens) · [Hub models in Ollama](https://huggingface.co/docs/hub/ollama)

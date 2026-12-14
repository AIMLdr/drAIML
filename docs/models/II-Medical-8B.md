# II-Medical-8B: drAIML's card

A short copy of the facts, for reference. Read on Hugging Face on 13 December 2026. [The makers' own card](https://huggingface.co/Intelligent-Internet/II-Medical-8B) comes first where they differ.

```bash
ollama pull hf.co/mradermacher/II-Medical-8B-GGUF:Q4_K_M
```

| | |
|---|---|
| Made by | [Intelligent Internet](https://huggingface.co/Intelligent-Internet) |
| Built from | [Qwen/Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B) |
| Size | 8.19 billion parameters, with room for 40,960 tokens |
| Licence | Apache-2.0, as is its base model |
| Revision read | `545fa0238261e041fb1ef3f6ed644a5a8f8400e3`, changed 12 August 2025 |
| Settings its makers suggest | temperature 0.6, top_p 0.9 |

## The file Ollama downloads

| | |
|---|---|
| Made by | [mradermacher](https://huggingface.co/mradermacher/II-Medical-8B-GGUF), who compresses models for home computers |
| File | Q4_K_M, 5.03 GB |
| Revision read | `9314dafac920562cf389d2eb818cfb4f2f84f491` |
| sha256 | `60165ce88768ffb9e050f65c3c31156fcf8f4d8b0008b41c66873419c0e38346` |

Compression loses a little quality. The scores below are for the full model, not for this file.

## What its makers report

| Test | Score |
|---|---|
| HealthBench, answers marked against doctors' criteria | 40% |
| Average of ten sets of medical questions | 70.49% |
| of which MedQA | 87.82% |
| of which PubMedQA | 78.2% |
| of which MedXpertQA, the hardest | 25.26% |

These are their figures. drAIML has not repeated them. An exam score does not show that advice is safe.

## Cautions
- **"It's not suitable for medical use"**, its makers write.
- Part of its training text was written by other models, so it can repeat their mistakes.
- It thinks before it answers. On a computer without a graphics card, expect minutes.
- **Not tested with drAIML.** drAIML treats it as a larger model: it writes, and code then removes what the sources do not support.

## Make your own copy on Hugging Face
The licence allows it, if you keep the licence and say what you changed. Install the tool with `pip install huggingface_hub`, sign in with `hf auth login`, then in Python:

```python
from huggingface_hub import duplicate_repo
duplicate_repo("mradermacher/II-Medical-8B-GGUF")     # a copy in your account
```

Back to [featured models](../FEATUREDMEDICALMODEL.md).

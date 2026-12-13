# browseML engine (vendored)

drAIML's **Bonsai · in this browser** source runs on the browseML engine: bankML compiled to WebAssembly,
running prism-ml's Bonsai-1.7B (1-bit, Q1_0) on the visitor's own CPU. Nothing the visitor types leaves
their computer.

- Source: https://github.com/browseML/browseML, `web/` at commit `3a7d7ac` (2026-10-21).
  Licence: MIT OR Apache-2.0 (`LICENSE-MIT`, `LICENSE-APACHE`).
- One change: `browseml.js` resolves `MODEL.fork` beside the module (`new URL(…, import.meta.url)`),
  because drAIML serves the engine from `browseml/` rather than from the page's own folder.
- Model: https://huggingface.co/prism-ml/Bonsai-1.7B-gguf at revision `210a9e99f79c…`, 248,302,272 bytes,
  sha256 `3d7c6c90dd98717a203adb22d5eacd2581850e40aa5327e144b97766cae5f7e3`
  (`browseML/Bonsai-1.7B-Q1_0.gguf.FORK.json`). The model is not stored here: the browser downloads it
  from Hugging Face once, after the visitor accepts drAIML's Agreement, and the engine refuses any file
  that does not match the pin.
- Model licence: Apache-2.0, © Prism ML, built from Qwen3-1.7B (Apache-2.0). See `BONSAI-NOTICE.txt`.
  Created using Bonsai by Prism ML.

The page side is `../bonsai.js` (the Agreement and the bridge); the Python side is
`../app/draiml/bonsai.py`.

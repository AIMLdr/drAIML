# drAIML WebGPU helper — privacy

The drAIML WebGPU helper collects no data. Nothing it does leaves your browser.

- **The check runs locally.** It asks your browser for a WebGPU adapter, reads that adapter's description (vendor,
  architecture, features, limits), and runs one small compute shader on it. The result appears on screen. It goes to a server
  only if you press **Copy report** and paste it somewhere yourself.
- **The content script stays on drAIML's own pages** (`pythai-draiml.static.hf.space`, and `127.0.0.1:8766` / `localhost:8766`
  for local development). There it does two things: it adds `data-webgpu-helper="<version>"` to the page, so drAIML's donation
  panel knows the helper is installed, and it opens the check when that page asks. It reads nothing from the page and runs on
  no other site.
- **No permissions, no storage, no network.** The extension asks for no permissions. It stores nothing and makes no network
  requests. The toolbar badge shows the last result until the browser restarts.
- **No analytics, no tracking, no third parties.**

Questions: the drAIML Space, https://huggingface.co/spaces/PYTHAI/drAIML (Community tab).

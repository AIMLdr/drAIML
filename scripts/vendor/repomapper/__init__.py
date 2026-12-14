"""repomapper: map every repository of a GitHub or Hugging Face account.

Snapshot an account from the GitHub or Hugging Face API (fetch), then build a map for people (index.html, <org>.html,
styled.css, app.js), for machines (llms.txt, an XML catalogue, data/*.json) and for programs (dapp.mjs),
with server.js to view it. Python standard library only; fetching from GitHub uses the gh CLI.
"""
__version__ = "0.4.0"

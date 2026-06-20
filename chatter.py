# chatter.py (c) 2025 Gregory L. Magnusson MIT license
#
# drAIML provider layer — now consumes mindX's LLM provider layer.
#
# The SDK-specific handlers (OpenAI / Groq / Together via `requests`) have been
# gutted. Every cloud provider is now routed through mindX's
# `llm.llm_factory.create_llm_handler`, which gives drAIML the full mindX stack
# for free: 11+ providers, free-tier routing, rate limiting, and the provider
# registry — without drAIML carrying any provider SDKs of its own.
#
# drAIML keeps ONLY its domain layer (hippocratic / socratic / medical patterns
# / oath / prompt). The "brain" is mindX.
#
# mindX must be importable. Point at it with MINDX_HOME (defaults to
# /home/hacker/mindX) and run drAIML where mindX's dependencies are available
# (e.g. mindX's .mindx_env venv, or a venv with mindX installed).

import os
import sys
import asyncio
import threading
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from logger import get_logger

# --------------------------------------------------------------------------- #
# mindX bridge plumbing
# --------------------------------------------------------------------------- #

_MINDX_DEFAULT_HOME = "/home/hacker/mindX"
_mindx_ready = False


def _ensure_mindx_on_path() -> str:
    """Put mindX on sys.path (idempotent). Returns the resolved mindX home."""
    global _mindx_ready
    home = os.getenv("MINDX_HOME", _MINDX_DEFAULT_HOME)
    if not _mindx_ready:
        if home not in sys.path:
            sys.path.insert(0, home)
        _mindx_ready = True
    return home


# --------------------------------------------------------------------------- #
# Provider mode: "mindx" (route via mindX) vs "direct" (drAIML's own API call).
#
# The client chooses with DRAIML_PROVIDER_MODE = auto | mindx | direct
# (default "auto" = use mindX if importable, else fall back to drAIML's own
# direct API ingestion). Can also be set per-handler via the `mode=` kwarg.
# This keeps drAIML usable STANDALONE against the client's own API keys even
# when mindX is absent.
# --------------------------------------------------------------------------- #

# OpenAI-compatible /chat/completions endpoints for direct (mindX-free) calls.
_DIRECT_ENDPOINTS = {
    "openai": "https://api.openai.com/v1/chat/completions",
    "together": "https://api.together.xyz/v1/chat/completions",
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "mistral": "https://api.mistral.ai/v1/chat/completions",
}

_PROVIDER_ENV = {
    "openai": "OPENAI_API_KEY",
    "together": "TOGETHER_API_KEY",
    "groq": "GROQ_API_KEY",
    "mistral": "MISTRAL_API_KEY",
}


def _mindx_available() -> bool:
    """True if mindX's provider layer can be imported (cheap — no heavy import)."""
    try:
        import importlib.util
        _ensure_mindx_on_path()
        return importlib.util.find_spec("llm.llm_factory") is not None
    except Exception:
        return False


def _run(coro):
    """Run an async coroutine from drAIML's synchronous (Streamlit) context.

    Handles both the common case (no running loop) and the rare case where a
    loop is already running in this thread (run the coroutine on its own
    thread + loop).
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    result: Dict[str, object] = {}

    def _runner():
        result["value"] = asyncio.run(coro)

    t = threading.Thread(target=_runner, daemon=True)
    t.start()
    t.join()
    return result.get("value")


def load_system_prompt() -> str:
    """Load drAIML's medical system prompt from file."""
    try:
        with open("prompt.txt", "r", encoding="utf-8") as f:
            return f.read().strip()
    except Exception as e:
        logging_logger = get_logger("chatter")
        logging_logger.error(f"Error loading system prompt: {e}")
        return "You are a medical AI assistant. Please provide accurate and helpful medical information."


# --------------------------------------------------------------------------- #
# mindX-backed provider base
# --------------------------------------------------------------------------- #

class MindXProvider:
    """Base handler that routes generation through mindX's llm_factory.

    Subclasses set `provider_name` / `default_model`. The public API
    (`select_model`, `generate_response`, `list_models`, `get_last_error`) is
    kept identical to the old SDK handlers so draiml.py needs no rewrite.
    """

    provider_name: Optional[str] = None
    default_model: Optional[str] = None
    _MODELS: List[Dict] = []

    def __init__(self, api_key: Optional[str] = None, mode: Optional[str] = None):
        _ensure_mindx_on_path()
        self.api_key = api_key  # optional; mindX resolves from env/vault if None
        self.selected_model = self.default_model
        self.system_prompt = load_system_prompt()
        self.logger = get_logger(self.provider_name or "mindx")
        self.last_error: Optional[str] = None
        self._mode_override = mode  # None -> DRAIML_PROVIDER_MODE / auto

    # -- mode --------------------------------------------------------------- #
    def _mode(self) -> str:
        """Resolve "mindx" vs "direct" for this call."""
        m = (self._mode_override or os.getenv("DRAIML_PROVIDER_MODE", "auto")).lower()
        if m == "auto":
            return "mindx" if _mindx_available() else "direct"
        return m

    # -- model selection ---------------------------------------------------- #
    def select_model(self, model_id: str) -> bool:
        self.selected_model = model_id
        self.logger.info(f"Model selected: {model_id}")
        return True

    def list_models(self) -> List[Dict]:
        return list(self._MODELS)

    def get_last_error(self) -> Optional[str]:
        return self.last_error

    # -- generation --------------------------------------------------------- #
    def _resolve(self) -> Tuple[Optional[str], Optional[str]]:
        """Return (provider_name, model_name) to hand to the mindX factory."""
        return self.provider_name, self.selected_model

    def generate_response(self, prompt: str) -> str:
        if self._mode() == "direct":
            return self._direct_generate(prompt)
        try:
            text = _run(self._agenerate(prompt))
            if text is None:
                self.last_error = "empty response from provider"
                return "Error generating response: empty response from provider"
            return text
        except Exception as e:
            self.last_error = str(e)
            self.logger.error(f"{self.provider_name} Error: {e}")
            return f"Error generating response: {str(e)}"

    def _direct_generate(self, prompt: str) -> str:
        """drAIML's OWN API ingestion — no mindX. OpenAI-compatible REST call
        using the client's stored API key. Lets drAIML run fully standalone."""
        import requests

        provider, model = self._resolve()
        url = _DIRECT_ENDPOINTS.get(provider or "")
        if not url:
            return (
                f"Error: direct mode is not available for provider '{provider}'. "
                "Use a concrete provider (OpenAI/Together/Groq/Mistral) or run "
                "with mindX available for Free Tier / Ollama routing."
            )
        key = self.api_key or os.getenv(_PROVIDER_ENV.get(provider, ""), "")
        if not key:
            self.last_error = f"no API key for {provider}"
            return f"Error: {provider} API key not found (direct mode)."
        try:
            resp = requests.post(
                url,
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": self.system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    "max_tokens": 1000,
                    "temperature": 0.7,
                },
                timeout=60,
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]
        except Exception as e:
            self.last_error = str(e)
            self.logger.error(f"{provider} direct Error: {e}")
            return f"Error generating response: {str(e)}"

    async def _agenerate(self, prompt: str) -> Optional[str]:
        try:
            from llm.llm_factory import create_llm_handler
        except Exception as e:  # mindX not importable
            self.last_error = str(e)
            home = os.getenv("MINDX_HOME", _MINDX_DEFAULT_HOME)
            return (
                "Error: mindX provider layer is not importable "
                f"(MINDX_HOME={home}). Run drAIML where mindX and its "
                f"dependencies are available. Detail: {e}"
            )

        provider, model = self._resolve()
        if not provider:
            return "Error: no free-tier provider available (no API keys set and no local Ollama)."

        handler = await create_llm_handler(
            provider_name=provider,
            model_name=model,
            api_key=self.api_key,
        )
        full_prompt = f"{self.system_prompt}\n\n{prompt}" if self.system_prompt else prompt
        return await handler.generate_text(
            prompt=full_prompt,
            model=model or handler.model_name_for_api,
            max_tokens=1000,
            temperature=0.7,
        )


# --------------------------------------------------------------------------- #
# Concrete providers (names preserved for backward compatibility)
# --------------------------------------------------------------------------- #

class GPT4o(MindXProvider):
    """OpenAI — routed through mindX."""
    provider_name = "openai"
    default_model = "gpt-4o"
    _MODELS = [
        {"id": "gpt-4o", "name": "GPT-4o", "type": "chat", "tokens": 128000, "developer": "OpenAI"},
        {"id": "gpt-4", "name": "GPT-4", "type": "chat", "tokens": 8192, "developer": "OpenAI"},
        {"id": "gpt-3.5-turbo", "name": "GPT-3.5 Turbo", "type": "chat", "tokens": 16385, "developer": "OpenAI"},
    ]


class GroqModel(MindXProvider):
    """Groq — routed through mindX (free tier)."""
    provider_name = "groq"
    default_model = "llama-3.3-70b-versatile"
    _MODELS = [
        {"id": "llama-3.3-70b-versatile", "name": "LLaMA 3.3 70B Versatile", "type": "chat", "tokens": 8192, "developer": "Meta"},
        {"id": "mixtral-8x7b-32768", "name": "Mixtral-8x7B", "type": "chat", "tokens": 32768, "developer": "Mistral"},
    ]


class TogetherModel(MindXProvider):
    """Together AI — routed through mindX. Defaults to a FREE endpoint."""
    provider_name = "together"
    default_model = "meta-llama/Llama-3.3-70B-Instruct-Turbo-Free"
    _MODELS = [
        {"id": "meta-llama/Llama-3.3-70B-Instruct-Turbo-Free", "name": "LLaMA 3.3 70B (Free)", "type": "chat", "tokens": 8192, "developer": "Meta"},
        {"id": "mistralai/Mixtral-8x7B-Instruct-v0.1", "name": "Mixtral-8x7B-Instruct", "type": "chat", "tokens": 32768, "developer": "Mistral"},
    ]


class MistralModel(MindXProvider):
    """Mistral La Plateforme — routed through mindX (free tier available)."""
    provider_name = "mistral"
    default_model = "mistral-small-latest"
    _MODELS = [
        {"id": "mistral-small-latest", "name": "Mistral Small (Free)", "type": "chat", "tokens": 32000, "developer": "Mistral"},
        {"id": "open-mistral-nemo", "name": "Mistral Nemo (Free)", "type": "chat", "tokens": 128000, "developer": "Mistral"},
        {"id": "mistral-large-latest", "name": "Mistral Large", "type": "chat", "tokens": 128000, "developer": "Mistral"},
    ]


class FreeTierModel(MindXProvider):
    """Auto free-tier — let mindX choose an available free provider+model.

    Uses mindX's `select_free_tier_provider`, which routes to a local/cloud
    Ollama model or a keyed free provider (Gemini/Mistral/Together) depending on
    what is available in the environment.
    """
    provider_name = "free"
    default_model = None
    _MODELS = [
        {"id": "auto", "name": "Auto (best available free)", "type": "chat", "tokens": "variable", "developer": "mindX"},
    ]

    def __init__(self, api_key: Optional[str] = None, task_kind: str = "agentic_general",
                 mode: Optional[str] = None):
        super().__init__(api_key, mode=mode)
        self.task_kind = task_kind
        self.resolved: Tuple[Optional[str], Optional[str]] = (None, None)

    def _resolve(self) -> Tuple[Optional[str], Optional[str]]:
        try:
            from llm.llm_factory import select_free_tier_provider
        except Exception as e:
            self.last_error = str(e)
            return None, None
        prov, model = select_free_tier_provider(self.task_kind)
        self.resolved = (prov, model)
        if prov:
            self.logger.info(f"Free tier resolved to provider={prov} model={model}")
        return prov, model


# --------------------------------------------------------------------------- #
# Ollama — stays LOCAL (the private/offline consultation path).
# Not an SDK being gutted; this is stdlib subprocess against a local daemon.
# --------------------------------------------------------------------------- #

class OllamaHandler:
    """Ollama local model handler (private consultation — no data leaves host)."""

    def __init__(self):
        self.logger = get_logger("ollama")
        self.selected_model = None
        self.last_error = None
        self.system_prompt = load_system_prompt()

    def check_installation(self) -> bool:
        try:
            result = subprocess.run(["ollama", "list"], capture_output=True, text=True)
            return result.returncode == 0
        except Exception as e:
            self.last_error = str(e)
            self.logger.error(f"Ollama installation check failed: {e}")
            return False

    def list_models(self) -> List[str]:
        try:
            result = subprocess.run(["ollama", "list"], capture_output=True, text=True)
            if result.returncode == 0:
                models = []
                for line in result.stdout.split("\n")[1:]:  # Skip header
                    if line.strip():
                        models.append(line.split()[0])
                return models
            return []
        except Exception as e:
            self.last_error = str(e)
            self.logger.error(f"Error listing Ollama models: {e}")
            return []

    def select_model(self, model_name: str) -> bool:
        try:
            if model_name in self.list_models():
                self.selected_model = model_name
                self.logger.info(f"Model selected: {model_name}")
                return True
            self.last_error = f"Model {model_name} not found"
            return False
        except Exception as e:
            self.last_error = str(e)
            self.logger.error(f"Error selecting Ollama model: {e}")
            return False

    def generate_response(self, prompt: str) -> str:
        if not self.selected_model:
            return "No model selected"
        try:
            cmd = [
                "ollama", "run", self.selected_model,
                f"{self.system_prompt}\n\nUser: {prompt}\nAssistant:",
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode == 0:
                return result.stdout.strip()
            self.last_error = result.stderr
            return f"Error: {result.stderr}"
        except Exception as e:
            self.last_error = str(e)
            self.logger.error(f"Ollama Error: {e}")
            return f"Error generating response: {str(e)}"

    def get_last_error(self) -> Optional[str]:
        return self.last_error

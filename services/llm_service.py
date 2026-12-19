"""Local Ollama LLM service using a single shared ChatOllama instance."""

from typing import Any, Optional
import threading
import requests
from langchain_ollama import ChatOllama

from config import get_settings


class LLMConnectionError(RuntimeError):
    """Raised when Ollama is unreachable or the requested model is unavailable."""


class LLMService:
    """Manages a single shared CPU-friendly ChatOllama instance across all agents."""

    _lock = threading.Lock()
    _instance: Optional[ChatOllama] = None
    _active_model_name: Optional[str] = None
    _active_base_url: Optional[str] = None
    _active_temperature: Optional[float] = None

    def __init__(self, base_url: Optional[str] = None, default_model: Optional[str] = None) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.default_model = default_model or settings.ollama_default_model
        self.fallback_model = settings.ollama_fallback_model
        self.temperature = settings.ollama_temperature
        self.num_ctx = settings.ollama_num_ctx

    def check_connection(self, timeout: float = 3.0) -> dict[str, Any]:
        """Check whether the Ollama server is reachable and list installed models."""
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=timeout)
            resp.raise_for_status()
            data = resp.json()
            models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            return {
                "connected": True,
                "base_url": self.base_url,
                "models": models,
                "error": None,
            }
        except requests.exceptions.ConnectionError:
            return {
                "connected": False,
                "base_url": self.base_url,
                "models": [],
                "error": (
                    f"Cannot connect to Ollama at {self.base_url}. "
                    "Please make sure Ollama is installed and running (e.g., run 'ollama serve' or open the Ollama app)."
                ),
            }
        except Exception as exc:
            return {
                "connected": False,
                "base_url": self.base_url,
                "models": [],
                "error": f"Ollama health check failed: {exc}",
            }

    def resolve_model_name(self, preferred_model: Optional[str] = None) -> str:
        """Pick the requested model if installed, otherwise fallback or raise a clear error."""
        target = preferred_model or self.default_model
        status = self.check_connection()
        if not status["connected"]:
            raise LLMConnectionError(status["error"])

        installed = status["models"]
        if not installed:
            raise LLMConnectionError(
                "Ollama is running, but no models are installed. "
                f"Run 'ollama pull {self.default_model}' in a terminal first."
            )

        # Exact match or tag-prefix match (e.g. 'qwen2.5:1.5b' matches 'qwen2.5:1.5b')
        if target in installed:
            return target
        if self.fallback_model in installed:
            return self.fallback_model
        # If using the default model and neither default nor fallback is pulled yet,
        # use the first installed local model so beginners can run immediately.
        if preferred_model is None or preferred_model == self.default_model:
            return installed[0]
        raise LLMConnectionError(
            f"Model '{target}' is not installed in Ollama. "
            f"Installed models: {', '.join(installed)}. "
            f"Run 'ollama pull {target}' or choose an installed model in Settings."
        )

    def get_llm(self, model_name: Optional[str] = None) -> ChatOllama:
        """Return the single shared ChatOllama instance, creating or refreshing only if needed."""
        resolved_model = self.resolve_model_name(model_name)
        with self._lock:
            needs_new = (
                LLMService._instance is None
                or LLMService._active_model_name != resolved_model
                or LLMService._active_base_url != self.base_url
                or LLMService._active_temperature != self.temperature
            )
            if needs_new:
                LLMService._instance = ChatOllama(
                    model=resolved_model,
                    base_url=self.base_url,
                    temperature=self.temperature,
                    num_ctx=self.num_ctx,
                )
                LLMService._active_model_name = resolved_model
                LLMService._active_base_url = self.base_url
                LLMService._active_temperature = self.temperature
            return LLMService._instance

    @classmethod
    def reset_shared_instance(cls) -> None:
        """Release the cached model reference."""
        with cls._lock:
            cls._instance = None
            cls._active_model_name = None

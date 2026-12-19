"""Centralized configuration for AgentOS."""

from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ollama_base_url: str = Field(default="http://127.0.0.1:11434", alias="OLLAMA_BASE_URL")
    ollama_default_model: str = Field(default="qwen2.5:1.5b", alias="OLLAMA_DEFAULT_MODEL")
    ollama_fallback_model: str = Field(default="qwen2.5:0.5b", alias="OLLAMA_FALLBACK_MODEL")
    ollama_temperature: float = Field(default=0.2, alias="OLLAMA_TEMPERATURE")
    ollama_num_ctx: int = Field(default=4096, alias="OLLAMA_NUM_CTX")

    db_path: str = Field(default="database/agentos.db", alias="AGENTOS_DB_PATH")
    checkpoint_db_path: str = Field(
        default="database/checkpoints.db", alias="AGENTOS_CHECKPOINT_DB_PATH"
    )
    output_dir: str = Field(default="outputs", alias="AGENTOS_OUTPUT_DIR")

    max_retries: int = Field(default=2, ge=0, le=5, alias="MAX_RETRIES")
    max_file_size_mb: int = Field(default=5, ge=1, le=50, alias="MAX_FILE_SIZE_MB")

    def resolve_path(self, relative_or_abs: str) -> Path:
        """Resolve a path relative to the agentos project root."""
        p = Path(relative_or_abs)
        if p.is_absolute():
            return p
        return (BASE_DIR / p).resolve()

    @property
    def resolved_db_path(self) -> Path:
        return self.resolve_path(self.db_path)

    @property
    def resolved_checkpoint_db_path(self) -> Path:
        return self.resolve_path(self.checkpoint_db_path)

    @property
    def resolved_output_dir(self) -> Path:
        return self.resolve_path(self.output_dir)


def get_settings() -> Settings:
    """Return a fresh Settings instance."""
    return Settings()

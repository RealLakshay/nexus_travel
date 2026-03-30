from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Ollama (local LLM) ────────────────────────────────────
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "mistral"
    ollama_timeout: float = 300.0
    ollama_max_tokens: int = 8192
    ollama_temperature: float = 0.7

    # ── Groq Cloud LLM ───────────────────────────────────────
    groq_api_key: str = ""
    groq_model: str = "llama-3.1-8b-instant"
    groq_max_tokens: int = 16384
    rate_limit_groq: float = 0.5          # Groq free-tier: ~30 req/min

    # ── HTTP defaults ───────────────────────────────────────
    http_timeout: float = 180.0
    http_max_retries: int = 3
    http_retry_wait_min: float = 1.0
    http_retry_wait_max: float = 30.0

    # ── Per-API rate limits (requests per second) ───────────
    rate_limit_ollama: float = 5.0
    rate_limit_nominatim: float = 1.0
    rate_limit_adsb: float = 2.0
    rate_limit_opensky: float = 1.0
    rate_limit_overpass: float = 0.5
    rate_limit_opentripmap: float = 1.0
    rate_limit_open_meteo: float = 5.0
    rate_limit_frankfurter: float = 5.0

    # ── API keys / config ───────────────────────────────────
    adsb_base_url: str = "https://api.adsb.lol"
    opentripmap_api_key: str = ""
    nominatim_user_agent: str = "NexusTravel/1.0 (academic research)"

    # ── Cache ───────────────────────────────────────────────
    cache_dir: str = ".cache"
    cache_ttl: int = Field(default=86400, description="Default TTL in seconds")

    # ── Logging ─────────────────────────────────────────────
    log_level: str = "INFO"
    log_format: str = Field(
        default="text", description="'text' for dev, 'json' for evaluation"
    )

    # ── Pipeline ────────────────────────────────────────────
    max_iterations: int = 5
    consensus_threshold: float = 0.8
    force_ollama: bool = False  # bypass Groq even when API key is set


settings = Settings()

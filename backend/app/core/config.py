from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path


class Settings(BaseSettings):
    # --- Required secrets ---
    GROQ_API_KEY: str = ""
    DATABASE_URL: str

    # --- AI configuration ---
    AI_MODEL: str = "llama-3.3-70b-versatile"
    GROQ_MODEL: str = ""
    GROQ_FALLBACK_MODELS: list[str] = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]
    MOCK_AI: bool = False

    @property
    def EFFECTIVE_MODEL(self) -> str:
        return self.GROQ_MODEL.strip() or self.AI_MODEL

    @property
    def HAS_REAL_GROQ_KEY(self) -> bool:
        key = self.GROQ_API_KEY.strip()
        if not key:
            return False
        low = key.lower()
        if low.startswith("your_") or low in {"changeme", "placeholder", "replace_me"}:
            return False
        return True

    @property
    def EFFECTIVE_MOCK_AI(self) -> bool:
        return self.MOCK_AI or not self.HAS_REAL_GROQ_KEY

    # --- Token pricing ($ per 1M tokens; 0.0 = auto-lookup by EFFECTIVE_MODEL) ---
    LLM_INPUT_COST_PER_M: float = 0.0
    LLM_OUTPUT_COST_PER_M: float = 0.0

    # --- App configuration ---
    DEBUG: bool = False
    APP_NAME: str = "AI Product Listing QC Agent"
    APP_VERSION: str = "1.0.0"

    # --- CORS ---
    ALLOWED_ORIGINS: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # --- File upload limits ---
    MAX_LISTING_SIZE_BYTES: int = 500_000   # 500 KB
    MAX_SPEC_SIZE_BYTES: int = 500_000      # 500 KB
    MAX_BATCH_SIZE: int = 50

    # --- Routing thresholds ---
    LOW_CONFIDENCE_THRESHOLD: float = 0.70

    # --- Data paths ---
    DATA_DIR: Path = Path(__file__).resolve().parent.parent.parent / "data"

    @property
    def POLICIES_DIR(self) -> Path:
        return self.DATA_DIR / "policies"

    @property
    def CONTENT_POLICY_PATH(self) -> Path:
        return self.POLICIES_DIR / "content_policy.md"

    @property
    def LISTING_RULES_PATH(self) -> Path:
        return self.POLICIES_DIR / "listing_rules.yaml"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

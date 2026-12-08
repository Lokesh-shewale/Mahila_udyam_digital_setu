"""
Sarvam AI Client Configuration.

Loads and validates environment variables for the Sarvam-105B client.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
project_root = Path(__file__).resolve().parents[1]
dotenv_path = project_root / ".env"
load_dotenv(dotenv_path=dotenv_path)


def _get_env(key: str, default: str | None = None) -> str | None:
    """Get environment variable with optional default."""
    value = os.getenv(key, default)
    return value.strip() if value else None


# Required
SARVAM_API_KEY = _get_env("SARVAM_API_KEY")
if not SARVAM_API_KEY:
    raise ValueError(
        "SARVAM_API_KEY is required. Set it in the .env file or environment."
    )

# Optional with defaults
SARVAM_MODEL = _get_env("SARVAM_MODEL", "sarvam-105b")
SARVAM_BASE_URL = _get_env("SARVAM_BASE_URL", "https://api.sarvam.ai/v1").rstrip("/")

# Numeric conversions with defaults
SARVAM_TIMEOUT = float(_get_env("SARVAM_TIMEOUT", "60"))
SARVAM_MAX_RETRIES = int(_get_env("SARVAM_MAX_RETRIES", "3"))
# In sarvam/client.py
from sarvam.config import (
    SARVAM_API_KEY,
    SARVAM_MODEL,
    SARVAM_BASE_URL,
    SARVAM_TIMEOUT,
    SARVAM_MAX_RETRIES,
)

class SarvamClient:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = SARVAM_TIMEOUT,
        max_retries: int = SARVAM_MAX_RETRIES,
    ):
        self.api_key = api_key or SARVAM_API_KEY
        self.base_url = (base_url or SARVAM_BASE_URL).rstrip("/")
        self.model = model or SARVAM_MODEL
        # ...

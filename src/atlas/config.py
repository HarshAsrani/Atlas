"""Local environment configuration for API and Modal scripts."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_API_BASE_URL = os.getenv("OPENAI_API_BASE_URL", "https://api.openai.com").rstrip("/")
OPENAI_API_CHAT_COMPLETIONS_ENDPOINT = os.getenv(
    "OPENAI_API_CHAT_COMPLETIONS_ENDPOINT", "/v1/chat/completions"
).strip("/")
OPENAI_API_URL = f"{OPENAI_API_BASE_URL}/{OPENAI_API_CHAT_COMPLETIONS_ENDPOINT}"
MODAL_PROXY_TOKEN_ID = os.getenv("MODAL_PROXY_TOKEN_ID", "")
MODAL_PROXY_TOKEN_SECRET = os.getenv("MODAL_PROXY_TOKEN_SECRET", "")

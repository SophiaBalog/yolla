import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


@dataclass(frozen=True)
class BotConfig:
    bot_token: str
    api_base_url: str
    bot_api_token: str


def load_config() -> BotConfig:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Не задано TELEGRAM_BOT_TOKEN у .env або змінних оточення.")
    return BotConfig(
        bot_token=token,
        api_base_url=os.getenv("VITE_API_BASE_URL", "http://127.0.0.1:8000/api/v1").strip().rstrip("/"),
        bot_api_token=os.getenv("BOT_API_TOKEN", "").strip(),
    )
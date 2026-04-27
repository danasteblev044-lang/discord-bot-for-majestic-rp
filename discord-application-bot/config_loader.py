import json
import logging
import os
import sys

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

REQUIRED_FIELDS = [
    "guild_id",
    "application_channel_id",
    "log_channel_id",
    "application_category_id",
    "moderator_role_ids",
    "voice_channel_ids",
    "categories",
]


def load_config(path: str = "config.json") -> dict:
    load_dotenv()

    if not os.path.exists(path):
        logger.error(f"Config file not found: {path}")
        sys.exit(1)

    try:
        with open(path, "r", encoding="utf-8") as f:
            config = json.load(f)
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in config file: {e}")
        sys.exit(1)

    # Token: from env or config
    token = os.getenv("BOT_TOKEN") or config.get("token")
    if not token:
        logger.error("Bot token not found. Set BOT_TOKEN in .env or 'token' in config.json")
        sys.exit(1)
    config["token"] = token

    missing = [f for f in REQUIRED_FIELDS if f not in config]
    if missing:
        logger.error(f"Missing required config fields: {missing}")
        sys.exit(1)

    return config

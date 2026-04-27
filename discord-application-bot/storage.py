import json
import logging
import os
from typing import Optional

from models import ApplicationRecord

logger = logging.getLogger(__name__)


class StorageManager:
    def __init__(self, path: str):
        self.path = path
        self._memory: Optional[dict] = None
        if path == ":memory:":
            self._memory = {"applications": {}, "user_applications": {}}
        else:
            os.makedirs(os.path.dirname(path), exist_ok=True) if os.path.dirname(path) else None
            if not os.path.exists(path):
                self._write_raw({"applications": {}, "user_applications": {}})

    def _write_raw(self, data: dict) -> None:
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def load(self) -> dict:
        if self._memory is not None:
            return self._memory
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            logger.error(f"Failed to load storage: {e}")
            return {"applications": {}, "user_applications": {}}

    def save(self, data: dict) -> None:
        if self._memory is not None:
            self._memory = data
            return
        try:
            self._write_raw(data)
        except OSError as e:
            logger.error(f"Failed to save storage: {e}")

    def get_user_applications(self, user_id: int) -> list[dict]:
        data = self.load()
        app_ids = data["user_applications"].get(str(user_id), [])
        result = []
        for app_id in app_ids:
            app = data["applications"].get(app_id)
            if app:
                result.append(app)
        return result

    def get_open_application(self, user_id: int) -> Optional[dict]:
        apps = self.get_user_applications(user_id)
        for app in apps:
            if app["status"] in ("pending", "reviewing"):
                return app
        return None

    def get_application(self, app_id: str) -> Optional[dict]:
        data = self.load()
        return data["applications"].get(app_id)

    def add_application(self, record: ApplicationRecord) -> None:
        data = self.load()
        data["applications"][record.id] = record.to_dict()
        uid = str(record.user_id)
        if uid not in data["user_applications"]:
            data["user_applications"][uid] = []
        if record.id not in data["user_applications"][uid]:
            data["user_applications"][uid].append(record.id)
        self.save(data)

    def update_application(
        self,
        app_id: str,
        status: str,
        moderator_id: Optional[int] = None,
        reason: str = "",
        log_message_id: Optional[int] = None,
    ) -> None:
        data = self.load()
        if app_id not in data["applications"]:
            logger.warning(f"Application {app_id} not found for update")
            return
        data["applications"][app_id]["status"] = status
        if moderator_id is not None:
            data["applications"][app_id]["moderator_id"] = moderator_id
        if reason:
            data["applications"][app_id]["rejection_reason"] = reason
        if log_message_id is not None:
            data["applications"][app_id]["log_message_id"] = log_message_id
        self.save(data)

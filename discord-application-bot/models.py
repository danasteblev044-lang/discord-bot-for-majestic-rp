from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class ApplicationFields:
    game_nick: str
    static: str
    age: str
    recoil: str
    families: str

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "ApplicationFields":
        return cls(
            game_nick=data["game_nick"],
            static=data["static"],
            age=data["age"],
            recoil=data["recoil"],
            families=data["families"],
        )


@dataclass
class ApplicationRecord:
    id: str
    user_id: int
    username: str
    category: str
    created_at: str
    status: str  # pending | reviewing | accepted | rejected
    channel_id: int
    log_message_id: int
    fields: ApplicationFields
    moderator_id: Optional[int] = None
    rejection_reason: Optional[str] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "ApplicationRecord":
        return cls(
            id=data["id"],
            user_id=data["user_id"],
            username=data["username"],
            category=data["category"],
            created_at=data["created_at"],
            status=data["status"],
            channel_id=data["channel_id"],
            log_message_id=data["log_message_id"],
            fields=ApplicationFields.from_dict(data["fields"]),
            moderator_id=data.get("moderator_id"),
            rejection_reason=data.get("rejection_reason"),
        )

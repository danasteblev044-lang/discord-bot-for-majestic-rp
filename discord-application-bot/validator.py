import re


class DataValidator:
    _MARKDOWN_SPECIAL = re.compile(r"([*_`~|\\<>])")

    @staticmethod
    def validate_age(value: str) -> tuple[bool, str]:
        stripped = value.strip()
        try:
            int(stripped)
            return True, stripped
        except ValueError:
            return False, stripped

    @staticmethod
    def sanitize_field(value: str, max_length: int = 1024) -> str:
        return value[:max_length]

    @staticmethod
    def escape_markdown(value: str) -> str:
        return DataValidator._MARKDOWN_SPECIAL.sub(r"\\\1", value)

    @staticmethod
    def is_valid_field(value: str) -> bool:
        return bool(value and value.strip())

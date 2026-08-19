import json
from pathlib import Path
from typing import Any, Dict

LOCALES_DIR = Path(__file__).parent.parent / "locales"


class SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


class LocalizationService:
    def __init__(self, locales_dir: Path = LOCALES_DIR):
        self.locales_dir = locales_dir
        self.translations: Dict[str, Dict[str, str]] = {}
        self.load_locales()

    def load_locales(self) -> None:
        """Load all json locale files from locales_dir."""
        for file_path in self.locales_dir.glob("*.json"):
            lang = file_path.stem
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    self.translations[lang] = json.load(f)
            except Exception as e:
                print(f"Error loading locale file {file_path}: {e}")

    def get(self, key: str, lang: str = "ru", **kwargs: Any) -> str:
        """Get translated text for given key and language, with safe formatting."""
        if lang not in self.translations:
            lang = "ru"

        locale_data = self.translations.get(lang, {})
        fallback_data = self.translations.get("ru", {})

        template = locale_data.get(key, fallback_data.get(key, key))
        if kwargs:
            try:
                return template.format_map(SafeDict(**kwargs))
            except Exception:
                return template
        return template

    def get_status_text(self, status: str, lang: str = "ru") -> str:
        """Get human-readable localized status name."""
        status_key = f"status_{status}"
        return self.get(status_key, lang=lang)


# Singleton instance
i18n = LocalizationService()

from __future__ import annotations

import json
import threading
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_STORE = BASE_DIR / "data" / "user_settings.json"


class SettingsStore:
    """Tiny per-client settings store backed by a single JSON file.

    Keyed by client IP. Not a real database — good enough for a
    single-node app that just needs to remember a user's appliances.
    """

    def __init__(self, path: Path = DEFAULT_STORE) -> None:
        self.path = path
        self._lock = threading.Lock()

    def _read_all(self) -> dict[str, dict]:
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (json.JSONDecodeError, OSError):
            return {}

    def get(self, key: str) -> dict | None:
        with self._lock:
            return self._read_all().get(key)

    def put(self, key: str, settings: dict) -> None:
        with self._lock:
            data = self._read_all()
            data[key] = settings
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self.path)


_store: SettingsStore | None = None


def get_settings_store() -> SettingsStore:
    global _store
    if _store is None:
        _store = SettingsStore()
    return _store

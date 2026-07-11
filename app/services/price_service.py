from __future__ import annotations

import json
from pathlib import Path

from app.models.price_profile import PriceProfile


class PriceService:
    def __init__(self, data_dir: Path | None = None) -> None:
        root = Path(__file__).resolve().parents[2]
        self._data_dir = data_dir or (root / "data")

    def load_test_profile(self) -> PriceProfile:
        path = self._data_dir / "test_prices.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        return PriceProfile.model_validate(raw)

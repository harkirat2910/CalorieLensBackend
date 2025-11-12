from __future__ import annotations
import json
from pathlib import Path
from typing import Tuple, Dict

DATA_DIR = Path(__file__).resolve().parent / "data"
NUTR_DB_PATH = DATA_DIR / "nutrition_db.json"

# nutrition_db.json schema:
# {
#   "<food>": {"kcal_per_100g": 250, "protein_g_per_100g": 12, "fat_g_per_100g": 8, "carb_g_per_100g": 30, "density_g_per_cm3": 0.85}
# }

def _load_db() -> Dict[str, dict]:
    if not NUTR_DB_PATH.exists():
        raise FileNotFoundError(f"Nutrition DB not found at {NUTR_DB_PATH}")
    return json.loads(NUTR_DB_PATH.read_text())

_DB = None

def nutrition_for(name: str, grams: float) -> Tuple[float, float, float, float]:
    """
    Returns tuple: (kcal, protein_g, fat_g, carb_g) for given grams.
    If food not found, uses 'unknown' entry.
    """
    global _DB
    if _DB is None:
        _DB = _load_db()

    entry = _DB.get(name) or _DB.get("unknown", {})
    kcal_per_100g = float(entry.get("kcal_per_100g", 150.0))
    p = float(entry.get("protein_g_per_100g", 5.0))
    f = float(entry.get("fat_g_per_100g", 5.0))
    c = float(entry.get("carb_g_per_100g", 20.0))

    kcal = grams * (kcal_per_100g / 100.0)
    protein = grams * (p / 100.0)
    fat = grams * (f / 100.0)
    carbs = grams * (c / 100.0)
    return round(kcal, 2), round(protein, 2), round(fat, 2), round(carbs, 2)

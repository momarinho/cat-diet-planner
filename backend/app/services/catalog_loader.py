import json
from functools import lru_cache
from pathlib import Path

from app.domain.feeding import calculate_phosphorus_g_per_1000kcal
from app.domain.toxicity import ToxicIngredientRecord
from app.schemas.foods import FoodResponse, FoodSeedItem, ToxicIngredientSeedItem

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@lru_cache
def load_foods_catalog() -> tuple[FoodResponse, ...]:
    raw_items = json.loads((DATA_DIR / "foods.json").read_text(encoding="utf-8"))
    validated = [FoodSeedItem.model_validate(item) for item in raw_items]
    return tuple(
        FoodResponse(
            **item.model_dump(),
            phosphorus_g_per_1000kcal=calculate_phosphorus_g_per_1000kcal(
                item.phosphorus_pct,
                item.kcal_per_100g,
            ),
        )
        for item in validated
    )


@lru_cache
def load_toxic_ingredients_seed() -> tuple[ToxicIngredientSeedItem, ...]:
    raw_items = json.loads((DATA_DIR / "toxic_ingredients.json").read_text(encoding="utf-8"))
    return tuple(ToxicIngredientSeedItem.model_validate(item) for item in raw_items)


@lru_cache
def load_toxic_records() -> tuple[ToxicIngredientRecord, ...]:
    return tuple(
        ToxicIngredientRecord(
            source_key=item.source_key,
            canonical_name=item.canonical_name,
            aliases=tuple(item.aliases),
            severity=item.severity,
            clinical_effects_code=item.clinical_effects_code,
            recommended_action_code=item.recommended_action_code,
            source_name=item.source_name,
            source_url=item.source_url,
        )
        for item in load_toxic_ingredients_seed()
    )


def get_toxic_seed_by_source_key(source_key: str) -> ToxicIngredientSeedItem | None:
    for item in load_toxic_ingredients_seed():
        if item.source_key == source_key:
            return item
    return None

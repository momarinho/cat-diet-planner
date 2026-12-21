import asyncio
import uuid
from decimal import Decimal

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.food import Food, ToxicIngredient
from app.db.session import AsyncSessionLocal
from app.services.catalog_loader import load_foods_catalog, load_toxic_ingredients_seed


def _dec(value: float | None) -> Decimal | None:
    return Decimal(str(value)) if value is not None else None


async def seed_catalog(session: AsyncSession) -> tuple[int, int]:
    foods = load_foods_catalog()
    for item in foods:
        stmt = (
            insert(Food)
            .values(
                id=uuid.uuid4(),
                slug=item.slug,
                name=item.name,
                brand=item.brand,
                category=item.category,
                kcal_per_100g=Decimal(str(item.kcal_per_100g)),
                protein_pct=_dec(item.protein_pct),
                fat_pct=_dec(item.fat_pct),
                fiber_pct=_dec(item.fiber_pct),
                moisture_pct=_dec(item.moisture_pct),
                carb_pct=_dec(item.carb_pct),
                phosphorus_pct=_dec(item.phosphorus_pct),
                sodium_mg_per_100g=_dec(item.sodium_mg_per_100g),
                ingredients_raw=item.ingredients_raw,
                is_complete_balanced=item.is_complete_balanced,
                source_name=item.source_name,
                source_url=item.source_url,
                verified_at=item.verified_at,
                extra_metadata={},
            )
            .on_conflict_do_update(
                index_elements=[Food.slug],
                set_={
                    "name": item.name,
                    "brand": item.brand,
                    "category": item.category,
                    "kcal_per_100g": Decimal(str(item.kcal_per_100g)),
                    "protein_pct": _dec(item.protein_pct),
                    "fat_pct": _dec(item.fat_pct),
                    "fiber_pct": _dec(item.fiber_pct),
                    "moisture_pct": _dec(item.moisture_pct),
                    "carb_pct": _dec(item.carb_pct),
                    "phosphorus_pct": _dec(item.phosphorus_pct),
                    "sodium_mg_per_100g": _dec(item.sodium_mg_per_100g),
                    "ingredients_raw": item.ingredients_raw,
                    "is_complete_balanced": item.is_complete_balanced,
                    "source_name": item.source_name,
                    "source_url": item.source_url,
                    "verified_at": item.verified_at,
                },
            )
        )
        await session.execute(stmt)

    toxics = load_toxic_ingredients_seed()
    for item in toxics:
        stmt_t = (
            insert(ToxicIngredient)
            .values(
                id=uuid.uuid4(),
                source_key=item.source_key,
                canonical_name=item.canonical_name,
                aliases=list(item.aliases),
                severity=item.severity,
                clinical_effects_code=item.clinical_effects_code,
                recommended_action_code=item.recommended_action_code,
                clinical_effects=item.clinical_effects,
                recommended_action=item.recommended_action,
                source_name=item.source_name,
                source_url=item.source_url,
            )
            .on_conflict_do_update(
                index_elements=[ToxicIngredient.canonical_name],
                set_={
                    "source_key": item.source_key,
                    "aliases": list(item.aliases),
                    "severity": item.severity,
                    "clinical_effects_code": item.clinical_effects_code,
                    "recommended_action_code": item.recommended_action_code,
                    "clinical_effects": item.clinical_effects,
                    "recommended_action": item.recommended_action,
                    "source_name": item.source_name,
                    "source_url": item.source_url,
                },
            )
        )
        await session.execute(stmt_t)

    await session.commit()
    return len(foods), len(toxics)


async def main() -> None:
    async with AsyncSessionLocal() as session:
        food_count, toxic_count = await seed_catalog(session)
    print(f"Seeded {food_count} foods and {toxic_count} toxic ingredients.")


if __name__ == "__main__":
    asyncio.run(main())

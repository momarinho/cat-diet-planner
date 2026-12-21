import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, Date, Index, Numeric, Text, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Food(Base):
    __tablename__ = "foods"
    __table_args__ = (
        CheckConstraint(
            "category IN ('dry', 'wet', 'therapeutic', 'natural', 'treat')",
            name="ck_foods_category",
        ),
        CheckConstraint("kcal_per_100g > 0", name="ck_foods_kcal_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    brand: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    kcal_per_100g: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    protein_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    fat_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    fiber_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    moisture_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    carb_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    phosphorus_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 3), nullable=True)
    sodium_mg_per_100g: Mapped[Decimal | None] = mapped_column(Numeric(7, 2), nullable=True)
    ingredients_raw: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_complete_balanced: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    source_name: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    extra_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )


class ToxicIngredient(Base):
    __tablename__ = "toxic_ingredients"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('blocked_critical', 'blocked_high', 'caution')",
            name="ck_toxic_severity",
        ),
        Index("idx_toxic_aliases_gin", "aliases", postgresql_using="gin"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_key: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    canonical_name: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    aliases: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    severity: Mapped[str] = mapped_column(Text, nullable=False)
    clinical_effects_code: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action_code: Mapped[str] = mapped_column(Text, nullable=False)
    clinical_effects: Mapped[dict[str, str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    recommended_action: Mapped[dict[str, str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    source_name: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)

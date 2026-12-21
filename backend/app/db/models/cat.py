import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.plan import DietPlan


class Cat(Base):
    __tablename__ = "cats"
    __table_args__ = (
        CheckConstraint("sex IN ('male', 'female', 'unknown')", name="ck_cats_sex"),
        CheckConstraint("age_months BETWEEN 1 AND 240", name="ck_cats_age_months"),
        CheckConstraint("weight_kg BETWEEN 0.5 AND 20.0", name="ck_cats_weight_kg"),
        CheckConstraint(
            "ideal_weight_kg IS NULL OR (ideal_weight_kg BETWEEN 0.5 AND 20.0)",
            name="ck_cats_ideal_weight_kg",
        ),
        CheckConstraint("bcs IS NULL OR (bcs BETWEEN 1 AND 9)", name="ck_cats_bcs"),
        CheckConstraint(
            "activity_level IN ('sedentary', 'moderate', 'active')",
            name="ck_cats_activity_level",
        ),
        CheckConstraint(
            "life_stage IN ('kitten_young', 'kitten_older', 'adult', 'senior')",
            name="ck_cats_life_stage",
        ),
        CheckConstraint(
            "goal IN ('maintenance', 'loss', 'gain', 'recovery', 'senior_support')",
            name="ck_cats_goal",
        ),
        CheckConstraint(
            "preferred_meals_per_day BETWEEN 2 AND 6",
            name="ck_cats_preferred_meals",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    avatar_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    sex: Mapped[str] = mapped_column(Text, nullable=False, server_default="unknown")
    breed: Mapped[str | None] = mapped_column(Text, nullable=True)
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    age_months: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    weight_kg: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    ideal_weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    bcs: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    neutered: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    activity_level: Mapped[str] = mapped_column(Text, nullable=False, server_default="moderate")
    life_stage: Mapped[str] = mapped_column(Text, nullable=False, server_default="adult")
    goal: Mapped[str] = mapped_column(Text, nullable=False, server_default="maintenance")
    clinical_conditions: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")
    )
    restrictions: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")
    )
    preferred_meals_per_day: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default="3"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    weight_records: Mapped[list["WeightRecord"]] = relationship(
        back_populates="cat",
        cascade="all, delete-orphan",
    )
    diet_plans: Mapped[list["DietPlan"]] = relationship(
        back_populates="cat",
        cascade="all, delete-orphan",
    )


class WeightRecord(Base):
    __tablename__ = "weight_records"
    __table_args__ = (
        CheckConstraint("weight_kg BETWEEN 0.5 AND 20.0", name="ck_weight_records_weight_kg"),
        CheckConstraint(
            "clinical_alert_level IN ('none', 'watch', 'moderate', 'high')",
            name="ck_weight_records_alert_level",
        ),
        Index("idx_weight_records_cat_date", "cat_id", text("recorded_at DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cat_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cats.id", ondelete="CASCADE"),
        nullable=False,
    )
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    weight_kg: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    context: Mapped[str | None] = mapped_column(Text, nullable=True)
    appetite: Mapped[str | None] = mapped_column(Text, nullable=True)
    stool: Mapped[str | None] = mapped_column(Text, nullable=True)
    vomit: Mapped[str | None] = mapped_column(Text, nullable=True)
    energy: Mapped[str | None] = mapped_column(Text, nullable=True)
    clinical_alert_level: Mapped[str] = mapped_column(Text, nullable=False, server_default="none")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    cat: Mapped[Cat] = relationship(back_populates="weight_records")

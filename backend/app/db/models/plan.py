import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.cat import Cat


class DietPlan(Base):
    __tablename__ = "diet_plans"
    __table_args__ = (
        Index(
            "uq_active_plan_per_cat",
            "cat_id",
            unique=True,
            postgresql_where=text("is_active"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cat_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cats.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    current_revision_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "diet_plan_revisions.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_diet_plans_current_revision",
        ),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    cat: Mapped["Cat"] = relationship(back_populates="diet_plans")
    revisions: Mapped[list["DietPlanRevision"]] = relationship(
        back_populates="plan",
        foreign_keys="DietPlanRevision.plan_id",
        order_by="DietPlanRevision.revision_number.desc()",
        cascade="all, delete-orphan",
    )


class DietPlanRevision(Base):
    __tablename__ = "diet_plan_revisions"
    __table_args__ = (
        UniqueConstraint("plan_id", "revision_number", name="uq_plan_revision_number"),
        CheckConstraint("target_kcal_per_day > 0", name="ck_revision_target_kcal_positive"),
        CheckConstraint("meals_per_day BETWEEN 2 AND 6", name="ck_revision_meals_per_day"),
        CheckConstraint(
            "actor_type IN ('user', 'assistant', 'rollback')",
            name="ck_revision_actor_type",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("diet_plans.id", ondelete="CASCADE"),
        nullable=False,
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    target_kcal_per_day: Mapped[Decimal] = mapped_column(Numeric(7, 2), nullable=False)
    rer_kcal: Mapped[Decimal] = mapped_column(Numeric(7, 2), nullable=False)
    der_factor: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)
    calculation_meta: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    meals_per_day: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    safety_warnings: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    change_reason: Mapped[str] = mapped_column(Text, nullable=False)
    actor_type: Mapped[str] = mapped_column(Text, nullable=False, server_default="user")
    reverted_from_revision_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("diet_plan_revisions.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    plan: Mapped[DietPlan] = relationship(
        back_populates="revisions",
        foreign_keys=[plan_id],
    )

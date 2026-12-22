import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FeedingLog(Base):
    __tablename__ = "feeding_logs"
    __table_args__ = (
        CheckConstraint("meal_number BETWEEN 1 AND 6", name="ck_feeding_logs_meal_number"),
        CheckConstraint("served_grams > 0", name="ck_feeding_logs_served_positive"),
        CheckConstraint(
            "leftover_grams >= 0 AND leftover_grams <= served_grams",
            name="ck_feeding_logs_leftover_range",
        ),
        CheckConstraint(
            "appetite_note IS NULL OR appetite_note IN "
            "('enthusiastic', 'normal', 'reduced', 'refused')",
            name="ck_feeding_logs_appetite_note",
        ),
        Index("idx_feeding_logs_cat_date", "cat_id", "log_date", "meal_number"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cat_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cats.id", ondelete="CASCADE"),
        nullable=False,
    )
    plan_revision_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("diet_plan_revisions.id", ondelete="SET NULL"),
        nullable=True,
    )
    log_date: Mapped[date] = mapped_column(Date, nullable=False)
    meal_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    food_slug: Mapped[str | None] = mapped_column(Text, nullable=True)
    food_name: Mapped[str] = mapped_column(Text, nullable=False)
    kcal_per_100g: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    served_grams: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    leftover_grams: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, server_default="0"
    )
    appetite_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

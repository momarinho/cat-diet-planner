"""Initial schema for CatDiet Planner (domain, plans, hybrid RAG, assistant runs).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-21
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    op.create_table(
        "cats",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("sex", sa.Text(), nullable=False, server_default="unknown"),
        sa.Column("breed", sa.Text(), nullable=True),
        sa.Column("birth_date", sa.Date(), nullable=True),
        sa.Column("age_months", sa.SmallInteger(), nullable=False),
        sa.Column("weight_kg", sa.Numeric(5, 2), nullable=False),
        sa.Column("ideal_weight_kg", sa.Numeric(5, 2), nullable=True),
        sa.Column("bcs", sa.SmallInteger(), nullable=True),
        sa.Column("neutered", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("activity_level", sa.Text(), nullable=False, server_default="moderate"),
        sa.Column("life_stage", sa.Text(), nullable=False, server_default="adult"),
        sa.Column("goal", sa.Text(), nullable=False, server_default="maintenance"),
        sa.Column(
            "clinical_conditions",
            postgresql.ARRAY(sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::text[]"),
        ),
        sa.Column(
            "restrictions",
            postgresql.ARRAY(sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::text[]"),
        ),
        sa.Column("preferred_meals_per_day", sa.SmallInteger(), nullable=False, server_default="3"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("sex IN ('male', 'female', 'unknown')", name="ck_cats_sex"),
        sa.CheckConstraint("age_months BETWEEN 1 AND 240", name="ck_cats_age_months"),
        sa.CheckConstraint("weight_kg BETWEEN 0.5 AND 20.0", name="ck_cats_weight_kg"),
        sa.CheckConstraint(
            "ideal_weight_kg IS NULL OR (ideal_weight_kg BETWEEN 0.5 AND 20.0)",
            name="ck_cats_ideal_weight_kg",
        ),
        sa.CheckConstraint("bcs IS NULL OR (bcs BETWEEN 1 AND 9)", name="ck_cats_bcs"),
        sa.CheckConstraint(
            "activity_level IN ('sedentary', 'moderate', 'active')",
            name="ck_cats_activity_level",
        ),
        sa.CheckConstraint(
            "life_stage IN ('kitten_young', 'kitten_older', 'adult', 'senior')",
            name="ck_cats_life_stage",
        ),
        sa.CheckConstraint(
            "goal IN ('maintenance', 'loss', 'gain', 'recovery', 'senior_support')",
            name="ck_cats_goal",
        ),
        sa.CheckConstraint(
            "preferred_meals_per_day BETWEEN 2 AND 6",
            name="ck_cats_preferred_meals",
        ),
    )

    op.create_table(
        "weight_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "cat_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("cats.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("weight_kg", sa.Numeric(5, 2), nullable=False),
        sa.Column("context", sa.Text(), nullable=True),
        sa.Column("appetite", sa.Text(), nullable=True),
        sa.Column("stool", sa.Text(), nullable=True),
        sa.Column("vomit", sa.Text(), nullable=True),
        sa.Column("energy", sa.Text(), nullable=True),
        sa.Column("clinical_alert_level", sa.Text(), nullable=False, server_default="none"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint("weight_kg BETWEEN 0.5 AND 20.0", name="ck_weight_records_weight_kg"),
        sa.CheckConstraint(
            "clinical_alert_level IN ('none', 'watch', 'moderate', 'high')",
            name="ck_weight_records_alert_level",
        ),
    )
    op.create_index(
        "idx_weight_records_cat_date",
        "weight_records",
        ["cat_id", sa.text("recorded_at DESC")],
    )

    op.create_table(
        "foods",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("slug", sa.Text(), nullable=False, unique=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("brand", sa.Text(), nullable=True),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("kcal_per_100g", sa.Numeric(6, 2), nullable=False),
        sa.Column("protein_pct", sa.Numeric(5, 2), nullable=True),
        sa.Column("fat_pct", sa.Numeric(5, 2), nullable=True),
        sa.Column("fiber_pct", sa.Numeric(5, 2), nullable=True),
        sa.Column("moisture_pct", sa.Numeric(5, 2), nullable=True),
        sa.Column("carb_pct", sa.Numeric(5, 2), nullable=True),
        sa.Column("phosphorus_pct", sa.Numeric(5, 3), nullable=True),
        sa.Column("sodium_mg_per_100g", sa.Numeric(7, 2), nullable=True),
        sa.Column("ingredients_raw", sa.Text(), nullable=True),
        sa.Column(
            "is_complete_balanced",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("source_name", sa.Text(), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("verified_at", sa.Date(), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.CheckConstraint(
            "category IN ('dry', 'wet', 'therapeutic', 'natural', 'treat')",
            name="ck_foods_category",
        ),
        sa.CheckConstraint("kcal_per_100g > 0", name="ck_foods_kcal_positive"),
    )

    op.create_table(
        "toxic_ingredients",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("source_key", sa.Text(), nullable=False, unique=True),
        sa.Column("canonical_name", sa.Text(), nullable=False, unique=True),
        sa.Column("aliases", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("severity", sa.Text(), nullable=False),
        sa.Column("clinical_effects_code", sa.Text(), nullable=False),
        sa.Column("recommended_action_code", sa.Text(), nullable=False),
        sa.Column(
            "clinical_effects",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "recommended_action",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("source_name", sa.Text(), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "severity IN ('blocked_critical', 'blocked_high', 'caution')",
            name="ck_toxic_severity",
        ),
    )
    op.create_index(
        "idx_toxic_aliases_gin",
        "toxic_ingredients",
        ["aliases"],
        postgresql_using="gin",
    )

    op.create_table(
        "diet_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "cat_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("cats.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("current_revision_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "uq_active_plan_per_cat",
        "diet_plans",
        ["cat_id"],
        unique=True,
        postgresql_where=sa.text("is_active"),
    )

    op.create_table(
        "diet_plan_revisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "plan_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("diet_plans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("target_kcal_per_day", sa.Numeric(7, 2), nullable=False),
        sa.Column("rer_kcal", sa.Numeric(7, 2), nullable=False),
        sa.Column("der_factor", sa.Numeric(4, 2), nullable=False),
        sa.Column("calculation_meta", postgresql.JSONB(), nullable=False),
        sa.Column("meals_per_day", sa.SmallInteger(), nullable=False),
        sa.Column("items", postgresql.JSONB(), nullable=False),
        sa.Column(
            "safety_warnings",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("change_reason", sa.Text(), nullable=False),
        sa.Column("actor_type", sa.Text(), nullable=False, server_default="user"),
        sa.Column(
            "reverted_from_revision_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("diet_plan_revisions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("plan_id", "revision_number", name="uq_plan_revision_number"),
        sa.CheckConstraint("target_kcal_per_day > 0", name="ck_revision_target_kcal_positive"),
        sa.CheckConstraint("meals_per_day BETWEEN 2 AND 6", name="ck_revision_meals_per_day"),
        sa.CheckConstraint(
            "actor_type IN ('user', 'assistant', 'rollback')",
            name="ck_revision_actor_type",
        ),
    )
    op.create_foreign_key(
        "fk_diet_plans_current_revision",
        "diet_plans",
        "diet_plan_revisions",
        ["current_revision_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "knowledge_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("source_key", sa.Text(), nullable=False, unique=True),
        sa.Column("source_org", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("published_year", sa.Integer(), nullable=True),
        sa.Column("version_hash", sa.Text(), nullable=False),
        sa.Column("embedding_model", sa.Text(), nullable=False),
        sa.Column("embedding_dim", sa.Integer(), nullable=False),
        sa.Column(
            "ingested_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "source_org IN ('WSAVA', 'FEDIAF', 'AAFCO', 'TOXICOLOGY', 'FOOD_LABEL')",
            name="ck_knowledge_docs_source_org",
        ),
    )

    op.create_table(
        "knowledge_chunks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("section_title", sa.Text(), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("language", sa.Text(), nullable=False, server_default="pt-BR"),
        sa.Column(
            "tags",
            postgresql.ARRAY(sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::text[]"),
        ),
        sa.Column(
            "tsv",
            postgresql.TSVECTOR(),
            sa.Computed(
                "CASE WHEN language = 'en' "
                "THEN to_tsvector('english', coalesce(section_title, '') || ' ' || content) "
                "ELSE to_tsvector('portuguese', coalesce(section_title, '') || ' ' || content) "
                "END",
                persisted=True,
            ),
            nullable=False,
        ),
        sa.Column("embedding", Vector(768), nullable=False),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_chunk_document_index"),
        sa.CheckConstraint("language IN ('pt-BR', 'en')", name="ck_chunks_language"),
    )
    op.create_index("idx_chunks_tsv_gin", "knowledge_chunks", ["tsv"], postgresql_using="gin")
    op.create_index("idx_chunks_tags_gin", "knowledge_chunks", ["tags"], postgresql_using="gin")
    op.create_index(
        "idx_chunks_embedding_hnsw",
        "knowledge_chunks",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )

    op.create_table(
        "assistant_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "cat_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("cats.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("locale", sa.Text(), nullable=False, server_default="pt-BR"),
        sa.Column("user_message", sa.Text(), nullable=False),
        sa.Column("guardrail_status", sa.Text(), nullable=False),
        sa.Column(
            "tool_calls",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "retrieved_chunks",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("response_payload", postgresql.JSONB(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("model_name", sa.Text(), nullable=False),
        sa.Column("embedding_model", sa.Text(), nullable=False),
        sa.Column("prompt_version", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("locale IN ('pt-BR', 'en')", name="ck_assistant_runs_locale"),
        sa.CheckConstraint(
            "guardrail_status IN ('allowed', 'escalated_vet', 'blocked_injection', 'abstained')",
            name="ck_assistant_runs_guardrail_status",
        ),
    )


def downgrade() -> None:
    op.drop_table("assistant_runs")
    op.drop_index("idx_chunks_embedding_hnsw", table_name="knowledge_chunks")
    op.drop_index("idx_chunks_tags_gin", table_name="knowledge_chunks")
    op.drop_index("idx_chunks_tsv_gin", table_name="knowledge_chunks")
    op.drop_table("knowledge_chunks")
    op.drop_table("knowledge_documents")
    op.drop_constraint("fk_diet_plans_current_revision", "diet_plans", type_="foreignkey")
    op.drop_table("diet_plan_revisions")
    op.drop_index("uq_active_plan_per_cat", table_name="diet_plans")
    op.drop_table("diet_plans")
    op.drop_index("idx_toxic_aliases_gin", table_name="toxic_ingredients")
    op.drop_table("toxic_ingredients")
    op.drop_table("foods")
    op.drop_index("idx_weight_records_cat_date", table_name="weight_records")
    op.drop_table("weight_records")
    op.drop_table("cats")

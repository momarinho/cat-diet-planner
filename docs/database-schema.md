# Schema do Banco de Dados — CatDiet Planner

Banco alvo: **PostgreSQL 17** com extensões:
- `vector` (`pgvector`) para busca vetorial com índice HNSW.
- `pgcrypto` (opcional, ou geração de UUIDv7 na camada Python).

## 1. Visão geral (ER)

```mermaid
erDiagram
    cats ||--o{ weight_records : has
    cats ||--o{ diet_plans : has
    cats ||--o{ assistant_runs : context
    diet_plans ||--o{ diet_plan_revisions : versions
    knowledge_documents ||--o{ knowledge_chunks : splits

    cats {
        uuid id PK
        text name
        numeric weight_kg
        numeric ideal_weight_kg
        smallint bcs
        boolean neutered
        text life_stage
        text goal
        text[] clinical_conditions
    }
    weight_records {
        uuid id PK
        uuid cat_id FK
        timestamptz recorded_at
        numeric weight_kg
        text clinical_alert_level
    }
    foods {
        uuid id PK
        text slug UK
        text category
        numeric kcal_per_100g
        numeric protein_pct
        numeric phosphorus_pct
        boolean is_complete_balanced
    }
    toxic_ingredients {
        uuid id PK
        text canonical_name UK
        text[] aliases
        text severity
    }
    diet_plans {
        uuid id PK
        uuid cat_id FK
        boolean is_active
        uuid current_revision_id
    }
    diet_plan_revisions {
        uuid id PK
        uuid plan_id FK
        int revision_number
        numeric target_kcal_per_day
        jsonb items
        text actor_type
        uuid reverted_from_revision_id
    }
    knowledge_documents {
        uuid id PK
        text source_key UK
        text source_org
        text version_hash
        text embedding_model
    }
    knowledge_chunks {
        uuid id PK
        uuid document_id FK
        text language
        tsvector tsv
        vector embedding
    }
    assistant_runs {
        uuid id PK
        uuid cat_id FK
        text guardrail_status
        jsonb tool_calls
        jsonb retrieved_chunks
    }
```

## 2. Aproveitamento e evolução do legado (`momarinho/cat_diet_planner`)

| Aspecto | Legado (Flutter / Hive) | Novo (PostgreSQL / FastAPI) |
| --- | --- | --- |
| Perfil do gato | `weight`, `idealWeight`, `bcs`, `clinicalConditions` | Mantido e tipado com `CHECK` constraints (`0.5..20.0 kg`, `bcs 1..9`, `age_months 1..240`) |
| Check-in de peso | `weightContext`, `appetite`, `stool`, `vomit`, `energy`, `clinicalAlertLevel` | Mantido em `weight_records` com índice `(cat_id, recorded_at DESC)` |
| Alimentos | `kcalPer100g`, `protein`, `fat`, `fiber`, `moisture`, `carb`, `sodium` | Adicionado **`phosphorus_pct`** (segurança renal), `ingredients_raw`, `is_complete_balanced` e procedência (`source_name`, `source_url`) |
| Cálculo de energia | Fatores empilhados (`loss: 0.8` + `0.92` + nudges) | Fórmula transparente e única, gravada em `calculation_meta` (JSONB) |
| Auditoria / rollback | Log local mutável em Hive | **Revisões imutáveis (`diet_plan_revisions`)**: rollback sempre cria revisão `N+1` |

## 3. Tabelas de domínio

### `cats`
| Coluna | Tipo | Regras / Observações |
| --- | --- | --- |
| `id` | `UUID` | PK |
| `name` | `TEXT` | `NOT NULL` |
| `sex` | `TEXT` | `male` \| `female` \| `unknown` |
| `breed` | `TEXT` | Nullable |
| `birth_date` | `DATE` | Nullable |
| `age_months` | `INT` | `CHECK (age_months BETWEEN 1 AND 240)` |
| `weight_kg` | `NUMERIC(5,2)` | `NOT NULL CHECK (weight_kg BETWEEN 0.5 AND 20.0)` |
| `ideal_weight_kg` | `NUMERIC(5,2)` | Nullable, `CHECK (ideal_weight_kg BETWEEN 0.5 AND 20.0)` |
| `bcs` | `SMALLINT` | Nullable, `CHECK (bcs BETWEEN 1 AND 9)` |
| `neutered` | `BOOLEAN` | `NOT NULL` |
| `activity_level` | `TEXT` | `sedentary` \| `moderate` \| `active` |
| `life_stage` | `TEXT` | `kitten_young` \| `kitten_older` \| `adult` \| `senior` |
| `goal` | `TEXT` | `maintenance` \| `loss` \| `gain` \| `recovery` \| `senior_support` |
| `clinical_conditions` | `TEXT[]` | Default `'{}'` (ex.: `['ckd', 'diabetes', 'urinary']`) |
| `restrictions` | `TEXT[]` | Default `'{}'` (ex.: alergias/intolerâncias) |
| `preferred_meals_per_day` | `SMALLINT` | Default `3`, `CHECK (preferred_meals_per_day BETWEEN 2 AND 6)` |
| `notes` | `TEXT` | Nullable |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` |

### `weight_records`
| Coluna | Tipo | Regras / Observações |
| --- | --- | --- |
| `id` | `UUID` | PK |
| `cat_id` | `UUID` | FK → `cats.id` `ON DELETE CASCADE` |
| `recorded_at` | `TIMESTAMPTZ` | `NOT NULL` |
| `weight_kg` | `NUMERIC(5,2)` | `NOT NULL CHECK (weight_kg BETWEEN 0.5 AND 20.0)` |
| `context` | `TEXT` | Nullable (`fasting`, `after_meal`, `different_scale`) |
| `appetite` | `TEXT` | Nullable (`normal`, `reduced`, `poor`, `high`) |
| `stool` | `TEXT` | Nullable (`normal`, `soft`, `hard`, `diarrhea`, `none`) |
| `vomit` | `TEXT` | Nullable (`none`, `occasional`, `frequent`) |
| `energy` | `TEXT` | Nullable (`low`, `normal`, `high`) |
| `clinical_alert_level` | `TEXT` | `none` \| `watch` \| `moderate` \| `high` |
| `notes` | `TEXT` | Nullable |

- Índice: `CREATE INDEX idx_weight_records_cat_date ON weight_records (cat_id, recorded_at DESC);`

### `foods`
| Coluna | Tipo | Regras / Observações |
| --- | --- | --- |
| `id` | `UUID` | PK |
| `slug` | `TEXT` | `UNIQUE NOT NULL` |
| `name` | `TEXT` | `NOT NULL` |
| `brand` | `TEXT` | Nullable |
| `category` | `TEXT` | `dry` \| `wet` \| `therapeutic` \| `natural` \| `treat` |
| `kcal_per_100g` | `NUMERIC(6,2)` | `NOT NULL CHECK (kcal_per_100g > 0)` |
| `protein_pct` | `NUMERIC(5,2)` | Nullable |
| `fat_pct` | `NUMERIC(5,2)` | Nullable |
| `fiber_pct` | `NUMERIC(5,2)` | Nullable |
| `moisture_pct` | `NUMERIC(5,2)` | Nullable |
| `carb_pct` | `NUMERIC(5,2)` | Nullable |
| `phosphorus_pct` | `NUMERIC(5,3)` | Nullable (exibição em g/1000 kcal calculada na camada de domínio) |
| `sodium_mg_per_100g` | `NUMERIC(7,2)` | Nullable |
| `ingredients_raw` | `TEXT` | Nullable (base para checagem determinística de tóxicos) |
| `is_complete_balanced` | `BOOLEAN` | `NOT NULL DEFAULT true` |
| `source_name` | `TEXT` | `NOT NULL` |
| `source_url` | `TEXT` | Nullable |
| `verified_at` | `DATE` | Nullable |
| `metadata` | `JSONB` | Default `'{}'` |

### `toxic_ingredients`
| Coluna | Tipo | Regras / Observações |
| --- | --- | --- |
| `id` | `UUID` | PK |
| `canonical_name` | `TEXT` | `UNIQUE NOT NULL` (ex.: `onion`, `garlic`, `grape`, `lily`, `chocolate`, `xylitol`) |
| `aliases` | `TEXT[]` | `NOT NULL` (sinônimos normalizados `pt-BR` e `en`) |
| `severity` | `TEXT` | `blocked_critical` \| `blocked_high` \| `caution` |
| `clinical_effects_code` | `TEXT` | Chave i18n estável + texto de apoio |
| `recommended_action_code` | `TEXT` | Chave i18n estável + texto de apoio |
| `source_name` | `TEXT` | `NOT NULL` |
| `source_url` | `TEXT` | Nullable |

- Índice: `CREATE INDEX idx_toxic_aliases_gin ON toxic_ingredients USING GIN (aliases);`

## 4. Planos alimentares, auditoria e rollback

### `diet_plans`
| Coluna | Tipo | Regras / Observações |
| --- | --- | --- |
| `id` | `UUID` | PK |
| `cat_id` | `UUID` | FK → `cats.id` `ON DELETE CASCADE` |
| `name` | `TEXT` | `NOT NULL` |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT false` |
| `current_revision_id` | `UUID` | Nullable (aponta para a revisão vigente) |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` |

- Índice único parcial:
  ```sql
  CREATE UNIQUE INDEX uq_active_plan_per_cat
    ON diet_plans (cat_id)
    WHERE is_active;
  ```

### `diet_plan_revisions` (append-only)
| Coluna | Tipo | Regras / Observações |
| --- | --- | --- |
| `id` | `UUID` | PK |
| `plan_id` | `UUID` | FK → `diet_plans.id` `ON DELETE CASCADE` |
| `revision_number` | `INT` | `NOT NULL`, `UNIQUE (plan_id, revision_number)` |
| `target_kcal_per_day` | `NUMERIC(7,2)` | `NOT NULL CHECK (target_kcal_per_day > 0)` |
| `rer_kcal` | `NUMERIC(7,2)` | `NOT NULL` |
| `der_factor` | `NUMERIC(4,2)` | `NOT NULL` |
| `calculation_meta` | `JSONB` | Fórmula, `basis_weight_kg`, justificativa e warnings |
| `meals_per_day` | `SMALLINT` | `NOT NULL CHECK (meals_per_day BETWEEN 2 AND 6)` |
| `items` | `JSONB` | Snapshot imutável (`food_id`, `food_name`, `share_kcal_pct`, `grams_per_day`, `grams_per_meal`) |
| `safety_warnings` | `JSONB` | Default `'[]'` |
| `change_reason` | `TEXT` | `NOT NULL` |
| `actor_type` | `TEXT` | `user` \| `assistant` \| `rollback` |
| `reverted_from_revision_id` | `UUID` | Nullable FK → `diet_plan_revisions.id` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` |

> **Regra de rollback:** restaurar uma revisão anterior nunca apaga nem altera revisões antigas; uma transação cria a revisão `N+1` copiando o snapshot desejado, marcando `actor_type = 'rollback'` e `reverted_from_revision_id = <id_restaurado>`.

## 5. Base RAG híbrida

### `knowledge_documents`
| Coluna | Tipo | Regras / Observações |
| --- | --- | --- |
| `id` | `UUID` | PK |
| `source_key` | `TEXT` | `UNIQUE NOT NULL` (ex.: `wsava-global-nutrition-guidelines-2011`) |
| `source_org` | `TEXT` | `WSAVA` \| `FEDIAF` \| `AAFCO` \| `TOXICOLOGY` \| `FOOD_LABEL` |
| `title` | `TEXT` | `NOT NULL` |
| `url` | `TEXT` | Nullable |
| `published_year` | `INT` | Nullable |
| `version_hash` | `TEXT` | `NOT NULL` (reingestão idempotente) |
| `embedding_model` | `TEXT` | `NOT NULL` (detecta troca de provedor/modelo) |
| `embedding_dim` | `INT` | `NOT NULL` (padrão `768`) |
| `ingested_at` | `TIMESTAMPTZ` | `NOT NULL` |

### `knowledge_chunks`
| Coluna | Tipo | Regras / Observações |
| --- | --- | --- |
| `id` | `UUID` | PK |
| `document_id` | `UUID` | FK → `knowledge_documents.id` `ON DELETE CASCADE` |
| `chunk_index` | `INT` | `NOT NULL`, `UNIQUE (document_id, chunk_index)` |
| `section_title` | `TEXT` | Nullable |
| `content` | `TEXT` | `NOT NULL` |
| `language` | `TEXT` | `NOT NULL DEFAULT 'pt-BR'` (`pt-BR` \| `en`) |
| `tags` | `TEXT[]` | Default `'{}'` |
| `tsv` | `TSVECTOR` | Coluna gerada com config por idioma (`portuguese` / `english` / `simple`) |
| `embedding` | `vector(768)` | Dimensão definida via migration/config (`EMBEDDING_DIM`) |

- Índices:
  - `CREATE INDEX idx_chunks_tsv_gin ON knowledge_chunks USING GIN (tsv);`
  - `CREATE INDEX idx_chunks_tags_gin ON knowledge_chunks USING GIN (tags);`
  - `CREATE INDEX idx_chunks_embedding_hnsw ON knowledge_chunks USING hnsw (embedding vector_cosine_ops);`

## 6. Observabilidade do assistente e evals

### `assistant_runs`
| Coluna | Tipo | Regras / Observações |
| --- | --- | --- |
| `id` | `UUID` | PK |
| `cat_id` | `UUID` | Nullable FK → `cats.id` `ON DELETE SET NULL` |
| `locale` | `TEXT` | `pt-BR` \| `en` |
| `user_message` | `TEXT` | `NOT NULL` |
| `guardrail_status` | `TEXT` | `allowed` \| `escalated_vet` \| `blocked_injection` \| `abstained` |
| `tool_calls` | `JSONB` | Default `'[]'` (nome, args e retorno exato da tool) |
| `retrieved_chunks` | `JSONB` | Default `'[]'` (`chunk_id`, `source_key`, `fts_rank`, `vec_rank`, `rrf_score`) |
| `response_payload` | `JSONB` | `NOT NULL` (`answer`, `citations[]`, `warnings[]`, `abstained`) |
| `latency_ms` | `INT` | Nullable |
| `model_name` | `TEXT` | `NOT NULL` |
| `embedding_model` | `TEXT` | `NOT NULL` |
| `prompt_version` | `TEXT` | `NOT NULL` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` |

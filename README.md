# CatDiet Planner

Plataforma full-stack de nutrição felina com **IA Aplicada determinística**. Combina **RAG híbrido grounded em diretrizes veterinárias curadas** (WSAVA, FEDIAF, AAFCO e ASPCA), **tool calling determinístico** para cálculos e checagem de toxicidade, **guardrails clínicos** e **planos alimentares versionados com auditoria e rollback imutável**.

> **Princípio central:** *O LLM raciocina, explica e orquestra. O código calcula, valida e bloqueia.*

## Status do MVP

Todas as sprints do MVP (**Sprints 0–5**) estão concluídas:
- **Fundação:** Monorepo (`backend/`, `frontend/`), PostgreSQL 17 + `pgvector`, Alembic, Docker Compose, Makefile e GitHub Actions CI.
- **Domínio determinístico:** `calculate_cat_energy` (`RER/DER` sem dupla contagem), `calculate_mixed_feeding` e `check_toxic_ingredient` (normalização sem acento + aliases `pt-BR`/`en`).
- **Persistência e auditoria:** CRUD de gatos, check-ins clínicos com alerta automático, catálogo persistido (18 alimentos, 15 tóxicos) e planos com **revisões append-only, diff e rollback transacional**.
- **RAG híbrido:** 8 documentos bilíngues curados (24 chunks), embeddings plugáveis (`openai_compat`, `ollama`, `fake` 768 dims), ingestão idempotente com detecção de troca de modelo, busca `ts_rank_cd` (FTS) + `pgvector` (HNSW) + RRF.
- **Agente, guardrails & evals:** bloqueio de prompt injection, escalonamento veterinário (`jejum > 24h`, sintomas agudos, cortes agressivos em DRC/diabetes), recusa segura (`abstain`), auditoria em `assistant_runs` e **suíte automatizada de 18 Evals**.
- **UI Mobile-First Cozy (React + TS):** 4 telas (`Gatos`, `Comida`, `Planos`, `Assistente`) com suporte bilíngue `pt-BR` / `en`, *bottom sheets* de check-in e evidências RAG, slider interativo da tigelinha e aplicação de rascunho direto do Assistente para o Plano.

## Stack

- **Back-end:** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), Alembic
- **Banco de dados:** PostgreSQL 17 + `pgvector` (HNSW) + FTS (`tsvector` bilíngue)
- **Front-end:** React 19, TypeScript (strict), Vite 6, Tailwind CSS 3, `react-i18next` (`pt-BR` / `en`)
- **IA / RAG:** Adapters multi-provedor desacoplados (`LLM_PROVIDER` e `EMBEDDING_PROVIDER` via `.env`), com modo `fake` determinístico offline para CI
- **Qualidade & Infra:** Docker Compose, Pytest, Ruff, mypy (`strict`), suíte de 18 Evals e GitHub Actions CI

## Como rodar localmente

```bash
cp .env.example .env

# 1. Subir PostgreSQL + pgvector
make db-up

# 2. Rodar migrations e popular catálogo + base RAG
make migrate
make seed

# 3. Subir tudo via Docker Compose (ou rodar backend/frontend em dev)
make up
```

Ou rodar os checks completos do repositório:

```bash
make check   # ruff + mypy + pytest + 18 evals + tsc + vite build
```

### Multi-provedor (`.env`)

- **LLM (`LLM_PROVIDER`):** `fake` (padrão offline/CI), `openai_compat` (OpenAI, Gemini compat, Groq, OpenRouter, Ollama, vLLM) ou `anthropic`.
- **Embeddings (`EMBEDDING_PROVIDER`):** `fake` (padrão 768 dims determinístico), `openai_compat` ou `ollama` (`EMBEDDING_DIM=768`).
- **Atenção:** ao trocar `EMBEDDING_MODEL` ou `EMBEDDING_DIM`, reexecute `make seed` — a ingestão detecta o mismatch e re-indexa os chunks automaticamente.

## Principais rotas da API (`/api/v1`)

| Domínio | Rotas |
| --- | --- |
| Saúde | `GET /health`, `GET /api/v1/health` |
| Calculadora | `POST /calculator/energy`, `POST /calculator/mixed-feeding`, `POST /calculator/toxicity` |
| Catálogo | `GET /foods`, `GET /foods/{slug}`, `GET /toxic-ingredients` |
| Gatos & Peso | `GET/POST /cats`, `GET/PATCH/DELETE /cats/{id}`, `GET/POST /cats/{id}/weights` |
| Planos & Rollback | `POST /plans/preview`, `GET/POST /cats/{id}/plans`, `GET /plans/{id}`, `POST /plans/{id}/revisions`, `POST /plans/{id}/rollback`, `POST /plans/{id}/activate` |
| RAG | `POST /knowledge/search`, `GET /knowledge/documents` |
| Assistente | `POST /assistant/chat`, `GET /assistant/runs` |

## Documentação

- [Arquitetura e IA Aplicada](docs/architecture.md)
- [Schema do Banco de Dados](docs/database-schema.md)
- [Roadmap de Sprints e Evals](docs/roadmap-and-evals.md)
- [Design Tokens (Mobile-First Cozy)](docs/design-tokens.md)
- [Prompts de Telas (Google Stitch)](docs/stitch-prompts.md)

## Aviso clínico

O CatDiet Planner é uma ferramenta de apoio nutricional e educacional. Não realiza diagnóstico, prescrição medicamentosa nem substitui avaliação médico-veterinária — especialmente em doenças crônicas (DRC, diabetes), sintomas agudos ou jejum superior a 24 horas.

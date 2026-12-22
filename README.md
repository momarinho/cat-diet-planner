# CatDiet Planner

Plataforma full-stack de nutrição felina com **IA Aplicada determinística**. Combina **RAG híbrido cross-lingual grounded em diretrizes veterinárias curadas** (WSAVA, FEDIAF, AAFCO e ASPCA), **tool calling determinístico** para cálculos e checagem de toxicidade, **guardrails clínicos e de ancoragem numérica**, **tracking diário** e **planos alimentares versionados com auditoria e rollback imutável**.

> **Princípio central:** *O LLM raciocina, explica e orquestra. O código calcula, valida e bloqueia.*

## O que já está construído

### MVP (Sprints 0–5)
- **Fundação:** Monorepo (`backend/`, `frontend/`), PostgreSQL 17 + `pgvector`, Alembic, Docker Compose, Makefile e GitHub Actions CI.
- **Domínio determinístico:** `calculate_cat_energy` (`RER/DER` sem dupla contagem), `calculate_mixed_feeding` e `check_toxic_ingredient` (normalização sem acento + aliases `pt-BR`/`en`).
- **Persistência e auditoria:** CRUD de gatos, check-ins clínicos com alerta automático, catálogo persistido (18 alimentos, 15 tóxicos) e planos com **revisões append-only, diff e rollback transacional**.
- **RAG híbrido:** 8 documentos bilíngues curados (24 chunks), embeddings plugáveis (`openai_compat`, `ollama`, `fake` 768 dims), ingestão idempotente com detecção de troca de modelo, busca `ts_rank_cd` (FTS) + `pgvector` (HNSW) + RRF.
- **UI Mobile-First Cozy (React + TS):** 4 telas (`Gatos`, `Comida`, `Planos`, `Assistente`) bilíngues (`pt-BR` / `en`), galeria de 8 avatares de gatos, *bottom sheets* e aplicação de rascunho direto do Assistente para o Plano.

### Ondas 1–3 & Endurecimento de Provedores
- **Onda 1 (UX Polish):** edição/exclusão de gato, guia rápido de BCS, onboarding 1-clique (`Explorar com Milo & Luna`), detalhes completos de alimentos + *Usar no plano*, troca entre múltiplos planos, diffs enriquecidos, chat persistido em memória por gato e toasts.
- **Onda 2 (IA Real & RAG Mais Forte):** RAG híbrido **cross-lingual** (`pt-BR` ↔ `en` com desconto `0.85x`), 6 tools determinísticas (`search_foods`, `get_cat_context`, `propose_plan_draft` além das 3 originais), guardrail de **ancoragem numérica** (`verify_numeric_grounding`), memória multi-turno por `conversation_id` e suíte expandida para **20 Evals**.
- **Onda 3 (Tracking & App Instalável):** **Diário alimentar** (`feeding_logs` + adesão semanal de 7 dias), **calendário de transição gradual** (7/10 dias), **cadastro de ração personalizada** (`POST /api/v1/foods` com bloqueio automático de tóxicos), **relatório veterinário imprimível/PDF** (`/cats/:catId/report`) e **PWA** (`manifest.webmanifest`, ícones e service worker).
- **Provedores reais endurecidos:** correção multi-step `tool_use` / `tool_result` na Anthropic, retries com backoff exponencial em erros transitórios (`429/5xx`/timeout), batching de embeddings, erros sanitizados e guard explícito em `make evals-live`.
- **E2E mobile:** testes Playwright em viewport `390×844` cobrindo toda a jornada principal com API e PostgreSQL reais.

## Stack

- **Back-end:** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), Alembic
- **Banco de dados:** PostgreSQL 17 + `pgvector` (HNSW) + FTS (`tsvector` bilíngue)
- **Front-end:** React 19, TypeScript (strict), Vite 6, Tailwind CSS 3, `react-i18next` (`pt-BR` / `en`), PWA
- **IA / RAG:** Adapters multi-provedor desacoplados (`LLM_PROVIDER` e `EMBEDDING_PROVIDER` via `.env`), com modo `fake` determinístico offline para CI
- **Qualidade & Infra:** Docker Compose, Pytest, Ruff, mypy (`strict`), 20 Evals automatizados, Playwright E2E e GitHub Actions CI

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

### Checks e testes

```bash
make check        # ruff + mypy + pytest + 20 evals CI + tsc + vite build
make evals-live   # roda os 20 evals contra o provedor real configurado no .env
```

Para rodar os testes **E2E mobile (Playwright `390×844`)** com PostgreSQL e FastAPI ativos em `:8000`:

```bash
cd frontend
npm run build
npm run test:e2e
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
| Catálogo | `GET/POST /foods`, `GET /foods/{slug}`, `GET /toxic-ingredients` |
| Gatos, Peso & Relatório | `GET/POST /cats`, `GET/PATCH/DELETE /cats/{id}`, `GET/POST /cats/{id}/weights`, `GET /cats/{id}/vet-report` |
| Planos & Transição | `POST /plans/preview`, `POST /plans/transition-schedule`, `GET/POST /cats/{id}/plans`, `GET /plans/{id}`, `POST /plans/{id}/revisions`, `POST /plans/{id}/rollback`, `POST /plans/{id}/activate` |
| Diário Alimentar | `GET/POST /cats/{id}/feeding-logs`, `DELETE /cats/{id}/feeding-logs/{log_id}` |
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

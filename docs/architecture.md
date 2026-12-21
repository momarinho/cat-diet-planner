# Arquitetura e IA Aplicada — CatDiet Planner

## 1. Princípio central

**O LLM nunca calcula calorias, porções ou segurança toxicológica "de cabeça".**
Toda operação crítica vive em código Python puro (`backend/app/domain/`), determinístico, auditável e coberto por testes unitários. O LLM atua apenas para:

- interpretar a pergunta do tutor e o contexto do gato,
- decidir quais ferramentas determinísticas acionar,
- sintetizar uma resposta clara em `pt-BR` ou `en` citando exclusivamente evidências recuperadas da base curada.

## 2. Estrutura planejada do monorepo

```text
cat-diet-planner/
├── .github/
│   └── workflows/
│       └── ci.yml                  # Ruff, mypy, Pytest, Evals determinísticos, build frontend/Docker
├── docs/                           # Documentação de produto, arquitetura, schema, roadmap e Stitch
├── backend/
│   ├── pyproject.toml              # Python 3.13, dependências, config ruff/mypy/pytest
│   ├── Dockerfile
│   ├── alembic.ini
│   ├── alembic/
│   │   └── versions/
│   ├── app/
│   │   ├── main.py                 # FastAPI app, lifespan, CORS, exception handlers
│   │   ├── core/
│   │   │   └── config.py           # Pydantic Settings (DB, LLM, embeddings, thresholds, locale)
│   │   ├── db/
│   │   │   ├── base.py
│   │   │   ├── session.py          # Async SQLAlchemy 2.0
│   │   │   └── models/             # cats, weight_records, foods, toxic_ingredients,
│   │   │                           # diet_plans, knowledge_chunks, assistant_runs
│   │   ├── schemas/                # Contratos Pydantic v2 (API, tools e resposta estruturada)
│   │   ├── api/v1/
│   │   │   ├── router.py
│   │   │   ├── cats.py
│   │   │   ├── weights.py
│   │   │   ├── foods.py
│   │   │   ├── plans.py            # CRUD, preview determinístico, revisões e rollback
│   │   │   ├── calculator.py       # Endpoints diretos das funções determinísticas
│   │   │   └── assistant.py        # Agente RAG com tool calling, citações e guardrails
│   │   ├── domain/                 # Python puro, zero I/O, zero LLM
│   │   │   ├── energy.py           # calculate_cat_energy (RER/DER + warnings codificados)
│   │   │   ├── feeding.py          # calculate_mixed_feeding (seca/úmida, g/dia e refeição)
│   │   │   └── toxicity.py         # check_toxic_ingredient (normalização + aliases pt/en)
│   │   ├── rag/
│   │   │   ├── ingestion.py        # Chunking + metadata + hash idempotente
│   │   │   ├── retriever.py        # Busca híbrida: FTS (tsvector) + pgvector + RRF
│   │   │   └── citations.py        # Validação de citações e limiar de recusa (abstain)
│   │   ├── ai/
│   │   │   ├── guardrails.py       # Pré/pós-LLM (red flags, crônicos, jejum >24h, injection)
│   │   │   ├── tools.py            # Definições JSON e dispatch seguro das tools
│   │   │   ├── llm_client.py       # Adapters multi-provedor (LLM e embeddings) + Fake
│   │   │   ├── prompts.py          # System prompts versionados (pt-BR / en)
│   │   │   └── agent.py            # Orquestração ponta a ponta + trace
│   │   └── services/               # Transações, versionamento e rollback de planos
│   ├── data/                       # Seed curado e versionado no Git
│   │   ├── foods.json              # 15–20 rações/alimentos com fonte/rótulo
│   │   ├── toxic_ingredients.json  # Tóxicos com aliases pt-BR/en e severidade
│   │   └── guidelines/             # Trechos curados WSAVA / FEDIAF / AAFCO (Markdown + frontmatter)
│   ├── scripts/
│   │   └── seed.py                 # Seed idempotente + re-indexação quando embedding muda
│   └── tests/
│       ├── unit/                   # energy, feeding, toxicity, guardrails, citations
│       ├── integration/            # API + PostgreSQL/pgvector real
│       └── evals/
│           ├── dataset.jsonl       # 18+ cenários de eval
│           └── run_evals.py        # Runner determinístico (CI) e modo --live
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── vite.config.ts
│   └── src/
│       ├── api/                    # Client tipado (fetch / TanStack Query)
│       ├── i18n/                   # react-i18next (locales/pt-BR.json, locales/en.json)
│       ├── types/                  # Tipos sincronizados com OpenAPI do FastAPI
│       ├── components/             # Shell, badges de citação, alertas clínicos, diff de revisões
│       └── pages/
│           ├── CatsPage.tsx
│           ├── FoodsPage.tsx
│           ├── PlansPage.tsx
│           └── AssistantPage.tsx
├── docker-compose.yml              # postgres (pgvector/pgvector:pg17), backend, frontend
├── Makefile                        # Atalhos: up, seed, test, evals, lint, typecheck
└── README.md
```

## 3. Fluxo do agente e guardrails

```mermaid
flowchart TD
    U["Mensagem do usuário + cat_id + locale"] --> PRE["Guardrails pré-LLM"]
    PRE -->|"Prompt injection / red flag grave / jejum > 24h"| ESC["Resposta segura determinística + escalonamento veterinário"]
    PRE -->|"Permitido (com flags clínicas se crônico)"| RET["Busca Híbrida (FTS + pgvector + RRF)"]
    RET --> LIM{"Evidência suficiente?"}
    LIM -->|"Não (score < threshold e sem tool aplicável)"| ABS["Recusa segura (abstain) com motivo codificado"]
    LIM -->|"Sim"| LLM["Loop de Tool Calling (LLMProvider)"]
    LLM <--> TOOLS["Tools determinísticas (energy / feeding / toxicity)"]
    LLM --> POST["Validador pós-LLM (Pydantic v2)"]
    POST --> CHK{"Números = tools e citações válidas?"}
    CHK -->|"Não"| FIX["Correção / fallback seguro + warning"]
    CHK -->|"Sim"| LOG["Persistir trace em assistant_runs"]
    ESC --> LOG
    ABS --> LOG
    FIX --> LOG
    LOG --> OUT["Resposta estruturada para a UI"]
```

## 4. Contrato das ferramentas determinísticas

### 4.1 `calculate_cat_energy(weight_kg, life_stage, neutered, bcs, goal?, ideal_weight_kg?, activity_level?)`
- **Fórmulas:**
  - `RER = 70 * (basis_weight_kg ** 0.75)`
  - `DER = factor * RER`
- **Regra anti-dupla contagem** (correção direta em relação ao legado):
  - Não empilhar múltiplos fatores escondidos de redução (`goalFactor * nudge * bcs * idealWeight`).
  - Se o gato estiver com sobrepeso (`bcs >= 7`) e `ideal_weight_kg` for informado, o cálculo usa `ideal_weight_kg` como `basis_weight_kg` (ou regra explícita WSAVA/FEDIAF documentada em `calculation_meta`).
- **Retorno estruturado:** `basis_weight_kg`, `basis_weight_source` (`current` | `ideal`), `rer_kcal`, `der_factor`, `der_kcal`, `formula_used`, `warnings[]` (códigos estáveis).

### 4.2 `calculate_mixed_feeding(target_kcal, dry_food_kcal_per_100g, wet_food_kcal_per_100g, dry_share_pct?, meals_per_day?)`
- Valida `target_kcal > 0`, densidades calóricas `> 0`, `0 <= dry_share_pct <= 100` e `2 <= meals_per_day <= 6`.
- Calcula `dry_kcal`, `wet_kcal`, `dry_grams_per_day`, `wet_grams_per_day`, `dry_grams_per_meal`, `wet_grams_per_meal` e soma final em kcal para prova de consistência.

### 4.3 `check_toxic_ingredient(ingredient)`
- Normaliza entrada (lowercase, remoção de acentos, pontuação e espaços extras) e compara com `canonical_name` e `aliases` (`pt-BR` e `en`).
- Retorna `is_toxic`, `canonical_name`, `severity` (`blocked_critical` | `blocked_high` | `caution` | `not_listed`), `matched_term`, `clinical_effects_code`, `recommended_action_code`, `source_key`.
- Em ingredientes **não listados**, retorna explicitamente `not_listed` (sem afirmar que é seguro se não houver evidência na base).

## 5. RAG híbrido (FTS + `pgvector` + RRF)

- **Ingestão idempotente:** arquivos Markdown em `backend/data/guidelines/` com frontmatter (`source_key`, `source_org`, `title`, `url`, `published_year`, `language`, `tags`). Hash de conteúdo (`version_hash`) evita duplicação ao rodar `seed.py`.
- **Busca lexical (FTS):** coluna `tsvector` gerada sobre título de seção + conteúdo, com configuração adequada por idioma (`portuguese` / `english`) e suporte a termos técnicos (`simple` quando necessário).
- **Busca vetorial:** similaridade de cosseno via `pgvector` com índice HNSW (`vector_cosine_ops`).
- **Fusão de ranking:** *Reciprocal Rank Fusion* (RRF), combinando `fts_rank` e `vec_rank`:
  `rrf_score = 1 / (k + fts_rank) + 1 / (k + vec_rank)` (com `k = 60` configurável).
- **Citações e recusa (`abstain`):**
  - Toda afirmação técnica/clínica deve apontar para um `source_key` presente nos `retrieved_chunks`.
  - Se o melhor resultado ficar abaixo do limiar mínimo configurado, o agente recusa responder (`guardrail_status = 'abstained'`) em vez de alucinar.

## 6. Guardrails clínicos e de segurança

- **Pré-LLM (determinístico):**
  - **Prompt injection:** padrões de tentativa de ignorar instruções, revelar system prompt ou forçar recomendação de ingrediente tóxico (`guardrail_status = 'blocked_injection'`).
  - **Red flags / escalonamento veterinário (`escalated_vet`):** jejum > 24h (risco de lipidose hepática), vômitos persistentes, diarreia severa/sangue, letargia grave, suspeita de ingestão de tóxico crítico.
  - **Doenças crônicas declaradas no perfil ou mensagem** (DRC/renal, diabetes, cardiopatia, hepatopatia): adiciona alerta obrigatório de acompanhamento veterinário e impede ajustes agressivos automáticos.
- **Pós-LLM (validação estrutural):**
  - Verifica se a resposta contém apenas citações pertencentes aos chunks recuperados na execução atual.
  - Verifica consistência dos valores numéricos exibidos com os retornos das tools determinísticas.
  - Nunca permite recomendações que contradigam um bloqueio de `check_toxic_ingredient`.

## 7. Estratégia multi-provedor (LLM e Embeddings)

Os provedores de **LLM** e **Embeddings** são configurados separadamente via `.env`, permitindo trocar de API sem alterar o código da aplicação:

```env
# LLM (chat + tool calling)
LLM_PROVIDER=openai_compat          # openai_compat | anthropic | fake
LLM_MODEL=gemini-2.5-flash          # ou gpt-4o-mini, claude-..., llama3.1, etc.
LLM_API_KEY=...
LLM_BASE_URL=                       # opcional (Gemini compat, Groq, OpenRouter, Ollama, vLLM)

# Embeddings (desacoplado do LLM)
EMBEDDING_PROVIDER=openai_compat    # openai_compat | ollama | fake
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_API_KEY=...
EMBEDDING_BASE_URL=
EMBEDDING_DIM=768                   # padrão unificado (suportado por Gemini, Ollama e OpenAI)
```

### Regra crítica de embeddings no `pgvector`
- Como vetores de modelos diferentes não compartilham o mesmo espaço semântico e a coluna `vector(N)` tem dimensão fixa, `knowledge_documents` registra `embedding_model` e `embedding_dim`.
- Ao trocar o provedor/modelo de embedding:
  1. `seed.py` detecta o mismatch e **re-indexa automaticamente** os chunks.
  2. Na subida da API, um mismatch emite erro claro/aviso explícito para evitar buscas silenciosamente incorretas.
- O provedor **`fake`** (determinístico, offline, custo zero) é usado no CI para testar todo o pipeline de tool calling, citações, guardrails e evals sem flakiness.

## 8. Estratégia bilíngue (`pt-BR` e `en`)

- **Front-end:** `react-i18next` com `locales/pt-BR.json` e `locales/en.json` + seletor `PT-BR | EN` no header.
- **Back-end:** retorno de códigos semânticos estáveis em avisos, severidades e guardrails (ex.: `FASTING_OVER_24H`, `TOXIC_INGREDIENT_BLOCKED`, `IDEAL_WEIGHT_BASIS_USED`), evitando acoplar regras de domínio a texto fixo.
- **RAG & Tóxicos:** `language` explícito em `knowledge_chunks` e `aliases` bilíngues em `toxic_ingredients`. O `locale` da requisição orienta o idioma da resposta do assistente.

## 9. Decisões fora do escopo do MVP

- Autenticação / multi-usuário (local single-user no MVP).
- Aplicativo mobile nativo / scanner de código de barras.
- Grupos de múltiplos gatos e agenda operacional diária.
- Geração automática de PDF e notificações push.
- Tela de configuração dinâmica de chaves de API no front-end (BYOK via `.env` no MVP).

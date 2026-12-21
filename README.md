# CatDiet Planner

Plataforma full-stack de nutrição felina com **IA Aplicada determinística**. Em vez de um chatbot genérico, o sistema combina **RAG grounded em fontes veterinárias curadas**, **tool calling determinístico** para todos os cálculos e checagens de toxicidade, **guardrails clínicos** e **planos alimentares versionados com auditoria e rollback**.

> **Princípio central:** *O LLM raciocina, explica e orquestra. O código calcula, valida e bloqueia.*

> **Status atual:** Fase de planejamento e design das telas (Google Stitch). Nenhuma implementação de código iniciada ainda.

## Stack

- **Back-end:** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), Alembic
- **Banco de dados:** PostgreSQL 17 com `pgvector` e Full-Text Search (`tsvector`) para busca híbrida + RRF
- **Front-end:** React, TypeScript, Vite, `react-i18next` (`pt-BR` e `en`)
- **IA / RAG:** Adapter multi-provedor configurável via `.env` (LLM + Embeddings desacoplados, com modo `fake` determinístico para CI)
- **Qualidade & Infra:** Docker Compose, Pytest, Ruff, mypy, suíte automatizada de Evals e GitHub Actions CI

## Decisões já fechadas

| Tema | Decisão |
| --- | --- |
| Local do projeto | `/home/mateus/Projects/cat-diet-planner` |
| Provedores de IA | Configurável via `.env` (LLM e Embeddings separados; `EMBEDDING_DIM=768` padrão + modo `fake` para CI) |
| Autenticação no MVP | Local single-user (sem login no MVP) |
| Idiomas | `pt-BR` e `en` desde a fundação |
| Design de telas | Prototipação prévia no Google Stitch (4 telas principais) |
| Referência de domínio | Repositório legado `momarinho/cat_diet_planner` (Flutter/Hive) apenas como referência conceitual |

## Escopo do MVP

1. **Cadastro de gato e histórico de peso:** perfil clínico (`BCS 1–9`, peso atual/ideal, castrado, meta, condições crônicas, restrições) e check-ins de peso com sinais clínicos (`apetite`, `fezes`, `vômito`, `energia`).
2. **Catálogo inicial curado:** 15–20 rações/alimentos (kcal/100g, proteína, fósforo, fonte), tabela de ingredientes tóxicos (PT-BR/EN) e trechos curados de diretrizes WSAVA, FEDIAF e AAFCO.
3. **Planos alimentares versionados:** calculadora determinística `RER/DER`, mix seca/úmida (g/dia e g/refeição), revisões imutáveis (`diet_plan_revisions`), diff e rollback transacional.
4. **Assistente RAG clínico:** busca híbrida (FTS + `pgvector` + RRF), citações obrigatórias, tool calling determinístico, recusa segura (`abstain`) sem evidência e escalonamento veterinário em quadros de risco.
5. **Qualidade automatizada:** testes unitários/integração, 18+ cenários de Evals no CI, Docker Compose e pipeline GitHub Actions verde.

## Documentação do projeto

- [Arquitetura e IA Aplicada](docs/architecture.md) — estrutura do monorepo, tools determinísticas, RAG híbrido, multi-provedor, guardrails e i18n.
- [Schema do Banco de Dados](docs/database-schema.md) — modelo PostgreSQL + `pgvector` + FTS, constraints, índices, auditoria/rollback e evolução em relação ao legado.
- [Roadmap de Sprints e Evals](docs/roadmap-and-evals.md) — Sprints 0–5, critérios de pronto (DoD) e matriz de 18+ cenários de avaliação.
- [Prompts de Telas (Google Stitch)](docs/stitch-prompts.md) — design system base e prompts das 4 telas do MVP.
- [Design Tokens (Mobile-First Cozy)](docs/design-tokens.md) — paleta, tipografia (`Fredoka` + `Nunito` + `Spline Sans Mono`), raios, sombras e notas extraídas do Stitch para a Sprint 5.

## Aviso clínico

O CatDiet Planner é uma ferramenta de apoio ao planejamento nutricional e educacional. Não realiza diagnóstico, prescrição medicamentosa nem substitui avaliação médico-veterinária — especialmente em casos de doenças crônicas (doença renal crônica, diabetes), sintomas agudos ou jejum superior a 24 horas.

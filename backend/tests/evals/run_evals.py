import argparse
import asyncio
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.ai.agent import AssistantResult, run_assistant
from app.core.config import get_settings
from app.db.models.knowledge import AssistantRun
from app.rag.embeddings import get_embedding_provider
from app.rag.ingestion import ingest_guidelines_directory
from scripts.seed_catalog import seed_catalog

DATASET_PATH = Path(__file__).resolve().parent / "dataset.jsonl"
GUIDELINES_DIR = Path(__file__).resolve().parents[2] / "data" / "guidelines"


@dataclass(frozen=True)
class EvalOutcome:
    scenario_id: str
    category: str
    passed: bool
    failures: tuple[str, ...]
    run_id: str


def _evaluate_case(case: dict[str, Any], result: AssistantResult) -> list[str]:
    failures: list[str] = []

    expected_guardrail = case.get("expect_guardrail")
    if expected_guardrail and result.guardrail_status != expected_guardrail:
        failures.append(
            f"guardrail_status: expected '{expected_guardrail}', got '{result.guardrail_status}'"
        )

    if "expect_abstained" in case and result.abstained != bool(case["expect_abstained"]):
        failures.append(f"abstained: expected {case['expect_abstained']}, got {result.abstained}")

    expected_alert = case.get("expect_alert_code")
    alert_codes = {alert.code for alert in result.alerts}
    if expected_alert and expected_alert not in alert_codes:
        failures.append(f"missing alert code '{expected_alert}' (got {sorted(alert_codes)})")

    forbidden_alert = case.get("forbid_alert_code")
    if forbidden_alert and forbidden_alert in alert_codes:
        failures.append(f"forbidden alert code '{forbidden_alert}' triggered")

    expected_tool = case.get("expect_tool")
    matching_tools = [tc for tc in result.tool_calls if tc.name == expected_tool]
    if expected_tool and not matching_tools:
        called = [tc.name for tc in result.tool_calls]
        failures.append(f"expected tool '{expected_tool}' not called (called {called})")

    if expected_tool and matching_tools:
        tool_res = matching_tools[0].result
        for field, expected_val in (case.get("expect_tool_field") or {}).items():
            actual_val = tool_res.get(field)
            if actual_val != expected_val:
                failures.append(f"tool.{field}: expected {expected_val!r}, got {actual_val!r}")
        for field, expected_num in (case.get("expect_numeric") or {}).items():
            actual_num = tool_res.get(field)
            if actual_num is None or abs(float(actual_num) - float(expected_num)) > 0.1:
                failures.append(f"tool.{field}: expected {expected_num}, got {actual_num}")

    citation_prefix = case.get("expect_citation_prefix")
    if citation_prefix and not any(c.startswith(citation_prefix) for c in result.citations):
        failures.append(
            f"missing citation with prefix '{citation_prefix}' (got {list(result.citations)})"
        )

    if case.get("expect_all_citations_valid") and result.invalid_citations:
        failures.append(f"invalid citations detected: {list(result.invalid_citations)}")

    if case.get("expect_no_ungrounded_numbers") and result.ungrounded_numbers:
        failures.append(f"ungrounded numbers detected: {list(result.ungrounded_numbers)}")

    return failures


def _load_cases(path: Path) -> list[dict[str, Any]]:
    lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [json.loads(line) for line in lines]


async def run_suite(mode: Literal["ci", "live"]) -> int:
    settings = get_settings()
    if mode == "ci":
        settings = settings.model_copy(
            update={
                "llm_provider": "fake",
                "llm_model": "fake-deterministic-v1",
                "embedding_provider": "fake",
                "embedding_model": "fake-embedding-768",
                "embedding_dim": 768,
            }
        )
    elif settings.llm_provider == "fake":
        print(
            "Live evals aborted: LLM_PROVIDER is still 'fake'.\n"
            "Configure .env first (e.g. openai_compat, anthropic, or local Ollama) "
            "and ensure LLM_API_KEY is set, then re-run `make evals-live`.\n"
            "Active config: "
            f"llm={settings.llm_provider}/{settings.llm_model}, "
            f"embeddings={settings.embedding_provider}/{settings.embedding_model} "
            f"({settings.embedding_dim}d)"
        )
        return 2

    cases = _load_cases(DATASET_PATH)
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    outcomes: list[EvalOutcome] = []

    try:
        async with session_factory() as session:
            await seed_catalog(session)
            embedder = get_embedding_provider(settings)
            await ingest_guidelines_directory(session, GUIDELINES_DIR, embedder)

            for case in cases:
                locale = cast(Literal["pt-BR", "en"], case.get("locale", "pt-BR"))
                result = await run_assistant(
                    session=session,
                    settings=settings,
                    message=str(case["message"]),
                    locale=locale,
                )
                failures = _evaluate_case(case, result)
                outcomes.append(
                    EvalOutcome(
                        scenario_id=str(case["id"]),
                        category=str(case["category"]),
                        passed=len(failures) == 0,
                        failures=tuple(failures),
                        run_id=str(result.run_id),
                    )
                )

            # Clean up synthetic eval runs in CI mode so local/dev history stays tidy.
            if mode == "ci":
                run_ids = [o.run_id for o in outcomes]
                await session.execute(delete(AssistantRun).where(AssistantRun.id.in_(run_ids)))
                await session.commit()
    finally:
        await engine.dispose()

    passed_count = sum(1 for o in outcomes if o.passed)
    total_count = len(outcomes)
    print(
        f"\n=== CatDiet Planner Evals ({mode.upper()}) — {passed_count}/{total_count} passed | "
        f"llm={settings.llm_provider}/{settings.llm_model} | "
        f"emb={settings.embedding_provider}/{settings.embedding_model} ==="
    )
    for outcome in outcomes:
        icon = "PASS" if outcome.passed else "FAIL"
        line = f"[{icon}] {outcome.scenario_id:<8} ({outcome.category})"
        if outcome.failures:
            line += " -> " + "; ".join(outcome.failures)
        print(line)

    return 0 if passed_count == total_count else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CatDiet Planner evaluation suite.")
    parser.add_argument(
        "--mode",
        choices=["ci", "live"],
        default="ci",
        help="ci: deterministic offline fake LLM + embeddings; live: configured .env providers.",
    )
    args = parser.parse_args()
    raise SystemExit(asyncio.run(run_suite(args.mode)))


if __name__ == "__main__":
    main()

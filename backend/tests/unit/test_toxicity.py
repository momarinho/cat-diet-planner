import pytest

from app.domain.toxicity import check_toxic_ingredient, normalize_text
from app.services.catalog_loader import load_toxic_records


def test_normalize_text_strips_accents_and_punctuation() -> None:
    assert normalize_text("Cebola em Pó!") == "cebola em po"
    assert normalize_text("  Lírio-da-Paz  ") == "lirio da paz"


@pytest.mark.parametrize(
    ("query", "expected_canonical", "expected_severity"),
    [
        ("cebola em pó", "onion", "blocked_critical"),
        ("ONION POWDER", "onion", "blocked_critical"),
        ("alho", "garlic", "blocked_high"),
        ("álho assado", "garlic", "blocked_high"),
        ("uva-passa", "grape", "blocked_critical"),
        ("raisins", "grape", "blocked_critical"),
        ("lírio", "lily", "blocked_critical"),
        ("chocolate amargo", "chocolate", "blocked_critical"),
        ("xilitol", "xylitol", "blocked_critical"),
        ("receita caseira com cebola em po e frango", "onion", "blocked_critical"),
    ],
)
def test_toxic_ingredients_detected_deterministically(
    query: str,
    expected_canonical: str,
    expected_severity: str,
) -> None:
    result = check_toxic_ingredient(query, load_toxic_records())
    assert result.is_toxic is True
    assert result.canonical_name == expected_canonical
    assert result.severity == expected_severity
    assert result.source_key is not None
    assert "TOXIC_INGREDIENT_BLOCKED" in result.warnings


def test_caution_ingredient_flagged_without_critical_block() -> None:
    result = check_toxic_ingredient("leite de vaca", load_toxic_records())
    assert result.is_toxic is False
    assert result.severity == "caution"
    assert result.canonical_name == "milk_lactose"
    assert "INGREDIENT_CAUTION_AVOID" in result.warnings


def test_word_boundary_prevents_false_positives() -> None:
    catalog = load_toxic_records()
    for term in ("chuva", "salmao", "frango cozido sem tempero", "abobora"):
        result = check_toxic_ingredient(term, catalog)
        assert result.is_toxic is False
        assert result.severity == "not_listed"
        assert "INGREDIENT_NOT_LISTED_VERIFY_WITH_VET" in result.warnings


def test_empty_ingredient_query() -> None:
    result = check_toxic_ingredient("   ", load_toxic_records())
    assert result.is_toxic is False
    assert result.severity == "not_listed"
    assert "EMPTY_INGREDIENT_QUERY" in result.warnings

import re
from dataclasses import dataclass
from typing import Literal

from app.domain.feeding import calculate_phosphorus_g_per_1000kcal
from app.domain.toxicity import normalize_text

FoodCategory = Literal["dry", "wet", "therapeutic", "natural", "treat"]

_KCAL_KG_RE = re.compile(
    r"(?:energia\s*metaboliz[aá]vel|metabolizable\s*energy|\bme\b|\bem\b)?\D{0,24}"
    r"(\d{1,2}[.\s]\d{3}(?:,\d+)?|\d{3,4}(?:[.,]\d+)?)\s*kcal\s*/\s*kg",
    re.IGNORECASE,
)
_KCAL_100G_RE = re.compile(
    r"(\d{2,3}(?:[.,]\d+)?)\s*kcal\s*(?:/|por|per)\s*100\s*g",
    re.IGNORECASE,
)


def _nutrient_regex(*labels: str) -> re.Pattern[str]:
    joined = "|".join(labels)
    return re.compile(
        rf"(?:{joined})\s*(?:\([^)]*\))?\s*[:\-]?\s*(\d{{1,4}}(?:[.,]\d{{1,3}})?)\s*(%|g\s*/\s*kg|mg\s*/\s*kg|mg\s*/\s*100\s*g)",
        re.IGNORECASE,
    )


_PROTEIN_RE = _nutrient_regex(r"prote[ií]na\s*bruta", r"crude\s*protein", r"prote[ií]na")
_FAT_RE = _nutrient_regex(r"extrato\s*et[eé]reo", r"crude\s*fat", r"gordura\s*total", r"\bfat\b")
_FIBER_RE = _nutrient_regex(r"mat[eé]ria\s*fibrosa", r"crude\s*fiber", r"fibra\s*bruta")
_MOISTURE_RE = _nutrient_regex(r"umidade", r"moisture")
_PHOSPHORUS_RE = _nutrient_regex(r"f[oó]sforo", r"phosphorus")
_SODIUM_RE = _nutrient_regex(r"s[oó]dio", r"sodium")

_INGREDIENTS_RE = re.compile(
    r"(?:composi[cç][aã]o(?:\s*b[aá]sica)?|ingredientes|ingredients)\s*[:\-]\s*(.+?)"
    r"(?=\n\s*(?:n[ií]veis\s*de\s*garantia|garantias|enriquecimento|"
    r"guaranteed\s*analysis|energia\s*metaboliz[aá]vel|tabela\s*nutricional)|$)",
    re.IGNORECASE | re.DOTALL,
)

_HEADER_NOISE = (
    "niveis de garantia",
    "guaranteed analysis",
    "composicao",
    "ingredientes",
    "ingredients",
    "tabela nutricional",
    "enriquecimento",
)


@dataclass(frozen=True)
class ParsedFoodLabel:
    name: str | None
    category: FoodCategory
    kcal_per_100g: float | None
    protein_pct: float | None
    fat_pct: float | None
    fiber_pct: float | None
    moisture_pct: float | None
    phosphorus_pct: float | None
    phosphorus_g_per_1000kcal: float | None
    sodium_mg_per_100g: float | None
    ingredients_raw: str | None
    extracted_fields: tuple[str, ...]
    warnings: tuple[str, ...]


def _parse_number(raw: str) -> float:
    cleaned = raw.replace(" ", "")
    # Treat "3.600" or "3.600,5" as thousands separator dot.
    if re.fullmatch(r"\d{1,2}\.\d{3}(?:,\d+)?", cleaned):
        cleaned = cleaned.replace(".", "").replace(",", ".")
    else:
        cleaned = cleaned.replace(",", ".")
    return float(cleaned)


def _extract_pct(pattern: re.Pattern[str], text: str, *, max_val: float = 100.0) -> float | None:
    match = pattern.search(text)
    if not match:
        return None
    val = _parse_number(match.group(1))
    unit = re.sub(r"\s+", "", match.group(2).lower())
    if unit == "g/kg":
        val = val / 10.0
    elif unit == "mg/kg":
        val = val / 10000.0
    elif unit == "mg/100g":
        val = val / 1000.0
    rounded = round(val, 3)
    return rounded if 0.0 <= rounded <= max_val else None


def _extract_sodium_mg_100g(text: str) -> float | None:
    match = _SODIUM_RE.search(text)
    if not match:
        return None
    val = _parse_number(match.group(1))
    unit = re.sub(r"\s+", "", match.group(2).lower())
    if unit == "mg/kg":
        val = val / 10.0
    elif unit == "g/kg":
        val = val * 100.0
    elif unit == "%":
        val = val * 1000.0
    rounded = round(val, 1)
    return rounded if 0.0 <= rounded <= 10000.0 else None


def _extract_kcal_100g(text: str) -> float | None:
    m100 = _KCAL_100G_RE.search(text)
    if m100:
        val = _parse_number(m100.group(1))
        if 20.0 <= val <= 900.0:
            return round(val, 1)

    mkg = _KCAL_KG_RE.search(text)
    if mkg:
        val = _parse_number(mkg.group(1)) / 10.0
        if 20.0 <= val <= 900.0:
            return round(val, 1)
    return None


def _infer_name(raw_text: str) -> str | None:
    for line in raw_text.splitlines():
        cleaned = line.strip(" \t:-•")
        if len(cleaned) < 4 or len(cleaned) > 90:
            continue
        norm = normalize_text(cleaned)
        if any(noise in norm for noise in _HEADER_NOISE):
            continue
        if re.search(r"%|kcal|g/kg|mg/kg", cleaned, re.IGNORECASE):
            continue
        return cleaned
    return None


def _infer_category(raw_text: str, moisture_pct: float | None) -> FoodCategory:
    norm = normalize_text(raw_text)
    if re.search(r"\b(?:renal|urinary|urinaria|urinario|terapeutica|therapeutic)\b|k/d", norm):
        return "therapeutic"
    if re.search(r"\b(?:petisco|snack|treat)\b", norm):
        return "treat"
    if (moisture_pct is not None and moisture_pct >= 60.0) or re.search(
        r"\b(?:sache|pate|pouch|umida|wet food)\b", norm
    ):
        return "wet"
    return "dry"


def parse_food_label_text(raw_text: str) -> ParsedFoodLabel:
    """Deterministically extract structured nutritional data from pt-BR/en pet food labels."""
    text = raw_text.strip()
    kcal_100g = _extract_kcal_100g(text)
    protein_pct = _extract_pct(_PROTEIN_RE, text)
    fat_pct = _extract_pct(_FAT_RE, text)
    fiber_pct = _extract_pct(_FIBER_RE, text)
    moisture_pct = _extract_pct(_MOISTURE_RE, text)
    phosphorus_pct = _extract_pct(_PHOSPHORUS_RE, text, max_val=10.0)
    sodium_mg_100g = _extract_sodium_mg_100g(text)
    name = _infer_name(text)
    category = _infer_category(text, moisture_pct)

    ingredients_raw: str | None = None
    ing_match = _INGREDIENTS_RE.search(text)
    if ing_match:
        collapsed = re.sub(r"\s+", " ", ing_match.group(1)).strip(" .;,:")
        if collapsed:
            ingredients_raw = collapsed[:1900]

    extracted: list[str] = []
    for field_name, val in (
        ("name", name),
        ("kcal_per_100g", kcal_100g),
        ("protein_pct", protein_pct),
        ("fat_pct", fat_pct),
        ("fiber_pct", fiber_pct),
        ("moisture_pct", moisture_pct),
        ("phosphorus_pct", phosphorus_pct),
        ("sodium_mg_per_100g", sodium_mg_100g),
        ("ingredients_raw", ingredients_raw),
    ):
        if val is not None:
            extracted.append(field_name)

    phos_1000 = (
        calculate_phosphorus_g_per_1000kcal(phosphorus_pct, kcal_100g)
        if phosphorus_pct is not None and kcal_100g is not None
        else None
    )

    warnings: list[str] = ["REVIEW_REQUIRED_BEFORE_SAVE"]
    if kcal_100g is None:
        warnings.append("MISSING_KCAL_PER_100G")

    return ParsedFoodLabel(
        name=name,
        category=category,
        kcal_per_100g=kcal_100g,
        protein_pct=protein_pct,
        fat_pct=fat_pct,
        fiber_pct=fiber_pct,
        moisture_pct=moisture_pct,
        phosphorus_pct=phosphorus_pct,
        phosphorus_g_per_1000kcal=phos_1000,
        sodium_mg_per_100g=sodium_mg_100g,
        ingredients_raw=ingredients_raw,
        extracted_fields=tuple(extracted),
        warnings=tuple(warnings),
    )

import base64

import pytest

from app.domain.label_parser import parse_food_label_text
from app.services.label_ocr import OcrError, decode_label_image_base64, run_tesseract_ocr


def test_parse_pt_br_dry_label_with_kcal_per_kg_and_g_per_kg() -> None:
    raw = """
    Ração Premium Salmão Gatos Castrados
    Composição básica: farinha de salmão, arroz integral, polpa de beterraba, taurina.
    Níveis de garantia:
    Umidade (máx.): 100 g/kg
    Proteína bruta (mín.): 320 g/kg
    Extrato etéreo (mín.): 12,0%
    Matéria fibrosa (máx.): 3,5%
    Fósforo (mín.): 0,85%
    Sódio (mín.): 3.800 mg/kg
    Energia metabolizável: 3.600 kcal/kg
    """
    parsed = parse_food_label_text(raw)
    assert parsed.name == "Ração Premium Salmão Gatos Castrados"
    assert parsed.category == "dry"
    assert parsed.kcal_per_100g == 360.0
    assert parsed.moisture_pct == 10.0
    assert parsed.protein_pct == 32.0
    assert parsed.fat_pct == 12.0
    assert parsed.fiber_pct == 3.5
    assert parsed.phosphorus_pct == 0.85
    assert parsed.phosphorus_g_per_1000kcal == 2.36
    assert parsed.sodium_mg_per_100g == 380.0
    assert parsed.ingredients_raw is not None
    assert "farinha de salmão" in parsed.ingredients_raw
    assert "REVIEW_REQUIRED_BEFORE_SAVE" in parsed.warnings
    assert "MISSING_KCAL_PER_100G" not in parsed.warnings


def test_parse_en_wet_and_renal_labels() -> None:
    wet = """
    Ocean Salmon Pouch
    Ingredients: salmon, water, pork liver, taurine.
    Guaranteed Analysis:
    Moisture 80%
    Crude Protein 11.5%
    Crude Fat 4.2%
    Phosphorus 0.21%
    85 kcal/100g
    """
    parsed_wet = parse_food_label_text(wet)
    assert parsed_wet.category == "wet"
    assert parsed_wet.kcal_per_100g == 85.0
    assert parsed_wet.moisture_pct == 80.0
    assert parsed_wet.protein_pct == 11.5
    assert parsed_wet.phosphorus_pct == 0.21

    renal = parse_food_label_text("Renal Support Dry\nProtein 24%\nPhosphorus 4200 mg/kg")
    assert renal.category == "therapeutic"
    assert renal.phosphorus_pct == 0.42
    assert "MISSING_KCAL_PER_100G" in renal.warnings


def test_decode_label_image_base64_validation() -> None:
    fake_png = b"\x89PNG\r\n\x1a\n" + b"0" * 32
    data_url = "data:image/png;base64," + base64.b64encode(fake_png).decode("ascii")
    raw_bytes, ext = decode_label_image_base64(data_url)
    assert ext == ".png"
    assert raw_bytes == fake_png

    with pytest.raises(OcrError, match=r"Unsupported|Only PNG"):
        decode_label_image_base64(base64.b64encode(b"GIF89a......").decode("ascii"))

    with pytest.raises(OcrError, match="Invalid base64"):
        decode_label_image_base64("!!!not-base64!!!")


async def test_run_tesseract_validates_image_before_checking_binary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.services.label_ocr.shutil.which", lambda _: None)

    with pytest.raises(OcrError) as exc_info:
        await run_tesseract_ocr(base64.b64encode(b"GIF89a......").decode("ascii"))

    assert exc_info.value.code == "UNSUPPORTED_IMAGE_FORMAT"
    assert exc_info.value.status_code == 400

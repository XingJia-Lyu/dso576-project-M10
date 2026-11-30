from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def design_section() -> str:
    text = (ROOT / "validation.md").read_text(encoding="utf-8")
    return text.split("## 1. Design", 1)[1].split("## 2. Cases", 1)[0]


def test_design_answers_r3_pricing_calculator_and_switch_user():
    design = design_section()
    lowered = design.lower()

    assert "aws pricing calculator" in lowered
    assert "public pricing calculator" in lowered
    assert "in-console aws pricing calculator" in lowered
    assert "historical usage" in lowered
    assert "existing commitments" in lowered
    assert "worth switching" in lowered
    assert "spreadsheet" in lowered

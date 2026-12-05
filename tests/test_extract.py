"""Unit tests for structured field extraction fallback and parsing rules."""

import pytest

from orderlens.llm.mock import MockProvider
from orderlens.orders.extract import extract_fields_rule_based, extract_order_fields


def test_rule_based_extraction_clean() -> None:
    text = (
        "Please machine 10 pieces of a mounting flange in Aluminium 6061-T6. "
        "Dimensions: 120mm x 80mm x 15mm with tolerance ±0.125mm. "
        "Finish: Bead blasting. Delivery needed within 14 business days."
    )
    fields = extract_fields_rule_based(text)

    assert fields.material == "Aluminium 6061-T6"
    assert fields.quantity == 10
    assert "120mm x 80mm x 15mm" in (fields.dimensions or "")
    assert fields.tolerance_mm == 0.125
    assert fields.surface_finish == "Bead Blasting"
    assert fields.deadline_days == 14


def test_rule_based_dfm_parsing() -> None:
    text = (
        "Need 5 housings with wall thickness of 0.6mm and sharp 90-degree internal corners. "
        "Also features 4mm diameter hole drilled to 48mm depth."
    )
    fields = extract_fields_rule_based(text)

    assert fields.quantity == 5
    assert fields.wall_thickness_mm == 0.6
    assert fields.has_sharp_internal_corners is True
    assert fields.hole_diameter_mm == 4.0
    assert fields.hole_depth_mm == 48.0


@pytest.mark.asyncio
async def test_extract_order_fields_with_mock() -> None:
    text = "Machine 20 parts in Stainless Steel 304, tolerance ±0.025mm, delivery in 10 days."
    fields = await extract_order_fields(text, MockProvider())

    assert fields.material == "Stainless Steel 304"
    assert fields.quantity == 20
    assert fields.tolerance_mm == 0.025
    assert fields.deadline_days == 10

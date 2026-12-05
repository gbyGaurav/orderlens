"""Unit tests for each of the 6 individual factory checks."""

from orderlens.orders.checks import (
    check_deadline_feasibility,
    check_dfm_rules,
    check_finish_impact,
    check_material_validity,
    check_missing_required_fields,
    check_tolerance_capability,
)
from orderlens.orders.extract import ExtractedOrderFields
from orderlens.retrieval.hybrid import HybridRetriever


def test_missing_fields_check(test_retriever: HybridRetriever) -> None:
    # Incomplete fields (missing surface finish, deadline, tolerance) -> plural
    fields_incomplete = ExtractedOrderFields(material="Aluminium 6061-T6", quantity=5)
    res1 = check_missing_required_fields(fields_incomplete, test_retriever)
    assert res1.status == "missing"
    assert "were not given" in res1.message

    # Single missing required field (quantity missing) -> singular
    fields_one_missing = ExtractedOrderFields(
        material="Aluminium 6061-T6",
        tolerance="±0.125 mm",
        surface_finish="Bead Blasting",
        deadline_days=10,
    )
    res_one = check_missing_required_fields(fields_one_missing, test_retriever)
    assert res_one.status == "missing"
    assert "Quantity was not given" in res_one.message

    # Missing tolerance alone does NOT trigger red missing_fields (handled as yellow question)
    fields_no_tol = ExtractedOrderFields(
        material="Aluminium 6061-T6",
        quantity=5,
        surface_finish="Bead Blasting",
        deadline_days=10,
    )
    res_no_tol = check_missing_required_fields(fields_no_tol, test_retriever)
    assert res_no_tol.status == "ok"

    # Complete fields
    fields_complete = ExtractedOrderFields(
        material="Aluminium 6061-T6",
        quantity=5,
        tolerance="±0.125 mm",
        surface_finish="Bead Blasting",
        deadline_days=10,
    )
    res2 = check_missing_required_fields(fields_complete, test_retriever)
    assert res2.status == "ok"


def test_material_validity_check(test_retriever: HybridRetriever) -> None:
    # Missing material
    res_missing = check_material_validity(ExtractedOrderFields(material=None), test_retriever)
    assert res_missing.status == "missing"
    assert res_missing.title == "Material missing"

    # Standard valid
    res_ok = check_material_validity(
        ExtractedOrderFields(material="Aluminium 6061-T6"), test_retriever
    )
    assert res_ok.status == "ok"

    # Hazardous magnesium
    res_mag = check_material_validity(
        ExtractedOrderFields(material="Magnesium AZ31B"), test_retriever
    )
    assert res_mag.status == "blocker"
    assert "fire" in res_mag.message.lower()

    # Titanium procurement warning
    res_ti = check_material_validity(
        ExtractedOrderFields(material="Titanium Grade 5 (Ti-6Al-4V)"), test_retriever
    )
    assert res_ti.status == "warning"


def test_tolerance_capability_check(test_retriever: HybridRetriever) -> None:
    # Standard tolerance
    res_std = check_tolerance_capability(ExtractedOrderFields(tolerance_mm=0.125), test_retriever)
    assert res_std.status == "ok"

    # Impossible tolerance 1 micron
    res_imp = check_tolerance_capability(ExtractedOrderFields(tolerance_mm=0.001), test_retriever)
    assert res_imp.status == "blocker"
    assert "smaller than" in res_imp.message.lower()

    # Tight tolerance on thin wall
    res_thin_tight = check_tolerance_capability(
        ExtractedOrderFields(tolerance_mm=0.005, wall_thickness_mm=0.6), test_retriever
    )
    assert res_thin_tight.status == "blocker"
    assert res_thin_tight.title == "Tolerance too tight for wall"


def test_dfm_rules_check(test_retriever: HybridRetriever) -> None:
    # Good shape
    res_ok = check_dfm_rules(
        ExtractedOrderFields(
            material="Aluminium 6061-T6", wall_thickness_mm=3.0, internal_corner_radius_mm=3.2
        ),
        test_retriever,
    )
    assert res_ok.status == "ok"

    # Thin wall below absolute min -> BLOCKER
    res_thin = check_dfm_rules(
        ExtractedOrderFields(material="Aluminium 6061-T6", wall_thickness_mm=0.5), test_retriever
    )
    assert res_thin.status == "blocker"
    assert res_thin.title == "Wall too thin"

    # Thin wall between abs min and rec min -> WARNING
    res_thin_warn = check_dfm_rules(
        ExtractedOrderFields(material="Aluminium 6061-T6", wall_thickness_mm=1.2), test_retriever
    )
    assert res_thin_warn.status == "warning"

    # Sharp corner
    res_sharp = check_dfm_rules(
        ExtractedOrderFields(has_sharp_internal_corners=True), test_retriever
    )
    assert res_sharp.status == "warning"
    assert "90-degree" in res_sharp.message.lower()

    # Deep hole
    res_deep = check_dfm_rules(
        ExtractedOrderFields(hole_diameter_mm=2.5, hole_depth_mm=35.0), test_retriever
    )
    assert res_deep.status == "warning"
    assert "14.0 times" in res_deep.message.lower()


def test_finish_impact_check(test_retriever: HybridRetriever) -> None:
    # Valid finish
    res_ok = check_finish_impact(
        ExtractedOrderFields(material="Aluminium 6061-T6", surface_finish="Type II Anodizing"),
        test_retriever,
    )
    assert res_ok.status == "ok"

    # Incompatible brass anodizing
    res_brass = check_finish_impact(
        ExtractedOrderFields(material="Brass C36000", surface_finish="Anodizing"), test_retriever
    )
    assert res_brass.status == "warning"
    assert "cannot be anodized" in res_brass.message.lower()


def test_deadline_feasibility_check(test_retriever: HybridRetriever) -> None:
    # Feasible
    res_ok = check_deadline_feasibility(
        ExtractedOrderFields(quantity=10, deadline_days=14, surface_finish="Bead Blasting"),
        test_retriever,
    )
    assert res_ok.status == "ok"

    # Impossible rush 2 days
    res_rush = check_deadline_feasibility(
        ExtractedOrderFields(quantity=10, deadline_days=2), test_retriever
    )
    assert res_rush.status == "blocker"

    # Infeasible finish rush (3 days with anodizing)
    res_finish_rush = check_deadline_feasibility(
        ExtractedOrderFields(quantity=10, deadline_days=3, surface_finish="Type II Anodizing"),
        test_retriever,
    )
    assert res_finish_rush.status == "blocker"

    # Missing deadline (nothing written) vs ASAP
    res_none = check_deadline_feasibility(ExtractedOrderFields(quantity=10), test_retriever)
    assert res_none.status == "warning"
    assert res_none.message == "No deadline was given."
    assert "ASAP" not in res_none.message

    res_asap = check_deadline_feasibility(
        ExtractedOrderFields(quantity=10, is_asap=True, deadline_days=2), test_retriever
    )
    assert res_asap.status == "warning"
    assert "marked ASAP" in res_asap.message

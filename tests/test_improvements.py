"""Tests for plain-English UI, Start Here, citations, confidence, autofix, and Job Review Brief."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from orderlens.orders.engine import OrderCheckEngine
from orderlens.orders.extract import extract_fields_rule_based

COMBO_ORDER = (
    "Please manufacture 10 pieces of a precision enclosure body, dimensions 120mm x 80mm x 40mm. "
    "The design features pocket wall thickness of 0.6mm and specifies a very tight linear tolerance "
    "of ±0.005mm across the pocket walls. Finish: Bead blasting. Needed within 15 business days. "
    "(Note: material type is not specified)."
)


@pytest.mark.asyncio
async def test_per_check_citations_and_no_faq_noise(test_engine: OrderCheckEngine) -> None:
    result = await test_engine.run_precheck(COMBO_ORDER)
    checks_by_type = {c["check_type"]: c for c in result["checks"]}

    # Material check cites materials doc, never faq_c003
    mat_cits = checks_by_type["material_validity"]["citations"]
    assert len(mat_cits) >= 1
    assert all(c["chunk_id"].startswith("materials_") for c in mat_cits)

    # Tolerance check cites tolerances doc
    tol_cits = checks_by_type["tolerance_capability"]["citations"]
    assert len(tol_cits) >= 1
    assert all(c["chunk_id"].startswith("tolerances_") for c in tol_cits)

    # Wall check cites dfm_rules doc
    wall_cits = checks_by_type["dfm_rules"]["citations"]
    assert len(wall_cits) >= 1
    assert all(c["chunk_id"].startswith("dfm_rules_") for c in wall_cits)

    # Finish check cites finishes doc
    fin_cits = checks_by_type["finish_lead_time"]["citations"]
    assert len(fin_cits) >= 1
    assert all(c["chunk_id"].startswith("finishes_") for c in fin_cits)

    # No irrelevant faq_c003 or *_c000 header boilerplate anywhere
    all_cids = [c["chunk_id"] for chk in result["checks"] for c in chk["citations"]]
    assert "faq_c003" not in all_cids
    assert not any(cid.endswith("_c000") for cid in all_cids)


@pytest.mark.asyncio
async def test_severity_matches_text_and_no_timeline_in_banner(
    test_engine: OrderCheckEngine,
) -> None:
    result = await test_engine.run_precheck(COMBO_ORDER)
    checks_by_type = {c["check_type"]: c for c in result["checks"]}

    # Wall 0.6mm is below 1.0mm absolute minimum -> BLOCKER
    assert checks_by_type["dfm_rules"]["status"] == "blocker"
    assert checks_by_type["tolerance_capability"]["status"] == "blocker"
    assert checks_by_type["material_validity"]["status"] == "missing"
    assert checks_by_type["finish_lead_time"]["status"] == "ok"
    assert checks_by_type["deadline_feasibility"]["status"] == "ok"

    # Top banner must say what is blocking and NOT mention timeline when deadline is ok
    cust = result["customer_view"]
    assert cust["traffic_light"] == "red"
    assert "3 things need fixing" in cust["headline"]
    assert "timeline" not in cust["action_prompt"].lower()
    assert "material" in cust["action_prompt"].lower()
    assert "tolerance" in cust["action_prompt"].lower()
    assert "wall thickness" in cust["action_prompt"].lower()


@pytest.mark.asyncio
async def test_confidence_drops_when_material_missing(test_engine: OrderCheckEngine) -> None:
    # Missing material -> at most medium confidence
    res_no_mat = await test_engine.run_precheck(COMBO_ORDER)
    assert res_no_mat["confidence"] in ("medium", "low")
    assert len(res_no_mat["confidence_reason"]) > 0

    # Complete clean order -> high confidence & new green result text
    clean_order = (
        "Please machine 10 units of an electronics mounting flange. Material: Aluminium 6061-T6. "
        "Dimensions 120mm x 80mm x 15mm, tolerance ±0.125mm, Bead blasting finish, 14 business days."
    )
    res_clean = await test_engine.run_precheck(clean_order)
    assert res_clean["confidence"] == "high"
    assert res_clean["engineer_view"]["recommendation"] == "Go"
    cust_clean = res_clean["customer_view"]
    assert cust_clean["traffic_light"] == "green"
    assert cust_clean["headline"] == "No problems found in the details you wrote."
    assert (
        cust_clean["action_prompt"] == "An engineer will still review your order before production."
    )
    assert "ready to order" not in cust_clean["headline"].lower()
    assert "everything looks good" not in cust_clean["headline"].lower()
    assert "drawing" not in cust_clean["action_prompt"].lower()
    assert "drawing" not in cust_clean["customer_message"].lower()


@pytest.mark.asyncio
async def test_unknown_display_and_deduplicated_fixes(test_engine: OrderCheckEngine) -> None:
    result = await test_engine.run_precheck(COMBO_ORDER)
    facts = result["engineer_view"]["order_facts"]

    # Missing material and corner radius must display "Unknown", never "No"
    assert facts["material"] == "Unknown"
    assert facts["shape_details"]["sharp_internal_corners"] == "Unknown"
    assert facts["use_case"] == "Unknown"

    # Top fixes must have unique advice (no duplicates)
    top_fixes = result["customer_view"]["top_fixes"]
    assert len(top_fixes) == 3
    fix_strings = [tf["what_to_do"].strip().lower() for tf in top_fixes]
    assert len(fix_strings) == len(set(fix_strings))

    # Open questions must also have unique items
    questions = result["engineer_view"]["open_questions"]
    q_lower = [q.strip().lower() for q in questions]
    assert len(q_lower) == len(set(q_lower))

    # Job Review Brief has Recommendation = Hold, Setup notes, and Similar past orders placeholder
    assert result["engineer_view"]["recommendation"] == "Hold"
    assert len(result["engineer_view"]["setup_notes"]) >= 1
    assert len(result["engineer_view"]["similar_past_orders"]) >= 1


def test_suggest_fixes_and_autofix_confirmation_flow(client: TestClient) -> None:
    # 1. Suggest fixes for thin-wall + tight-tolerance + missing material sample
    sug_res = client.post("/api/orders/suggest-fixes", json={"description": COMBO_ORDER})
    assert sug_res.status_code == 200
    sug_data = sug_res.json()

    # Must propose exactly two changes: wall and tolerance
    suggestions = sug_data["suggestions"]
    assert len(suggestions) == 2
    ids = [s["id"] for s in suggestions]
    assert ids == ["wall_thickness", "tolerance"]
    assert suggestions[0]["label"] == "Wall thickness: 0.6 mm -> 2.0 mm"
    assert suggestions[1]["label"] == "Tolerance: ±0.005 mm -> ±0.05 mm"

    # Missing material must appear as a question, NOT as a change card
    assert "Please tell us the material" in sug_data["questions"]

    # 2. Rush order: never propose changing deadline, quantity, material, or finish
    rush_order = (
        "Urgent order: 15 sensor brackets in Aluminium 7075-T6, dimensions 70mm x 50mm x 25mm, "
        "tolerance ±0.05mm. Required finish: Black Type II Anodized. "
        "Must have delivery on site in 2 business days."
    )
    rush_sug = client.post("/api/orders/suggest-fixes", json={"description": rush_order}).json()
    assert rush_sug["suggestions"] == []

    # 3. Accept a single fix (wall_thickness only)
    single_res = client.post(
        "/api/orders/autofix",
        json={"description": COMBO_ORDER, "change_ids": ["wall_thickness"]},
    )
    assert single_res.status_code == 200
    single_data = single_res.json()
    assert single_data["changes_applied"] == ["Wall thickness: 0.6 mm -> 2.0 mm"]
    assert "2.0mm" in single_data["fixed_description"]
    assert "±0.005mm" in single_data["fixed_description"]  # tolerance untouched
    assert "15 business days" in single_data["fixed_description"]  # deadline untouched
    assert "corner" not in single_data["fixed_description"].lower()
    assert "radius" not in single_data["fixed_description"].lower()

    # 4. Accept all fixes
    res = client.post("/api/orders/autofix", json={"description": COMBO_ORDER})
    assert res.status_code == 200
    data = res.json()

    assert data["before"]["overall_status"] == "blocker"
    assert data["changes_applied"] == [
        "Wall thickness: 0.6 mm -> 2.0 mm",
        "Tolerance: ±0.005 mm -> ±0.05 mm",
    ]
    assert "Please tell us the material" in data["questions"]

    # Deadline and corners must NEVER be touched
    assert "15 business days" in data["fixed_description"]
    assert "corner" not in data["fixed_description"].lower()
    assert "radius" not in data["fixed_description"].lower()

    after_checks = {c["check_type"]: c["status"] for c in data["after"]["checks"]}
    assert after_checks["dfm_rules"] == "ok"
    assert after_checks["tolerance_capability"] == "ok"
    assert after_checks["material_validity"] == "missing"
    assert after_checks["deadline_feasibility"] == "ok"
    assert after_checks["finish_lead_time"] == "ok"
    assert data["after"]["overall_status"] == "missing"


def test_start_here_page_and_no_banned_jargon(client: TestClient) -> None:
    res = client.get("/")
    assert res.status_code == 200
    html = res.text

    # Required Start Here elements
    assert "Get your metal part order right the first time." in html
    assert "This is a demo with SAMPLE data." in html
    assert "Try this example" in html
    assert "Start checking my order" in html

    # Required tab titles in order
    for tab_label in ["Start Here", "Check My Order", "Job Review Brief", "Ask a Question"]:
        assert tab_label in html

    # Check header pill, renames, suggestion confirmation UI, What we understood, and spellcheck=false
    assert "Demo mode - sample data" in html
    assert "Where this came from" in html
    assert "How sure are we?" in html
    assert "Suggested changes. Please confirm." in html
    assert "Accept all" in html
    assert "Ignore" in html
    assert "What we understood" in html
    assert 'spellcheck="false"' in html
    assert "No problems found in the details you wrote." in html
    assert "An engineer will still review your order before production." in html
    assert "Ready to order" not in html
    assert "Everything looks good" not in html

    # Ensure none of the banned words appear in index.html
    banned_words = ["rfq", "dfm", "retrieval", "grounding", "mock", "chunk", "deterministic"]
    html_lower = html.lower()
    for word in banned_words:
        assert not re.search(rf"\b{word}\b", html_lower), (
            f"Banned word '{word}' found in index.html"
        )

    # Also check visible text strings in app.js (excluding API property key chunk_id)
    app_js = Path("src/orderlens/web/app.js").read_text(encoding="utf-8")
    app_js_cleaned = app_js.replace("chunk_id", "source_key")
    for word in banned_words:
        assert not re.search(rf"\b{word}\b", app_js_cleaned.lower()), (
            f"Banned word '{word}' found in app.js"
        )


def test_inch_order_and_finish_anodize(client: TestClient) -> None:
    inch_order = (
        "5 pcs aluminium 6061 bracket, 4 x 3 x 1.5 inches, "
        "wall 0.04 inch, finish anodize, need in 10 days"
    )
    res = client.post("/api/orders/check", json={"description": inch_order})
    assert res.status_code == 200
    data = res.json()

    fields = data["structured_fields"]
    assert fields["material"] == "Aluminium 6061-T6"
    assert fields["quantity"] == 5
    assert fields["surface_finish"] == "Anodizing"
    assert fields["dimensions"] == "101.6 x 76.2 x 38.1 mm (4 x 3 x 1.5 inches)"
    assert abs(fields["wall_thickness_mm"] - 1.02) <= 0.01
    assert fields["wall_thickness_display"] == "1.02 mm (0.04 inch)"
    assert fields["deadline_days"] == 10

    checks = {c["check_type"]: c for c in data["checks"]}
    assert checks["finish_lead_time"]["status"] == "ok"
    assert checks["material_validity"]["status"] == "ok"
    assert checks["tolerance_capability"]["status"] == "warning"
    assert (
        checks["tolerance_capability"]["message"]
        == "No tolerance given. Is standard tolerance OK? (Standard is ±0.125 mm / ISO 2768-m)."
    )
    assert checks["missing_fields"]["status"] == "ok"

    cust = data["customer_view"]
    assert cust["traffic_light"] == "yellow"
    assert "Tolerance is missing." in cust["action_prompt"]
    assert "need changes" not in cust["action_prompt"].replace("Wall thickness needs changes.", "")


@pytest.mark.parametrize(
    ("finish_phrase", "expected_finish"),
    [
        ("finish anodize", "Anodizing"),
        ("finish anodise", "Anodizing"),
        ("finish anodised", "Anodizing"),
        ("finish anodized", "Anodizing"),
        ("finish anodizing", "Anodizing"),
        ("finish anodising", "Anodizing"),
        ("finish bead blast", "Bead Blasting"),
        ("finish bead blasted", "Bead Blasting"),
        ("finish bead blasting", "Bead Blasting"),
        ("finish powder coat", "Powder Coating"),
        ("finish powder coated", "Powder Coating"),
        ("finish passivate", "Passivation"),
        ("finish passivation", "Passivation"),
        ("finish as machined", "As-Machined"),
        ("finish as-machined", "As-Machined"),
        ("no finish", "As-Machined"),
    ],
)
def test_finish_variants_mapping(finish_phrase: str, expected_finish: str) -> None:
    desc = f"10 pcs Aluminium 6061-T6 block, 50 x 40 x 20 mm, {finish_phrase}, tolerance ±0.125mm, need in 10 days"
    fields = extract_fields_rule_based(desc)
    assert fields.surface_finish == expected_finish


def test_unrecognized_finish_asks_suggestion(client: TestClient) -> None:
    # Typo close to anodize still gives either a match or a suggestion, not missing
    typo_fields = extract_fields_rule_based(
        "10 pcs Aluminium 6061-T6 block, 50 x 40 x 20 mm, "
        "finish anodizze, tolerance ±0.125mm, need in 10 days"
    )
    assert typo_fields.surface_finish == "Anodizing" or bool(typo_fields.finish_suggestions)

    # Unrecognized finish ("chromate") asks "Did you mean: ...?" instead of calling it missing
    desc_unknown = (
        "10 pcs Aluminium 6061-T6 block, 50 x 40 x 20 mm, "
        "finish chromate, tolerance ±0.125mm, need in 10 days"
    )
    res = client.post("/api/orders/check", json={"description": desc_unknown})
    assert res.status_code == 200
    data = res.json()
    checks = {c["check_type"]: c for c in data["checks"]}
    fin_check = checks["finish_lead_time"]
    assert fin_check["status"] == "warning"
    assert "Did you mean:" in fin_check["message"]
    assert checks["missing_fields"]["status"] == "ok"


def test_material_typo_alluminium(client: TestClient) -> None:
    # Known grade with misspelled alluminium -> recognized directly
    fields_6061 = extract_fields_rule_based("5 pcs alluminium 6061 bracket, 50x40x20mm")
    assert fields_6061.material == "Aluminium 6061-T6"

    # Bare misspelled alluminium without grade -> asks Did you mean and banner says "Please confirm the material."
    res = client.post(
        "/api/orders/check",
        json={
            "description": "5 pcs alluminium bracket, 50 x 40 x 20 mm, tolerance ±0.125mm, finish anodize, need in 10 days"
        },
    )
    assert res.status_code == 200
    data = res.json()
    mat_check = {c["check_type"]: c for c in data["checks"]}["material_validity"]
    assert mat_check["status"] == "warning"
    assert "Did you mean" in mat_check["message"]
    assert data["customer_view"]["action_prompt"] == "Please confirm the material."
    assert "needs changes" not in data["customer_view"]["action_prompt"]


def test_deadline_missing_vs_asap_wording(client: TestClient) -> None:
    # No deadline written -> "No deadline was given.", never "marked ASAP"
    res_none = client.post(
        "/api/orders/check",
        json={
            "description": "10 pcs Aluminium 6061-T6 bracket, 50 x 40 x 20 mm, tolerance ±0.125mm, finish anodize"
        },
    )
    assert res_none.status_code == 200
    dl_none = {c["check_type"]: c for c in res_none.json()["checks"]}["deadline_feasibility"]
    assert dl_none["message"] == "No deadline was given."
    assert "ASAP" not in dl_none["message"]

    # Explicit ASAP -> uses marked ASAP wording
    res_asap = client.post(
        "/api/orders/check",
        json={
            "description": "10 pcs Aluminium 6061-T6 bracket, 50 x 40 x 20 mm, tolerance ±0.125mm, finish anodize, ASAP"
        },
    )
    assert res_asap.status_code == 200
    dl_asap = {c["check_type"]: c for c in res_asap.json()["checks"]}["deadline_feasibility"]
    assert "marked ASAP" in dl_asap["message"]


def test_banner_grammar_and_fix_button_hidden_without_suggestions(client: TestClient) -> None:
    # Missing tolerance + finish -> plural "Tolerance and finish are missing." + yellow/red check, 0 suggested changes
    desc_missing_two = "10 pcs Aluminium 6061-T6 bracket, 80 x 50 x 20 mm, need in 10 days"
    res = client.post("/api/orders/check", json={"description": desc_missing_two})
    assert res.status_code == 200
    cust = res.json()["customer_view"]
    assert "Tolerance and finish are missing." in cust["action_prompt"]
    assert "need changes" not in cust["action_prompt"]
    assert cust["suggested_changes_count"] == 0

    # Clean order -> green text, 0 suggested changes
    clean_desc = (
        "10 pcs Aluminium 6061-T6 bracket, 120mm x 80mm x 15mm, "
        "tolerance ±0.125mm, finish Bead blasting, need in 14 business days."
    )
    res_clean = client.post("/api/orders/check", json={"description": clean_desc})
    assert res_clean.status_code == 200
    cust_clean = res_clean.json()["customer_view"]
    assert cust_clean["traffic_light"] == "green"
    assert cust_clean["headline"] == "No problems found in the details you wrote."
    assert cust_clean["suggested_changes_count"] == 0

    # Missing material only -> red status, 0 suggested changes (Fix it for me hidden)
    missing_mat_only = (
        "10 pcs precision bracket, 120mm x 80mm x 15mm, "
        "tolerance ±0.125mm, finish Bead blasting, need in 14 business days."
    )
    res_mat = client.post("/api/orders/check", json={"description": missing_mat_only})
    assert res_mat.status_code == 200
    cust_mat = res_mat.json()["customer_view"]
    assert cust_mat["traffic_light"] == "red"
    assert "Material is missing." in cust_mat["action_prompt"]
    assert cust_mat["suggested_changes_count"] == 0

    # Thin-wall combo order -> has suggested changes > 0 (Fix it for me shown)
    res_combo = client.post("/api/orders/check", json={"description": COMBO_ORDER})
    assert res_combo.status_code == 200
    assert res_combo.json()["customer_view"]["suggested_changes_count"] == 2

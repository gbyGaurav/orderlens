"""Step B: Six factory domain checks grounded in the knowledge base."""

from dataclasses import dataclass
from typing import Any

from orderlens.orders.extract import ExtractedOrderFields
from orderlens.retrieval.hybrid import HybridRetriever


@dataclass
class CheckResult:
    check_type: str
    title: str
    status: str  # "ok" | "warning" | "missing" | "blocker"
    message: str
    why_it_matters: str
    fix: str
    citations: list[dict[str, Any]]


def _plural(count: int, singular: str, plural: str) -> str:
    return singular if count == 1 else plural


def _find_specific_citations(
    retriever: HybridRetriever,
    query: str,
    allowed_doc_ids: set[str],
    top_k: int = 2,
) -> list[dict[str, Any]]:
    """Retrieve only relevant, non-boilerplate citations from specified knowledge base docs."""
    candidates = retriever.retrieve(query, top_k=10)
    filtered = []
    for c in candidates:
        if c.chunk_id.endswith("_c000"):
            continue
        if c.doc_id not in allowed_doc_ids:
            continue
        if c.chunk_id == "faq_c003" and "faq" not in allowed_doc_ids:
            continue
        filtered.append(c.to_citation())
        if len(filtered) >= top_k:
            break
    return filtered


def check_missing_required_fields(
    fields: ExtractedOrderFields, retriever: HybridRetriever
) -> CheckResult:
    """Check 1: Verify presence of core order fields (quantity, finish, deadline)."""
    missing: list[str] = []
    cit_queries: list[tuple[str, set[str]]] = []

    if not fields.quantity:
        missing.append("Quantity")
        cit_queries.append(("Prototyping and Low Volume quantity lead time", {"lead_times"}))
    if not fields.surface_finish and not fields.raw_finish_text:
        missing.append("Surface finish")
        cit_queries.append(("As-Machined Finish Bead Blasting", {"finishes"}))
    if not fields.deadline_days and not fields.is_asap:
        missing.append("Delivery deadline")
        cit_queries.append(("Standard Manufacturing Lead Times", {"lead_times"}))

    # Tolerance alone is handled as a yellow question in check_tolerance_capability.
    # Include tolerance here only if quantity or multiple other fields are also missing.
    if not fields.tolerance and (not fields.quantity or len(missing) >= 1):
        missing.append("Tolerance")
        cit_queries.append(("Standard Commercial Tolerance ISO 2768-m", {"tolerances"}))

    citations: list[dict[str, Any]] = []
    seen_cids: set[str] = set()
    for q, doc_ids in cit_queries:
        for cit in _find_specific_citations(retriever, q, doc_ids, top_k=1):
            if cit["chunk_id"] not in seen_cids:
                seen_cids.add(cit["chunk_id"])
                citations.append(cit)
        if len(citations) >= 2:
            break

    # Trigger missing (red) if quantity is missing OR 2+ core fields are missing
    if not fields.quantity or len(missing) >= 2:
        n = len(missing)
        verb = _plural(n, "was", "were")
        return CheckResult(
            check_type="missing_fields",
            title="Missing details",
            status="missing",
            message=f"{', '.join(missing)} {verb} not given.",
            why_it_matters="The factory cannot price or plan your part without these details.",
            fix=f"Please add: {', '.join(missing)}.",
            citations=citations,
        )

    return CheckResult(
        check_type="missing_fields",
        title="Order details complete",
        status="ok",
        message="Quantity, finish, and deadline are all given.",
        why_it_matters="Having core details upfront avoids delays.",
        fix="No changes needed.",
        citations=[],
    )


def check_material_validity(
    fields: ExtractedOrderFields, retriever: HybridRetriever
) -> CheckResult:
    """Check 2: Verify material availability, machinability, and safety restrictions."""
    if not fields.material:
        if fields.raw_material_text:
            citations = _find_specific_citations(
                retriever,
                "Aluminium 6061-T6 Aluminium 7075-T6 Stock Availability",
                {"materials"},
                top_k=1,
            )
            suggs = ", ".join(fields.material_suggestions)
            return CheckResult(
                check_type="material_validity",
                title="Confirm material",
                status="warning",
                message=f"You wrote '{fields.raw_material_text}'. Did you mean: {suggs}?",
                why_it_matters="Each alloy cuts differently and has different stock sizes.",
                fix=f"Confirm the exact alloy grade, such as {suggs}.",
                citations=citations,
            )

        citations = _find_specific_citations(
            retriever,
            "Aluminium 6061-T6 Stock Availability Stainless Steel 304",
            {"materials"},
            top_k=1,
        )
        return CheckResult(
            check_type="material_validity",
            title="Material missing",
            status="missing",
            message="No metal or plastic type was written.",
            why_it_matters="Cutting tools, speeds, and stock depend on the metal.",
            fix="Tell us which metal to use, such as Aluminium 6061 or Stainless Steel 304.",
            citations=citations,
        )

    mat_lower = fields.material.lower()

    if "magnesium" in mat_lower:
        citations = _find_specific_citations(
            retriever,
            "Magnesium NOT machined fire explosion hazards",
            {"materials"},
            top_k=1,
        )
        return CheckResult(
            check_type="material_validity",
            title="Material not allowed",
            status="blocker",
            message="We cannot cut Magnesium because its dust is a fire hazard.",
            why_it_matters="Dry metal dust from Magnesium can catch fire inside our machines.",
            fix="Switch to Aluminium 6061-T6 or 7075-T6 for a light, strong part.",
            citations=citations,
        )

    if "plastic" in mat_lower or any(p in mat_lower for p in ["delrin", "pom", "peek", "ptfe"]):
        citations = _find_specific_citations(
            retriever, "Plastics Delrin POM PEEK PTFE secondary", {"materials"}, top_k=1
        )
        return CheckResult(
            check_type="material_validity",
            title="Plastic needs special setup",
            status="warning",
            message=f"{fields.material} is cut in a separate plastics work area.",
            why_it_matters="Plastics need special clamping so they do not bend or melt.",
            fix="Allow 2 extra business days, or switch to Aluminium 6061.",
            citations=citations,
        )

    if "titanium" in mat_lower:
        citations = _find_specific_citations(
            retriever,
            "Titanium Grade 5 Ti-6Al-4V limited inventory procurement",
            {"materials"},
            top_k=1,
        )
        return CheckResult(
            check_type="material_validity",
            title="Titanium stock limited",
            status="warning",
            message="Titanium Grade 5 plates may need 3 to 5 days to order in.",
            why_it_matters="Titanium heats up tools quickly and is not always on the shelf.",
            fix="Confirm stock size early and allow extra time and cost.",
            citations=citations,
        )

    alloy_queries = {
        "6061": "Aluminium 6061-T6 Machinability Stock Availability",
        "7075": "Aluminium 7075-T6 Machinability Stock Availability",
        "1018": "Mild Steel AISI 1018 Machinability Stock",
        "mild steel": "Mild Steel AISI 1018 Machinability Stock",
        "304": "Stainless Steel 304 Machinability Stock",
        "316": "Stainless Steel 316 Machinability Stock",
        "brass": "Brass C36000 Free-Cutting Machinability Stock",
        "c36000": "Brass C36000 Free-Cutting Machinability Stock",
    }
    for key, query in alloy_queries.items():
        if key in mat_lower:
            citations = _find_specific_citations(retriever, query, {"materials"}, top_k=1)
            return CheckResult(
                check_type="material_validity",
                title="Material in stock",
                status="ok",
                message=f"{fields.material} is kept in stock and cuts well.",
                why_it_matters="Stocked metals avoid supply delays.",
                fix="No changes needed.",
                citations=citations,
            )

    citations = _find_specific_citations(
        retriever, "Aluminium 6061 Mild Steel Stainless Brass", {"materials"}, top_k=1
    )
    return CheckResult(
        check_type="material_validity",
        title="Unknown material",
        status="warning",
        message=f"'{fields.material}' is not on our standard stocked metal list.",
        why_it_matters="Special alloys take longer to buy and test.",
        fix="Pick a standard metal like Aluminium 6061, Steel 1018, Stainless 304, or Brass.",
        citations=citations,
    )


def check_tolerance_capability(
    fields: ExtractedOrderFields, retriever: HybridRetriever
) -> CheckResult:
    """Check 3: Verify requested tolerance against machine limits and wall thickness."""
    if fields.tolerance_mm is None:
        citations = _find_specific_citations(
            retriever, "Standard Commercial Tolerance ISO 2768-m 0.125", {"tolerances"}, top_k=1
        )
        return CheckResult(
            check_type="tolerance_capability",
            title="Tolerance question",
            status="warning",
            message="No tolerance given. Is standard tolerance OK? (Standard is ±0.125 mm / ISO 2768-m).",
            why_it_matters="Parts that fit tightly together may need smaller limits than ±0.125 mm.",
            fix="Confirm standard ±0.125 mm is OK, or tell us the exact tolerance you need.",
            citations=citations,
        )

    tol = fields.tolerance_mm

    if tol < 0.003:
        citations = _find_specific_citations(
            retriever,
            "Impossible Tolerances tighter 0.003 grinding wire EDM blocked",
            {"tolerances"},
            top_k=1,
        )
        return CheckResult(
            check_type="tolerance_capability",
            title="Tolerance too tight",
            status="blocker",
            message=f"±{tol:.4f} mm is smaller than our cutting machines can hold.",
            why_it_matters="Limits under ±0.003 mm need grinding machines that we do not run.",
            fix="Loosen the tolerance to ±0.025 mm or wider.",
            citations=citations,
        )

    if tol <= 0.010 and fields.wall_thickness_mm is not None and fields.wall_thickness_mm < 2.0:
        citations = _find_specific_citations(
            retriever,
            "Ultra-Precision Tolerance thin-walled sections 2.0 mm deflection",
            {"tolerances"},
            top_k=1,
        )
        wall_disp = fields.wall_thickness_display or f"{fields.wall_thickness_mm} mm"
        return CheckResult(
            check_type="tolerance_capability",
            title="Tolerance too tight for wall",
            status="blocker",
            message=f"±{tol:.4f} mm cannot be held across a {wall_disp} wall.",
            why_it_matters="Cutting tools push and bend thin walls past this tiny limit.",
            fix="Relax the tolerance on thin walls to ±0.05 mm or ±0.125 mm.",
            citations=citations,
        )

    if tol < 0.010:
        citations = _find_specific_citations(
            retriever,
            "Ultra-Precision Tolerance 0.005 surcharge inspection",
            {"tolerances"},
            top_k=1,
        )
        return CheckResult(
            check_type="tolerance_capability",
            title="Very tight tolerance",
            status="warning",
            message=f"±{tol:.4f} mm needs trial cuts, special checks, and adds 3 to 5 days.",
            why_it_matters="Ultra-tight limits raise cost by 75% to 150%.",
            fix="Use ±0.005 mm only on key fitting faces, or relax to ±0.025 mm.",
            citations=citations,
        )

    if tol <= 0.030:
        citations = _find_specific_citations(
            retriever,
            "Tight Precision Tolerance 0.025 boring cost increase",
            {"tolerances"},
            top_k=1,
        )
        return CheckResult(
            check_type="tolerance_capability",
            title="Tight tolerance adds cost",
            status="warning",
            message=f"±{tol:.3f} mm needs slower passes and adds 20% to 40% to price.",
            why_it_matters="Tighter cuts take more machine time and special checks.",
            fix="Mark only key fitting faces with ±0.025 mm.",
            citations=citations,
        )

    citations = _find_specific_citations(
        retriever, "Standard Commercial Tolerance ISO 2768-m 0.125", {"tolerances"}, top_k=1
    )
    return CheckResult(
        check_type="tolerance_capability",
        title="Tolerance looks good",
        status="ok",
        message=f"Tolerance {fields.tolerance or f'±{tol} mm'} fits standard machine limits.",
        why_it_matters="Standard tolerances keep cutting fast and affordable.",
        fix="No changes needed.",
        citations=citations,
    )


def check_dfm_rules(fields: ExtractedOrderFields, retriever: HybridRetriever) -> CheckResult:
    """Check 4: Check part shape rules (walls, corner radii, hole depth ratios)."""
    issues: list[str] = []
    whys: list[str] = []
    fixes: list[str] = []
    citations: list[dict[str, Any]] = []
    seen_cids: set[str] = set()
    worst_status = "ok"
    title = "Part shape looks good"

    def _add_cit(query: str) -> None:
        for cit in _find_specific_citations(retriever, query, {"dfm_rules"}, top_k=1):
            if cit["chunk_id"] not in seen_cids:
                seen_cids.add(cit["chunk_id"])
                citations.append(cit)

    # 1. Wall thickness
    if fields.wall_thickness_mm is not None:
        wt = fields.wall_thickness_mm
        wall_disp = fields.wall_thickness_display or f"{wt} mm"
        mat_lower = (fields.material or "").lower()
        is_al = "alumin" in mat_lower
        is_ti = "titanium" in mat_lower
        if is_al:
            min_rec, min_abs = 1.5, 0.8
        elif is_ti:
            min_rec, min_abs = 2.5, 1.5
        else:
            min_rec, min_abs = 2.0, 1.0

        target_rec = (
            max(min_rec, 2.0)
            if (fields.tolerance_mm is not None and fields.tolerance_mm <= 0.010)
            else min_rec
        )

        if wt < min_abs:
            worst_status = "blocker"
            title = "Wall too thin"
            issues.append(f"Wall is {wall_disp}, below our {min_abs} mm hard limit.")
            whys.append("Walls this thin vibrate, bend, or break while cutting.")
            fixes.append(f"Make the wall at least {target_rec} mm thick.")
            _add_cit("Rule 1 Minimum Wall Thickness Aluminium Steels absolute minimum")
        elif wt < min_rec:
            if worst_status == "ok":
                worst_status = "warning"
                title = "Thin wall"
            issues.append(f"Wall is {wall_disp}, thinner than our {min_rec} mm guideline.")
            whys.append("Thin walls can shake during cutting and hurt finish.")
            fixes.append(f"Thicken the wall to {target_rec} mm or add support ribs.")
            _add_cit("Rule 1 Minimum Wall Thickness recommended")

    # 2. Internal corners
    if fields.has_sharp_internal_corners or (
        fields.internal_corner_radius_mm is not None and fields.internal_corner_radius_mm == 0.0
    ):
        if worst_status == "ok":
            worst_status = "warning"
            title = "Sharp inside corners"
        issues.append("90-degree square inside corners cannot be cut directly.")
        whys.append("Spinning cutting tools are round and always leave a curve.")
        fixes.append("Round inside corners to 3.0 mm or add corner relief cutouts.")
        _add_cit("Rule 2 Minimum Internal Corner Radii Cavity Pockets sharp")
    elif fields.internal_corner_radius_mm is not None and fields.internal_corner_radius_mm < 1.0:
        if worst_status == "ok":
            worst_status = "warning"
            title = "Small corner curve"
        rad_disp = fields.internal_corner_radius_display or f"{fields.internal_corner_radius_mm} mm"
        issues.append(f"Inside corner curve of {rad_disp} needs tiny fragile tools.")
        whys.append("Tiny cutters break easily and slow down cutting.")
        fixes.append("Increase the inside corner curve to at least 1.5 mm.")
        _add_cit("Rule 2 Minimum Internal Corner Radii")

    # 3. Hole depth-to-diameter ratio
    if fields.hole_diameter_mm and fields.hole_depth_mm:
        ratio = fields.hole_depth_mm / fields.hole_diameter_mm
        if ratio > 10.0:
            if worst_status == "ok":
                worst_status = "warning"
                title = "Deep hole"
            issues.append(f"Hole is {ratio:.1f} times deeper than wide (above our 10:1 max).")
            whys.append("Deep, narrow drills wander off center and snap.")
            fixes.append("Make the hole wider or shallower so depth is under 6 times width.")
            _add_cit("Rule 3 Hole Depth-to-Diameter Ratio 10:1")
        elif ratio > 6.0:
            if worst_status == "ok":
                worst_status = "warning"
                title = "Deep hole"
            issues.append(f"Hole is {ratio:.1f} times deeper than wide (above standard 6:1).")
            whys.append("Deep holes trap chips and need slow peck drilling.")
            fixes.append("Keep hole depth under 6 times its width if you can.")
            _add_cit("Rule 3 Hole Depth-to-Diameter Ratio 6:1")

    if issues:
        return CheckResult(
            check_type="dfm_rules",
            title=title,
            status=worst_status,
            message=" ".join(issues),
            why_it_matters=" ".join(whys),
            fix=" ".join(fixes),
            citations=citations,
        )

    return CheckResult(
        check_type="dfm_rules",
        title="Part shape looks good",
        status="ok",
        message="Wall thickness, corners, and holes follow factory shape rules.",
        why_it_matters="Clean shapes cut faster with less tool wear.",
        fix="No changes needed.",
        citations=[],
    )


def check_finish_impact(fields: ExtractedOrderFields, retriever: HybridRetriever) -> CheckResult:
    """Check 5: Verify surface finish compatibility and lead time implications."""
    if not fields.surface_finish:
        if fields.raw_finish_text:
            citations = _find_specific_citations(
                retriever,
                "Anodizing Bead Blasting Powder Coating Passivation",
                {"finishes"},
                top_k=1,
            )
            suggs = ", ".join(fields.finish_suggestions)
            return CheckResult(
                check_type="finish_lead_time",
                title="Finish not recognized",
                status="warning",
                message=f"Could not match '{fields.raw_finish_text}'. Did you mean: {suggs}?",
                why_it_matters="Different coatings add 1 to 5 days and change cost.",
                fix=f"Confirm one of these finishes: {suggs}.",
                citations=citations,
            )

        citations = _find_specific_citations(
            retriever, "As-Machined Finish Surface Roughness", {"finishes"}, top_k=1
        )
        return CheckResult(
            check_type="finish_lead_time",
            title="Finish missing",
            status="warning",
            message="No surface finish was written. Parts will ship as-cut.",
            why_it_matters="As-cut metal shows light tool marks.",
            fix="Confirm as-cut is OK, or pick bead blasting or anodizing.",
            citations=citations,
        )

    finish_lower = fields.surface_finish.lower()
    mat_lower = (fields.material or "").lower()

    if "anodiz" in finish_lower:
        if "brass" in mat_lower:
            citations = _find_specific_citations(
                retriever, "Anodizing Aluminium Only Brass", {"finishes", "materials"}, top_k=1
            )
            return CheckResult(
                check_type="finish_lead_time",
                title="Incompatible finish",
                status="warning",
                message="Brass cannot be anodized. Only Aluminium takes anodizing.",
                why_it_matters="Anodizing only works chemically on Aluminium parts.",
                fix="Pick nickel plating, clear coat, or as-cut finish for brass.",
                citations=citations,
            )
        elif "steel" in mat_lower and "stainless" not in mat_lower:
            citations = _find_specific_citations(
                retriever, "Anodizing Aluminium Only Mild steel", {"finishes"}, top_k=1
            )
            return CheckResult(
                check_type="finish_lead_time",
                title="Incompatible finish",
                status="warning",
                message="Mild steel cannot be anodized. It needs plating or powder coat.",
                why_it_matters="Anodizing works on Aluminium only, and bare steel rusts.",
                fix="Choose zinc plating, black oxide, or powder coating instead.",
                citations=citations,
            )

    if "steel" in mat_lower and "stainless" not in mat_lower:
        if "bead blast" in finish_lower or "as-machined" in finish_lower:
            citations = _find_specific_citations(
                retriever,
                "Mild Steel corrosion protection rust bead blast",
                {"materials", "finishes"},
                top_k=1,
            )
            return CheckResult(
                check_type="finish_lead_time",
                title="Rust protection needed",
                status="warning",
                message="Bare or bead-blasted mild steel will rust quickly.",
                why_it_matters="Moisture in the air rusts untreated steel.",
                fix="Add zinc plating, black oxide, or powder coating.",
                citations=citations,
            )

    extra_days = 0
    finish_query = "As-Machined Finish"
    if "hardcoat" in finish_lower or "type iii" in finish_lower:
        extra_days = 5
        finish_query = "Type III Hardcoat Anodizing"
    elif "anodiz" in finish_lower:
        extra_days = 4
        finish_query = "Type II Anodizing"
    elif "powder" in finish_lower:
        extra_days = 5
        finish_query = "Powder Coating"
    elif "passivat" in finish_lower:
        extra_days = 2
        finish_query = "Passivation Stainless Steel"
    elif "bead" in finish_lower:
        extra_days = 1
        finish_query = "Bead Blasting"

    citations = _find_specific_citations(retriever, finish_query, {"finishes"}, top_k=1)

    if extra_days >= 3 and fields.deadline_days is not None and fields.deadline_days <= extra_days:
        day_word = _plural(extra_days, "day", "days")
        return CheckResult(
            check_type="finish_lead_time",
            title="Finish needs more time",
            status="warning",
            message=f"{fields.surface_finish} alone takes {extra_days} business {day_word}.",
            why_it_matters="Coating tanks need extra days on top of cutting time.",
            fix=f"Allow at least {extra_days} extra business {day_word} for this finish.",
            citations=citations,
        )

    day_word = _plural(extra_days, "day", "days")
    extra_note = f" Adds +{extra_days} business {day_word}." if extra_days > 0 else ""
    return CheckResult(
        check_type="finish_lead_time",
        title="Surface finish looks good",
        status="ok",
        message=f"{fields.surface_finish} works well.{extra_note}",
        why_it_matters="This surface finish is supported in our shop.",
        fix="No changes needed.",
        citations=citations,
    )


def check_deadline_feasibility(
    fields: ExtractedOrderFields, retriever: HybridRetriever
) -> CheckResult:
    """Check 6: Verify requested deadline against production volume and secondary operations."""
    if fields.is_asap:
        citations = _find_specific_citations(
            retriever, "Prototyping Low Volume Standard Lead Time", {"lead_times"}, top_k=1
        )
        return CheckResult(
            check_type="deadline_feasibility",
            title="Deadline unclear",
            status="warning",
            message="Deadline was marked ASAP with no day count.",
            why_it_matters="The shop needs a target date to schedule machines.",
            fix="Pick a clear delivery window, such as 7 to 10 business days.",
            citations=citations,
        )

    if fields.deadline_days is None:
        citations = _find_specific_citations(
            retriever, "Prototyping Low Volume Standard Lead Time", {"lead_times"}, top_k=1
        )
        return CheckResult(
            check_type="deadline_feasibility",
            title="Deadline missing",
            status="warning",
            message="No deadline was given.",
            why_it_matters="The shop needs a target date to schedule machines.",
            fix="Pick a clear delivery window, such as 7 to 10 business days.",
            citations=citations,
        )

    deadline = fields.deadline_days
    qty = fields.quantity or 1
    finish_lower = (fields.surface_finish or "").lower()

    if qty <= 20:
        machining_days = 5
        vol_query = "Prototyping and Low Volume Lead Times"
    elif qty <= 100:
        machining_days = 10
        vol_query = "Medium Volume Lead Times"
    else:
        machining_days = 18
        vol_query = "Production Volume Lead Times"

    finish_days = 0
    if "hardcoat" in finish_lower or "type iii" in finish_lower:
        finish_days = 5
    elif "anodiz" in finish_lower:
        finish_days = 4
    elif "powder" in finish_lower:
        finish_days = 5
    elif "passivat" in finish_lower:
        finish_days = 2
    elif "bead" in finish_lower:
        finish_days = 1

    total_expected_days = machining_days + finish_days
    req_word = _plural(deadline, "day", "days")

    if deadline < 3:
        citations = _find_specific_citations(
            retriever,
            "Rush and Expedited Policy less than 3 business days",
            {"lead_times"},
            top_k=1,
        )
        return CheckResult(
            check_type="deadline_feasibility",
            title="Timeline too short",
            status="blocker",
            message=f"{deadline} business {req_word} is too fast to machine and ship.",
            why_it_matters="Orders under 3 business days cannot be guaranteed without manager sign-off.",
            fix="Move the deadline to 5 days or more (7 to 10 days with coating).",
            citations=citations,
        )

    if finish_days >= 3 and deadline < 5:
        citations = _find_specific_citations(
            retriever,
            "Rush and Expedited Policy less than 5 business days finishing",
            {"lead_times"},
            top_k=1,
        )
        return CheckResult(
            check_type="deadline_feasibility",
            title="Timeline too short for finish",
            status="blocker",
            message=f"{deadline} business {req_word} is not enough for cutting plus {fields.surface_finish}.",
            why_it_matters=f"The coating process alone takes {finish_days} business days.",
            fix=f"Allow at least {total_expected_days} business days, or ship parts as-cut.",
            citations=citations,
        )

    if deadline < total_expected_days:
        citations = _find_specific_citations(retriever, vol_query, {"lead_times"}, top_k=1)
        return CheckResult(
            check_type="deadline_feasibility",
            title="Timeline is tight",
            status="warning",
            message=f"{deadline} business {req_word} is shorter than our normal {total_expected_days}-day schedule.",
            why_it_matters="Rush scheduling needs open machine slots and a rush fee.",
            fix=f"Allow {total_expected_days} business days, or ask for a rush slot.",
            citations=citations,
        )

    citations = _find_specific_citations(retriever, vol_query, {"lead_times"}, top_k=1)
    return CheckResult(
        check_type="deadline_feasibility",
        title="Timeline looks good",
        status="ok",
        message=f"{deadline} business {req_word} fits our {total_expected_days}-day schedule.",
        why_it_matters="There is plenty of time to cut and finish your parts.",
        fix="No changes needed.",
        citations=citations,
    )

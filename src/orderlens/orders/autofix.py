"""Suggestion-based order fix helper for 'Fix it for me' workflow."""

import re
from dataclasses import dataclass

from orderlens.orders.checks import CheckResult
from orderlens.orders.extract import ExtractedOrderFields

_UNIT_PAT = r"(?:mm|inches|inch|in|\")"

_WALL_PAT_1 = re.compile(
    rf"((?:wall(?:\s+thickness)?\s*(?:of|is|are|designed\s+with|:)?\s*))(\d+(?:\.\d+)?\s*{_UNIT_PAT})",
    re.IGNORECASE,
)
_WALL_PAT_2 = re.compile(
    rf"(\d+(?:\.\d+)?\s*{_UNIT_PAT})(\s*(?:pocket\s+)?wall(?:s)?(?:\s+thickness)?)",
    re.IGNORECASE,
)
_TOL_PAT = re.compile(
    r"(?:±|\+/-)\s*\d+(?:\.\d+)?\s*(?:mm|inches|inch|in|\"|microns?|um|µm)?",
    re.IGNORECASE,
)
_SHARP_CORNER_PAT = re.compile(
    r"sharp\s+(?:\d+-degree\s+)?(?:square\s+)?(?:internal\s+)?corners?(?:\s*\(zero\s+radius\))?",
    re.IGNORECASE,
)
_RAD_PAT = re.compile(
    rf"((?:internal|inside|corner)?\s*radius\s*(?:of|is|:)?\s*)\d+(?:\.\d+)?\s*{_UNIT_PAT}",
    re.IGNORECASE,
)


@dataclass
class SuggestedChange:
    id: str
    label: str
    reason: str
    old_value: str
    new_value: str


@dataclass
class FixSuggestionsPlan:
    suggestions: list[SuggestedChange]
    questions: list[str]


def _fmt_mm(val: float) -> str:
    s = f"{val:.4f}".rstrip("0").rstrip(".")
    return f"{s} mm"


def propose_fixes(
    description: str,
    fields: ExtractedOrderFields,
    checks: list[CheckResult],
) -> FixSuggestionsPlan:
    """Propose changes only for failed shape/tolerance checks on features the user mentioned."""
    failed_types = {c.check_type: c for c in checks if c.status != "ok"}
    suggestions: list[SuggestedChange] = []
    questions: list[str] = []

    # 1. Material missing -> show as a question, NEVER a change
    mat_chk = failed_types.get("material_validity")
    if mat_chk and mat_chk.status == "missing":
        questions.append("Please tell us the material")

    # 2. Wall thickness (only if dfm_rules failed AND wall thickness was mentioned)
    dfm_chk = failed_types.get("dfm_rules")
    if dfm_chk and fields.wall_thickness_mm is not None:
        wt = fields.wall_thickness_mm
        mat_lower = (fields.material or "").lower()
        is_al = "alumin" in mat_lower
        is_ti = "titanium" in mat_lower
        min_rec = 1.5 if is_al else (2.5 if is_ti else 2.0)
        target_wt = (
            max(min_rec, 2.0)
            if (fields.tolerance_mm is not None and fields.tolerance_mm <= 0.010)
            else min_rec
        )

        if wt < min_rec and (_WALL_PAT_1.search(description) or _WALL_PAT_2.search(description)):
            old_disp = fields.wall_thickness_display or _fmt_mm(wt)
            reason = (
                "Walls under 1.0 mm bend and shake while cutting."
                if dfm_chk.status == "blocker"
                else f"Walls under {min_rec} mm can shake while cutting."
            )
            suggestions.append(
                SuggestedChange(
                    id="wall_thickness",
                    label=f"Wall thickness: {old_disp} -> {target_wt:.1f} mm",
                    reason=reason,
                    old_value=old_disp,
                    new_value=f"{target_wt:.1f} mm",
                )
            )

    # 3. Tolerance (only if tolerance_capability failed AND tolerance was mentioned)
    tol_chk = failed_types.get("tolerance_capability")
    if tol_chk and fields.tolerance_mm is not None and _TOL_PAT.search(description):
        tol = fields.tolerance_mm
        if tol < 0.05:
            old_tol = fields.tolerance or f"±{_fmt_mm(tol)}"
            if (
                fields.wall_thickness_mm is not None
                and fields.wall_thickness_mm < 2.0
                and tol <= 0.010
            ):
                reason = f"{old_tol} cannot be held on a thin {fields.wall_thickness_mm} mm wall."
            elif tol < 0.003:
                reason = "Limits under ±0.003 mm need grinding machines we do not run."
            else:
                reason = "This tight limit adds high cost and extra setup time."

            suggestions.append(
                SuggestedChange(
                    id="tolerance",
                    label=f"Tolerance: {old_tol} -> ±0.05 mm",
                    reason=reason,
                    old_value=old_tol,
                    new_value="±0.05 mm",
                )
            )

    # 4. Inside corner radius (only if dfm_rules failed AND customer mentioned sharp/small corners)
    if dfm_chk:
        if fields.has_sharp_internal_corners and _SHARP_CORNER_PAT.search(description):
            suggestions.append(
                SuggestedChange(
                    id="corner_radius",
                    label="Inside corners: sharp 90° -> 3.0 mm curve",
                    reason="Round cutting tools cannot cut sharp 90° inside corners.",
                    old_value="sharp 90°",
                    new_value="3.0 mm curve",
                )
            )
        elif (
            fields.internal_corner_radius_mm is not None
            and 0.0 < fields.internal_corner_radius_mm < 1.0
            and _RAD_PAT.search(description)
        ):
            old_rad = fields.internal_corner_radius_display or _fmt_mm(
                fields.internal_corner_radius_mm
            )
            suggestions.append(
                SuggestedChange(
                    id="corner_radius",
                    label=f"Inside corner curve: {old_rad} -> 1.5 mm",
                    reason="Very small corner curves need fragile tiny cutters.",
                    old_value=old_rad,
                    new_value="1.5 mm",
                )
            )

    # Never change deadline, quantity, material, or finish.
    return FixSuggestionsPlan(suggestions=suggestions, questions=questions)


def apply_selected_fixes(
    description: str,
    fields: ExtractedOrderFields,
    checks: list[CheckResult],
    change_ids: list[str] | None = None,
) -> tuple[str, list[SuggestedChange], list[str]]:
    """Applies only the approved suggestion IDs to order text without adding unmentioned features."""
    plan = propose_fixes(description, fields, checks)
    selected_ids = set(change_ids) if change_ids is not None else {s.id for s in plan.suggestions}

    updated = description.strip()
    applied: list[SuggestedChange] = []

    for sug in plan.suggestions:
        if sug.id not in selected_ids:
            continue

        if sug.id == "wall_thickness":
            target_no_space = sug.new_value.replace(" ", "")
            if _WALL_PAT_1.search(updated):
                updated = _WALL_PAT_1.sub(rf"\g<1>{target_no_space}", updated, count=1)
                applied.append(sug)
            elif _WALL_PAT_2.search(updated):
                updated = _WALL_PAT_2.sub(rf"{target_no_space}\g<2>", updated, count=1)
                applied.append(sug)

        elif sug.id == "tolerance":
            if _TOL_PAT.search(updated):
                updated = _TOL_PAT.sub("±0.05mm", updated, count=1)
                applied.append(sug)

        elif sug.id == "corner_radius":
            if _SHARP_CORNER_PAT.search(updated):
                updated = _SHARP_CORNER_PAT.sub("3.0mm rounded internal corners", updated, count=1)
                applied.append(sug)
            elif _RAD_PAT.search(updated):
                updated = _RAD_PAT.sub(r"\g<1>1.5mm", updated, count=1)
                applied.append(sug)

    return updated, applied, plan.questions

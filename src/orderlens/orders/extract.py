"""Step A: Order field extraction via LLM with robust regex/rule-based fallback."""

import difflib
import logging
import re
from typing import Any

from pydantic import BaseModel, Field

from orderlens.llm.base import LLMProvider

logger = logging.getLogger(__name__)

KNOWN_FINISHES = [
    "Anodizing",
    "Type II Anodizing",
    "Type III Hardcoat Anodizing",
    "Bead Blasting",
    "Powder Coating",
    "Passivation",
    "Zinc Plating",
    "Electroless Nickel Plating",
    "As-Machined",
]


class ExtractedOrderFields(BaseModel):
    """Pydantic model representing structured parameters parsed from an order description."""

    material: str | None = Field(default=None, description="Material alloy or family requested.")
    raw_material_text: str | None = Field(
        default=None, description="Unrecognized material phrase written by customer."
    )
    material_suggestions: list[str] = Field(
        default_factory=list, description="Suggested matching materials."
    )
    quantity: int | None = Field(default=None, description="Number of units/parts requested.")
    dimensions: str | None = Field(default=None, description="Overall part dimensions (L x W x H).")
    tolerance: str | None = Field(
        default=None, description="Specified linear or geometric tolerance."
    )
    tolerance_mm: float | None = Field(
        default=None, description="Parsed numerical tolerance in +/- mm."
    )
    surface_finish: str | None = Field(
        default=None, description="Requested surface finish or coating."
    )
    raw_finish_text: str | None = Field(
        default=None, description="Unrecognized finish phrase written by customer."
    )
    finish_suggestions: list[str] = Field(
        default_factory=list, description="Suggested matching finishes."
    )
    deadline_days: int | None = Field(
        default=None, description="Delivery deadline in business days."
    )
    is_asap: bool = Field(
        default=False, description="Whether delivery was requested ASAP/urgent without clear days."
    )
    use_case: str | None = Field(default=None, description="Intended application or context.")

    # Shape details
    wall_thickness_mm: float | None = Field(
        default=None, description="Wall thickness in mm if mentioned."
    )
    wall_thickness_display: str | None = Field(
        default=None, description="Wall thickness display string (with original unit if inches)."
    )
    internal_corner_radius_mm: float | None = Field(
        default=None, description="Internal corner radius in mm."
    )
    internal_corner_radius_display: str | None = Field(
        default=None, description="Corner radius display string."
    )
    has_sharp_internal_corners: bool = Field(
        default=False, description="True if sharp 90 deg corners requested."
    )
    hole_diameter_mm: float | None = Field(default=None, description="Drilled hole diameter in mm.")
    hole_diameter_display: str | None = Field(
        default=None, description="Hole diameter display string."
    )
    hole_depth_mm: float | None = Field(default=None, description="Drilled hole depth in mm.")
    hole_depth_display: str | None = Field(default=None, description="Hole depth display string.")
    thread_spec: str | None = Field(default=None, description="Thread designation if mentioned.")


EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "material": {"type": "string"},
        "quantity": {"type": "integer"},
        "dimensions": {"type": "string"},
        "tolerance": {"type": "string"},
        "tolerance_mm": {"type": "number"},
        "surface_finish": {"type": "string"},
        "deadline_days": {"type": "integer"},
        "is_asap": {"type": "boolean"},
        "use_case": {"type": "string"},
        "wall_thickness_mm": {"type": "number"},
        "internal_corner_radius_mm": {"type": "number"},
        "has_sharp_internal_corners": {"type": "boolean"},
        "hole_diameter_mm": {"type": "number"},
        "hole_depth_mm": {"type": "number"},
        "thread_spec": {"type": "string"},
    },
}

_UNIT_PAT = r"(mm|inches|inch|in|\")"


def _is_inch_unit(unit: str | None) -> bool:
    if not unit:
        return False
    u = unit.strip().lower()
    return u in ("in", "inch", "inches", '"')


def _fmt_num(val: float) -> str:
    return f"{val:.4f}".rstrip("0").rstrip(".")


def _convert_to_mm(val_str: str, unit: str | None, decimals: int = 2) -> tuple[float, str]:
    """Converts a numeric string + unit to mm and builds a clear display label."""
    raw_val = float(val_str)
    if _is_inch_unit(unit):
        mm_val = round(raw_val * 25.4, decimals)
        unit_label = unit.strip() if unit else "in"
        return (
            mm_val,
            f"{_fmt_num(mm_val)} mm ({val_str} {unit_label})"
            if unit_label != '"'
            else f'{_fmt_num(mm_val)} mm ({val_str}")',
        )
    return raw_val, f"{_fmt_num(raw_val)} mm"


def extract_fields_rule_based(text: str) -> ExtractedOrderFields:
    """Deterministic regex and pattern matching extractor for machining orders."""
    res = ExtractedOrderFields()
    lower = text.lower()

    # 1. Material extraction (handles common misspellings like "alluminium")
    mat_patterns = [
        (r"\b(?:all?umini?um|al)\s*6061(?:-t6)?", "Aluminium 6061-T6"),
        (r"\b(?:all?umini?um|al)\s*7075(?:-t6)?", "Aluminium 7075-T6"),
        (r"(?:mild\s+steel|steel\s*1018|aisi\s*1018|1018\s*steel)", "Mild Steel 1018"),
        (r"(?:stainless\s+(?:steel\s+)?316l?|ss\s*316l?|316l?\s*stainless)", "Stainless Steel 316"),
        (r"(?:stainless\s+(?:steel\s+)?304|ss\s*304|304\s*stainless)", "Stainless Steel 304"),
        (r"(?:brass\s*(?:c36000)?|c36000\s*brass)", "Brass C36000"),
        (r"(?:titanium\s*(?:grade\s*5|ti-6al-4v)?|ti-6al-4v)", "Titanium Grade 5 (Ti-6Al-4V)"),
        (r"(?:magnesium\s*(?:az31b)?|az31b)", "Magnesium AZ31B"),
        (r"(?:delrin|pom|peek|ptfe)", "Plastics (Secondary Cell)"),
    ]
    for pattern, name in mat_patterns:
        if re.search(pattern, lower):
            res.material = name
            break

    # Check for bare "aluminium" / "alluminium" without grade -> confirm grade
    if not res.material:
        bare_al = re.search(r"\b(all?umini?um)\b", lower)
        if bare_al:
            res.raw_material_text = bare_al.group(1)
            res.material_suggestions = ["Aluminium 6061-T6", "Aluminium 7075-T6"]
        else:
            mat_mention = re.search(
                r"\bmaterial\s*(?:is|type|:)?\s*([a-z0-9][a-z0-9\s-]{1,25}?)(?:,|\.|;|$)",
                lower,
            )
            if mat_mention:
                candidate = mat_mention.group(1).strip()
                if not any(
                    skip in candidate
                    for skip in ("not specified", "missing", "unknown", "tbd", "none")
                ):
                    res.raw_material_text = candidate
                    matches = difflib.get_close_matches(
                        candidate.title(),
                        [
                            "Aluminium 6061-T6",
                            "Aluminium 7075-T6",
                            "Mild Steel 1018",
                            "Stainless Steel 304",
                            "Stainless Steel 316",
                            "Brass C36000",
                            "Titanium Grade 5",
                        ],
                        n=2,
                        cutoff=0.45,
                    )
                    res.material_suggestions = matches or [
                        "Aluminium 6061-T6",
                        "Stainless Steel 304",
                    ]

    # 2. Quantity extraction
    qty_patterns = [
        r"\b(\d+)\s*(?:[\w-]+\s+){0,3}(?:pieces|units|pcs|parts|items|flanges|brackets|blocks|covers|housings|plates|pins|bushings)\b",
        r"(?:quantity|qty|need|machine|manufacture|quote|order|produce|make|for)\s*(?:of|is|:)?\s*(\d+)",
        r"^(\d+)\s+[\w-]+",
    ]
    for qpat in qty_patterns:
        m = re.search(qpat, lower)
        if m:
            try:
                res.quantity = int(m.group(1))
                break
            except ValueError:
                pass

    # 3. Dimensions (supports mm and inches / in / ")
    dim_match = re.search(
        rf"(\d+(?:\.\d+)?)\s*{_UNIT_PAT}?\s*[xX*×]\s*(\d+(?:\.\d+)?)\s*{_UNIT_PAT}?\s*[xX*×]\s*(\d+(?:\.\d+)?)\s*{_UNIT_PAT}?",
        text,
        re.IGNORECASE,
    )
    if dim_match:
        v1, u1, v2, u2, v3, u3 = dim_match.groups()
        raw_str = dim_match.group(0).strip()
        shared_unit = u3 or u2 or u1
        if _is_inch_unit(shared_unit) or _is_inch_unit(u1) or _is_inch_unit(u2):
            m1 = round(float(v1) * 25.4, 2) if _is_inch_unit(u1 or shared_unit) else float(v1)
            m2 = round(float(v2) * 25.4, 2) if _is_inch_unit(u2 or shared_unit) else float(v2)
            m3 = round(float(v3) * 25.4, 2) if _is_inch_unit(u3 or shared_unit) else float(v3)
            res.dimensions = f"{_fmt_num(m1)} x {_fmt_num(m2)} x {_fmt_num(m3)} mm ({raw_str})"
        else:
            res.dimensions = raw_str
    else:
        dia_match = re.search(
            rf"(\d+(?:\.\d+)?)\s*{_UNIT_PAT}\s*(?:diameter|dia)\s*[xX*×]\s*(\d+(?:\.\d+)?)\s*{_UNIT_PAT}\s*(?:length|long)",
            text,
            re.IGNORECASE,
        )
        if dia_match:
            v1, u1, v2, u2 = dia_match.groups()
            raw_str = dia_match.group(0).strip()
            if _is_inch_unit(u1) or _is_inch_unit(u2):
                m1 = round(float(v1) * 25.4, 2) if _is_inch_unit(u1) else float(v1)
                m2 = round(float(v2) * 25.4, 2) if _is_inch_unit(u2) else float(v2)
                res.dimensions = f"{_fmt_num(m1)} mm dia x {_fmt_num(m2)} mm ({raw_str})"
            else:
                res.dimensions = raw_str

    # 4. Tolerance (supports mm, inches / in / ", microns)
    tol_match = re.search(
        r"(?:±|\+/-)\s*(\d+(?:\.\d+)?)\s*(mm|inches|inch|in|\"|microns?|um|µm)?",
        text,
        re.IGNORECASE,
    )
    if tol_match:
        raw_num = tol_match.group(1)
        val = float(raw_num)
        unit = tol_match.group(2) or "mm"
        unit_l = unit.lower()
        if "micron" in unit_l or "um" in unit_l or "µm" in unit_l:
            val = val / 1000.0
            res.tolerance_mm = val
            res.tolerance = f"±{_fmt_num(val)} mm"
        elif _is_inch_unit(unit_l):
            mm_val = round(val * 25.4, 4)
            res.tolerance_mm = mm_val
            res.tolerance = f"±{_fmt_num(mm_val)} mm (±{raw_num} {unit.strip()})"
        else:
            res.tolerance_mm = val
            res.tolerance = f"±{_fmt_num(val)} mm"
    elif "iso 2768-m" in lower or "standard commercial tolerance" in lower:
        res.tolerance = "Standard ISO 2768-m (±0.125 mm)"
        res.tolerance_mm = 0.125
    elif "standard tolerance" in lower or "standard" in lower:
        res.tolerance = "Standard (±0.125 mm)"
        res.tolerance_mm = 0.125

    # 5. Surface finish (variants + misspellings + unrecognized fallback)
    finish_patterns = [
        (
            r"(?:hard[\s-]*coat\s*anod[iy][zs](?:e|ed|ing|ation)?|type\s*(?:iii|3)\s*anod[iy][zs](?:e|ed|ing|ation)?)",
            "Type III Hardcoat Anodizing",
        ),
        (
            r"(?:black|clear|blue|red|gold|green|silver)?\s*type\s*(?:ii|2)\s*anod[iy][zs](?:e|ed|ing|ation)?",
            "Type II Anodizing",
        ),
        (
            r"(?:(?:black|clear|blue|red|gold|green|silver)\s+)?anod[iy][zs](?:e|ed|ing|ation)?",
            "Anodizing",
        ),
        (r"(?:bead[\s-]*blast(?:ed|ing)?|glass[\s-]*bead(?:ing)?)", "Bead Blasting"),
        (r"passivat(?:e|ed|ion|ing)", "Passivation"),
        (r"powder[\s-]*coat(?:ed|ing)?", "Powder Coating"),
        (r"zinc[\s-]*plat(?:ed|ing)?", "Zinc Plating"),
        (r"(?:electroless[\s-]*nickel|nickel[\s-]*plat(?:ed|ing)?)", "Electroless Nickel Plating"),
        (r"(?:as[\s-]*machin(?:ed|ing)?|no\s+finish|uncoated)", "As-Machined"),
    ]
    for pat, name in finish_patterns:
        if re.search(pat, lower):
            res.surface_finish = name
            break

    if not res.surface_finish:
        fin_mention = re.search(
            r"\b(?:surface\s+finish|finish|coating)\s*(?:is|requested|:|of)?\s*([a-z0-9][a-z0-9\s-]{1,28}?)(?:,|\.|;|$|\bneed|\bdeliver)",
            lower,
        )
        if fin_mention:
            cand = fin_mention.group(1).strip()
            if not any(skip in cand for skip in ("not specified", "missing", "unknown", "tbd")):
                res.raw_finish_text = cand
                # Fuzzy match against known finishes & common base words
                lookup = {
                    "anodize": "Anodizing",
                    "anodise": "Anodizing",
                    "anodizing": "Anodizing",
                    "bead blast": "Bead Blasting",
                    "powder coat": "Powder Coating",
                    "passivate": "Passivation",
                    "passivation": "Passivation",
                    "as machined": "As-Machined",
                    "nickel plating": "Electroless Nickel Plating",
                    "zinc plating": "Zinc Plating",
                }
                close = difflib.get_close_matches(cand, list(lookup.keys()), n=3, cutoff=0.45)
                suggs: list[str] = []
                for c in close:
                    mapped = lookup[c]
                    if mapped not in suggs:
                        suggs.append(mapped)
                res.finish_suggestions = suggs or [
                    "Anodizing",
                    "Bead Blasting",
                    "Powder Coating",
                    "As-Machined",
                ]

    # 6. Deadline
    deadline_match = re.search(
        r"\b(\d+)\s*(?:business\s+days?|working\s+days?|days?|weeks?)\b",
        lower,
    )
    if deadline_match:
        val = int(deadline_match.group(1))
        matched_str = deadline_match.group(0)
        if "week" in matched_str:
            val = val * 5
        res.deadline_days = val
    elif "asap" in lower or "urgent" in lower or "rush" in lower:
        res.is_asap = True
        res.deadline_days = 2

    # 7. Use case
    use_match = re.search(
        r"(?:for\s+(?:our|a|an)?\s*)([\w\s]{4,35}?)(?:\.|$|,|dimensions|material)",
        lower,
    )
    if use_match:
        res.use_case = use_match.group(1).strip().capitalize()

    # 8. Shape features (with inch -> mm conversion everywhere)
    wall_match = re.search(
        rf"(?:wall(?:\s+thickness)?)\s*(?:of|is|are|designed\s+with|:)?\s*(\d+(?:\.\d+)?)\s*{_UNIT_PAT}",
        lower,
    )
    if not wall_match:
        wall_match = re.search(
            rf"(\d+(?:\.\d+)?)\s*{_UNIT_PAT}\s*(?:pocket\s+)?wall(?:s)?(?:\s+thickness)?",
            lower,
        )

    if wall_match:
        mm_val, disp = _convert_to_mm(wall_match.group(1), wall_match.group(2), decimals=2)
        res.wall_thickness_mm = mm_val
        res.wall_thickness_display = disp

    # Internal corner radius / sharp corners
    if re.search(
        r"sharp\s+(?:\d+-degree\s+)?(?:square\s+)?(?:internal\s+)?corners?|zero\s+radius", lower
    ):
        res.has_sharp_internal_corners = True
        res.internal_corner_radius_mm = 0.0
        res.internal_corner_radius_display = "Sharp 90° (0 mm)"
    else:
        rad_match = re.search(
            rf"(?:internal|inside|corner)?\s*radius\s*(?:of|is|:)?\s*(\d+(?:\.\d+)?)\s*{_UNIT_PAT}",
            lower,
        )
        if rad_match:
            mm_val, disp = _convert_to_mm(rad_match.group(1), rad_match.group(2), decimals=2)
            res.internal_corner_radius_mm = mm_val
            res.internal_corner_radius_display = disp

    # Hole diameter and depth (supports mm and inches)
    hole_match = re.search(
        rf"(\d+(?:\.\d+)?)\s*{_UNIT_PAT}\s*(?:diameter|dia|wide)?\s*(?:drilled\s+)?(?:to|through|x)?\s*(\d+(?:\.\d+)?)\s*{_UNIT_PAT}\s*(?:depth|deep)",
        lower,
    )
    if not hole_match:
        hole_match = re.search(
            rf"holes?\s*(?:of\s*)?(\d+(?:\.\d+)?)\s*{_UNIT_PAT}\s*(?:diameter|dia|wide)?\s*(?:drilled\s+to|drilled\s+through|to|x)?\s*(\d+(?:\.\d+)?)\s*{_UNIT_PAT}\s*(?:depth|deep)",
            lower,
        )

    if hole_match:
        d_mm, d_disp = _convert_to_mm(hole_match.group(1), hole_match.group(2), decimals=2)
        h_mm, h_disp = _convert_to_mm(hole_match.group(3), hole_match.group(4), decimals=2)
        res.hole_diameter_mm = d_mm
        res.hole_diameter_display = d_disp
        res.hole_depth_mm = h_mm
        res.hole_depth_display = h_disp
    else:
        dia_m = re.search(rf"(\d+(?:\.\d+)?)\s*{_UNIT_PAT}\s*(?:diameter|dia|wide)\s*holes?", lower)
        depth_m = re.search(rf"(\d+(?:\.\d+)?)\s*{_UNIT_PAT}\s*(?:depth|deep)", lower)
        if dia_m:
            d_mm, d_disp = _convert_to_mm(dia_m.group(1), dia_m.group(2), decimals=2)
            res.hole_diameter_mm = d_mm
            res.hole_diameter_display = d_disp
        if depth_m:
            h_mm, h_disp = _convert_to_mm(depth_m.group(1), depth_m.group(2), decimals=2)
            res.hole_depth_mm = h_mm
            res.hole_depth_display = h_disp

    return res


async def extract_order_fields(
    description: str,
    llm: LLMProvider,
) -> ExtractedOrderFields:
    """Extract structured fields using LLM if available, falling back to rule-based extraction."""
    rule_fields = extract_fields_rule_based(description)

    try:
        prompt = (
            "Extract CNC machining order parameters from the following order inquiry into structured JSON.\n\n"
            f"Order Description:\n{description}\n"
        )
        data = await llm.generate_json(
            prompt=prompt,
            schema=EXTRACTION_SCHEMA,
            system_instruction=(
                "You are an expert CNC machining estimator. Extract material, quantity, dimensions, tolerance, "
                "finish, deadline, and shape features from order text."
            ),
        )
        if data:
            llm_fields = ExtractedOrderFields.model_validate(data)
            merged_dict: dict[str, Any] = llm_fields.model_dump()
            for k, v in rule_fields.model_dump().items():
                if merged_dict.get(k) is None and v is not None:
                    merged_dict[k] = v
            return ExtractedOrderFields.model_validate(merged_dict)
    except Exception as exc:
        logger.info("LLM extraction failed or returned empty; using rule-based fallback: %s", exc)

    return rule_fields

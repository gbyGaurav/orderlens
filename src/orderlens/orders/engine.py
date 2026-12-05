"""Step C: Order check orchestration, customer checklist, and Job Review Brief."""

import uuid
from typing import Any

from orderlens.config import settings
from orderlens.llm.base import LLMProvider
from orderlens.orders.autofix import apply_selected_fixes, propose_fixes
from orderlens.orders.checks import (
    CheckResult,
    _find_specific_citations,
    check_deadline_feasibility,
    check_dfm_rules,
    check_finish_impact,
    check_material_validity,
    check_missing_required_fields,
    check_tolerance_capability,
)
from orderlens.orders.extract import ExtractedOrderFields, extract_order_fields
from orderlens.retrieval.hybrid import HybridRetriever
from orderlens.store import Store


def _plural(count: int, singular: str, plural: str) -> str:
    return singular if count == 1 else plural


def _join_plain(items: list[str]) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f", and {items[-1]}"


class OrderCheckEngine:
    """Orchestrates order field extraction, factory rule checks, and view generation."""

    def __init__(self, store: Store, llm: LLMProvider, retriever: HybridRetriever) -> None:
        self.store = store
        self.llm = llm
        self.retriever = retriever

    async def run_precheck(self, description: str, order_id: str | None = None) -> dict[str, Any]:
        """Runs the complete pre-check pipeline on an order description."""
        oid = order_id or f"ord_{uuid.uuid4().hex[:8]}"

        # Step A: Extract structured fields
        fields = await extract_order_fields(description, self.llm)

        # Step B: Run the 6 factory checks
        checks: list[CheckResult] = [
            check_missing_required_fields(fields, self.retriever),
            check_material_validity(fields, self.retriever),
            check_tolerance_capability(fields, self.retriever),
            check_dfm_rules(fields, self.retriever),
            check_finish_impact(fields, self.retriever),
            check_deadline_feasibility(fields, self.retriever),
        ]

        # Determine overall order status
        status_ranks = {"blocker": 4, "missing": 3, "warning": 2, "ok": 1}
        worst_status = "ok"
        for chk in checks:
            if status_ranks.get(chk.status, 0) > status_ranks.get(worst_status, 0):
                worst_status = chk.status

        # Determine confidence ("How sure are we?") with missing-field drop
        confidence, confidence_reason = self._compute_confidence(fields, description)

        # Setup notes from knowledge base for the engineer brief
        setup_notes, setup_citations = self._build_setup_notes(fields)

        # Collect unique citations actually used by checks & setup notes
        all_citations: list[dict[str, Any]] = []
        seen_chunks: set[str] = set()
        for chk in checks:
            for cit in chk.citations:
                cid = cit.get("chunk_id", "")
                if cid and cid not in seen_chunks:
                    seen_chunks.add(cid)
                    all_citations.append(cit)
        for cit in setup_citations:
            cid = cit.get("chunk_id", "")
            if cid and cid not in seen_chunks:
                seen_chunks.add(cid)
                all_citations.append(cit)

        # Step C: Customer View & Job Review Brief (Engineer View)
        fix_plan = propose_fixes(description, fields, checks)
        customer_view = self._build_customer_view(
            fields,
            checks,
            worst_status,
            suggested_changes_count=len(fix_plan.suggestions),
        )
        engineer_view = self._build_engineer_view(
            fields,
            checks,
            worst_status,
            confidence,
            confidence_reason,
            setup_notes,
            all_citations,
        )

        # Serialize checks
        checks_data = [
            {
                "check_type": c.check_type,
                "title": c.title,
                "status": c.status,
                "message": c.message,
                "why_it_matters": c.why_it_matters,
                "fix": c.fix,
                "citations": c.citations,
            }
            for c in checks
        ]

        fields_dict = fields.model_dump()
        self.store.save_order_check(
            order_id=oid,
            description=description,
            overall_status=worst_status,
            confidence=confidence,
            structured_fields=fields_dict,
            customer_view=customer_view,
            engineer_view=engineer_view,
            checks=checks_data,
        )

        return {
            "order_id": oid,
            "overall_status": worst_status,
            "confidence": confidence,
            "confidence_reason": confidence_reason,
            "structured_fields": fields_dict,
            "checks": checks_data,
            "customer_view": customer_view,
            "engineer_view": engineer_view,
            "citations": all_citations,
        }

    def _evaluate_checks(self, fields: ExtractedOrderFields) -> list[CheckResult]:
        return [
            check_missing_required_fields(fields, self.retriever),
            check_material_validity(fields, self.retriever),
            check_tolerance_capability(fields, self.retriever),
            check_dfm_rules(fields, self.retriever),
            check_finish_impact(fields, self.retriever),
            check_deadline_feasibility(fields, self.retriever),
        ]

    async def suggest_fixes(self, description: str) -> dict[str, Any]:
        """Returns proposed change cards and open questions without modifying the order."""
        fields = await extract_order_fields(description, self.llm)
        checks = self._evaluate_checks(fields)
        plan = propose_fixes(description, fields, checks)
        return {
            "suggestions": [
                {
                    "id": s.id,
                    "label": s.label,
                    "reason": s.reason,
                    "old_value": s.old_value,
                    "new_value": s.new_value,
                }
                for s in plan.suggestions
            ],
            "questions": plan.questions,
        }

    async def run_autofix(
        self, description: str, change_ids: list[str] | None = None
    ) -> dict[str, Any]:
        """Runs pre-check before and after applying only the accepted fix IDs."""
        before_result = await self.run_precheck(description)
        fields = await extract_order_fields(description, self.llm)
        checks = self._evaluate_checks(fields)
        fixed_desc, applied, questions = apply_selected_fixes(
            description, fields, checks, change_ids=change_ids
        )
        after_result = await self.run_precheck(fixed_desc)
        return {
            "fixed_description": fixed_desc,
            "changes_applied": [s.label for s in applied],
            "questions": questions,
            "before": before_result,
            "after": after_result,
        }

    def _compute_confidence(
        self, fields: ExtractedOrderFields, description: str
    ) -> tuple[str, str]:
        """Computes confidence ('high'|'medium'|'low') and a plain one-line reason."""
        query_text = f"{fields.material or ''} {fields.surface_finish or ''} {fields.tolerance or ''} {description}"
        retrieved_chunks = self.retriever.retrieve(query_text, top_k=3)
        base_conf = self.retriever.assess_confidence(retrieved_chunks)

        missing_count = sum(
            [
                1 if not fields.material else 0,
                1 if not fields.quantity else 0,
                1 if not fields.tolerance else 0,
                1 if not fields.surface_finish else 0,
                1 if (not fields.deadline_days and not fields.is_asap) else 0,
            ]
        )

        if base_conf == "low":
            return (
                "low",
                "This order did not closely match our factory rules, so an engineer should check it.",
            )

        if missing_count >= 2:
            return (
                "low",
                f"{missing_count} key details are missing, so an engineer needs to review this.",
            )

        if fields.material is None:
            return (
                "medium",
                "Material is missing, so metal cutting rules could not be checked fully.",
            )

        if missing_count == 1:
            return "medium", "One order detail is missing, so some checks used defaults."

        if base_conf == "medium":
            return "medium", "Some details only partly match our standard factory rules."

        return "high", "All key details matched our factory rules clearly."

    def _build_customer_view(
        self,
        fields: ExtractedOrderFields,
        checks: list[CheckResult],
        overall_status: str,
        suggested_changes_count: int = 0,
    ) -> dict[str, Any]:
        """Constructs a plain, friendly customer view with traffic light and max 3 top fixes."""
        severity_order = {"blocker": 0, "missing": 1, "warning": 2, "ok": 3}
        sorted_checks = sorted(checks, key=lambda c: severity_order.get(c.status, 3))

        # Deduplicate fixes across non-ok checks
        seen_fixes: set[str] = set()
        failing_checks: list[CheckResult] = []
        for chk in sorted_checks:
            if chk.status != "ok":
                norm_fix = chk.fix.strip().lower()
                if norm_fix not in seen_fixes:
                    seen_fixes.add(norm_fix)
                failing_checks.append(chk)

        # Traffic light & headline
        n_issues = len(failing_checks)
        thing_word = _plural(n_issues, "thing", "things")
        need_word = _plural(n_issues, "needs", "need")

        if overall_status in ("blocker", "missing"):
            traffic_light = "red"
            traffic_label = "Must fix"
            headline = f"Not ready yet. {n_issues} {thing_word} {need_word} fixing."
        elif overall_status == "warning":
            traffic_light = "yellow"
            traffic_label = "Fix recommended"
            headline = f"Almost ready. {n_issues} {thing_word} can be improved."
        else:
            traffic_light = "green"
            traffic_label = "Clear"
            headline = "No problems found in the details you wrote."

        # Exact blocking summary (mention timeline ONLY if deadline check failed)
        missing_topics: list[str] = []
        confirm_topics: list[str] = []
        change_topics: list[str] = []
        for chk in failing_checks:
            if chk.check_type == "material_validity":
                if not fields.material and fields.raw_material_text:
                    confirm_topics.append("material")
                elif chk.status == "missing":
                    missing_topics.append("material")
                else:
                    change_topics.append("material")
            elif chk.check_type == "tolerance_capability":
                if fields.tolerance_mm is None:
                    missing_topics.append("tolerance")
                else:
                    change_topics.append("tolerance")
            elif chk.check_type == "dfm_rules":
                if fields.wall_thickness_mm is not None and fields.wall_thickness_mm < 1.5:
                    change_topics.append("wall thickness")
                elif fields.has_sharp_internal_corners:
                    change_topics.append("inside corners")
                elif fields.hole_diameter_mm and fields.hole_depth_mm:
                    change_topics.append("hole depth")
                else:
                    change_topics.append("part shape")
            elif chk.check_type == "finish_lead_time":
                if not fields.surface_finish and not fields.raw_finish_text:
                    missing_topics.append("finish")
                else:
                    change_topics.append("surface finish")
            elif chk.check_type == "deadline_feasibility":
                if not fields.deadline_days and not fields.is_asap:
                    missing_topics.append("deadline")
                else:
                    change_topics.append("timeline")
            elif chk.check_type == "missing_fields":
                if fields.quantity is None:
                    missing_topics.append("quantity")

        missing_topics = list(dict.fromkeys(missing_topics))
        confirm_topics = list(dict.fromkeys(confirm_topics))
        change_topics = list(dict.fromkeys(change_topics))

        parts: list[str] = []
        if missing_topics:
            verb = _plural(len(missing_topics), "is", "are")
            parts.append(f"{_join_plain(missing_topics).capitalize()} {verb} missing.")
        if confirm_topics:
            parts.append(f"Please confirm the {_join_plain(confirm_topics)}.")
        if change_topics:
            verb = _plural(len(change_topics), "needs", "need")
            parts.append(f"{_join_plain(change_topics).capitalize()} {verb} changes.")

        action_prompt = (
            " ".join(parts)
            if parts
            else "An engineer will still review your order before production."
        )

        # Top fixes (max 3, ordered by severity)
        top_fixes: list[dict[str, Any]] = []
        for chk in failing_checks[:3]:
            top_fixes.append(
                {
                    "check_type": chk.check_type,
                    "title": chk.title,
                    "status": chk.status,
                    "what_is_wrong": chk.message,
                    "why_it_matters": chk.why_it_matters,
                    "what_to_do": chk.fix,
                    "citations": chk.citations,
                }
            )

        # Full checklist for "See all checks"
        checklist_items: list[dict[str, Any]] = []
        for chk in sorted_checks:
            checklist_items.append(
                {
                    "check_type": chk.check_type,
                    "title": chk.title,
                    "status": chk.status,
                    "message": chk.message,
                    "why_it_matters": chk.why_it_matters,
                    "suggested_fix": chk.fix if chk.status != "ok" else None,
                    "citations": chk.citations,
                }
            )

        # Polite copyable message for customer
        customer_message = self._build_customer_message(failing_checks)

        return {
            "traffic_light": traffic_light,
            "traffic_label": traffic_label,
            "headline": headline,
            "overall_status": overall_status,
            "action_prompt": action_prompt,
            "suggested_changes_count": suggested_changes_count,
            "top_fixes": top_fixes,
            "checklist": checklist_items,
            "customer_message": customer_message,
        }

    def _build_customer_message(self, failing_checks: list[CheckResult]) -> str:
        """Creates a short, polite message asking the customer for missing details or changes."""
        if not failing_checks:
            return "Hello! No problems were found in the details you wrote. An engineer will still review your order before production."

        lines = [
            "Hello! Thank you for sending your part order. Before we start, please help us with these updates:",
        ]
        seen_fixes: set[str] = set()
        idx = 1
        for chk in failing_checks:
            fix_text = chk.fix.strip()
            if fix_text.lower() in seen_fixes:
                continue
            seen_fixes.add(fix_text.lower())
            lines.append(f"{idx}. {chk.title}: {fix_text}")
            idx += 1
        lines.append("Please reply with these updates so we can move forward quickly. Thank you!")
        return "\n".join(lines)

    def _build_setup_notes(
        self, fields: ExtractedOrderFields
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Builds engineer setup notes drawn strictly from the knowledge base."""
        notes: list[dict[str, Any]] = []
        citations: list[dict[str, Any]] = []

        def _add_note(note_text: str, query: str, docs: set[str]) -> None:
            cits = _find_specific_citations(self.retriever, query, docs, top_k=1)
            notes.append({"note": note_text, "citations": cits})
            citations.extend(cits)

        if fields.wall_thickness_mm is not None and fields.wall_thickness_mm < 2.0:
            _add_note(
                "Thin walls need gentle cuts and rigid support to stop bending and chatter.",
                "Rule 1 Minimum Wall Thickness deflection chatter",
                {"dfm_rules"},
            )

        if fields.tolerance_mm is not None and fields.tolerance_mm <= 0.025:
            _add_note(
                "Tight tolerances need slower finish passes and climate-controlled CMM checks at 20°C.",
                "Tight Precision Tolerance CMM climate-controlled 20C",
                {"tolerances", "machines"},
            )

        if fields.has_sharp_internal_corners or (
            fields.internal_corner_radius_mm is not None and fields.internal_corner_radius_mm < 1.0
        ):
            _add_note(
                "Check tool reach for pocket corners. Use a cutter smaller than the corner curve.",
                "Rule 2 Minimum Internal Corner Radii cutter radius",
                {"dfm_rules"},
            )

        if (
            fields.hole_diameter_mm
            and fields.hole_depth_mm
            and (fields.hole_depth_mm / fields.hole_diameter_mm) > 6.0
        ):
            _add_note(
                "Deep holes need special parabolic drills, peck cycles, and slower feeds.",
                "Rule 3 Hole Depth-to-Diameter Ratio parabolic pecking",
                {"dfm_rules"},
            )

        if fields.surface_finish and "bead" in fields.surface_finish.lower():
            _add_note(
                "Mask threaded holes and tight sealing faces before bead blasting.",
                "Bead Blasting Critical sealing faces threads masked",
                {"finishes"},
            )
        elif fields.surface_finish and "anodiz" in fields.surface_finish.lower():
            _add_note(
                "Anodizing adds thickness to surfaces. Check thread and hole sizes before coating.",
                "Anodizing Dimensional Growth masked threads",
                {"finishes"},
            )
        elif fields.surface_finish and "powder" in fields.surface_finish.lower():
            _add_note(
                "Plug all threaded holes and mask mating faces before powder coating.",
                "Powder Coating threaded holes masked silicone",
                {"finishes"},
            )

        if fields.material:
            m = fields.material.lower()
            if "304" in m or "316" in m:
                _add_note(
                    "Stainless steel hardens while cutting. Use sharp carbide tools and firm chip clearing.",
                    "Stainless Steel 304 316 work-harden sharp carbide",
                    {"materials"},
                )
            elif "titanium" in m:
                _add_note(
                    "Titanium builds high tool heat. Use high-pressure through-spindle coolant and low RPM.",
                    "Titanium Grade 5 high-pressure coolant lower RPM",
                    {"materials"},
                )

        if not notes:
            _add_note(
                "Fits standard 3-axis mill setup (max 1200 x 480 x 550 mm) with normal clamping.",
                "3-Axis CNC Machining Centers Size Limits",
                {"machines"},
            )

        return notes, citations

    def _build_engineer_view(
        self,
        fields: ExtractedOrderFields,
        checks: list[CheckResult],
        overall_status: str,
        confidence: str,
        confidence_reason: str,
        setup_notes: list[dict[str, Any]],
        citations: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Constructs the one-page Job Review Brief for the approving engineer."""
        severity_order = {"blocker": 0, "missing": 1, "warning": 2, "ok": 3}
        sorted_checks = sorted(checks, key=lambda c: severity_order.get(c.status, 3))

        # Recommendation: Go / Hold / Needs engineer call
        if overall_status in ("blocker", "missing"):
            recommendation = "Hold"
            if overall_status == "blocker":
                recommendation_reason = (
                    "At least one part spec breaks factory limits and cannot be cut as written."
                )
                next_action = (
                    "Send the top fixes back to the customer before quoting or scheduling."
                )
            else:
                recommendation_reason = "Required order details are missing."
                next_action = "Ask the customer for the missing details before pricing."
        elif overall_status == "warning" or confidence == "low":
            recommendation = "Needs engineer call"
            recommendation_reason = (
                "The order can likely be made, but carries cost, shape, or timeline risks."
            )
            next_action = "Review the flagged risks and confirm tool setup or customer changes."
        else:
            recommendation = "Go"
            recommendation_reason = "All checked details fit factory rules and current stock."
            next_action = "Approve for quoting and review part details before production."

        # Risks ranked by severity (NO internal names!)
        risks: list[dict[str, str]] = []
        open_questions: list[str] = []
        seen_questions: set[str] = set()

        for chk in sorted_checks:
            if chk.status in ("blocker", "missing", "warning"):
                risks.append(
                    {
                        "severity": chk.status,
                        "title": chk.title,
                        "detail": chk.message,
                    }
                )
                q = chk.fix.strip()
                if q and q != "No changes needed." and q.lower() not in seen_questions:
                    seen_questions.add(q.lower())
                    open_questions.append(q)

        if confidence == "low":
            q_low = (
                "Check customer drawings by hand because several details are missing or unclear."
            )
            if q_low.lower() not in seen_questions:
                open_questions.append(q_low)

        # Sharp corners: Unknown if neither sharp nor radius was specified!
        if fields.has_sharp_internal_corners:
            sharp_display = "Yes (90° sharp corners)"
        elif fields.internal_corner_radius_mm is not None and fields.internal_corner_radius_mm > 0:
            sharp_display = "No"
        else:
            sharp_display = "Unknown"

        conf_label = (
            "High"
            if confidence == "high"
            else ("Medium" if confidence == "medium" else "Low - Needs engineer review")
        )

        deadline_display = (
            f"{fields.deadline_days} business {_plural(fields.deadline_days, 'day', 'days')}"
            if fields.deadline_days
            else ("ASAP (no date given)" if fields.is_asap else "Unknown")
        )

        return {
            "factory_name": settings.factory_name,
            "title": "Job Review Brief",
            "recommendation": recommendation,
            "recommendation_reason": recommendation_reason,
            "next_action": next_action,
            "overall_status": overall_status,
            "confidence": confidence,
            "confidence_label": conf_label,
            "confidence_reason": confidence_reason,
            "order_facts": {
                "material": fields.material or "Unknown",
                "quantity": fields.quantity if fields.quantity is not None else "Unknown",
                "dimensions": fields.dimensions or "Unknown",
                "tolerance": fields.tolerance or "Unknown",
                "surface_finish": fields.surface_finish or "Unknown",
                "deadline_days": deadline_display,
                "use_case": fields.use_case or "Unknown",
                "shape_details": {
                    "wall_thickness_mm": fields.wall_thickness_mm,
                    "wall_thickness_display": fields.wall_thickness_display,
                    "internal_corner_radius_mm": fields.internal_corner_radius_mm,
                    "internal_corner_radius_display": fields.internal_corner_radius_display,
                    "sharp_internal_corners": sharp_display,
                    "hole_diameter_mm": fields.hole_diameter_mm,
                    "hole_diameter_display": fields.hole_diameter_display,
                    "hole_depth_mm": fields.hole_depth_mm,
                    "hole_depth_display": fields.hole_depth_display,
                },
            },
            "technical_risks": risks,
            "open_questions": open_questions
            if open_questions
            else ["No open questions. All order details are clear."],
            "setup_notes": setup_notes,
            "similar_past_orders": [
                "No past order history is stored in this demo yet. Matching past jobs will appear here once logged."
            ],
            "citations": citations,
        }

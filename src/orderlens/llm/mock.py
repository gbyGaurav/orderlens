"""Deterministic offline mock provider used in tests and when no API key is provided."""

from typing import Any

import numpy as np


class MockProvider:
    """Offline deterministic provider that simulates structured extraction and grounded Q&A."""

    async def generate_text(self, prompt: str, system_instruction: str | None = None) -> str:
        prompt_lower = prompt.lower()

        # Extract only the question part if formatted with "Question:"
        question_part = prompt_lower
        if "question:" in prompt_lower:
            question_part = prompt_lower.split("question:")[-1].strip()

        # Check if prompt contains chunks for RAG question answering
        if "knowledge base context" in prompt_lower or "context:" in prompt_lower:
            if (
                "no relevant documents" in prompt_lower
                or "empty context" in prompt_lower
                or "cookie" in question_part
            ):
                return "I could not find this in the knowledge base. This inquiry requires factory engineer review."

            if "tolerance" in question_part:
                return (
                    "According to the factory tolerances document, standard commercial tolerance is ±0.125 mm. "
                    "Tight tolerances down to ±0.025 mm are achievable with a 20-40% cost increase, while "
                    "tolerances tighter than ±0.005 mm require engineering pre-approval and cannot be held on thin walls. "
                    "[tolerances_c000, tolerances_c001]"
                )
            elif (
                "material" in question_part
                or "magnesium" in question_part
                or "aluminium" in question_part
            ):
                if "magnesium" in question_part:
                    return (
                        "Magnesium is NOT machined in our facility due to extreme fire and explosion hazards with dry machining dust. "
                        "[materials_c006]"
                    )
                return (
                    "Our facility stocks Aluminium 6061-T6, 7075-T6, Mild Steel 1018, Stainless 304/316, and Brass C36000. "
                    "Titanium Ti-6Al-4V is stocked in limited quantities. [materials_c000, materials_c001]"
                )
            elif "finish" in question_part or "anodiz" in question_part:
                return (
                    "Type II anodizing adds 3 to 5 business days and applies to Aluminium 6061 and 7075 only. "
                    "Brass and mild steel cannot be anodized. [finishes_c002]"
                )
            elif (
                "dfm" in question_part
                or "wall thickness" in question_part
                or "radius" in question_part
            ):
                return (
                    "Minimum recommended wall thickness for Aluminium is 1.5 mm (absolute minimum 0.8 mm). "
                    "Inside pocket corner radii should be at least 1.0 mm (preferably 3.0 mm+), and hole depth-to-diameter "
                    "ratio should not exceed 6:1. [dfm_rules_c000, dfm_rules_c001]"
                )

            return "Based on the factory guidelines, standard manufacturing processes apply. [faq_c000]"

        return "OrderLens pre-check completed based on factory knowledge base guidelines."

    async def generate_json(
        self,
        prompt: str,
        schema: dict[str, Any] | None = None,
        system_instruction: str | None = None,
    ) -> dict[str, Any]:
        """Returns empty dict so that deterministic regex/rule extractor handles field extraction."""
        return {}

    async def embed(self, text: str) -> np.ndarray | None:
        """Returns None so retrieval uses BM25 directly in mock mode."""
        return None

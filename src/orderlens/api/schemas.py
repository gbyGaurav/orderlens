"""Pydantic v2 schemas for OrderLens API request and response models."""

from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    version: str
    factory_name: str = "Sample Factory"
    documents_count: int
    chunks_count: int
    llm_mode: str
    sample_data_notice: str = "SAMPLE - not real factory data"


class IngestResponse(BaseModel):
    message: str
    documents_ingested: int
    chunks_created: int


class DocSummary(BaseModel):
    id: str
    title: str
    source_path: str
    file_type: str
    chunk_count: int
    created_at: str


class DocsListResponse(BaseModel):
    documents: list[DocSummary]
    total_chunks: int


class CitationItem(BaseModel):
    chunk_id: str
    doc_title: str
    heading: str
    snippet: str


class AskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000, description="Question to ask")


class AskResponse(BaseModel):
    question: str
    answer: str
    confidence: str
    citations: list[CitationItem]
    sample_data_notice: str = "SAMPLE - not real factory data"


class OrderCheckRequest(BaseModel):
    description: str = Field(
        ..., min_length=5, description="Free-text CNC machining order description"
    )


class CheckItem(BaseModel):
    check_type: str
    title: str = ""
    status: str
    message: str
    why_it_matters: str = ""
    fix: str
    citations: list[CitationItem]


class TopFixCard(BaseModel):
    check_type: str
    title: str
    status: str
    what_is_wrong: str
    why_it_matters: str
    what_to_do: str
    citations: list[CitationItem]


class CustomerChecklistItem(BaseModel):
    check_type: str = ""
    title: str
    status: str
    message: str
    why_it_matters: str = ""
    suggested_fix: str | None = None
    citations: list[CitationItem] = []


class CustomerView(BaseModel):
    traffic_light: str = "green"
    traffic_label: str = "Ready"
    headline: str
    overall_status: str
    action_prompt: str
    suggested_changes_count: int = 0
    top_fixes: list[TopFixCard] = []
    checklist: list[CustomerChecklistItem]
    customer_message: str = ""


class EngineerFactSheet(BaseModel):
    material: str
    quantity: Any
    dimensions: str
    tolerance: str
    surface_finish: str
    deadline_days: str
    use_case: str
    shape_details: dict[str, Any] = {}


class EngineerRiskItem(BaseModel):
    severity: str
    title: str
    detail: str


class SetupNoteItem(BaseModel):
    note: str
    citations: list[CitationItem] = []


class EngineerView(BaseModel):
    factory_name: str = "Sample Factory"
    title: str
    recommendation: str = "Go"
    recommendation_reason: str = ""
    next_action: str = ""
    overall_status: str
    confidence: str
    confidence_label: str
    confidence_reason: str = ""
    order_facts: EngineerFactSheet
    technical_risks: list[EngineerRiskItem] = []
    open_questions: list[str]
    setup_notes: list[SetupNoteItem] = []
    similar_past_orders: list[str] = []
    citations: list[CitationItem]


class OrderCheckResponse(BaseModel):
    order_id: str
    overall_status: str
    confidence: str
    confidence_reason: str = ""
    structured_fields: dict[str, Any]
    checks: list[CheckItem]
    customer_view: CustomerView
    engineer_view: EngineerView
    citations: list[CitationItem]
    sample_data_notice: str = "SAMPLE - not real factory data"


class AutoFixRequest(BaseModel):
    description: str = Field(
        ..., min_length=5, description="Free-text CNC machining order description"
    )
    change_ids: list[str] | None = Field(
        default=None, description="Optional list of accepted suggestion IDs; null applies all"
    )


class SuggestedChangeItem(BaseModel):
    id: str
    label: str
    reason: str
    old_value: str
    new_value: str


class FixSuggestionsResponse(BaseModel):
    suggestions: list[SuggestedChangeItem]
    questions: list[str]


class AutoFixResponse(BaseModel):
    fixed_description: str
    changes_applied: list[str]
    questions: list[str] = []
    before: OrderCheckResponse
    after: OrderCheckResponse

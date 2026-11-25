"""Pydantic schemas for every structured LLM output (Requirement 1)."""
from typing import Literal, Optional
from pydantic import BaseModel, Field

Category = Literal[
    "quran", "hadith", "emotional_support", "general_knowledge", "religious_ruling", "chitchat"
]


class QuestionAnalysis(BaseModel):
    category: Category
    search_query: str = Field(description="Best single search query for retrieval")
    requires_human_review: bool = Field(
        description="True if the user needs a qualified scholar (fatwa / complex ruling)"
    )
    confidence: float = Field(description="Classifier confidence between 0 and 1")


class ChatReply(BaseModel):
    reply: str


class RewriteResult(BaseModel):
    standalone_question: str
    referenced_ids: list[str] = Field(
        default_factory=list,
        description="IDs of previously shown evidence the follow-up refers to",
    )


class QueryVariants(BaseModel):
    queries: list[str]


class RetrievalGrade(BaseModel):
    relevant_ids: list[str]
    sufficient: bool = Field(description="Is the relevant evidence enough to answer?")
    reasoning: str


class FinalAnswer(BaseModel):
    explanation: str
    used_evidence_ids: list[str]
    confidence: float
    safety_note: Optional[str] = None


class SafetyCheck(BaseModel):
    has_unsupported_claims: bool
    issues: list[str] = Field(default_factory=list)


class DocumentProposal(BaseModel):
    title: str
    summary: str
    doc_type: Literal["tafsir", "reference", "hadith_commentary", "other"]
    topics: list[str]
    risk_flags: list[str] = Field(
        default_factory=list,
        description="Anything a reviewer should double-check (unclear author, no sources...)",
    )

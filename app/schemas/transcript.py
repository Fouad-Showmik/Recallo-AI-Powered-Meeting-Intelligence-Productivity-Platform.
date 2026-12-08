
from pydantic import BaseModel, ConfigDict, Field

#A decision explicitly made during the meeting.
class DecisionExtraction(BaseModel):

    model_config = ConfigDict(extra="forbid")

    decision_text: str = Field(
        description="A clear description of the decision made."
    )

#An actionable task identified in the meeting.
class ActionItemExtraction(BaseModel):

    model_config = ConfigDict(extra="forbid")

    description: str = Field(
        description="A specific task or action that needs to be completed."
    )

    assignee_name: str | None = Field(
        description="Name of the responsible person, or null if unspecified."
    )

    assignee_email: str | None = Field(
        description="Email of the responsible person, or null if unspecified."
    )

    due_date: str | None = Field(
        description="Deadline in YYYY-MM-DD format, or null if not specified."
    )

    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence score between 0 and 1."
    )

#Complete structured intelligence extracted from a meeting.
class MeetingIntelligenceExtraction(BaseModel):

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(
        description="A comprehensive summary of the meeting."
    )

    key_points: list[str] = Field(
        description="The most important discussion points."
    )

    decisions: list[DecisionExtraction] = Field(
        description="Decisions explicitly agreed upon during the meeting."
    )

    action_items: list[ActionItemExtraction] = Field(
        description="Tasks, responsible people and deadlines identified."
    )

from typing import Literal, Optional
from pydantic import BaseModel, Field


class Deadline(BaseModel):
    date: str = Field(description="ISO date YYYY-MM-DD")
    what: str = Field(description="What must happen by this date, in English")
    source_text: str = Field(description="The exact Dutch sentence the date came from")
    verified: Optional[bool] = Field(None, description="Leave null. Set by the verifier, not by you.")


class Amount(BaseModel):
    value: float
    currency: str = "EUR"
    meaning: str = Field(description="e.g. 'amount to pay', 'refund', 'monthly installment'")


class Action(BaseModel):
    step: str
    how: Optional[str] = Field(None, description="Where/how: website, phone, mail, DigiD…")


class GlossaryTerm(BaseModel):
    dutch: str
    english: str
    explanation: str


class LetterAnalysis(BaseModel):
    sender: str
    letter_type: Literal[
        "tax_assessment", "tax_return_request", "fine", "payment_reminder",
        "invoice", "benefit_decision", "appointment", "information", "contract_change", "other",
    ]
    urgency: Literal["green", "orange", "red"]
    summary_en: str = Field(description="Plain-English summary, max 120 words")
    actions: list[Action]
    deadlines: list[Deadline]
    amounts: list[Amount]
    reference_numbers: list[str]
    glossary: list[GlossaryTerm]
    consequence_if_ignored: Optional[str] = None

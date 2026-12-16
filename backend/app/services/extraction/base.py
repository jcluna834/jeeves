"""Extraction contract shared by every extractor.

`ExtractedReceipt` is exactly what the LLM must return (enforced with structured
outputs). It is deliberately "dumb": amounts and dates are strings, as printed.
Turning them into typed values and checking they make sense is our job, in
`validation.py`, not the model's.
"""

from typing import Literal, Protocol

from pydantic import BaseModel, Field

Category = Literal[
    "Meals", "Transport", "Lodging", "Software", "Supplies", "Fuel", "Shipping", "Telecom",
    "Health", "Other",
]  # fmt: skip


class FieldConfidence(BaseModel):
    merchant: float = Field(description="0-1: how sure you are about the merchant name")
    purchase_date: float = Field(description="0-1: how sure you are about the purchase date")
    total: float = Field(description="0-1: how sure you are about the total amount")
    currency: float = Field(description="0-1: how sure you are about the currency")


class ExtractedReceipt(BaseModel):
    is_receipt: bool = Field(description="False if the document is not a receipt or invoice")
    merchant: str | None = Field(description="Trade name of the business, as customers know it")
    purchase_date: str | None = Field(description="Date of purchase, YYYY-MM-DD")
    currency: str | None = Field(description="ISO 4217 code, e.g. COP, USD")
    total: str | None = Field(
        description="Final amount printed on the receipt, e.g. 18500 or 21.50"
    )
    subtotal: str | None = Field(description="Amount before taxes, if printed")
    tax: str | None = Field(description="Total taxes (e.g. IVA), if printed")
    tip: str | None = Field(description="Tip, only if a tip amount is actually filled in")
    category: Category
    confidence: FieldConfidence
    notes: str | None = Field(description="Anything unusual a reviewer should know, briefly")


class ExtractionError(Exception):
    """Extraction failed; the message is safe to show to the user."""


class ReceiptExtractor(Protocol):
    name: str

    def extract(self, content: bytes, media_type: str) -> ExtractedReceipt: ...


SUPPORTED_MEDIA_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif", "application/pdf"}

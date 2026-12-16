"""Receipt extraction with Claude (vision + structured outputs)."""

import base64

import anthropic

from app.services.extraction.base import (
    SUPPORTED_MEDIA_TYPES,
    ExtractedReceipt,
    ExtractionError,
)

SYSTEM_PROMPT = """\
You read receipts and invoices for a corporate expense-management system. The data you \
extract is matched against corporate-card charges, so precision matters more than \
completeness: when a value is not printed or not legible, return null instead of guessing.

Field rules:
- merchant: the trade name customers know (e.g. "Café Luna"), not the legal entity name.
- purchase_date: the date of the purchase or invoice, as YYYY-MM-DD. Receipts from Colombia \
and Latin America usually print dates as DD/MM/YYYY.
- currency: ISO 4217. "$" on a Colombian receipt is COP unless USD is stated.
- total: the final amount printed on the receipt. If a tip line is left blank, do not add \
anything to the total and return tip as null.
- Amounts: plain decimal strings with "." as decimal separator, no thousands separators \
or currency symbols. Colombian receipts use "." to group thousands and "," for decimals: \
"$18.500" is "18500" and "$1.249.500,50" is "1249500.50". A US invoice's "$1,249.50" is \
"1249.50".
- tax: the sum of all taxes printed (IVA, impuesto al consumo/INC), if any.
- confidence: for each field, how sure you are that the value is legible and correct, from \
0 to 1. Use values below 0.6 when the image is blurry, digits are ambiguous, or you inferred \
the value instead of reading it.
- notes: one short sentence only if something is unusual (blank tip line, handwritten \
changes, partial receipt); otherwise null."""


class ClaudeExtractor:
    def __init__(self, model: str, client: anthropic.Anthropic | None = None):
        self.model = model
        self.name = f"claude:{model}"
        # With no explicit key the SDK resolves ANTHROPIC_API_KEY or an `ant auth login` profile.
        self._client = client or anthropic.Anthropic()

    def extract(self, content: bytes, media_type: str) -> ExtractedReceipt:
        if media_type not in SUPPORTED_MEDIA_TYPES:
            raise ExtractionError(f"Unsupported file type: {media_type}")

        data = base64.standard_b64encode(content).decode("ascii")
        if media_type == "application/pdf":
            source_block = {
                "type": "document",
                "source": {"type": "base64", "media_type": media_type, "data": data},
            }
        else:
            source_block = {
                "type": "image",
                "source": {"type": "base64", "media_type": media_type, "data": data},
            }

        try:
            response = self._client.beta.messages.parse(
                model=self.model,
                max_tokens=16000,
                system=SYSTEM_PROMPT,
                output_config={"effort": "medium"},
                # If a safety classifier declines (a false positive on a receipt is possible
                # but rare), retry server-side on Anthropic's recommended fallback model.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                output_format=ExtractedReceipt,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            source_block,
                            {"type": "text", "text": "Extract the data from this receipt."},
                        ],
                    }
                ],
            )
        except anthropic.AuthenticationError as exc:
            raise ExtractionError("The Anthropic API key is invalid.") from exc
        except anthropic.RateLimitError as exc:
            raise ExtractionError("Rate limited by the Anthropic API; try again shortly.") from exc
        except anthropic.BadRequestError as exc:
            raise ExtractionError(f"The receipt could not be processed: {exc.message}") from exc
        except anthropic.APIStatusError as exc:
            raise ExtractionError(f"Anthropic API error ({exc.status_code}).") from exc
        except anthropic.APIConnectionError as exc:
            raise ExtractionError("Could not reach the Anthropic API.") from exc

        if response.stop_reason == "refusal":
            raise ExtractionError("The model declined to process this document.")
        if response.stop_reason == "max_tokens":
            raise ExtractionError("The extraction was cut off; try again.")
        if response.parsed_output is None:
            raise ExtractionError("The model did not return a valid extraction.")
        return response.parsed_output

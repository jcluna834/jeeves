"""Merchant-name normalization and similarity.

Card statements and receipts name the same merchant differently:

    statement: "SQ *CAFE LUNA"              receipt: "Café Luna Roma Norte"
    statement: "AMZN MKTP MX"               receipt: "Amazon.com.mx"
    statement: "TAQUERIA EL FOGON"          receipt: "Taquería El Fogón S.A. de C.V."

We strip the noise (payment-processor prefixes, domains, store numbers, legal
suffixes, accents) and then compare with fuzzy matching. The alias table is
deliberately small and explicit; in production it would grow from the matches
users confirm.
"""

import re
import unicodedata
from functools import lru_cache

from rapidfuzz import fuzz

# "SQ *CAFE LUNA", "MERPAGO*PAPELERIA": the part before "*" is the processor, not the merchant.
PROCESSOR_PREFIX = re.compile(r"^(sq|sp|tst|paypal|pp|merpago|mp|clip|dlo|ifttt)\s*\*\s*")

LEGAL_SUFFIX = re.compile(
    r"\b("
    r"s\.?\s?a\.?\s?(p\.?\s?i\.?\s?)?de\s+c\.?\s?v\.?"  # S.A. de C.V., SAPI de CV
    r"|s\.?\s?de\s?r\.?\s?l\.?(\s+de\s+c\.?\s?v\.?)?"  # S. de R.L. (de C.V.)
    r"|inc\.?|llc\.?|ltd\.?|corp\.?"
    r")(?=\s|,|$)"
)

TLDS = {"com", "co", "mx", "net", "org", "io"}
DOMAIN = re.compile(r"\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|co|mx|net|org|io)(?:\.mx)?\b")

# Token-level rewrites: abbreviations and well-known brand aliases.
ALIASES = {
    "amzn": "amazon",
    "aws": "amazon web services",
    "rest": "restaurante",
    "mty": "monterrey",
    "nte": "norte",
}
NOISE_TOKENS = {"mktp"}


def _strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _domain_to_name(match: re.Match[str]) -> str:
    # "help.uber.com" -> "uber", "amazon.com.mx" -> "amazon"
    labels = [label for label in match.group(0).split(".") if label not in TLDS]
    return f" {labels[-1]} " if labels else " "


@lru_cache(maxsize=4096)
def normalize_merchant(name: str) -> str:
    text = _strip_accents(name).lower().strip()
    text = PROCESSOR_PREFIX.sub("", text)
    text = LEGAL_SUFFIX.sub(" ", text)
    text = DOMAIN.sub(_domain_to_name, text)
    text = re.sub(r"[^a-z0-9]+", " ", text)

    tokens: list[str] = []
    for token in text.split():
        if token.isdigit() or token in NOISE_TOKENS:  # store numbers, marketplace noise
            continue
        tokens.extend(ALIASES.get(token, token).split())
    return " ".join(tokens)


def merchant_similarity(a: str, b: str) -> float:
    """Similarity in [0, 1] between two raw merchant names."""
    na, nb = normalize_merchant(a), normalize_merchant(b)
    if not na or not nb:
        return 0.0
    # token_set_ratio handles extra words ("cafe luna" vs "cafe luna roma norte");
    # the space-less comparison handles glued names ("papelerialaestrella").
    by_tokens = fuzz.token_set_ratio(na, nb)
    glued = fuzz.ratio(na.replace(" ", ""), nb.replace(" ", ""))
    return max(by_tokens, glued) / 100

import pytest

from app.services.matching.normalize import merchant_similarity, normalize_merchant


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("SQ *CAFE LUNA", "cafe luna"),  # processor prefix
        ("MERPAGO*PAPELERIALAESTRELLA", "papelerialaestrella"),
        ("UBER *TRIP HELP.UBER.COM", "uber trip uber"),  # domain -> brand
        ("Amazon.com.mx", "amazon"),
        ("AMZN MKTP MX", "amazon mx"),  # alias + marketplace noise
        ("Taquería El Fogón S.A. de C.V.", "taqueria el fogon"),  # accents + legal suffix
        ("Figma, Inc.", "figma"),
        ("OFFICE DEPOT 0567", "office depot"),  # store number
        ("HOTEL BRISA MTY", "hotel brisa monterrey"),  # abbreviation
    ],
)
def test_normalize_merchant(raw, expected):
    assert normalize_merchant(raw) == expected


@pytest.mark.parametrize(
    ("receipt", "statement"),
    [
        ("Café Luna Roma Norte", "SQ *CAFE LUNA"),
        ("Papelería La Estrella", "MERPAGO*PAPELERIALAESTRELLA"),
        ("Amazon Web Services", "AWS EMEA AWS.AMAZON.CO"),
        ("Restaurante Los Arcos Polanco", "REST LOS ARCOS POLANCO"),
    ],
)
def test_same_merchant_scores_high(receipt, statement):
    assert merchant_similarity(receipt, statement) >= 0.9


@pytest.mark.parametrize(
    ("receipt", "statement"),
    [("Servicio Lomas del Valle", "PEMEX ES 4521"), ("Farmacia San Pablo", "OXXO INSURGENTES")],
)
def test_different_merchants_score_low(receipt, statement):
    assert merchant_similarity(receipt, statement) < 0.5


def test_empty_name_is_zero():
    assert merchant_similarity("", "OXXO") == 0.0

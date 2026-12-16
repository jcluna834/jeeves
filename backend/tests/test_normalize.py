import pytest

from app.services.matching.normalize import merchant_similarity, normalize_merchant


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("BOLD*CAFE LUNA", "cafe luna"),  # processor prefix
        ("WOMPI*PAPELERIALAESTRELLA", "papelerialaestrella"),
        ("SQ *CAFE LUNA", "cafe luna"),
        ("UBER *TRIP HELP.UBER.COM", "uber trip uber"),  # domain -> brand
        ("MercadoLibre.com.co", "mercadolibre"),
        ("MELI MKTP", "mercadolibre"),  # alias + marketplace noise
        ("Asadero El Fogón S.A.S.", "asadero el fogon"),  # accents + legal suffix
        ("Distribuidora Andina Ltda.", "distribuidora andina"),
        ("Taquería El Fogón S.A. de C.V.", "taqueria el fogon"),  # other LatAm suffixes too
        ("Figma, Inc.", "figma"),
        ("PANAMERICANA 0567", "panamericana"),  # store number
        ("HOTEL BRISA MDE", "hotel brisa medellin"),  # abbreviation
    ],
)
def test_normalize_merchant(raw, expected):
    assert normalize_merchant(raw) == expected


@pytest.mark.parametrize(
    ("receipt", "statement"),
    [
        ("Café Luna Chapinero", "BOLD*CAFE LUNA"),
        ("Papelería La Estrella", "WOMPI*PAPELERIALAESTRELLA"),
        ("Amazon Web Services", "AWS EMEA AWS.AMAZON.CO"),
        ("Restaurante La Farola Usaquén", "REST LA FAROLA USAQUEN"),
    ],
)
def test_same_merchant_scores_high(receipt, statement):
    assert merchant_similarity(receipt, statement) >= 0.9


@pytest.mark.parametrize(
    ("receipt", "statement"),
    [("EDS Lomas del Valle", "TERPEL ES 4521"), ("Droguería Cruz Verde", "EXITO EXPRESS")],
)
def test_different_merchants_score_low(receipt, statement):
    assert merchant_similarity(receipt, statement) < 0.5


def test_empty_name_is_zero():
    assert merchant_similarity("", "EXITO") == 0.0

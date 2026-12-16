"""Render extra receipts for charges that have no receipt in the demo data.

These are for trying live extraction with Claude: they are NOT in the demo cache,
so in demo mode they fail with "configure an API key". Each one is written as PNG
(to photograph or upload) and PDF (to upload as a document).

Usage (from backend/): uv run python -m scripts.generate_extra_receipts
"""

from app.config import REPO_DIR
from scripts.generate_sample_receipts import Layout, draw_receipt, render_lines

OUT_DIR = REPO_DIR / "data" / "extra_receipts"

# (file name, layout, extraction-like values, charge it should match)
RECEIPTS = [
    ("E01-github", Layout("github", ["GitHub, Inc.", "RECEIPT", "Team plan - 3 seats"],
                          [("GitHub Team (monthly)", None)], ["Thank you for using GitHub"],
                          english=True),
     {"total": "21.00", "subtotal": None, "tax": None, "purchase_date": "2026-12-05",
      "currency": "USD"}, "TXN-0012 GITHUB INC COP 84,791 (USD at FX + bank spread)"),
    ("E02-juan-valdez", Layout("juan-valdez", ["JUAN VALDEZ CAFE", "Parque 93, Bogota",
                               "Cra. 13 #93-40"], [("Tinto grande", "4800"), ("Pandebono", None)],
                               ["Gracias por tu visita"], tax_label="INC 8%"),
     {"total": "9800", "subtotal": "9074", "tax": "726", "purchase_date": "2026-12-01",
      "currency": "COP"}, "TXN-0013 JUAN VALDEZ PARQUE 93 COP 9,800"),
    ("E03-homecenter", Layout("homecenter", ["HOMECENTER", "Calle 80, Bogota",
                              "Sodimac Colombia S.A."],
                              [("Taladro inalambrico", "189000"), ("Juego de brocas", "32000"),
                               ("Extension 10 m", None)], card="VISA ****7730"),
     {"total": "289900", "subtotal": "243614", "tax": "46286", "purchase_date": "2026-12-05",
      "currency": "COP"}, "TXN-0020 HOMECENTER CALLE 80 COP 289,900"),
    ("E04-didi-food", Layout("didi-food", ["DiDi Food", "Recibo de pedido", "Pedido #DF-88213"],
                             [("Bowl de pollo", "21900"), ("Limonada de coco", "6500"),
                              ("Tarifa de envio", None)], ["Entregado a: Luis G."]),
     {"total": "32900", "subtotal": None, "tax": None, "purchase_date": "2026-12-11",
      "currency": "COP"}, "TXN-0011 DIDI FOOD COP 32,900"),
    ("E05-libreria", Layout("libreria", ["LIBRERIA NACIONAL", "Unicentro, Bogota",
                            "Av. 15 #124-30"], [("Libro: Contabilidad basica", "64000"),
                            ("Libro: Finanzas personales", None)],
                            ["Libros exentos de IVA"], card="AMEX ****3007"),
     {"total": "119000", "subtotal": None, "tax": None, "purchase_date": "2026-12-09",
      "currency": "COP"}, "no charge: paid with a personal card (orphan)"),
]  # fmt: skip


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, layout, ext, target in RECEIPTS:
        layout.items = [(d, a.replace(",", "") if a else a) for d, a in layout.items]
        image = draw_receipt(render_lines(layout, ext), layout)
        image.save(OUT_DIR / f"{name}.png", optimize=True)
        image.save(OUT_DIR / f"{name}.pdf", resolution=150)
        print(f"wrote {name}.png/.pdf  ->  {target}")


if __name__ == "__main__":
    main()

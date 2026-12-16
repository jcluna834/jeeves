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
      "currency": "USD"}, "TXN-0012 GITHUB INC MXN 408.82 (USD at FX + bank spread)"),
    ("E02-starbucks", Layout("starbucks", ["STARBUCKS", "Roma Norte, CDMX", "Orizaba 101"],
                             [("Latte venti", "68.00"), ("Galleta avena", None)],
                             ["Gracias por tu visita"]),
     {"total": "98.00", "subtotal": "84.48", "tax": "13.52", "purchase_date": "2026-12-01",
      "currency": "MXN"}, "TXN-0013 STARBUCKS ROMA NTE MXN 98.00"),
    ("E03-home-depot", Layout("home-depot", ["THE HOME DEPOT", "Tienda 8012 Coyoacan",
                              "Home Depot Mexico S. de R.L."],
                              [("Taladro inalambrico", "1,299.00"), ("Juego de brocas", "389.00"),
                               ("Extension 10 m", None)], card="VISA ****7730"),
     {"total": "2315.60", "subtotal": "1996.21", "tax": "319.39", "purchase_date": "2026-12-05",
      "currency": "MXN"}, "TXN-0020 HOME DEPOT MEXICO MXN 2,315.60"),
    ("E04-didi-food", Layout("didi-food", ["DiDi Food", "Recibo de pedido", "Pedido #DF-88213"],
                             [("Bowl de pollo", "149.00"), ("Agua de jamaica", "39.00"),
                              ("Tarifa de envio", None)], ["Entregado a: Luis G."]),
     {"total": "238.00", "subtotal": None, "tax": None, "purchase_date": "2026-12-11",
      "currency": "MXN"}, "TXN-0011 DIDI FOOD MXN 238.00"),
    ("E05-libreria", Layout("libreria", ["LIBRERIA EL SOTANO", "Av. Juarez 20, Centro",
                            "CDMX"], [("Libro: Contabilidad basica", "689.00"),
                            ("Libro: Finanzas personales", None)],
                            ["Gracias por leer"], card="AMEX ****3007"),
     {"total": "1187.50", "subtotal": None, "tax": None, "purchase_date": "2026-12-09",
      "currency": "MXN"}, "no charge: paid with a personal card (orphan)"),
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

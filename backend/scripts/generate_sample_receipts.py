"""Render the sample receipt images used in the demo (data/sample_receipts/).

The amounts, dates and merchants come from data/seed/receipt_scenarios.json, so
images and scenarios cannot drift apart. The images are committed; this script
only needs to run again if the scenarios change.

Usage (from backend/): uv run python -m scripts.generate_sample_receipts
"""

import json
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from app.config import REPO_DIR, get_settings

OUT_DIR = REPO_DIR / "data" / "sample_receipts"
WIDTH_CHARS = 38
FONT_SIZE = 18
MARGIN = 28
MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


@dataclass
class Layout:
    slug: str
    header: list[str]
    items: list[tuple[str, str | None]]  # None = remainder, so items add up exactly
    footer: list[str] = field(default_factory=list)
    card: str = "VISA ****4821"
    english: bool = False
    tip_line: bool = False
    tax_label: str = "IVA 19%"  # restaurants and bars charge impuesto al consumo (INC 8%)
    total_override: str | None = None  # what is actually printed, when the scenario is a misread
    blur: bool = False
    rotate: float = 0.0


LAYOUTS: dict[str, Layout] = {
    "R01": Layout("uber", ["Uber", "Recibo de viaje", "Pasajero: Ana T."],
                  [("Viaje UberX", None)], ["Gracias por viajar con Uber"]),
    "R02": Layout("uber", ["Uber", "Recibo de viaje", "Pasajero: Ana T."],
                  [("Viaje Uber Comfort", None)], ["Gracias por viajar con Uber"]),
    "R03": Layout("cafe-luna", ["CAFE LUNA", "Chapinero, Bogota", "Calle 57 #9-14"],
                  [("Latte grande", "7200"), ("Croissant", None)], ["Vuelve pronto!"],
                  tax_label="INC 8%", rotate=1.2),
    "R04": Layout("la-farola", ["RESTAURANTE LA FAROLA", "Usaquen, Bogota",
                  "Mesa 12  Comensales 4"],
                  [("Ajiaco x2", "64000"), ("Bandeja paisa", "48000"), ("Limonadas x4", None)],
                  ["Propina voluntaria no incluida"], tax_label="INC 8%", tip_line=True),
    "R05": Layout("hotel-brisa", ["HOTEL BRISA MEDELLIN", "Cra. 43A #7-50, El Poblado",
                  "Medellin, Antioquia", "Check-out"], [("Hospedaje 2 noches", None)],
                  ["Huesped: Ana Torres"]),
    "R06": Layout("exito", ["EXITO EXPRESS", "Calle 85 #11-20, Bogota", "Tienda 1234"],
                  [("Agua natural 1L", "3200"), ("Sandwich jamon", None)]),
    "R07": Layout("aws", ["Amazon Web Services, Inc.", "INVOICE", "Account: 4821-7730"],
                  [("Amazon EC2", "71.40"), ("Amazon S3", None)], ["Thank you for using AWS"],
                  english=True),
    "R08": Layout("figma", ["Figma, Inc.", "RECEIPT", "Professional plan"],
                  [("Figma Professional (monthly)", None)], english=True),
    "R09": Layout("mercadolibre", ["MercadoLibre.com.co", "Resumen de compra",
                  "Compra #2000005583120"],
                  [("Teclado inalambrico", "129000"), ("Mouse ergonomico", None)]),
    "R10": Layout("papeleria", ["PAPELERIA LA ESTRELLA", "Calle 19 #4-45, Bogota"],
                  [("Cuadernos x4", "15600"), ("Esferos caja", "9280"), ("Carpetas x10", None)],
                  total_override="35680", blur=True),
    "R11": Layout("asadero", ["ASADERO EL FOGON S.A.S.", "Av. Boyaca #68-12", "Bogota"],
                  [("Churrasco", "26000"), ("Limonada x2", "9000"), ("Arepa con queso", None)],
                  tax_label="INC 8%"),
    "R12": Layout("panamericana", ["PANAMERICANA", "Sucursal 0567"],
                  [("Resma papel carta x5", "64500"), ("Toner HP 85A", None)]),
    "R13": Layout("cantina", ["LA CANTINA DEL PARQUE", "Parque 93, Bogota", "Mesa 4"],
                  [("Cerveza nacional x6", "54000"), ("Aguardiente media", "68000"),
                   ("Picada", None)], tax_label="INC 8%"),
    "R14": Layout("gasolinera", ["EDS LOMAS DEL VALLE", "Estacion de servicio 4521",
                  "Cali, Valle del Cauca"], [("Gasolina corriente 7.4 gal", None)], ["Isla 3"]),
    "R15": Layout("servientrega", ["SERVIENTREGA", "Guia 2231 8850 7745"],
                  [("Envio nacional 24h", None)]),
    "R16": Layout("drogueria", ["DROGUERIA CRUZ VERDE", "Sucursal Cedritos"],
                  [("Acetaminofen 500mg", "8900"), ("Vitamina C", None)], card="MC ****1190"),
}  # fmt: skip


def money(value: Decimal, currency: str = "USD") -> str:
    """Print an amount the way a receipt in that currency would: "$18.500" for COP."""
    if currency == "COP":
        return "$" + f"{value:,.0f}".replace(",", ".")
    return f"{value:,.2f}"


def pair(left: str, right: str) -> str:
    return f"{left[: WIDTH_CHARS - len(right) - 1]:<{WIDTH_CHARS - len(right)}}{right}"


def render_lines(layout: Layout, ext: dict) -> list[tuple[str, str]]:
    """Return (style, text) lines; style is 'center', 'bold' or 'left'."""
    total = Decimal(ext["total"])
    subtotal = Decimal(ext["subtotal"]) if ext["subtotal"] else None
    tax = Decimal(ext["tax"]) if ext["tax"] else None
    items_sum = subtotal if subtotal is not None else total
    purchase = date.fromisoformat(ext["purchase_date"])
    currency = ext["currency"]

    known = sum(Decimal(a) for _, a in layout.items if a is not None)
    items = [(d, Decimal(a) if a is not None else items_sum - known) for d, a in layout.items]

    rule = "-" * WIDTH_CHARS
    lines = [("bold", layout.header[0])] + [("center", h) for h in layout.header[1:]]
    if layout.english:
        lines += [("center", f"{MONTHS_EN[purchase.month - 1]} {purchase.day}, {purchase.year}")]
    else:
        lines += [("center", f"Fecha: {purchase:%d/%m/%Y}  Hora: 14:32")]
    lines += [("left", rule)]
    lines += [("left", pair(desc, money(amount, currency))) for desc, amount in items]
    lines += [("left", rule)]

    if subtotal is not None:
        lines.append(("left", pair("Subtotal", money(subtotal, currency))))
    if tax is not None:
        lines.append(("left", pair(layout.tax_label, money(tax, currency))))
    printed_total = Decimal(layout.total_override) if layout.total_override else total
    label = "Amount paid" if layout.english else "TOTAL"
    lines.append(("bold", pair(f"{label} {currency}", money(printed_total, currency))))
    if layout.tip_line:
        lines.append(("left", pair("PROPINA:", "__________")))
        lines.append(("left", pair("TOTAL C/PROPINA:", "__________")))
    lines.append(("left", rule))
    lines.append(("left", f"{'Card' if layout.english else 'TARJETA'} {layout.card}"))
    lines += [("center", f) for f in layout.footer]
    return lines


def load_fonts() -> tuple[ImageFont.FreeTypeFont, ImageFont.FreeTypeFont]:
    for path in ("/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/Courier.ttc"):
        if Path(path).exists():
            return ImageFont.truetype(path, FONT_SIZE, index=0), ImageFont.truetype(
                path, FONT_SIZE, index=1
            )
    default = ImageFont.load_default(size=FONT_SIZE)
    return default, default


def draw_receipt(lines: list[tuple[str, str]], layout: Layout) -> Image.Image:
    regular, bold = load_fonts()
    char_w = regular.getlength("M")
    line_h = int(FONT_SIZE * 1.5)
    width = int(char_w * WIDTH_CHARS) + 2 * MARGIN
    height = line_h * len(lines) + 2 * MARGIN

    paper = (255, 255, 255) if layout.english else (250, 247, 238)
    img = Image.new("RGB", (width, height), paper)
    draw = ImageDraw.Draw(img)
    for i, (style, text) in enumerate(lines):
        font = bold if style == "bold" else regular
        y = MARGIN + i * line_h
        if style in ("center", "bold") and len(text) < WIDTH_CHARS:
            x = (width - font.getlength(text)) / 2
        else:
            x = MARGIN
        draw.text((x, y), text, fill=(35, 35, 35), font=font)

    if layout.blur:
        img = img.filter(ImageFilter.GaussianBlur(radius=1.8))
        img = ImageEnhance.Contrast(img).enhance(0.55)
    if layout.rotate:
        img = img.rotate(layout.rotate, expand=True, fillcolor=(205, 205, 205))
    return img


def main() -> None:
    scenarios = json.loads(
        (get_settings().seed_dir / "receipt_scenarios.json").read_text(encoding="utf-8")
    )
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob("R*.png"):
        old.unlink()
    for scenario in scenarios["receipts"]:
        layout = LAYOUTS[scenario["id"]]
        image = draw_receipt(render_lines(layout, scenario["extraction"]), layout)
        path = OUT_DIR / f"{scenario['id']}-{layout.slug}.png"
        image.save(path, optimize=True)
        print(f"wrote {path.relative_to(REPO_DIR)}")


if __name__ == "__main__":
    main()

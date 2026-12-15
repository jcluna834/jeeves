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
    total_override: str | None = None  # what is actually printed, when the scenario is a misread
    blur: bool = False
    rotate: float = 0.0


LAYOUTS: dict[str, Layout] = {
    "R01": Layout("uber", ["Uber", "Recibo de viaje", "Pasajero: Ana T."],
                  [("Viaje UberX", None)], ["Gracias por viajar con Uber"]),
    "R02": Layout("uber", ["Uber", "Recibo de viaje", "Pasajero: Ana T."],
                  [("Viaje Uber Comfort", None)], ["Gracias por viajar con Uber"]),
    "R03": Layout("cafe-luna", ["CAFE LUNA", "Roma Norte, CDMX", "Colima 142"],
                  [("Latte grande", "68.00"), ("Croissant", None)], ["Vuelve pronto!"], rotate=1.2),
    "R04": Layout("los-arcos", ["RESTAURANTE LOS ARCOS", "Polanco, CDMX", "Mesa 12  Comensales 4"],
                  [("Ceviche", "245.00"), ("Pescado zarandeado", "320.00"), ("Refrescos x4", None)],
                  ["Propina no incluida"], tip_line=True),
    "R05": Layout("hotel-brisa", ["HOTEL BRISA MONTERREY", "Av. Constitucion 300",
                  "Monterrey, N.L.", "Check-out"], [("Hospedaje 2 noches", None)],
                  ["Huesped: Ana Torres"]),
    "R06": Layout("oxxo", ["OXXO", "Insurgentes Sur 1234", "Tienda 1234"],
                  [("Agua natural 1L", "18.50"), ("Sandwich jamon", None)]),
    "R07": Layout("aws", ["Amazon Web Services, Inc.", "INVOICE", "Account: 4821-7730"],
                  [("Amazon EC2", "71.40"), ("Amazon S3", None)], ["Thank you for using AWS"],
                  english=True),
    "R08": Layout("figma", ["Figma, Inc.", "RECEIPT", "Professional plan"],
                  [("Figma Professional (monthly)", None)], english=True),
    "R09": Layout("amazon", ["Amazon.com.mx", "Resumen del pedido", "Pedido 702-5583120"],
                  [("Teclado inalambrico", "689.66"), ("Mouse ergonomico", None)]),
    "R10": Layout("papeleria", ["PAPELERIA LA ESTRELLA", "Calle Hidalgo 45"],
                  [("Cuadernos x4", "156.00"), ("Plumas caja", "92.80"), ("Folders x10", None)],
                  total_override="356.80", blur=True),
    "R11": Layout("taqueria", ["TAQUERIA EL FOGON", "S.A. de C.V.", "Av. Revolucion 88"],
                  [("Tacos al pastor x8", "206.90"), ("Horchata x2", "68.97"), ("Gringa", None)]),
    "R12": Layout("office-depot", ["OFFICE DEPOT", "Sucursal 0567"],
                  [("Papel bond 5 paq", "689.65"), ("Toner HP 85A", None)]),
    "R13": Layout("cantina", ["LA CANTINA DEL CENTRO", "Centro Historico, CDMX", "Mesa 4"],
                  [("Cerveza nacional x6", "413.79"), ("Mezcal x2", "340.00"), ("Botana", None)]),
    "R14": Layout("gasolinera", ["SERVICIO LOMAS DEL VALLE", "S.A. de C.V.",
                  "Estacion de servicio 4521"], [("Magna 39.6 L", None)], ["Bomba 3"]),
    "R15": Layout("estafeta", ["ESTAFETA", "Guia 8850 2231 7745"], [("Envio dia siguiente", None)]),
    "R16": Layout("farmacia", ["FARMACIA SAN PABLO", "Sucursal Del Valle"],
                  [("Paracetamol 500mg", "89.00"), ("Vitamina C", None)], card="MC ****1190"),
}  # fmt: skip


def money(value: Decimal) -> str:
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
    lines += [("left", pair(desc, money(amount))) for desc, amount in items]
    lines += [("left", rule)]

    if subtotal is not None:
        lines.append(
            ("left", pair("Subtotal" if not layout.english else "Subtotal", money(subtotal)))
        )
    if tax is not None:
        lines.append(("left", pair("IVA 16%", money(tax))))
    printed_total = Decimal(layout.total_override) if layout.total_override else total
    label = "Amount paid" if layout.english else "TOTAL"
    lines.append(("bold", pair(f"{label} {currency}", money(printed_total))))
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

from __future__ import annotations

import csv
import math
import random
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "output"
WIDTH = 1536
HEIGHT = 1024


@dataclass(frozen=True)
class CategorySpec:
    name: str
    labels: list[str]
    secondary: str
    ink: tuple[int, int, int]
    icon: str
    illustration: str


CATEGORY_SPECS: list[CategorySpec] = [
    CategorySpec("Fragile glass", ["GLASS - FRAGILE", "HANDLE WITH CARE", "FRAGILE GLASSWARE"], "HANDLE WITH CARE", (210, 52, 47), "glass", "glassware"),
    CategorySpec("Electronics", ["ELECTRONICS", "SENSITIVE EQUIPMENT", "HANDLE WITH CARE"], "STATIC SENSITIVE", (19, 86, 133), "electronics", "electronics_set"),
    CategorySpec("Plastic containers", ["PLASTIC CONTAINERS", "STACK SECURELY", "BOTTLED GOODS"], "SEALED PLASTIC GOODS", (31, 98, 73), "containers", "bottles"),
    CategorySpec("Books / non-fragile", ["BOOKS", "NON-FRAGILE PRINTED MATERIAL", "PRINTED MATERIAL"], "DENSE PAPER GOODS", (89, 56, 29), "books", "books_stack"),
    CategorySpec("Clothing", ["CLOTHING", "FOLDED GARMENTS", "TEXTILES"], "SOFT GOODS", (83, 75, 132), "clothing", "shirt_fold"),
    CategorySpec("Perishable / keep refrigerated", ["PERISHABLE", "KEEP REFRIGERATED", "COLD CHAIN"], "TEMP CONTROL REQUIRED", (37, 128, 173), "refrigerated", "cold_goods"),
    CategorySpec("Medical supplies", ["MEDICAL SUPPLIES", "STERILE GOODS", "CLINICAL SUPPLIES"], "STORE CLEAN AND DRY", (25, 125, 92), "medical", "medical_pack"),
    CategorySpec("Hazardous materials", ["HAZARDOUS MATERIALS", "CHEMICAL HANDLING", "WARNING"], "AUTHORIZED HANDLING ONLY", (193, 88, 20), "hazard", "hazmat"),
    CategorySpec("Lithium battery", ["LITHIUM BATTERY", "BATTERY PACKS", "CAUTION BATTERIES"], "DO NOT CRUSH", (185, 49, 47), "battery", "battery_pack"),
    CategorySpec("Keep dry", ["KEEP DRY", "PROTECT FROM MOISTURE", "DRY STORAGE"], "KEEP AWAY FROM WATER", (23, 91, 145), "dry", "umbrella_box"),
    CategorySpec("Food items", ["FOOD ITEMS", "PANTRY GOODS", "PACKAGED FOOD"], "SEALED CONSUMABLES", (171, 72, 33), "food", "produce_pack"),
    CategorySpec("Office supplies", ["OFFICE SUPPLIES", "STATIONERY", "DOCUMENT STORAGE"], "STACK FLAT", (67, 83, 97), "office", "office_pack"),
    CategorySpec("Computer parts", ["COMPUTER PARTS", "SENSITIVE COMPONENTS", "HANDLE WITH CARE"], "ESD CAUTION", (27, 109, 146), "chip", "pc_parts"),
    CategorySpec("Canned goods", ["CANNED GOODS", "SEALED FOOD CANS", "STACK EVENLY"], "HEAVY SEALED PACK", (94, 107, 36), "cans", "cans_pack"),
    CategorySpec("Cleaning supplies", ["CLEANING SUPPLIES", "HOUSEHOLD CHEMICALS", "STORE UPRIGHT"], "KEEP SEALED", (20, 119, 126), "cleaning", "cleaning_pack"),
]

DAMAGE_TYPES = [
    "crushed corners",
    "torn edges",
    "dented panels",
    "partially open flap",
    "creased sides",
    "slightly collapsed top",
]
DAMAGED_POSITIONS = {2, 5, 8, 11, 14, 17, 20, 23, 26, 29, 32, 35, 38, 41, 44, 47, 50}
SIZE_SEQUENCE = ["small-wide", "medium-standard", "large-square", "medium-tall", "large-wide", "small-square"]
LAYOUT_SEQUENCE = ["image-dominant", "text-dominant", "image-dominant", "text-dominant", "image-dominant", "image-dominant"]


def get_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    font_candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for candidate in font_candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def fit_font(draw: ImageDraw.ImageDraw, text: str, max_width: int, start_size: int) -> tuple[ImageFont.FreeTypeFont | ImageFont.ImageFont, tuple[int, int, int, int]]:
    size = start_size
    while size >= 28:
        font = get_font(size)
        bbox = draw.textbbox((0, 0), text, font=font, stroke_width=max(1, size // 18))
        if bbox[2] - bbox[0] <= max_width:
            return font, bbox
        size -= 2
    font = get_font(28)
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=1)
    return font, bbox


def build_plan() -> list[dict[str, str]]:
    sequence = CATEGORY_SPECS * 3 + CATEGORY_SPECS[:5]
    rows: list[dict[str, str]] = []
    damage_index = 0
    for i, spec in enumerate(sequence, start=1):
        damaged = i in DAMAGED_POSITIONS
        if i <= 45:
            label_text = spec.labels[(i - 1) // 15]
        else:
            label_text = spec.labels[(i - 46) % len(spec.labels)]
        rows.append(
            {
                "filename": f"image_{i:03d}.png",
                "category": spec.name,
                "damage_status": "damaged" if damaged else "intact",
                "damage_type": DAMAGE_TYPES[damage_index % len(DAMAGE_TYPES)] if damaged else "none",
                "box_size": SIZE_SEQUENCE[(i - 1) % len(SIZE_SEQUENCE)],
                "label_text": label_text,
                "secondary_text": spec.secondary,
                "icon": spec.icon,
                "illustration": spec.illustration,
                "ink": ",".join(str(v) for v in spec.ink),
                "layout": LAYOUT_SEQUENCE[(i - 1) % len(LAYOUT_SEQUENCE)],
            }
        )
        if damaged:
            damage_index += 1
    return rows


def draw_conveyor(draw: ImageDraw.ImageDraw) -> None:
    draw.rectangle((0, 0, WIDTH, HEIGHT), fill=(28, 29, 34))
    rail_color = (182, 183, 186)
    rail_shadow = (110, 111, 115)
    draw.rectangle((70, 0, 122, HEIGHT), fill=rail_color)
    draw.rectangle((1414, 0, 1466, HEIGHT), fill=rail_color)
    draw.rectangle((122, 0, 130, HEIGHT), fill=rail_shadow)
    draw.rectangle((1406, 0, 1414, HEIGHT), fill=rail_shadow)

    roller_height = 86
    gap = 18
    y = -30
    while y < HEIGHT + 40:
        for offset, color in [(0, (22, 23, 27)), (6, (39, 40, 45)), (20, (79, 80, 88)), (34, (44, 45, 50))]:
            draw.rounded_rectangle((126, y + offset, 1410, y + roller_height - offset // 2), radius=28, fill=color)
        y += roller_height + gap


def add_cardboard_texture(image: Image.Image, box_rect: tuple[int, int, int, int], rng: random.Random) -> None:
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    x1, y1, x2, y2 = box_rect
    for _ in range(650):
        x = rng.randint(x1 + 8, x2 - 8)
        y = rng.randint(y1 + 8, y2 - 8)
        alpha = rng.randint(7, 16)
        shade = rng.randint(115, 155)
        draw.rectangle((x, y, x + 1, y + 1), fill=(shade, shade - 8, shade - 16, alpha))
    image.alpha_composite(overlay)


def box_dimensions(size_name: str, rng: random.Random) -> tuple[int, int]:
    if size_name == "small-wide":
        return rng.randint(820, 920), rng.randint(470, 540)
    if size_name == "medium-standard":
        return rng.randint(930, 1040), rng.randint(560, 640)
    if size_name == "large-square":
        side = rng.randint(900, 980)
        return side, side - rng.randint(10, 28)
    if size_name == "medium-tall":
        return rng.randint(860, 950), rng.randint(650, 730)
    if size_name == "large-wide":
        return rng.randint(1060, 1160), rng.randint(600, 680)
    side = rng.randint(720, 800)
    return side, side - rng.randint(0, 20)


def draw_box_base(image: Image.Image, rng: random.Random, size_name: str) -> tuple[tuple[int, int, int, int], Image.Image]:
    width, height = box_dimensions(size_name, rng)
    cx = WIDTH // 2 + rng.randint(-32, 32)
    cy = HEIGHT // 2 + rng.randint(-24, 24)
    x1 = cx - width // 2
    y1 = cy - height // 2
    x2 = cx + width // 2
    y2 = cy + height // 2

    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    shadow_rect = (x1 + 18, y1 + 26, x2 + 20, y2 + 22)
    draw.rounded_rectangle(shadow_rect, radius=18, fill=(0, 0, 0, 95))

    base = (203 + rng.randint(-5, 8), 161 + rng.randint(-4, 6), 112 + rng.randint(-5, 5), 255)
    draw.rounded_rectangle((x1, y1, x2, y2), radius=12, fill=base, outline=(118, 86, 55, 255), width=4)

    draw.rectangle((x1 + width * 0.47, y1, x1 + width * 0.53, y2), fill=(187, 145, 103, 128))
    draw.rectangle((x1 + width * 0.48, y1, x1 + width * 0.52, y2), fill=(214, 176, 132, 80))
    draw.line((x1 + width // 2, y1 + 6, x1 + width // 2, y2 - 6), fill=(165, 126, 89, 150), width=3)

    draw.line((x1 + 16, y1 + 10, x2 - 18, y1 + 10), fill=(226, 195, 154, 110), width=3)
    draw.line((x1 + 10, y2 - 12, x2 - 12, y2 - 12), fill=(133, 97, 63, 120), width=4)
    draw.line((x1 + 8, y1 + 20, x1 + 8, y2 - 16), fill=(118, 87, 58, 90), width=3)
    draw.line((x2 - 9, y1 + 20, x2 - 9, y2 - 16), fill=(118, 87, 58, 90), width=3)

    image.alpha_composite(layer)
    add_cardboard_texture(image, (x1, y1, x2, y2), rng)
    return (x1, y1, x2, y2), layer


def draw_glass_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    w = scale
    bowl = [(cx - w // 2, cy - w // 2), (cx + w // 2, cy - w // 2), (cx + w // 3, cy), (cx - w // 3, cy)]
    draw.polygon(bowl, outline=color, width=6)
    draw.line((cx, cy, cx, cy + w // 2), fill=color, width=6)
    draw.line((cx - w // 3, cy + w // 2, cx + w // 3, cy + w // 2), fill=color, width=6)


def draw_electronics_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    rect = (cx - scale // 2, cy - scale // 2, cx + scale // 2, cy + scale // 2)
    draw.rounded_rectangle(rect, radius=12, outline=color, width=6)
    for dx in range(-scale // 2 + 10, scale // 2, 18):
        draw.line((cx + dx, cy - scale // 2 - 10, cx + dx, cy - scale // 2), fill=color, width=4)
        draw.line((cx + dx, cy + scale // 2, cx + dx, cy + scale // 2 + 10), fill=color, width=4)
    for dy in range(-scale // 2 + 10, scale // 2, 18):
        draw.line((cx - scale // 2 - 10, cy + dy, cx - scale // 2, cy + dy), fill=color, width=4)
        draw.line((cx + scale // 2, cy + dy, cx + scale // 2 + 10, cy + dy), fill=color, width=4)


def draw_bottle_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    w = scale // 2
    draw.rounded_rectangle((cx - w // 2, cy - scale // 2 + 12, cx + w // 2, cy + scale // 2), radius=20, outline=color, width=6)
    draw.rectangle((cx - w // 5, cy - scale // 2 - 8, cx + w // 5, cy - scale // 2 + 16), outline=color, width=6)


def draw_books_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    for i in range(3):
        y = cy - scale // 2 + i * (scale // 3)
        draw.rounded_rectangle((cx - scale // 2, y, cx + scale // 2, y + scale // 4), radius=8, outline=color, width=5)
        draw.line((cx - scale // 3, y + scale // 9, cx + scale // 3, y + scale // 9), fill=color, width=3)


def draw_shirt_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    s = scale
    pts = [
        (cx - s // 2, cy - s // 3),
        (cx - s // 4, cy - s // 2),
        (cx - s // 8, cy - s // 3),
        (cx + s // 8, cy - s // 3),
        (cx + s // 4, cy - s // 2),
        (cx + s // 2, cy - s // 3),
        (cx + s // 3, cy + s // 2),
        (cx - s // 3, cy + s // 2),
    ]
    draw.polygon(pts, outline=color, width=6)


def draw_snowflake_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    r = scale // 2
    for angle in [0, 60, 120]:
        rad = math.radians(angle)
        dx = int(math.cos(rad) * r)
        dy = int(math.sin(rad) * r)
        draw.line((cx - dx, cy - dy, cx + dx, cy + dy), fill=color, width=5)


def draw_medical_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    arm = scale // 5
    draw.rounded_rectangle((cx - arm, cy - scale // 2, cx + arm, cy + scale // 2), radius=8, fill=color)
    draw.rounded_rectangle((cx - scale // 2, cy - arm, cx + scale // 2, cy + arm), radius=8, fill=color)


def draw_hazard_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    pts = [(cx, cy - scale // 2), (cx + scale // 2, cy + scale // 2), (cx - scale // 2, cy + scale // 2)]
    draw.polygon(pts, outline=color, width=6)
    font = get_font(scale // 2)
    draw.text((cx, cy + scale // 14), "!", fill=color, font=font, anchor="mm")


def draw_battery_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw.rounded_rectangle((cx - scale // 2, cy - scale // 3, cx + scale // 2, cy + scale // 3), radius=10, outline=color, width=6)
    draw.rectangle((cx + scale // 2, cy - scale // 8, cx + scale // 2 + 16, cy + scale // 8), fill=color)
    bolt = [(cx - 10, cy - scale // 4), (cx + 10, cy - scale // 4), (cx - 2, cy), (cx + 16, cy), (cx - 18, cy + scale // 4), (cx - 4, cy + 6)]
    draw.polygon(bolt, fill=color)


def draw_umbrella_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw.arc((cx - scale // 2, cy - scale // 2, cx + scale // 2, cy + scale // 2), 180, 360, fill=color, width=6)
    draw.line((cx, cy, cx, cy + scale // 2), fill=color, width=6)
    draw.arc((cx - 18, cy + scale // 2 - 8, cx + 22, cy + scale // 2 + 30), 0, 180, fill=color, width=5)


def draw_food_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw.ellipse((cx - scale // 3, cy - scale // 3, cx + scale // 3, cy + scale // 3), outline=color, width=6)
    draw.line((cx, cy - scale // 3, cx + scale // 8, cy - scale // 2), fill=color, width=5)


def draw_office_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw.rounded_rectangle((cx - scale // 2, cy - scale // 2, cx + scale // 2, cy + scale // 2), radius=10, outline=color, width=6)
    for i in range(3):
        y = cy - scale // 5 + i * 18
        draw.line((cx - scale // 4, y, cx + scale // 4, y), fill=color, width=4)


def draw_chip_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw.rounded_rectangle((cx - scale // 3, cy - scale // 3, cx + scale // 3, cy + scale // 3), radius=8, outline=color, width=6)
    for i in range(-2, 3):
        draw.line((cx - scale // 2 - 10, cy + i * 14, cx - scale // 3, cy + i * 14), fill=color, width=4)
        draw.line((cx + scale // 3, cy + i * 14, cx + scale // 2 + 10, cy + i * 14), fill=color, width=4)
        draw.line((cx + i * 14, cy - scale // 2 - 10, cx + i * 14, cy - scale // 3), fill=color, width=4)
        draw.line((cx + i * 14, cy + scale // 3, cx + i * 14, cy + scale // 2 + 10), fill=color, width=4)


def draw_can_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw.ellipse((cx - scale // 3, cy - scale // 2, cx + scale // 3, cy - scale // 3), outline=color, width=5)
    draw.rectangle((cx - scale // 3, cy - scale // 2 + 12, cx + scale // 3, cy + scale // 2 - 12), outline=color, width=5)
    draw.ellipse((cx - scale // 3, cy + scale // 3, cx + scale // 3, cy + scale // 2), outline=color, width=5)


def draw_cleaning_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw.polygon(
        [
            (cx - scale // 4, cy - scale // 2),
            (cx + scale // 8, cy - scale // 2),
            (cx + scale // 3, cy - scale // 3),
            (cx + scale // 5, cy - scale // 4),
            (cx + scale // 4, cy + scale // 2),
            (cx - scale // 4, cy + scale // 2),
        ],
        outline=color,
        width=6,
    )
    draw.line((cx - scale // 10, cy - scale // 2 - 12, cx + scale // 10, cy - scale // 2 - 12), fill=color, width=5)


ICON_DRAWERS = {
    "glass": draw_glass_icon,
    "electronics": draw_electronics_icon,
    "containers": draw_bottle_icon,
    "books": draw_books_icon,
    "clothing": draw_shirt_icon,
    "refrigerated": draw_snowflake_icon,
    "medical": draw_medical_icon,
    "hazard": draw_hazard_icon,
    "battery": draw_battery_icon,
    "dry": draw_umbrella_icon,
    "food": draw_food_icon,
    "office": draw_office_icon,
    "chip": draw_chip_icon,
    "cans": draw_can_icon,
    "cleaning": draw_cleaning_icon,
}


def draw_glassware_illustration(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw_glass_icon(draw, cx - scale // 3, cy + 8, scale // 2, color)
    draw_glass_icon(draw, cx, cy, scale // 2, color)
    draw_bottle_icon(draw, cx + scale // 3, cy + 10, scale // 2, color)


def draw_electronics_illustration(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw.rounded_rectangle((cx - scale // 2, cy - scale // 4, cx + scale // 8, cy + scale // 5), radius=12, outline=color, width=6)
    draw.line((cx - scale // 2 + 18, cy + scale // 4, cx + scale // 8 - 18, cy + scale // 4), fill=color, width=6)
    draw.line((cx - scale // 6, cy + scale // 5, cx - scale // 10, cy + scale // 2), fill=color, width=5)
    draw.line((cx - scale // 3, cy + scale // 2, cx + scale // 20, cy + scale // 2), fill=color, width=5)
    draw.rounded_rectangle((cx + scale // 6, cy - scale // 3, cx + scale // 2, cy + scale // 3), radius=18, outline=color, width=6)
    draw.ellipse((cx + scale // 3 - 6, cy + scale // 4 - 6, cx + scale // 3 + 6, cy + scale // 4 + 6), fill=color)


def draw_bottles_illustration(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    offsets = [(-scale // 3, 0, scale // 2), (0, -12, scale // 2 + 10), (scale // 3, 8, scale // 2 - 10)]
    for dx, dy, sc in offsets:
        draw_bottle_icon(draw, cx + dx, cy + dy, sc, color)


def draw_books_illustration(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    for i in range(3):
        x = cx - scale // 2 + i * 44
        y = cy - scale // 5 + i * 10
        draw.rounded_rectangle((x, y, x + scale // 2, y + scale // 6), radius=10, outline=color, width=5)
        draw.line((x + 12, y + 16, x + scale // 2 - 12, y + 16), fill=color, width=3)


def draw_shirt_illustration(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw_shirt_icon(draw, cx, cy, scale, color)
    draw.line((cx - scale // 10, cy - scale // 6, cx + scale // 10, cy - scale // 6), fill=color, width=4)


def draw_cold_goods_illustration(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw_snowflake_icon(draw, cx - scale // 5, cy, scale // 2, color)
    draw.rounded_rectangle((cx + scale // 12, cy - scale // 4, cx + scale // 2, cy + scale // 3), radius=12, outline=color, width=5)
    draw.line((cx + scale // 12, cy - scale // 8, cx + scale // 2, cy - scale // 8), fill=color, width=4)


def draw_medical_pack_illustration(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw.rounded_rectangle((cx - scale // 2, cy - scale // 4, cx + scale // 2, cy + scale // 4), radius=18, outline=color, width=6)
    draw_medical_icon(draw, cx, cy, scale // 2, color)


def draw_hazmat_illustration(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw_hazard_icon(draw, cx - scale // 4, cy, scale // 2, color)
    draw_bottle_icon(draw, cx + scale // 5, cy + 8, scale // 2, color)


def draw_battery_pack_illustration(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw_battery_icon(draw, cx - scale // 5, cy, scale // 2, color)
    draw_battery_icon(draw, cx + scale // 5, cy + 8, scale // 2, color)


def draw_umbrella_box_illustration(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw_umbrella_icon(draw, cx - scale // 8, cy, scale // 2, color)
    draw.rectangle((cx + scale // 8, cy - scale // 8, cx + scale // 2, cy + scale // 4), outline=color, width=5)


def draw_produce_pack_illustration(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw_food_icon(draw, cx - scale // 5, cy, scale // 2, color)
    draw_food_icon(draw, cx + scale // 6, cy + 10, scale // 2 - 8, color)


def draw_office_pack_illustration(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw_office_icon(draw, cx - scale // 6, cy, scale // 2, color)
    draw.line((cx + scale // 8, cy - scale // 4, cx + scale // 3, cy + scale // 4), fill=color, width=6)
    draw.ellipse((cx + scale // 3 - 8, cy + scale // 4 - 8, cx + scale // 3 + 8, cy + scale // 4 + 8), fill=color)


def draw_pc_parts_illustration(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw_chip_icon(draw, cx - scale // 6, cy, scale // 2, color)
    draw.rounded_rectangle((cx + scale // 12, cy - scale // 4, cx + scale // 2, cy + scale // 4), radius=10, outline=color, width=5)
    draw.line((cx + scale // 12, cy, cx + scale // 2, cy), fill=color, width=4)


def draw_cans_pack_illustration(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    for dx in (-scale // 4, 0, scale // 4):
        draw_can_icon(draw, cx + dx, cy, scale // 2, color)


def draw_cleaning_pack_illustration(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: tuple[int, int, int]) -> None:
    draw_cleaning_icon(draw, cx - scale // 6, cy, scale // 2, color)
    draw_bottle_icon(draw, cx + scale // 5, cy + 4, scale // 2 - 8, color)


ILLUSTRATION_DRAWERS = {
    "glassware": draw_glassware_illustration,
    "electronics_set": draw_electronics_illustration,
    "bottles": draw_bottles_illustration,
    "books_stack": draw_books_illustration,
    "shirt_fold": draw_shirt_illustration,
    "cold_goods": draw_cold_goods_illustration,
    "medical_pack": draw_medical_pack_illustration,
    "hazmat": draw_hazmat_illustration,
    "battery_pack": draw_battery_pack_illustration,
    "umbrella_box": draw_umbrella_box_illustration,
    "produce_pack": draw_produce_pack_illustration,
    "office_pack": draw_office_pack_illustration,
    "pc_parts": draw_pc_parts_illustration,
    "cans_pack": draw_cans_pack_illustration,
    "cleaning_pack": draw_cleaning_pack_illustration,
}


def draw_label(image: Image.Image, box_rect: tuple[int, int, int, int], row: dict[str, str]) -> dict[str, int]:
    draw = ImageDraw.Draw(image)
    x1, y1, x2, y2 = box_rect
    ink = tuple(int(v) for v in row["ink"].split(","))
    label_width = int((x2 - x1) * 0.76)
    image_dominant = row["layout"] == "image-dominant"

    primary_font, primary_bbox = fit_font(draw, row["label_text"], label_width, max(48, int((y2 - y1) * (0.11 if image_dominant else 0.125))))
    secondary_max_width = int((x2 - x1) * 0.62)
    secondary_font, secondary_bbox = fit_font(draw, row["secondary_text"], secondary_max_width, max(26, int((y2 - y1) * 0.052)))
    primary_w = primary_bbox[2] - primary_bbox[0]
    primary_h = primary_bbox[3] - primary_bbox[1]
    secondary_w = secondary_bbox[2] - secondary_bbox[0]
    secondary_h = secondary_bbox[3] - secondary_bbox[1]

    center_x = (x1 + x2) // 2
    top_y = y1 + int((y2 - y1) * 0.14)
    stroke = max(1, primary_h // 18)

    draw.text((center_x, top_y + primary_h // 2), row["label_text"], fill=ink, font=primary_font, anchor="mm", stroke_width=stroke, stroke_fill=ink)

    divider_y = top_y + primary_h + int((y2 - y1) * 0.08)
    draw.line((x1 + 100, divider_y, x2 - 100, divider_y), fill=(*ink, 140), width=4)

    illustration_scale = int(min(x2 - x1, y2 - y1) * (0.34 if image_dominant else 0.25))
    illustration_y = divider_y + illustration_scale // 2 + (18 if image_dominant else 12)
    ILLUSTRATION_DRAWERS[row["illustration"]](draw, center_x, illustration_y, illustration_scale, ink)

    icon_scale = max(74, min(110, int((y2 - y1) * 0.12)))
    text_line_y = illustration_y + illustration_scale // 2 + secondary_h + 18
    if text_line_y > y2 - 52:
        text_line_y = y2 - 52
    icon_x = center_x - secondary_w // 2 - icon_scale // 2 - 18
    icon_y = text_line_y - 8
    ICON_DRAWERS[row["icon"]](draw, icon_x, icon_y, icon_scale, ink)
    draw.text((center_x + 24, text_line_y), row["secondary_text"], fill=ink, font=secondary_font, anchor="mm", stroke_width=max(1, secondary_h // 18), stroke_fill=ink)

    return {
        "primary_font_size": getattr(primary_font, "size", 28),
        "secondary_font_size": getattr(secondary_font, "size", 28),
        "primary_width": primary_w,
        "secondary_width": secondary_w,
        "divider_y": divider_y,
        "bottom_y": text_line_y,
    }


def background_patch(color: tuple[int, int, int], alpha: int = 255) -> tuple[int, int, int, int]:
    return color[0], color[1], color[2], alpha


def apply_crushed_corners(image: Image.Image, box_rect: tuple[int, int, int, int], rng: random.Random) -> None:
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    x1, y1, x2, y2 = box_rect
    corners = [
        [(x1, y1), (x1 + 120, y1), (x1, y1 + 120)],
        [(x2, y1), (x2 - 120, y1), (x2, y1 + 120)],
        [(x1, y2), (x1 + 120, y2), (x1, y2 - 120)],
        [(x2, y2), (x2 - 120, y2), (x2, y2 - 120)],
    ]
    pts = rng.choice(corners)
    draw.polygon(pts, fill=(118, 81, 55, 220))
    draw.line((pts[0], pts[1]), fill=(74, 45, 30, 240), width=8)
    draw.line((pts[0], pts[2]), fill=(74, 45, 30, 240), width=8)
    draw.line((pts[1], pts[2]), fill=(140, 104, 70, 180), width=4)
    image.alpha_composite(overlay)


def apply_torn_edges(image: Image.Image, box_rect: tuple[int, int, int, int], rng: random.Random) -> None:
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    x1, y1, x2, y2 = box_rect
    if rng.random() < 0.5:
        base_x = x2
        pts = [(base_x, y1 + 80), (base_x - 54, y1 + 124), (base_x - 22, y1 + 184), (base_x - 84, y1 + 236), (base_x - 10, y1 + 288), (base_x, y1 + 250)]
    else:
        base_x = x1
        pts = [(base_x, y1 + 110), (base_x + 58, y1 + 154), (base_x + 34, y1 + 208), (base_x + 92, y1 + 248), (base_x + 24, y1 + 292), (base_x, y1 + 278)]
    draw.polygon(pts, fill=(28, 29, 34, 255))
    draw.line(pts, fill=(84, 57, 42, 240), width=7)
    image.alpha_composite(overlay)


def apply_dented_panels(image: Image.Image, box_rect: tuple[int, int, int, int], _rng: random.Random) -> None:
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    x1, y1, x2, y2 = box_rect
    cx = (x1 + x2) // 2 + 40
    cy = (y1 + y2) // 2 + 20
    draw.ellipse((cx - 190, cy - 128, cx + 190, cy + 128), fill=(100, 72, 52, 92), outline=(118, 83, 60, 150), width=5)
    draw.arc((cx - 162, cy - 94, cx + 162, cy + 94), 205, 22, fill=(82, 58, 40, 200), width=7)
    image.alpha_composite(overlay)


def apply_partially_open_flap(image: Image.Image, box_rect: tuple[int, int, int, int], _rng: random.Random) -> None:
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    x1, y1, x2, _y2 = box_rect
    center = (x1 + x2) // 2
    draw.rectangle((center - 190, y1 + 2, center + 190, y1 + 30), fill=(45, 36, 31, 200))
    flap = [(center - 190, y1 + 30), (center + 190, y1 + 30), (center + 144, y1 - 68), (center - 168, y1 - 42)]
    draw.polygon(flap, fill=(196, 153, 108, 235), outline=(120, 89, 62, 255))
    draw.line((center - 180, y1 + 30, center + 180, y1 + 30), fill=(72, 56, 45, 200), width=5)
    image.alpha_composite(overlay)


def apply_creased_sides(image: Image.Image, box_rect: tuple[int, int, int, int], _rng: random.Random) -> None:
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    x1, y1, x2, y2 = box_rect
    crease_x = x2 - 128
    draw.line((crease_x, y1 + 60, crease_x - 44, y2 - 50), fill=(110, 78, 52, 210), width=7)
    draw.line((crease_x - 46, y1 + 96, crease_x + 32, y2 - 104), fill=(90, 63, 44, 150), width=5)
    draw.polygon([(x2 - 150, y1 + 46), (x2 - 18, y1 + 64), (x2 - 66, y2 - 26), (x2 - 196, y2 - 44)], fill=(128, 93, 63, 58))
    image.alpha_composite(overlay)


def apply_collapsed_top(image: Image.Image, box_rect: tuple[int, int, int, int], _rng: random.Random) -> None:
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    x1, y1, x2, y2 = box_rect
    inset = 72
    pts = [(x1 + inset, y1 + inset), (x2 - inset, y1 + inset + 26), (x2 - inset - 28, y2 - inset), (x1 + inset + 20, y2 - inset - 30)]
    draw.polygon(pts, fill=(116, 84, 58, 84), outline=(92, 67, 48, 170))
    draw.line((x1 + inset + 16, y1 + inset + 18, x2 - inset - 10, y2 - inset - 12), fill=(84, 59, 42, 190), width=6)
    draw.line((x1 + inset + 90, y1 + inset + 6, x2 - inset - 84, y2 - inset - 74), fill=(84, 59, 42, 150), width=4)
    image.alpha_composite(overlay)


DAMAGE_APPLIERS = {
    "crushed corners": apply_crushed_corners,
    "torn edges": apply_torn_edges,
    "dented panels": apply_dented_panels,
    "partially open flap": apply_partially_open_flap,
    "creased sides": apply_creased_sides,
    "slightly collapsed top": apply_collapsed_top,
}


def validate_scene(row: dict[str, str], box_rect: tuple[int, int, int, int], label_info: dict[str, int], output_path: Path) -> tuple[bool, list[str]]:
    issues: list[str] = []
    x1, y1, x2, y2 = box_rect
    if not output_path.exists():
        issues.append("missing output file")
    else:
        with Image.open(output_path) as im:
            if getattr(im, "n_frames", 1) != 1:
                issues.append("image is not a single standalone frame")
            if im.size != (WIDTH, HEIGHT):
                issues.append("unexpected canvas size")

    if not (140 <= x1 and x2 <= 1398 and 40 <= y1 and y2 <= HEIGHT - 40):
        issues.append("box is not fully on conveyor")
    if label_info["primary_font_size"] < 34 or label_info["secondary_font_size"] < 28:
        issues.append("label text too small")
    if label_info["primary_width"] > int((x2 - x1) * 0.76) + 4:
        issues.append("primary label overflow")
    if label_info["secondary_width"] > int((x2 - x1) * 0.62) + 10:
        issues.append("secondary label overflow")
    if label_info["bottom_y"] > y2 - 34:
        issues.append("lower label sits too low")
    if row["damage_status"] == "damaged" and row["damage_type"] == "none":
        issues.append("damage status mismatch")
    if row["damage_status"] == "intact" and row["damage_type"] != "none":
        issues.append("intact image has damage type")
    if row["damage_status"] == "damaged" and row["damage_type"] not in DAMAGE_APPLIERS:
        issues.append("unknown damage type")
    return not issues, issues


def render_image(row: dict[str, str], attempt: int) -> tuple[Image.Image, tuple[int, int, int, int], dict[str, int]]:
    rng = random.Random(f"{row['filename']}::{attempt}")
    image = Image.new("RGBA", (WIDTH, HEIGHT), (28, 29, 34, 255))
    draw_conveyor(ImageDraw.Draw(image))
    box_rect, _layer = draw_box_base(image, rng, row["box_size"])
    label_info = draw_label(image, box_rect, row)
    if row["damage_status"] == "damaged":
        DAMAGE_APPLIERS[row["damage_type"]](image, box_rect, rng)
    return image.filter(ImageFilter.GaussianBlur(radius=0.2)), box_rect, label_info


def save_manifest(rows: list[dict[str, str]]) -> None:
    manifest_path = OUTPUT_DIR / "dataset_manifest.csv"
    with manifest_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["filename", "category", "damage_status", "damage_type", "box_size", "label_text"])
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row[key] for key in writer.fieldnames})


def main() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    rows = build_plan()
    print("Planned dataset")
    print("filename,category,damage_status,damage_type,label_text")
    for row in rows:
        print(",".join([row["filename"], row["category"], row["damage_status"], row["damage_type"], row["label_text"]]))

    for row in rows:
        output_path = OUTPUT_DIR / row["filename"]
        for attempt in range(1, 8):
            image, box_rect, label_info = render_image(row, attempt)
            image.convert("RGB").save(output_path)
            ok, issues = validate_scene(row, box_rect, label_info, output_path)
            if ok:
                break
            if attempt == 7:
                raise RuntimeError(f"Validation failed for {row['filename']}: {', '.join(issues)}")

    save_manifest(rows)

    print("\nSummary")
    print("filename | label_text")
    for row in rows:
        print(f"{row['filename']} | {row['label_text']}")


if __name__ == "__main__":
    main()

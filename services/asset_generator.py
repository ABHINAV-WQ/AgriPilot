"""Generates crisp local agricultural illustrations, crop visuals, and sample leaf images.

Ensures zero broken external image links and 100% offline visual richness.
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

from PIL import Image, ImageDraw, ImageFont


BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"


def _font(size: int = 16) -> ImageFont.ImageFont:
    for candidate in ("arial.ttf", "segoeui.ttf", "calibri.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _draw_rounded_bg(size: Tuple[int, int], bg1: Tuple[int, int, int], bg2: Tuple[int, int, int]) -> Image.Image:
    w, h = size
    img = Image.new("RGB", (w, h), bg1)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        r = int(bg1[0] * (1 - t) + bg2[0] * t)
        g = int(bg1[1] * (1 - t) + bg2[1] * t)
        b = int(bg1[2] * (1 - t) + bg2[2] * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))
    return img


def generate_logo() -> None:
    path = ASSETS_DIR / "icons" / "agripilot_logo.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return
    img = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([6, 6, 122, 122], radius=28, fill=(27, 94, 32, 255))
    d.ellipse([24, 24, 104, 104], fill=(67, 160, 71, 255))
    # Stylized leaf + sun
    d.ellipse([74, 22, 102, 50], fill=(253, 216, 53, 255))
    d.polygon([(36, 92), (64, 32), (92, 74), (64, 96)], fill=(255, 255, 255, 245))
    d.line([(64, 38), (64, 98)], fill=(27, 94, 32, 255), width=4)
    img.save(path)


def generate_crop_images() -> None:
    out_dir = ASSETS_DIR / "crop_images"
    out_dir.mkdir(parents=True, exist_ok=True)
    specs = {
        "rice": ((232, 245, 233), (200, 230, 201), (46, 125, 50), (249, 168, 37), "Rice (Paddy)"),
        "maize": ((255, 248, 225), (255, 236, 179), (56, 142, 60), (251, 192, 45), "Maize (Corn)"),
        "cotton": ((227, 242, 253), (187, 222, 251), (46, 125, 50), (255, 255, 255), "Cotton"),
        "groundnut": ((255, 243, 224), (255, 224, 178), (67, 160, 71), (191, 134, 72), "Groundnut"),
        "chickpea": ((241, 248, 233), (220, 237, 200), (85, 139, 47), (212, 162, 92), "Chickpea"),
        "chilli": ((255, 235, 238), (255, 205, 210), (46, 125, 50), (211, 47, 47), "Chilli"),
        "tomato": ((255, 243, 224), (255, 205, 210), (56, 142, 60), (229, 57, 53), "Tomato"),
        "wheat": ((255, 253, 231), (255, 245, 157), (104, 159, 56), (245, 176, 65), "Wheat"),
        "soybean": ((232, 245, 233), (220, 237, 200), (56, 142, 60), (174, 213, 129), "Soybean"),
        "sugarcane": ((224, 242, 241), (200, 230, 201), (27, 94, 32), (124, 179, 66), "Sugarcane"),
    }
    f_title = _font(18)
    for key, (bg1, bg2, leaf_col, accent_col, label) in specs.items():
        path = out_dir / f"{key}.png"
        if path.exists():
            continue
        img = _draw_rounded_bg((260, 170), bg1, bg2)
        d = ImageDraw.Draw(img)
        # Soil mound
        d.pieslice([20, 118, 240, 210], 180, 360, fill=(109, 76, 65))
        # Stems & leaves
        d.line([(130, 130), (130, 46)], fill=leaf_col, width=5)
        d.polygon([(130, 95), (86, 64), (104, 102)], fill=leaf_col)
        d.polygon([(130, 88), (174, 58), (156, 98)], fill=leaf_col)
        # Fruit / panicle / grain accent
        if key in ("tomato", "chilli", "cotton"):
            for cx, cy in [(112, 62), (148, 66), (130, 44)]:
                d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=accent_col, outline=(80, 80, 80))
        elif key in ("wheat", "rice", "maize", "sugarcane"):
            for dx in (-18, 0, 18):
                d.line([(130 + dx, 128), (130 + dx, 42)], fill=leaf_col, width=3)
                d.ellipse([122 + dx, 28, 138 + dx, 58], fill=accent_col)
        else:
            for cx, cy in [(112, 80), (148, 82), (130, 56)]:
                d.ellipse([cx - 10, cy - 8, cx + 10, cy + 8], fill=accent_col, outline=leaf_col)

        d.rectangle([0, 134, 260, 170], fill=(27, 94, 32))
        d.text((14, 142), label, fill=(255, 255, 255), font=f_title)
        img.save(path)


def generate_soil_and_workflow_illustrations() -> None:
    out_dir = ASSETS_DIR / "illustrations"
    out_dir.mkdir(parents=True, exist_ok=True)

    soil_styles = {
        "soil_alluvial.png": ("Alluvial / Clay Loam", (141, 110, 99), (121, 85, 72), "Fertile riverine silt & clay"),
        "soil_black.png": ("Black Cotton Soil", (62, 54, 52), (38, 32, 30), "High moisture-retentive Vertisol"),
        "soil_red.png": ("Red Sandy Loam", (183, 86, 56), (149, 64, 38), "Well-drained iron-rich Alfisol"),
        "soil_sandy.png": ("Sandy Soil", (215, 179, 120), (190, 150, 90), "Fast-draining, low water retention"),
        "soil_laterite.png": ("Laterite / Gravelly", (166, 75, 42), (120, 55, 30), "Acidic well-drained upland soil"),
    }
    f_big = _font(16)
    f_sm = _font(12)
    for fname, (title, c1, c2, sub) in soil_styles.items():
        p = out_dir / fname
        if p.exists():
            continue
        img = _draw_rounded_bg((260, 140), (245, 250, 245), (225, 238, 225))
        d = ImageDraw.Draw(img)
        # Soil horizons
        d.rectangle([20, 20, 240, 58], fill=c1)
        d.rectangle([20, 58, 240, 96], fill=c2)
        for sx in range(32, 230, 24):
            d.ellipse([sx, 28, sx + 7, 35], fill=(255, 255, 255))
            d.ellipse([sx + 8, 70, sx + 14, 76], fill=(90, 70, 60))
        d.text((20, 102), title, fill=(27, 94, 32), font=f_big)
        d.text((20, 121), sub, fill=(75, 75, 75), font=f_sm)
        img.save(p)

    # Soil lab & fertilizer bag illustrations
    lab_path = out_dir / "soil_lab_workflow.png"
    if not lab_path.exists():
        img = _draw_rounded_bg((420, 130), (232, 245, 233), (227, 242, 253))
        d = ImageDraw.Draw(img)
        steps = [("1. Zig-Zag Sample", (46, 125, 50)), ("2. Shade Dry & Mix", (249, 168, 37)), ("3. Lab NPK & pH", (2, 136, 209))]
        for i, (txt, col) in enumerate(steps):
            x0 = 14 + i * 136
            d.rounded_rectangle([x0, 22, x0 + 120, 106], radius=12, fill=(255, 255, 255), outline=col, width=3)
            d.ellipse([x0 + 44, 34, x0 + 76, 66], fill=col)
            d.text((x0 + 10, 78), txt, fill=(33, 33, 33), font=f_sm)
            if i < 2:
                d.line([(x0 + 122, 64), (x0 + 134, 64)], fill=(27, 94, 32), width=3)
        img.save(lab_path)

    fert_path = out_dir / "fertilizer_bags.png"
    if not fert_path.exists():
        img = _draw_rounded_bg((360, 130), (255, 253, 245), (232, 245, 233))
        d = ImageDraw.Draw(img)
        bags = [("UREA\n46% N", (2, 136, 209)), ("DAP\n18-46-0", (239, 108, 0)), ("MOP\n60% K2O", (198, 40, 40))]
        for i, (txt, col) in enumerate(bags):
            x0 = 18 + i * 114
            d.rounded_rectangle([x0, 20, x0 + 96, 112], radius=12, fill=col)
            d.rectangle([x0 + 8, 34, x0 + 88, 98], fill=(255, 255, 255))
            d.text((x0 + 16, 48), txt, fill=col, font=f_sm)
        img.save(fert_path)

    # 11 Stage icons
    stage_colors = [
        (121, 85, 72), (56, 142, 60), (0, 137, 123), (46, 125, 50),
        (2, 136, 209), (239, 108, 0), (158, 157, 36), (198, 40, 40),
        (67, 160, 71), (249, 168, 37), (93, 64, 55),
    ]
    stage_names = [
        "stage_1_land.png", "stage_2_seed.png", "stage_3_treatment.png",
        "stage_4_sowing.png", "stage_5_irrigation.png", "stage_6_fertilizer.png",
        "stage_7_weed.png", "stage_8_pest.png", "stage_9_growth.png",
        "stage_10_harvest.png", "stage_11_postharvest.png",
    ]
    f_num = _font(22)
    for idx, (fname, col) in enumerate(zip(stage_names, stage_colors), start=1):
        p = out_dir / fname
        if p.exists():
            continue
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse([4, 4, 60, 60], fill=col)
        d.text((24 if idx < 10 else 18, 18), str(idx), fill=(255, 255, 255), font=f_num)
        img.save(p)


def generate_disease_comparison_and_sample_leaves() -> None:
    out_dir = ASSETS_DIR / "disease_images"
    out_dir.mkdir(parents=True, exist_ok=True)

    def _make_leaf(fname: str, mode: str) -> None:
        p = out_dir / fname
        if p.exists():
            return
        img = _draw_rounded_bg((240, 240), (245, 248, 244), (232, 240, 232))
        d = ImageDraw.Draw(img)
        # Leaf blade
        d.polygon([(120, 22), (186, 85), (170, 175), (120, 212), (70, 175), (54, 85)], fill=(56, 142, 60), outline=(27, 94, 32))
        d.line([(120, 32), (120, 225)], fill=(200, 230, 201), width=4)
        for vy in (75, 115, 155):
            d.line([(120, vy), (76, vy - 18)], fill=(200, 230, 201), width=2)
            d.line([(120, vy), (164, vy - 18)], fill=(200, 230, 201), width=2)

        if mode == "early_blight":
            for sx, sy, r in [(92, 95, 14), (144, 130, 16), (105, 155, 12)]:
                d.ellipse([sx - r - 4, sy - r - 4, sx + r + 4, sy + r + 4], fill=(251, 192, 45))
                d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(109, 76, 65))
                d.ellipse([sx - r // 2, sy - r // 2, sx + r // 2, sy + r // 2], fill=(62, 39, 35))
        elif mode == "late_blight":
            d.polygon([(62, 90), (112, 82), (105, 152), (68, 168)], fill=(55, 50, 45))
            d.polygon([(130, 110), (178, 95), (170, 165), (128, 168)], fill=(45, 42, 38))
            d.ellipse([80, 110, 96, 128], fill=(210, 215, 205))
        img.save(p)

    _make_leaf("sample_healthy_leaf.png", "healthy")
    _make_leaf("sample_early_blight_leaf.png", "early_blight")
    _make_leaf("sample_late_blight_leaf.png", "late_blight")

    comp_path = out_dir / "leaf_comparison_guide.png"
    if not comp_path.exists():
        f_sm = _font(13)
        canvas = Image.new("RGB", (540, 190), (255, 255, 255))
        d = ImageDraw.Draw(canvas)
        items = [
            ("sample_healthy_leaf.png", "Healthy Leaf", (46, 125, 50)),
            ("sample_early_blight_leaf.png", "Early Blight (Target Rings)", (239, 108, 0)),
            ("sample_late_blight_leaf.png", "Late Blight (Dark Patches)", (198, 40, 40)),
        ]
        for i, (fn, title, col) in enumerate(items):
            sub = Image.open(out_dir / fn).resize((150, 140))
            x = 15 + i * 175
            canvas.paste(sub, (x, 10))
            d.rectangle([x, 152, x + 150, 182], fill=col)
            d.text((x + 6, 159), title, fill=(255, 255, 255), font=f_sm)
        canvas.save(comp_path)


def ensure_all_assets() -> None:
    generate_logo()
    generate_crop_images()
    generate_soil_and_workflow_illustrations()
    generate_disease_comparison_and_sample_leaves()


if __name__ == "__main__":
    ensure_all_assets()
    print("Generated all local AgriPilot visual assets.")

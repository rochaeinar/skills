"""Build Google Play phone screenshots with a headline: brand, headline, subline and the real
screenshot in a phone frame, in the look of the feature graphic (play-feature-graphic).

Usage:
    python build_screenshots.py <config.json> [--locale en-US,fr-FR] [--only 1,3] [--jobs 8]

For every locale (and every screen) it writes, in output_dir:
    <locale>/01.png ...          final images (default 1080x1920, 24-bit PNG without alpha)
    work/<locale>/NN/            the screenshot, logo and the HTML it rendered
    <locale>/contact-sheet.jpg   all the screens of the locale side by side, to review at a glance

Needs Python 3 with Pillow, and Microsoft Edge or Google Chrome (headless render).
See ../SKILL.md for the config format and the design rules.
"""
import argparse
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from string import Template

from PIL import Image, ImageChops, ImageDraw, ImageStat

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_DIR / "templates" / "screenshot.html"
# Rendered at 2x and reduced with Lanczos: sharp text and a sharp screenshot inside the frame.
SCALE = 2

DEFAULT_PALETTE = {
    "bg": "#12181A", "accent": "#49CC87", "accent_soft": "#82BFAB", "deep": "#1E6B57",
    "text": "#EEF3F1", "muted": "#9AA8A4",
}
DEFAULT_FONTS = {"title": "Plus Jakarta Sans", "title_weight": 800, "body": "Inter"}

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/microsoft-edge",
]


class BuildError(Exception):
    pass


def fail(message):
    raise BuildError(message)


def find_browser(config):
    for path in [config.get("browser")] + BROWSERS:
        if path and Path(path).exists():
            return path
    fail("No Edge or Chrome found. Set \"browser\" in the config to its executable.")


def run_browser(browser, args, timeout=120):
    for _ in range(3):  # a headless browser sometimes hangs: try again
        # A profile of its own per call: browsers running in parallel must not share one.
        with tempfile.TemporaryDirectory(prefix="play-screenshots-") as profile:
            try:
                return subprocess.run([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                                       f"--user-data-dir={profile}", "--no-first-run",
                                       "--allow-file-access-from-files", "--virtual-time-budget=10000"] + args,
                                      capture_output=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                print("  (the browser did not answer in 120 s; trying again)", flush=True)
    fail("The browser keeps hanging")


def render_once(browser, html_path, png_path, size, scale):
    if png_path.exists():
        png_path.unlink()
    run_browser(browser, ["--run-all-compositor-stages-before-draw", f"--force-device-scale-factor={scale}",
                          f"--window-size={size[0]},{size[1]}", f"--screenshot={png_path}",
                          html_path.resolve().as_uri()])
    if not png_path.exists():
        fail(f"The browser did not write {png_path}")
    return Image.open(png_path).convert("RGB")


def missing_tiles(big, reference, block=40, limit=48):
    """Blocks where the reduced big render differs a lot from a 1x render: unpainted tiles."""
    small = big.resize(reference.size, Image.LANCZOS)
    diff = ImageChops.difference(small, reference).convert("L")
    bad = []
    for y in range(0, reference.height, block):
        for x in range(0, reference.width, block):
            box = (x, y, min(x + block, reference.width), min(y + block, reference.height))
            if ImageStat.Stat(diff.crop(box)).mean[0] > limit:
                bad.append(box)
    return bad


def copy_fits(browser, html_path, size):
    """The page shrinks long texts itself and sets its title to fits / overflow."""
    result = run_browser(browser, [f"--window-size={size[0]},{size[1]}", "--dump-dom", html_path.resolve().as_uri()])
    match = re.search(r"<title>(\w+)</title>", result.stdout.decode("utf-8", "replace"))
    return match is not None and match.group(1) == "fits"


def render(browser, html_path, png_path, size):
    reference = render_once(browser, html_path, png_path.with_name("render-1x.png"), size, 1)
    for attempt in range(3):
        big = render_once(browser, html_path, png_path, size, SCALE)
        bad = missing_tiles(big, reference)
        if not bad:
            return
        print(f"  (render {attempt + 1}: {len(bad)} unpainted blocks; rendering again)")
    fail(f"{png_path}: the browser keeps leaving unpainted blocks: {bad[:3]}")


def prepare_logo(logo, dst):
    image = Image.open(logo["path"]).convert("RGBA")
    if logo.get("crop"):
        image = image.crop(tuple(logo["crop"]))
    image.save(dst)


def crop_screen(src, dst, crop):
    image = Image.open(src).convert("RGB")
    top, bottom = crop.get("top", 0), crop.get("bottom", 0)
    image = image.crop((0, top, image.width, image.height - bottom))
    image.save(dst)
    return image.width / image.height


def layout(size, ratio, index):
    """Phone and copy positions for a canvas: the phone takes the lower ~70 % and bleeds a little
    past the bottom edge; the copy sits above it. Glow and corner alternate from screen to screen."""
    width, height = size
    phone_w = round(width * 0.65)
    bezel = 13
    phone_h = round((phone_w - 2 * bezel) / ratio) + 2 * bezel
    phone_top = round(height * 0.315)
    return {
        "width": width, "height": height,
        "phone_w": phone_w, "phone_h": phone_h, "phone_top": phone_top,
        "copy_top": round(height * 0.055),
        "copy_limit": phone_top - round(height * 0.025),
        "glow_y": 62 if index % 2 == 0 else 70,
        "corner_x": 8 if index % 2 == 0 else 92,
    }


def build_screen(config, locale, data, index, screen, browser, output_dir, size):
    work = output_dir / "work" / locale / f"{index + 1:02d}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    source = Path(screen["file"])
    if not source.exists():
        fail(f"{locale} #{index + 1}: screenshot not found: {source}")
    ratio = crop_screen(source, work / "screen.png", data.get("screen_crop", config.get("screen_crop", {})))
    prepare_logo(config["logo"], work / "logo.png")

    palette = {**DEFAULT_PALETTE, **config.get("palette", {})}
    fonts = {**DEFAULT_FONTS, **config.get("fonts", {}), **data.get("fonts", {})}
    brand = data.get("brand", config.get("brand", config.get("app_name", "")))
    brand_html = (f'<div class="brand-row"><img class="logo" src="logo.png" alt="">'
                  f'<span class="brand">{brand}</span></div>') if config.get("show_brand", True) else ""
    sub = screen.get("sub", "")
    values = {
        **{f"c_{k}": v for k, v in palette.items()},
        **layout(size, ratio, index),
        "lang": locale.split("-")[0],
        "font_title": fonts["title"], "font_title_weight": fonts["title_weight"], "font_body": fonts["body"],
        "font_query": "family=" + fonts["title"].replace(" ", "+") + f":wght@{fonts['title_weight']}"
                      + "&family=" + fonts["body"].replace(" ", "+") + ":wght@400;500;600",
        "logo_size": config.get("logo_size", 64),
        "brand_html": brand_html,
        "headline_html": screen["headline"],
        "headline_size": data.get("headline_size", config.get("headline_size", 86)),
        "sub_html": f'<p class="sub">{sub}</p>' if sub else "",
        "sub_size": data.get("sub_size", config.get("sub_size", 38)),
    }
    html_path = work / "screen.html"
    html_path.write_text(Template(TEMPLATE.read_text(encoding="utf-8")).substitute(values), encoding="utf-8")

    if not copy_fits(browser, html_path, size):
        fail(f"{locale} #{index + 1}: the text does not fit above the phone even at the smallest size: "
             f"shorten \"{re.sub('<[^>]+>', '', screen['headline'])}\"")
    raw = work / "render.png"
    render(browser, html_path, raw, size)
    image = Image.open(raw).convert("RGB").resize(size, Image.LANCZOS)  # Play rejects alpha
    out_dir = output_dir / locale
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{index + 1:02d}.png"
    image.save(out, optimize=True)
    print(f"OK {locale} {index + 1:02d}: {out} ({size[0]}x{size[1]}, {out.stat().st_size // 1024} KB)", flush=True)
    return out


def contact_sheet(paths, out):
    if not paths:
        return
    thumbs = [Image.open(p).convert("RGB") for p in paths]
    w = 270
    h = round(w * thumbs[0].height / thumbs[0].width)
    sheet = Image.new("RGB", (len(thumbs) * (w + 8) + 8, h + 16), "white")
    for i, im in enumerate(thumbs):
        sheet.paste(im.resize((w, h), Image.LANCZOS), (8 + i * (w + 8), 8))
    sheet.save(out, quality=85)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("config")
    parser.add_argument("--locale", help="Build only these locales (comma separated)")
    parser.add_argument("--only", help="Build only these screens (1-based, comma separated)")
    parser.add_argument("--jobs", type=int, default=8, help="Screens rendered in parallel (default 8)")
    args = parser.parse_args()
    try:
        build(args)
    except BuildError as error:
        print(f"ERROR: {error}", file=sys.stderr, flush=True)
        sys.exit(1)


def build(args):
    config_path = Path(args.config).resolve()
    config = json.loads(config_path.read_text(encoding="utf-8"))
    os.chdir(config_path.parent)  # relative paths in the config are relative to it
    output_dir = Path(config["output_dir"]).resolve()
    size = tuple(config.get("size", [1080, 1920]))
    if not (320 <= min(size) and max(size) <= 3840 and max(size) <= 2 * min(size)):
        fail(f"size {size}: Play needs 320-3840 px per side and at most 2:1")
    browser = find_browser(config)

    locales = config["locales"]
    if args.locale:
        wanted = [code.strip() for code in args.locale.split(",") if code.strip()]
        unknown = [code for code in wanted if code not in locales]
        if unknown:
            fail(f"Locales not in the config: {', '.join(unknown)}")
        locales = {code: locales[code] for code in wanted}
    only = {int(n) - 1 for n in args.only.split(",")} if args.only else None
    tasks = []
    for locale, data in locales.items():
        screens = data["screens"]
        if not 2 <= len(screens) <= 8:
            fail(f"{locale}: Play takes 2 to 8 phone screenshots, the config has {len(screens)}")
        tasks += [(locale, data, i, s) for i, s in enumerate(screens) if only is None or i in only]
    # Every screen renders in its own browser processes and work folder, so they run in parallel.
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        futures = [pool.submit(build_screen, config, locale, data, i, s, browser, output_dir, size)
                   for locale, data, i, s in tasks]
        results = [future.result() for future in futures]
    if only is None:
        for locale in locales:
            done = [out for (code, _, _, _), out in zip(tasks, results) if code == locale]
            contact_sheet(done, output_dir / locale / "contact-sheet.jpg")


if __name__ == "__main__":
    main()

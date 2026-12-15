"""Fill a design template with code: base.png + layout.json + your texts -> PNG and editable .pptx.

You export your design once as a PNG with the text removed (base.png) and describe
each text box in layout.json. This script fits each text into its box (wraps it,
then shrinks it down to min_size, never past max_lines) and writes:

  - <name>.png   the finished image
  - <name>.pptx  one slide: base.png as the background, one real text box per text,
                 so you can open it in Keynote, PowerPoint, Google Slides or Canva and edit

Nothing here touches the network.

Single:  python autofill.py examples/event-card --set title="Plant swap" --set date="Sat, May 9"
Batch:   python autofill.py examples/event-card --rows examples/event-card/rows.csv
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

EMU_PER_PX = 9525        # 1 px at 96 dpi, in the units .pptx uses
PT_PER_PX = 0.75

BOX_DEFAULTS = {
    "min_size": 0,
    "max_lines": 0,          # 0 = no limit, only the box height counts
    "color": "#000000",
    "align": "left",         # left | center | right
    "valign": "top",         # top | middle | bottom
    "line_spacing": 1.15,
    "upper": False,
}
BOX_REQUIRED = ("field", "x", "y", "w", "h", "font", "size")
ALIGNS = ("left", "center", "right")
VALIGNS = ("top", "middle", "bottom")
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


class TemplateError(ValueError):
    """The template folder is missing something or layout.json is wrong."""


@dataclass
class Font:
    path: Path
    family: str
    bold: bool
    italic: bool


@dataclass
class Box:
    field: str
    x: int
    y: int
    w: int
    h: int
    font: str
    size: int
    min_size: int = 0
    max_lines: int = 0
    color: str = "#000000"
    align: str = "left"
    valign: str = "top"
    line_spacing: float = 1.15
    upper: bool = False


@dataclass
class Template:
    folder: Path
    name: str
    size: tuple
    fonts: dict
    boxes: list


@dataclass
class Placed:
    box: Box
    text: str
    lines: list
    size: int


@dataclass
class Result:
    png: bytes
    pptx: bytes
    warnings: list = field(default_factory=list)


# ---------------------------------------------------------------- loading


def _where(folder: Path) -> str:
    return str(folder / "layout.json")


def _check_number(value, what: str, where: str, minimum: float = 0) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < minimum:
        raise TemplateError(f"{where}: {what} must be a number >= {minimum:g}, got {value!r}")


def _load_fonts(spec: dict, folder: Path, where: str) -> dict:
    fonts = spec.get("fonts")
    if not isinstance(fonts, dict) or not fonts:
        raise TemplateError(f'{where}: add a "fonts" section, e.g. '
                            '{"title": {"file": "../../fonts/BricolageGrotesque-Bold.ttf"}}')
    out = {}
    for key, item in fonts.items():
        if isinstance(item, str):
            item = {"file": item}
        if not isinstance(item, dict) or "file" not in item:
            raise TemplateError(f'{where}: font "{key}" needs a "file" (path to a .ttf or .otf)')
        path = (folder / item["file"]).resolve()
        if not path.is_file():
            raise TemplateError(f'{where}: font "{key}" points to {path}, which does not exist. '
                                "Put the .ttf file there or fix the path (it is relative to layout.json).")
        try:
            family, style = ImageFont.truetype(str(path), 20).getname()
        except OSError as e:
            raise TemplateError(f'{where}: font "{key}" ({path.name}) could not be opened: {e}') from None
        style = (style or "").lower()
        out[key] = Font(path=path,
                        family=item.get("family") or family,
                        bold=bool(item.get("bold", "bold" in style)),
                        italic=bool(item.get("italic", "italic" in style)))
    return out


def _load_box(raw, index: int, fonts: dict, canvas: tuple, where: str) -> Box:
    if not isinstance(raw, dict):
        raise TemplateError(f"{where}: box #{index + 1} must be an object {{...}}")
    label = f'box #{index + 1} ("{raw.get("field", "?")}")'
    missing = [k for k in BOX_REQUIRED if k not in raw]
    if missing:
        raise TemplateError(f"{where}: {label} is missing {', '.join(missing)}")
    known = set(BOX_REQUIRED) | set(BOX_DEFAULTS)
    unknown = [k for k in raw if k not in known and not k.startswith("_")]
    if unknown:
        raise TemplateError(f"{where}: {label} has unknown key(s) {', '.join(unknown)}. "
                            f"Allowed: {', '.join(sorted(known))}")
    box = Box(**{**BOX_DEFAULTS, **{k: v for k, v in raw.items() if not k.startswith("_")}})
    if not isinstance(box.field, str) or not box.field.strip():
        raise TemplateError(f"{where}: box #{index + 1} needs a text name in \"field\"")
    for name in ("x", "y"):
        _check_number(getattr(box, name), name, f"{where}: {label}")
    for name in ("w", "h", "size"):
        _check_number(getattr(box, name), name, f"{where}: {label}", minimum=1)
    _check_number(box.min_size, "min_size", f"{where}: {label}")
    _check_number(box.max_lines, "max_lines", f"{where}: {label}")
    _check_number(box.line_spacing, "line_spacing", f"{where}: {label}", minimum=0.5)
    if box.min_size > box.size:
        raise TemplateError(f"{where}: {label} has min_size {box.min_size} bigger than size {box.size}")
    if box.font not in fonts:
        raise TemplateError(f'{where}: {label} uses font "{box.font}", which is not in "fonts". '
                            f"Options: {', '.join(fonts)}")
    if not isinstance(box.color, str) or not HEX.match(box.color):
        raise TemplateError(f'{where}: {label} color must look like "#1A2B3C", got {box.color!r}')
    if box.align not in ALIGNS:
        raise TemplateError(f"{where}: {label} align must be one of {', '.join(ALIGNS)}")
    if box.valign not in VALIGNS:
        raise TemplateError(f"{where}: {label} valign must be one of {', '.join(VALIGNS)}")
    if box.x + box.w > canvas[0] or box.y + box.h > canvas[1]:
        raise TemplateError(f"{where}: {label} goes past the edge of the {canvas[0]}x{canvas[1]} canvas")
    return box


def load_template(folder) -> Template:
    folder = Path(folder)
    where = _where(folder)
    try:
        spec = json.loads((folder / "layout.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise TemplateError(f"Missing {where}") from None
    except json.JSONDecodeError as e:
        raise TemplateError(f"{where} is not valid JSON (line {e.lineno}, column {e.colno}): {e.msg}") from None
    if not isinstance(spec, dict):
        raise TemplateError(f"{where} must be a JSON object {{...}}")
    base = folder / "base.png"
    if not base.is_file():
        raise TemplateError(f"Missing {base}: export your design as a PNG without the text and save it there")
    size = spec.get("size")
    if (not isinstance(size, list) or len(size) != 2
            or not all(isinstance(n, int) and not isinstance(n, bool) and n > 0 for n in size)):
        raise TemplateError(f'{where}: "size" must be [width, height] in pixels, e.g. [1080, 1080]')
    with Image.open(base) as image:
        if list(image.size) != size:
            raise TemplateError(f"base.png is {image.size[0]}x{image.size[1]} but layout.json says "
                                f"{size[0]}x{size[1]}. Make them match.")
    fonts = _load_fonts(spec, folder, where)
    boxes = spec.get("boxes")
    if not isinstance(boxes, list) or not boxes:
        raise TemplateError(f'{where}: add at least one text box to "boxes"')
    boxes = [_load_box(raw, i, fonts, tuple(size), where) for i, raw in enumerate(boxes)]
    return Template(folder=folder, name=spec.get("name", folder.name), size=tuple(size),
                    fonts=fonts, boxes=boxes)


# ---------------------------------------------------------------- fitting


def _font(template: Template, key: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(template.fonts[key].path), size)


def wrap(text: str, font: ImageFont.FreeTypeFont, width: float) -> list:
    """Greedy word wrap. Your own line breaks (\\n) are kept."""
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}".strip()
            if not line or font.getlength(candidate) <= width:
                line = candidate
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def _fits(lines: list, font, box: Box, size: int) -> bool:
    if box.max_lines and len(lines) > box.max_lines:
        return False
    if any(font.getlength(line) > box.w for line in lines):
        return False
    return len(lines) * size * box.line_spacing <= box.h + 0.5


def fit(template: Template, box: Box, text: str) -> tuple:
    """(lines, size, overflowed): the biggest size from box.size down to min_size that fits."""
    floor = box.min_size or box.size
    size = box.size
    while True:
        font = _font(template, box.font, size)
        lines = wrap(text, font, box.w)
        if _fits(lines, font, box, size):
            return lines, size, False
        if size <= floor:
            return lines, size, True
        size = max(floor, size - 1)


def place(template: Template, texts: dict) -> tuple:
    placed, warnings = [], []
    for box in template.boxes:
        text = str(texts.get(box.field) or "").replace("\\n", "\n").strip()
        if not text:
            continue
        if box.upper:
            text = text.upper()
        lines, size, overflowed = fit(template, box, text)
        if overflowed:
            warnings.append(f'"{box.field}" does not fit its box even at {size}px. '
                            "Shorten the text, lower min_size, or make the box bigger.")
        placed.append(Placed(box, text, lines, size))
    return placed, warnings


# ---------------------------------------------------------------- output


def _png(template: Template, placed: list) -> bytes:
    with Image.open(template.folder / "base.png") as raw:
        image = raw.convert("RGBA")
    draw = ImageDraw.Draw(image)
    for p in placed:
        font = _font(template, p.box.font, p.size)
        step = p.size * p.box.line_spacing
        block = len(p.lines) * step
        top = p.box.y + {"top": 0, "middle": (p.box.h - block) / 2, "bottom": p.box.h - block}[p.box.valign]
        for i, line in enumerate(p.lines):
            width = font.getlength(line)
            left = p.box.x + {"left": 0, "center": (p.box.w - width) / 2, "right": p.box.w - width}[p.box.align]
            # anchor "ls" = left/baseline, so every line sits on the same grid the .pptx uses
            baseline = top + i * step + (step + p.size * 0.7) / 2
            draw.text((left, baseline), line, font=font, fill=p.box.color, anchor="ls")
    out = io.BytesIO()
    image.convert("RGB").save(out, format="PNG")
    return out.getvalue()


def _pptx(template: Template, placed: list) -> bytes:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
    from pptx.util import Emu, Pt

    deck = Presentation()
    width, height = template.size
    deck.slide_width, deck.slide_height = Emu(width * EMU_PER_PX), Emu(height * EMU_PER_PX)
    slide = deck.slides.add_slide(deck.slide_layouts[6])  # the blank layout
    background = slide.shapes.add_picture(str(template.folder / "base.png"), 0, 0,
                                          deck.slide_width, deck.slide_height)
    background.name = "base"
    for p in placed:
        font = template.fonts[p.box.font]
        shape = slide.shapes.add_textbox(Emu(p.box.x * EMU_PER_PX), Emu(p.box.y * EMU_PER_PX),
                                         Emu(p.box.w * EMU_PER_PX), Emu(p.box.h * EMU_PER_PX))
        shape.name = p.box.field
        frame = shape.text_frame
        frame.word_wrap = True
        frame.auto_size = MSO_AUTO_SIZE.NONE
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        frame.vertical_anchor = {"top": MSO_ANCHOR.TOP, "middle": MSO_ANCHOR.MIDDLE,
                                 "bottom": MSO_ANCHOR.BOTTOM}[p.box.valign]
        for i, chunk in enumerate(p.text.split("\n")):
            para = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            para.alignment = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER,
                              "right": PP_ALIGN.RIGHT}[p.box.align]
            para.line_spacing = Pt(p.size * p.box.line_spacing * PT_PER_PX)
            run = para.add_run()
            run.text = chunk
            run.font.name, run.font.bold, run.font.italic = font.family, font.bold, font.italic
            run.font.size = Pt(p.size * PT_PER_PX)
            run.font.color.rgb = RGBColor.from_string(p.box.color.lstrip("#").upper())
    out = io.BytesIO()
    deck.save(out)
    return out.getvalue()


def render(template, texts: dict) -> Result:
    """Render one design. `template` is a folder path or an already loaded Template."""
    if not isinstance(template, Template):
        template = load_template(template)
    placed, warnings = place(template, texts)
    return Result(png=_png(template, placed), pptx=_pptx(template, placed), warnings=warnings)


# ---------------------------------------------------------------- batch


def read_rows(path) -> list:
    """Rows from a .csv (first line = field names) or a .json list of objects."""
    path = Path(path)
    if path.suffix.lower() == ".json":
        rows = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise TemplateError(f"{path} must be a list of objects: [{{\"title\": \"...\"}}, ...]")
        return rows
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def slug(text: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return text[:40].rstrip("-") or "design"


def render_rows(template, rows: list, out_dir, name_field: str | None = None) -> list:
    """One PNG + one .pptx per row. Returns [(png_path, pptx_path, warnings), ...]."""
    if not isinstance(template, Template):
        template = load_template(template)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    first = template.boxes[0].field
    written, used = [], set()
    for number, row in enumerate(rows, start=1):
        label = row.get(name_field) if name_field else row.get(first)
        stem = f"{number:02d}-{slug(label or '')}"
        while stem in used:
            stem += "-x"
        used.add(stem)
        result = render(template, row)
        png, pptx = out_dir / f"{stem}.png", out_dir / f"{stem}.pptx"
        png.write_bytes(result.png)
        pptx.write_bytes(result.pptx)
        written.append((png, pptx, result.warnings))
    return written


# ---------------------------------------------------------------- command line


def _parse_sets(pairs: list) -> dict:
    texts = {}
    for pair in pairs:
        if "=" not in pair:
            raise TemplateError(f'--set needs field=text, got "{pair}"')
        key, value = pair.split("=", 1)
        texts[key.strip()] = value
    return texts


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Fill a design template (base.png + layout.json) and get a PNG plus an editable .pptx.")
    parser.add_argument("template", help="folder with base.png and layout.json")
    parser.add_argument("--set", action="append", default=[], metavar="FIELD=TEXT",
                        help='text for one box, e.g. --set title="Plant swap". Use \\n for a line break.')
    parser.add_argument("--rows", help="CSV or JSON file: one design per row")
    parser.add_argument("--name-from", help="field used to name the files (default: the first box)")
    parser.add_argument("--out", default="out", help="output folder (default: out)")
    args = parser.parse_args(argv)

    try:
        template = load_template(args.template)
        if args.rows:
            results = render_rows(template, read_rows(args.rows), args.out, args.name_from)
        else:
            texts = _parse_sets(args.set)
            if not texts:
                fields = ", ".join(dict.fromkeys(b.field for b in template.boxes))
                parser.error(f"give some text with --set or a file with --rows. Fields: {fields}")
            result = render(template, texts)
            out = Path(args.out)
            out.mkdir(parents=True, exist_ok=True)
            key = args.name_from or template.boxes[0].field
            stem = slug(texts.get(key) or template.name)
            png, pptx = out / f"{stem}.png", out / f"{stem}.pptx"
            png.write_bytes(result.png)
            pptx.write_bytes(result.pptx)
            results = [(png, pptx, result.warnings)]
    except TemplateError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    for png, pptx, warnings in results:
        print(f"{png}  +  {pptx.name}")
        for warning in warnings:
            print(f"  ! {warning}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

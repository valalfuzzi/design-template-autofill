import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import autofill  # noqa: E402

FONT = str(ROOT / "fonts" / "BricolageGrotesque-Bold.ttf")
EXAMPLE = ROOT / "examples" / "event-card"


def make_template(folder: Path, boxes=None, size=(400, 300), base_size=None, fonts=None) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", base_size or size, "#F0F0F0").save(folder / "base.png")
    spec = {
        "name": "test",
        "size": list(size),
        "fonts": fonts if fonts is not None else {"bold": {"file": FONT}},
        "boxes": boxes if boxes is not None else [
            {"field": "title", "x": 20, "y": 20, "w": 360, "h": 160, "font": "bold",
             "size": 60, "min_size": 20, "max_lines": 2},
            {"field": "date", "x": 20, "y": 220, "w": 360, "h": 50, "font": "bold",
             "size": 30, "color": "#FF0000", "align": "right"},
        ],
    }
    (folder / "layout.json").write_text(json.dumps(spec), encoding="utf-8")
    return folder


def slide_xml(pptx: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(pptx)) as z:
        return z.read("ppt/slides/slide1.xml").decode("utf-8")


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def assertTemplateError(self, folder, *fragments):
        with self.assertRaises(autofill.TemplateError) as ctx:
            autofill.load_template(folder)
        for fragment in fragments:
            self.assertIn(fragment, str(ctx.exception))


class LayoutValidation(Base):
    def test_valid_template_loads_with_defaults(self):
        t = autofill.load_template(make_template(self.tmp / "t"))
        self.assertEqual(t.size, (400, 300))
        self.assertEqual([b.field for b in t.boxes], ["title", "date"])
        self.assertEqual(t.boxes[0].align, "left")
        self.assertEqual(t.fonts["bold"].family, "Bricolage Grotesque")
        self.assertTrue(t.fonts["bold"].bold)

    def test_missing_layout(self):
        folder = self.tmp / "empty"
        folder.mkdir()
        self.assertTemplateError(folder, "Missing", "layout.json")

    def test_missing_base_png(self):
        folder = make_template(self.tmp / "t")
        (folder / "base.png").unlink()
        self.assertTemplateError(folder, "base.png", "without the text")

    def test_bad_json_points_to_line(self):
        folder = make_template(self.tmp / "t")
        (folder / "layout.json").write_text('{"size": [1, 2],\n "boxes": [}', encoding="utf-8")
        self.assertTemplateError(folder, "not valid JSON", "line 2")

    def test_size_mismatch_with_base(self):
        self.assertTemplateError(make_template(self.tmp / "t", base_size=(500, 300)),
                                 "500x300", "400x300")

    def test_missing_box_key(self):
        boxes = [{"field": "title", "x": 0, "y": 0, "w": 100, "font": "bold", "size": 20}]
        self.assertTemplateError(make_template(self.tmp / "t", boxes=boxes), '"title"', "missing h")

    def test_typo_in_box_key(self):
        boxes = [{"field": "title", "x": 0, "y": 0, "w": 100, "h": 50, "font": "bold",
                  "size": 20, "colour": "#000000"}]
        self.assertTemplateError(make_template(self.tmp / "t", boxes=boxes), "unknown key", "colour")

    def test_underscore_keys_are_comments(self):
        boxes = [{"field": "title", "x": 0, "y": 0, "w": 100, "h": 50, "font": "bold",
                  "size": 20, "_why": "just a note"}]
        autofill.load_template(make_template(self.tmp / "t", boxes=boxes))

    def test_unknown_font_key(self):
        boxes = [{"field": "title", "x": 0, "y": 0, "w": 100, "h": 50, "font": "serif", "size": 20}]
        self.assertTemplateError(make_template(self.tmp / "t", boxes=boxes), '"serif"', "Options: bold")

    def test_font_file_missing(self):
        folder = make_template(self.tmp / "t", fonts={"bold": {"file": "nope.ttf"}})
        self.assertTemplateError(folder, "nope.ttf", "does not exist")

    def test_bad_color(self):
        boxes = [{"field": "t", "x": 0, "y": 0, "w": 100, "h": 50, "font": "bold",
                  "size": 20, "color": "red"}]
        self.assertTemplateError(make_template(self.tmp / "t", boxes=boxes), "color", "'red'")

    def test_bad_align(self):
        boxes = [{"field": "t", "x": 0, "y": 0, "w": 100, "h": 50, "font": "bold",
                  "size": 20, "align": "middle"}]
        self.assertTemplateError(make_template(self.tmp / "t", boxes=boxes), "align must be one of")

    def test_box_outside_canvas(self):
        boxes = [{"field": "t", "x": 350, "y": 0, "w": 100, "h": 50, "font": "bold", "size": 20}]
        self.assertTemplateError(make_template(self.tmp / "t", boxes=boxes), "past the edge")

    def test_min_size_bigger_than_size(self):
        boxes = [{"field": "t", "x": 0, "y": 0, "w": 100, "h": 50, "font": "bold",
                  "size": 20, "min_size": 30}]
        self.assertTemplateError(make_template(self.tmp / "t", boxes=boxes), "min_size 30")

    def test_example_template_is_valid(self):
        t = autofill.load_template(EXAMPLE)
        self.assertEqual(t.size, (1080, 1080))


class Fitting(Base):
    def setUp(self):
        super().setUp()
        self.t = autofill.load_template(make_template(self.tmp / "t"))
        self.title = self.t.boxes[0]

    def test_short_text_keeps_full_size(self):
        lines, size, overflowed = autofill.fit(self.t, self.title, "Hi")
        self.assertEqual((lines, size, overflowed), (["Hi"], 60, False))

    def test_long_text_shrinks_and_respects_max_lines(self):
        text = "A fairly long event title that will not fit at the biggest size"
        lines, size, overflowed = autofill.fit(self.t, self.title, text)
        self.assertFalse(overflowed)
        self.assertLess(size, 60)
        self.assertGreaterEqual(size, 20)
        self.assertLessEqual(len(lines), 2)
        self.assertEqual(" ".join(lines), text)

    def test_text_that_never_fits_warns(self):
        text = " ".join(["word"] * 80)
        placed, warnings = autofill.place(self.t, {"title": text})
        self.assertEqual(placed[0].size, 20)
        self.assertEqual(len(warnings), 1)
        self.assertIn('"title" does not fit', warnings[0])

    def test_manual_line_breaks_are_kept(self):
        lines, _, _ = autofill.fit(self.t, self.title, "One\nTwo")
        self.assertEqual(lines, ["One", "Two"])

    def test_upper_and_empty_fields(self):
        boxes = [{"field": "tag", "x": 0, "y": 0, "w": 300, "h": 60, "font": "bold",
                  "size": 30, "upper": True},
                 {"field": "other", "x": 0, "y": 100, "w": 300, "h": 60, "font": "bold", "size": 30}]
        t = autofill.load_template(make_template(self.tmp / "u", boxes=boxes))
        placed, _ = autofill.place(t, {"tag": "workshop", "other": "  "})
        self.assertEqual([p.text for p in placed], ["WORKSHOP"])


class Output(Base):
    def setUp(self):
        super().setUp()
        self.folder = make_template(self.tmp / "t")
        self.result = autofill.render(self.folder, {"title": "Plant swap", "date": "Sun, Apr 5"})

    def test_png_has_template_size_and_text_was_drawn(self):
        image = Image.open(io.BytesIO(self.result.png))
        self.assertEqual(image.format, "PNG")
        self.assertEqual(image.size, (400, 300))
        with Image.open(self.folder / "base.png") as raw:
            base = raw.convert("RGB")
        self.assertNotEqual(image.convert("RGB").tobytes(), base.tobytes())
        # the red date sits in the right-aligned box
        colors = image.convert("RGB").crop((20, 220, 380, 270)).getcolors(100000)
        reds = [c for _, c in colors if c[0] > 200 and c[1] < 80]
        self.assertTrue(reds)

    def test_pptx_opens_with_editable_text_boxes(self):
        with zipfile.ZipFile(io.BytesIO(self.result.pptx)) as z:
            self.assertIsNone(z.testzip())
            names = z.namelist()
        self.assertIn("ppt/slides/slide1.xml", names)
        self.assertTrue(any(n.startswith("ppt/media/") for n in names))
        xml = slide_xml(self.result.pptx)
        self.assertIn("<p:pic>", xml)                     # the background image
        self.assertEqual(xml.count('txBox="1"'), 2)       # two real text boxes
        self.assertIn("<a:t>Plant swap</a:t>", xml)
        self.assertIn("<a:t>Sun, Apr 5</a:t>", xml)
        self.assertIn('typeface="Bricolage Grotesque"', xml)
        self.assertIn('val="FF0000"', xml)

    def test_pptx_slide_matches_template_size(self):
        with zipfile.ZipFile(io.BytesIO(self.result.pptx)) as z:
            pres = z.read("ppt/presentation.xml").decode("utf-8")
        match = re.search(r'<p:sldSz cx="(\d+)" cy="(\d+)"', pres)
        self.assertEqual((int(match.group(1)), int(match.group(2))),
                         (400 * autofill.EMU_PER_PX, 300 * autofill.EMU_PER_PX))


class Batch(Base):
    def test_example_csv_makes_one_png_and_pptx_per_row(self):
        rows = autofill.read_rows(EXAMPLE / "rows.csv")
        self.assertEqual(len(rows), 3)
        written = autofill.render_rows(EXAMPLE, rows, self.tmp / "out")
        self.assertEqual(len(written), 3)
        for (png, pptx, warnings), row in zip(written, rows):
            self.assertTrue(png.is_file() and pptx.is_file())
            self.assertEqual(warnings, [])
            with Image.open(png) as image:
                self.assertEqual(image.size, (1080, 1080))
            xml = slide_xml(pptx.read_bytes())
            self.assertIn(f"<a:t>{row['date']}</a:t>", xml)
            self.assertIn(f"<a:t>{row['tag'].upper()}</a:t>", xml)
        self.assertEqual(written[0][0].name, "01-watercolor-for-total-beginners.png")

    def test_json_rows_and_name_from(self):
        folder = make_template(self.tmp / "t")
        rows_file = self.tmp / "rows.json"
        rows_file.write_text(json.dumps([{"title": "A", "date": "x", "slug": "first one"},
                                         {"title": "B", "date": "y", "slug": "first one"}]))
        written = autofill.render_rows(folder, autofill.read_rows(rows_file), self.tmp / "o", "slug")
        self.assertEqual([p.name for p, _, _ in written], ["01-first-one.png", "02-first-one.png"])

    def test_bad_json_rows(self):
        rows_file = self.tmp / "rows.json"
        rows_file.write_text('{"title": "A"}')
        with self.assertRaises(autofill.TemplateError):
            autofill.read_rows(rows_file)

    def test_command_line_single_and_error(self):
        folder = make_template(self.tmp / "t")
        out = self.tmp / "cli"
        with contextlib.redirect_stdout(io.StringIO()):
            code = autofill.main([str(folder), "--set", "title=Hello there", "--out", str(out)])
        self.assertEqual(code, 0)
        self.assertTrue((out / "hello-there.png").is_file())
        self.assertTrue((out / "hello-there.pptx").is_file())
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = autofill.main([str(self.tmp / "missing"), "--set", "title=x"])
        self.assertEqual(code, 1)
        self.assertIn("Missing", err.getvalue())


if __name__ == "__main__":
    unittest.main()

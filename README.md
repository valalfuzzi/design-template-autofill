[Español](README.es.md) · **English**

![Design Template Autofill](assets/banner-en.png)

# Design Template Autofill

Turn one design and a spreadsheet into finished images, plus a `.pptx` copy of each one you can still edit.

![base.png with no text, then three event cards filled from rows.csv](assets/demo.gif)

## What this is

You export your design once as a PNG with the text taken out, and you write down where each piece of text goes. Then you give it your texts, one at a time or a whole spreadsheet, and it hands back two files per design: the finished PNG, and a `.pptx` where the picture is the background and every text is a real text box. If something needs a tweak, open the `.pptx` in Keynote, PowerPoint or Google Slides, or drag it into Canva, and fix it by hand.

Works with designs exported from Canva (or Figma, Keynote, anything that exports a PNG). Not affiliated with Canva.

## The problem it solves

Every event, product or new episode needs the same graphic again with different words. So you duplicate the design, retype five fields, check that the long title didn't spill out of its box, export, and repeat. Ten versions is an afternoon. Here, ten versions is one command, and long titles shrink on their own until they fit.

## How to install it

You need Python 3.9 or newer ([python.org](https://www.python.org/downloads/)). Then, in a terminal:

1. Download it: `git clone https://github.com/valalfuzzi/design-template-autofill && cd design-template-autofill`
2. Install the two libraries it uses: `python3 -m pip install -r requirements.txt`
3. Try the example: `python3 autofill.py examples/event-card --rows examples/event-card/rows.csv`

**You'll know it worked when** the `out/` folder has three event cards, each as a `.png` and a `.pptx`.

## How to use it

**One design.** Give each text with `--set`:

```bash
python3 autofill.py examples/event-card \
  --set tag="Workshop" --set title="Plant swap & coffee morning" \
  --set date="Sun, Apr 5" --set time="9:30 AM" --set place="Corner Library Patio"
```

**Many designs.** Put one design per row in a CSV (first row = the field names) or a JSON list, and point to it with `--rows`. Add `--name-from title` to name the files after a column, and `--out somewhere/` to choose the folder.

If a text can't fit even at its smallest size, you get a warning naming the field, and the files are still written so you can fix that one by hand.

**Editing the .pptx.** It uses the fonts named in your template. Install them on your computer first (the example's font is in `fonts/`, double-click to install), or upload them to your brand fonts in Canva, or the app will swap in a different one.

## Make your own template

1. **Export your design without the text.** Delete or hide the text layers and export a PNG. That's `base.png`.
2. **Write `layout.json` next to it.** One box per text, in pixels on top of `base.png`. Most design apps show a selected element's position and size, so copy those numbers before you delete the text.
3. **Put your font files somewhere** the layout can point to (a `.ttf` or `.otf`).

```json
{
  "name": "My event card",
  "size": [1080, 1080],
  "fonts": {
    "bold": {"file": "../../fonts/BricolageGrotesque-Bold.ttf"}
  },
  "boxes": [
    {"field": "title", "x": 80, "y": 190, "w": 660, "h": 330,
     "font": "bold", "size": 104, "min_size": 56, "max_lines": 3,
     "color": "#1D1B33", "align": "left", "valign": "bottom"}
  ]
}
```

| Key | What it means |
|---|---|
| `size` | Width and height of `base.png`. They must match. |
| `fonts` | A short name for each font file. Paths are relative to `layout.json`. |
| `field` | The name of the text: the `--set` name or the CSV column. |
| `x`, `y`, `w`, `h` | Where the box starts and how big it is, in pixels. |
| `size` / `min_size` | The size you want, and how small it may shrink to fit. |
| `max_lines` | Never wrap past this many lines (optional). |
| `color`, `align`, `valign` | `#RRGGBB`; `left`/`center`/`right`; `top`/`middle`/`bottom`. |
| `line_spacing`, `upper` | Line height (default 1.15); `true` for ALL CAPS. |

Keys that start with `_` are ignored, so you can leave notes. A typo in a key gives you a clear error that names the box. `examples/event-card/` is a full template you can copy.

## What's inside

- `autofill.py`: the whole tool, one file.
- `examples/event-card/`: an example template with invented events (`base.png`, `layout.json`, `rows.csv`). `draw_base.py` drew the background.
- `fonts/`: Bricolage Grotesque, a free font (SIL Open Font License) used by the example.
- `tests/`: checks that run without internet: `python3 -m unittest discover -s tests`.
- `tools/make_demo.py`: rebuilds the GIF above.

## It's safe because

It never connects to the internet and never logs into anything. It reads your template and your texts from your computer and writes new files to the `out/` folder. Nothing leaves your machine.

<details>
<summary>Technical background</summary>

- **Stack:** Python 3.9+, Pillow (PNG), python-pptx (`.pptx`).
- **How it works:** each box wraps its text word by word, then drops the size 1 px at a time from `size` to `min_size` until the text fits the box width, its height and `max_lines`. The PNG is `base.png` with the lines drawn on top. The `.pptx` is one slide the size of `base.png` (1 px = 9525 EMU, 96 dpi): the PNG as a full-bleed picture, then one text box per field with zero margins, no autofit, and the fitted size (px × 0.75 = pt).
- **Why `.pptx`:** design apps import it as real text boxes over an image. PDF text tends to come in as loose lines, and SVG text often comes in as a picture.
- **Limitations:** one text style per box (no mixed bold inside a line). Line breaks in the `.pptx` are left to the app, so a line can wrap one word differently there. Fonts aren't embedded in the `.pptx`.

</details>

## Questions and next steps

- Shared as-is: open an issue and I'll look when I can.
- MIT license. The bundled font keeps its own license (`fonts/OFL.txt`).

## More tools like this

I publish free tools like this one in my newsletter, [Val en Nerd Heart](https://valatnerdheart.substack.com) (in Spanish).

## Who made it

Me, [Valeria Alfuzzi](https://www.valeriaalfuzzi.com), a Notion consultant and AI systems architect at [Nerd Heart](https://nerdheart.net). If you want something like this for your business, or have an idea to make it better, email me at [team@nerdheart.net](mailto:team@nerdheart.net) or visit [valeriaalfuzzi.com](https://www.valeriaalfuzzi.com).

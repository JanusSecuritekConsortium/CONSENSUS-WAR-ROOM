"""Build the MAGI themes' Japanese title font (10.28.0).

The full Shippori Mincho B1 ExtraBold is 14 MB; the board needs only a few dozen Japanese characters. This keeps the
characters CONSENSUS's interface uses (every Japanese character in ui/, plus printable ASCII and a few marks) and
squeezes the letters to 76% of their width, the narrow title lettering of the original screen, so the board can draw
them as they are. The result is renamed "CONSENSUS MAGI Mincho", as the SIL Open Font License asks of a changed font,
and saved in static/fonts. Run it again when a new Japanese word is added to the interface:

    .venv/Scripts/python.exe tools/build_magi_fonts.py path/to/ShipporiMinchoB1-ExtraBold.ttf

Source: https://github.com/google/fonts/tree/main/ofl/shipporiminchob1 (SIL Open Font License 1.1). Needs fontTools,
a build-time tool only; the program itself never runs this.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "static" / "fonts" / "ConsensusMagiMincho.ttf"
FAMILY = "CONSENSUS MAGI Mincho"
SQUEEZE = 0.76
EXTRA = "·…—–・「」『』（）［］：　"


def interface_characters(root: Path = ROOT / "ui") -> str:
    """Every Japanese character in the interface's source, plus printable ASCII and a few marks."""
    found = {chr(code) for code in range(0x20, 0x7F)} | set(EXTRA)
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8", errors="ignore")
        found |= {c for c in text if "\u3000" <= c <= "\u9fff" or "\uff00" <= c <= "\uffef"}
    return "".join(sorted(found))


def build(source: Path, output: Path = OUTPUT) -> Path:
    from fontTools import subset
    from fontTools.ttLib import TTFont

    options = subset.Options()
    options.layout_features = []      # no ligatures or kerning: the board draws short words
    options.hinting = False
    options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
    font = TTFont(str(source))
    subsetter = subset.Subsetter(options)
    subsetter.populate(text=interface_characters())
    subsetter.subset(font)

    glyf, hmtx = font["glyf"], font["hmtx"]
    for name in font.getGlyphOrder():
        glyph = glyf[name]
        if glyph.isComposite():
            for component in glyph.components:
                component.x = round(component.x * SQUEEZE)
        elif glyph.numberOfContours > 0:
            glyph.coordinates.scale((SQUEEZE, 1))
            glyph.coordinates.toInt()
        glyph.recalcBounds(glyf)
        width, _ = hmtx[name]
        hmtx[name] = (round(width * SQUEEZE), getattr(glyph, "xMin", 0))
    font["OS/2"].xAvgCharWidth = round(font["OS/2"].xAvgCharWidth * SQUEEZE)

    names = font["name"]
    for record in list(names.names):
        if record.nameID in (1, 4, 16):
            names.setName(FAMILY, record.nameID, record.platformID, record.platEncID, record.langID)
        elif record.nameID == 6:
            names.setName(FAMILY.replace(" ", ""), 6, record.platformID, record.platEncID, record.langID)
        elif record.nameID == 3:
            names.setName(f"{FAMILY.replace(' ', '')}-10.28.0", 3, record.platformID, record.platEncID,
                          record.langID)
    names.names = [record for record in names.names if record.nameID != 17]
    output.parent.mkdir(parents=True, exist_ok=True)
    font.save(str(output))
    return output


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path, help="ShipporiMinchoB1-ExtraBold.ttf")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args(argv)
    path = build(args.source, args.output)
    print(f"{path} {path.stat().st_size} bytes, {len(interface_characters())} characters")
    return 0


if __name__ == "__main__":
    sys.exit(main())

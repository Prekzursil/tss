"""Build the course presentation - Topic 4: AmbieGen (two 10-minute parts).

Run:  python build_deck.py   (writes presentation.pptx next to this script)

What the script guarantees:

* every figure of our own runs - in titles, slide text and speaker notes - is read from
  ``evidence/`` at build time (stats, convergence, scenario config, run logs), so the
  presentation cannot drift from the logged runs; figures quoted from the paper or from the tool's code
  are constants with their source on the slide;
* the vector drawings are re-derived from the same evidence and cross-checked - the maze
  walls come from the tc0 genome, the A* path must have exactly the logged fitness and may
  not touch a wall, the road trace must reproduce the logged lane deviation;
* the build is audited with ``qa_deck.audit_presentation`` before it replaces the
  file, and fails on a finding - a failed build leaves the existing file untouched;
* output bytes are stable across rebuilds with the same toolchain (fixed timestamps), so a
  rebuild leaves ``git status`` clean.

Design: an "asphalt + lane-marking amber" theme (dark cover / dividers / close, light
content), four slide layouts with real title placeholders, a "genome chip" motif, native
charts and tables, speaker notes on every slide.
"""

from __future__ import annotations

import datetime as dt
import html
import io
import json
import math
import re
import zipfile
from pathlib import Path

import qa_deck
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.dml.fill import FillFormat
from pptx.enum.chart import (
    XL_CHART_TYPE,
    XL_LABEL_POSITION,
    XL_LEGEND_POSITION,
    XL_MARKER_STYLE,
    XL_TICK_LABEL_POSITION,
)
from pptx.enum.dml import MSO_LINE_DASH_STYLE, MSO_THEME_COLOR
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE, PP_PLACEHOLDER
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.opc.oxml import serialize_part_xml
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "evidence"
OUT = HERE / "presentation.pptx"

# ---------------------------------------------------------------------------
# geometry (inches) and type
# ---------------------------------------------------------------------------
W, H = 13.333, 7.5  # slide size - the same numbers qa_deck audits against
M = 0.6  # side margin
CW = W - 2 * M  # content width
TOP = 1.85  # first content line under the title
BOTTOM = 6.72  # last content line above the source footer
GAP = 0.3  # gap between content blocks
SANS = "Segoe UI"  # theme font (headings + body); runs inherit it
MONO = "Consolas"  # genomes, commands, file names
NBSP = "\u00a0"  # no-break space: keeps a number with its unit, a date or a reference together
BREAK = "\v"  # soft line break inside a paragraph (<a:br>), for a balanced break PowerPoint keeps
CV_MIN = ("cv_min", {"font": MONO})  # the run log's column name: set as code wherever it appears
TITLE_CHARS = 44  # longest title that still fits one line at 36 pt
TEAM = ("Andrei Mihai VISALON", "Antonio LIPAN")  # the two team members, named on the cover

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
P14_NS = "http://schemas.microsoft.com/office/powerpoint/2010/main"

# ---------------------------------------------------------------------------
# theme: asphalt + lane-marking amber
# ---------------------------------------------------------------------------
THEME_COLORS = {
    "dk1": "17202B",  # ink - text on light slides
    "lt1": "FFFFFF",
    "dk2": "141B24",  # asphalt - dark slides
    "lt2": "EEF2F5",  # card tint
    "accent1": "F2A61D",  # lane-marking amber - the one sharp accent
    "accent2": "3F5B73",  # slate - supporting marks
    "accent3": "9FB1BF",  # mist - baselines, muted text on dark
    "accent4": "C8443C",  # signal red - failure thresholds only
    "accent5": "5B6B7A",  # muted text on light
    "accent6": "8A5A00",  # deep amber - amber-coloured text on light
    "hlink": "3F5B73",
    "folHlink": "5B6B7A",
}
_T = MSO_THEME_COLOR
# colour roles: (theme colour, brightness); brightness lightens (>0) or darkens (<0)
INK = (_T.TEXT_1, 0.0)
PAPER = (_T.BACKGROUND_1, 0.0)
ASPHALT = (_T.TEXT_2, 0.0)
CARD = (_T.BACKGROUND_2, 0.0)
AMBER = (_T.ACCENT_1, 0.0)
SLATE = (_T.ACCENT_2, 0.0)
MIST = (_T.ACCENT_3, 0.0)
RED = (_T.ACCENT_4, 0.0)
MUTED = (_T.ACCENT_5, 0.0)
AMBER_DEEP = (_T.ACCENT_6, 0.0)
HAIR = (_T.BACKGROUND_2, -0.1)  # hairlines and grids on light
AMBER_TINT = (_T.ACCENT_1, 0.82)  # callout background
CARD_DARK = (_T.TEXT_2, 0.08)  # cards on dark slides
GRID_DARK = (_T.TEXT_2, 0.16)  # hairlines and grids on dark
SCHEME_NAME = {
    _T.TEXT_1: "tx1",
    _T.BACKGROUND_1: "bg1",
    _T.TEXT_2: "tx2",
    _T.BACKGROUND_2: "bg2",
    _T.ACCENT_1: "accent1",
    _T.ACCENT_2: "accent2",
    _T.ACCENT_3: "accent3",
    _T.ACCENT_4: "accent4",
    _T.ACCENT_5: "accent5",
    _T.ACCENT_6: "accent6",
}

# ---------------------------------------------------------------------------
# geometry re-derived from the evidence (see AI_USAGE.md, entry 6, for the method)
# ---------------------------------------------------------------------------
MAZE = 40  # robot map is 40 x 40 cells (AmbieGen-tool config.py:13-19)
ROAD_MAP = 200  # vehicle map is 200 x 200 units (config.py:5-11)
ROAD_HALF_WIDTH = 8.0  # road band drawn by the tool: centre-line buffered by 8

# A* path of builtin tc0, start -> goal, corner points only. Recomputed with an independent
# A* (8-connected, unit / sqrt(2) costs) from the tc0 genome; build() checks that its length
# equals the logged fitness and that it never touches a wall cell.
ROBOT_TC0_PATH = [
    (1, 1), (7, 7), (7, 9), (6, 10), (7, 11), (7, 18), (8, 19), (9, 19), (18, 10), (18, 2),
    (19, 1), (20, 2), (20, 8), (21, 9), (23, 9), (24, 10), (24, 12), (25, 13), (32, 13),
    (33, 12), (34, 13), (34, 31), (33, 32), (32, 31), (32, 26), (30, 24), (29, 25), (25, 25),
    (24, 26), (24, 35), (23, 36), (24, 37), (29, 37), (30, 38), (38, 38),
]  # fmt: skip

# Road way-points and car positions of team tc0 / tc1, traced from the marker centres of the
# evidence images (evidence/team/16-10-2026_team_tc_images_nsga2/run0/{0,1}.png), map units.
ROAD_TC0 = [
    (100.0, 100.0), (98.7, 95.5), (96.1, 91.3), (92.6, 87.3), (88.7, 83.8), (84.5, 80.2),
    (80.3, 76.3), (76.5, 72.7), (73.2, 68.5), (71.3, 64.3), (70.3, 59.7), (70.3, 54.5),
    (70.7, 49.3), (70.7, 44.5), (71.6, 39.6), (73.9, 34.8), (77.1, 30.5), (81.0, 26.9),
    (85.5, 24.4), (90.0, 22.4),
]  # fmt: skip
CAR_TC0 = [
    (102.6, 90.3), (93.8, 85.6), (83.6, 82.0), (76.3, 74.5), (69.4, 64.8), (68.2, 53.1),
    (72.6, 42.3), (71.9, 30.5), (82.0, 25.1),
]  # fmt: skip
CAR_TC0_WORST = 7  # index of the car position with the largest counted lane deviation
ROAD_TC1 = [
    (100.0, 100.0), (97.7, 95.8), (94.8, 91.6), (91.9, 87.7), (88.4, 83.8), (84.5, 80.2),
    (81.0, 76.3), (77.7, 72.7), (74.5, 68.8), (71.9, 64.6), (70.0, 60.1), (68.7, 55.3),
    (67.1, 50.4), (65.5, 45.8), (63.9, 41.0), (62.3, 36.1), (60.3, 31.5), (57.4, 27.3),
    (54.8, 23.1), (51.9, 18.8), (48.4, 15.6), (43.9, 13.0), (38.7, 11.7), (33.6, 11.0),
    (28.5, 11.4), (23.6, 12.7),
]  # fmt: skip
CAR_TC1 = [
    (101.6, 90.0), (93.9, 83.8), (83.7, 82.3), (76.9, 75.0), (71.7, 66.2), (66.8, 54.4),
    (65.8, 42.6), (60.9, 29.8), (52.6, 20.2), (42.6, 8.8),
]  # fmt: skip


# ---------------------------------------------------------------------------
# evidence
# ---------------------------------------------------------------------------
def check(condition: bool, message: str) -> None:
    """Abort the build when a figure would no longer match the evidence."""
    if not condition:
        raise ValueError(f"build_deck: {message}")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def grab(pattern: str, text: str) -> str:
    match = re.search(pattern, text, flags=re.MULTILINE)
    if match is None:
        raise ValueError(f"build_deck: pattern {pattern!r} not found in the run log")
    return match.group(1)


def load_run(folder: Path, tag: str) -> dict:
    """One logged NSGA-II run: stats, convergence, genomes and the numbers quoted from its log."""
    stats_dir = folder / f"16-10-2026_{tag}stats_nsga2"
    stats = read_json(stats_dir / "16-10-2026-stats.json")["run0"]
    conv = read_json(stats_dir / "16-10-2026-conv.json")["run0"]
    tcs = read_json(folder / f"16-10-2026_{tag}tcs_nsga2" / "16-10-2026-tcs.json")["run0"]
    log = (folder / "run_log.txt").read_text(encoding="utf-8")
    cv_rows = re.findall(r"^\s*\d+ \|\s*\d+ \|\s*\d+ \|\s*([\d.E+-]+) \|", log, flags=re.MULTILINE)
    run = {
        "fitness": stats["fitness"],
        "novelty": stats["novelty"],
        "best": [conv[key] for key in sorted(conv, key=int)],
        "evals": sorted(int(key) for key in conv),
        "tcs": [tcs[key] for key in sorted(tcs, key=int)],
        "cv_min": [float(value) for value in cv_rows],
        "wall_s": float(grab(r"total wall time: ([\d.]+)s", log)),
        "seed": int(grab(r"Using random seed: (\d+)", log)),
        "search_s": float(grab(r"Execution time, ([\d.]+) sec", log)),
        "images": folder / f"16-10-2026_{tag}tc_images_nsga2" / "run0",
    }
    check(len(run["best"]) == len(run["cv_min"]) > 1, f"{folder.name}: log and conv.json disagree")
    check(abs(run["best"][-1] - max(run["fitness"])) < 1e-9, f"{folder.name}: best != suite max")
    return run


def load_evidence() -> dict:
    robot = load_run(EVIDENCE / "builtin", "")
    team = load_run(EVIDENCE / "team", "team_")
    team["config"] = read_json(EVIDENCE / "team" / "team_scenario_config.json")
    return {"robot": robot, "team": team}


def novelty(a: list, b: list, tolerance: int = 5) -> tuple[float, list[int]]:
    """Vehicle novelty of two genomes (ambiegen/solutions/vehicle_solution.py:64-101)."""
    same = [
        i
        for i, (ea, eb) in enumerate(zip(a, b, strict=False))
        if ea[0] == eb[0]
        and abs(ea[1 if ea[0] == 0 else 2] - eb[1 if ea[0] == 0 else 2]) <= tolerance
    ]
    return 1 - len(same) / (len(a) + len(b) - len(same)), same


def element_cells(kind: int, length: int, pos: int, number: int) -> set[tuple[int, int]]:
    """Map cells of the wall encoded by genome element `number` (1-based).

    Semantics of ambiegen/utils/robot_map.py:44-151: the wall is centred at x = pos on level
    number + 1, reaches round(length / 2) - 1 cells to each side, and skips cells outside the
    map or inside the two protected 5 x 5 corners (start and goal).
    """
    level = number + 1
    reach = round(length / 2) - 1
    cells = set()
    for d in range(-reach, reach + 1):
        x, lvl = (pos + d, level) if kind == 0 else (pos, level + d)
        inside = 0 <= x < MAZE and 0 <= lvl < MAZE
        protected = (x < 5 and lvl < 5) or (x > MAZE - 5 and lvl > MAZE - 5)
        if inside and not protected:
            cells.add((x, MAZE - 1 - (MAZE - lvl) % MAZE))  # stored row -> plotted y
    return cells


def maze_cells(states: list) -> set[tuple[int, int]]:
    """All wall cells of a robot genome: the border box plus one wall per element."""
    cells = set()
    for i in range(MAZE):
        cells.update({(i, 0), (i, MAZE - 1), (0, i), (MAZE - 1, i)})
    for number, (kind, length, pos) in enumerate(states, start=1):
        cells |= element_cells(kind, length, pos, number)
    return cells


def polyline_length(points: list) -> float:
    return sum(math.dist(a, b) for a, b in zip(points, points[1:], strict=False))


def verify_geometry(ev: dict) -> None:
    """Cross-check the hand-carried geometry constants against the evidence files."""
    robot, team = ev["robot"], ev["team"]
    walls = maze_cells(robot["tcs"][0])
    check(
        abs(polyline_length(ROBOT_TC0_PATH) - robot["fitness"][0]) < 1e-9,
        "robot tc0: A* path length differs from the logged fitness",
    )
    for a, b in zip(ROBOT_TC0_PATH, ROBOT_TC0_PATH[1:], strict=False):
        steps = max(abs(b[0] - a[0]), abs(b[1] - a[1]))
        for s in range(steps + 1):
            cell = (a[0] + (b[0] - a[0]) * s // steps, a[1] + (b[1] - a[1]) * s // steps)
            check(cell not in walls, f"robot tc0: path crosses a wall at {cell}")
    check(
        ROAD_TC0[0] == (ROAD_MAP / 2, ROAD_MAP / 2), "team tc0: road must start at the map centre"
    )
    worst = CAR_TC0[CAR_TC0_WORST]
    traced = min(math.dist(worst, point) for point in ROAD_TC0)
    check(abs(traced - team["fitness"][0]) < 0.1, "team tc0: traced deviation differs from the log")
    value, _ = novelty(team["tcs"][0], team["tcs"][3])
    pairs = [(i, j) for i in range(len(team["tcs"])) for j in range(i + 1, len(team["tcs"]))]
    mean = sum(novelty(team["tcs"][i], team["tcs"][j])[0] for i, j in pairs) / len(pairs)
    check(
        abs(mean - team["novelty"]) < 1e-9, "team: recomputed suite novelty differs from stats.json"
    )
    check(0 < value < 1, "team: tc0/tc3 novelty out of range")


# ---------------------------------------------------------------------------
# low-level drawing helpers
# ---------------------------------------------------------------------------
def paint(color_format, color) -> None:
    theme, brightness = color
    color_format.theme_color = theme
    if brightness:
        color_format.brightness = brightness


def scheme_xml(color) -> str:
    """<a:schemeClr> for a colour role, for the few places python-pptx has no API for."""
    theme, brightness = color
    name = SCHEME_NAME[theme]
    if not brightness:
        return f'<a:schemeClr val="{name}"/>'
    if brightness > 0:
        mod, off = round((1 - brightness) * 100000), round(brightness * 100000)
        return f'<a:schemeClr val="{name}"><a:lumMod val="{mod}"/><a:lumOff val="{off}"/></a:schemeClr>'
    return f'<a:schemeClr val="{name}"><a:lumMod val="{round((1 + brightness) * 100000)}"/></a:schemeClr>'


def box_emu(box):
    return tuple(Inches(v) for v in box)


def add_text(
    shapes,
    box,
    paras,
    *,
    size=15.0,
    color=INK,
    bold=False,
    italic=False,
    font=None,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.TOP,
    spacing=1.0,
    after=0.0,
    bullet=None,
    name=None,
):
    """Text box at box = (x, y, w, h).

    `paras` is a string or a list of paragraphs; a paragraph is a string or a list of runs;
    a run is a string or a (text, overrides) pair with size / color / bold / italic / font,
    or rgb (a hex colour, for a key that must match an evidence image). A BREAK inside a
    run's text becomes a soft line break. `bullet` is a colour role: every paragraph then
    gets a real (list) bullet.
    """
    tb = shapes.add_textbox(*box_emu(box))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    base = {"size": size, "color": color, "bold": bold, "italic": italic, "font": font}
    for i, para in enumerate([paras] if isinstance(paras, str) else paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        if after:
            p.space_after = Pt(after)
        for item in [para] if isinstance(para, str) else para:
            text, overrides = (item, {}) if isinstance(item, str) else item
            style = {**base, **overrides}
            for k, piece in enumerate(text.split(BREAK)):
                if k:
                    line_break(p, style["size"], style["bold"])
                run = p.add_run()
                run.text = piece
                run.font.size = Pt(style["size"])
                run.font.bold = style["bold"]
                run.font.italic = style["italic"]
                if style["font"]:
                    run.font.name = style["font"]
                if "rgb" in style:
                    run.font.color.rgb = RGBColor.from_string(style["rgb"])
                else:
                    paint(run.font.color, style["color"])
    if bullet is not None:
        indent = Inches(0.26)
        for p_elm in tb.element.txBody.p_lst:
            ppr = p_elm.get_or_add_pPr()
            ppr.set("marL", str(indent))
            ppr.set("indent", str(-indent))
            for xml in (
                f'<a:buClr xmlns:a="{A_NS}">{scheme_xml(bullet)}</a:buClr>',
                f'<a:buFont xmlns:a="{A_NS}" typeface="Arial"/>',
                f'<a:buChar xmlns:a="{A_NS}" char="&#8226;"/>',
            ):
                ppr.append(parse_xml(xml))
    return tb


def line_break(paragraph, size: float, bold: bool) -> None:
    """Soft line break (<a:br>) sized like the text around it, so the line keeps its height."""
    props = paragraph._p.add_br().get_or_add_rPr()
    props.set("sz", str(round(size * 100)))
    props.set("b", str(int(bold)))


def plain(sp):
    """Drop the theme style reference python-pptx attaches to new shapes.

    The reference carries a theme shadow that some renderers draw even when the shape says
    "no effects"; fill and outline are always set explicitly in this presentation instead.
    """
    style = sp.element.find(qn("p:style"))
    if style is not None:
        sp.element.remove(style)
    return sp


def rect(shapes, box, fill, *, outline=None, outline_pt=0.75, radius=None, shape=None, name=None):
    """Rectangle (rounded when `radius`, in inches, is given) with explicit fill and outline."""
    kind = shape or (MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE)
    sp = shapes.add_shape(kind, *box_emu(box))
    if name:
        sp.name = name
    if fill is None:
        sp.fill.background()
    else:
        sp.fill.solid()
        paint(sp.fill.fore_color, fill)
    if outline is None:
        sp.line.fill.background()
    else:
        paint(sp.line.color, outline)
        sp.line.width = Pt(outline_pt)
    plain(sp)
    if radius and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        sp.adjustments[0] = min(0.5, radius / min(box[2], box[3]))
    return sp


def shape_text(sp, text, *, size, color, bold=True, font=None, align=PP_ALIGN.CENTER):
    """Centred one-line label inside an autoshape."""
    tf = sp.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    if font:
        run.font.name = font
    paint(run.font.color, color)
    return sp


def chip(shapes, x, y, text, *, fill, color, size=13.0, w=None, h=0.36, outline=None, name=None):
    """Genome chip - the presentation's motif: a small rounded cell with mono text. Returns its width."""
    width = w if w is not None else len(text) * size * 0.55 / 72 + 0.24
    sp = rect(shapes, (x, y, width, h), fill, outline=outline, radius=0.07, name=name)
    shape_text(sp, text, size=size, color=color, bold=False, font=MONO)
    return width


def number_chip(shapes, x, y, label, *, fill=AMBER, color=INK, size=0.46, pt=16.0):
    sp = rect(shapes, (x, y, size, size), fill, radius=0.1)
    return shape_text(sp, label, size=pt, color=color)


def stroke(sp, color, width_pt, *, dash=None, cap="flat", head=None, tail=None):
    """Outline styling for lines and open freeforms, including caps, joins and arrow heads."""
    paint(sp.line.color, color)
    sp.line.width = Pt(width_pt)
    if dash is not None:
        sp.line.dash_style = dash
    ln = sp.element.spPr.get_or_add_ln()
    ln.set("cap", cap)
    ln.append(parse_xml(f'<a:round xmlns:a="{A_NS}"/>'))
    for tag, kind in (("a:headEnd", head), ("a:tailEnd", tail)):
        if kind:
            ln.append(parse_xml(f'<{tag} xmlns:a="{A_NS}" type="{kind}" w="med" len="med"/>'))
    return sp


def line(shapes, a, b, color, width_pt=1.0, **style):
    """Straight line from a = (x, y) to b = (x, y)."""
    sp = shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(a[0]), Inches(a[1]), Inches(b[0]), Inches(b[1])
    )
    return stroke(plain(sp), color, width_pt, **style)


def polyline(shapes, points, color, width_pt, *, name=None, **style):
    """Open poly-line through `points` (inches)."""
    pts = [(Inches(px), Inches(py)) for px, py in points]
    builder = shapes.build_freeform(pts[0][0], pts[0][1], scale=1.0)
    builder.add_line_segments(pts[1:], close=False)
    sp = builder.convert_to_shape()
    if name:
        sp.name = name
    sp.fill.background()
    return stroke(plain(sp), color, width_pt, **style)


def filled_polygons(shapes, polygons, fill, *, name=None):
    """One freeform made of several closed, non-overlapping contours (inches)."""
    first = polygons[0]
    builder = shapes.build_freeform(Inches(first[0][0]), Inches(first[0][1]), scale=1.0)
    builder.add_line_segments([(Inches(px), Inches(py)) for px, py in first[1:]], close=True)
    for polygon in polygons[1:]:
        builder.move_to(Inches(polygon[0][0]), Inches(polygon[0][1]))
        builder.add_line_segments([(Inches(px), Inches(py)) for px, py in polygon[1:]], close=True)
    sp = builder.convert_to_shape()
    if name:
        sp.name = name
    sp.fill.solid()
    paint(sp.fill.fore_color, fill)
    paint(sp.line.color, fill)  # hairline in the fill colour hides seams between contours
    sp.line.width = Pt(0.25)
    return plain(sp)


def dots(shapes, centres, radius, fill, *, name=None):
    """Many small discs as a single shape (12-gons are round enough at this size)."""
    polygons = [
        [
            (cx + radius * math.cos(math.tau * k / 12), cy + radius * math.sin(math.tau * k / 12))
            for k in range(12)
        ]
        for cx, cy in centres
    ]
    return filled_polygons(shapes, polygons, fill, name=name)


def alt_text(shape, description: str) -> None:
    shape.element.xpath(".//p:cNvPr")[0].set("descr", description)


def group(slide, name: str):
    grp = slide.shapes.add_group_shape()
    grp.name = name
    return grp.shapes


# ---------------------------------------------------------------------------
# scenario drawings
# ---------------------------------------------------------------------------
def maze_rects(cells: set) -> list[tuple[int, int, int, int]]:
    """Cover the wall cells with disjoint rectangles (x, y, w, h), horizontal runs first."""
    todo = set(cells)
    rects = []
    for y in range(MAZE):
        x = 0
        while x < MAZE:
            if (x, y) in todo and (x + 1, y) in todo:
                end = x
                while (end + 1, y) in todo:
                    end += 1
                rects.append((x, y, end - x + 1, 1))
                todo -= {(i, y) for i in range(x, end + 1)}
                x = end + 1
            else:
                x += 1
    for x in range(MAZE):
        y = 0
        while y < MAZE:
            if (x, y) in todo:
                end = y
                while (x, end + 1) in todo:
                    end += 1
                rects.append((x, y, 1, end - y + 1))
                y = end + 1
            else:
                y += 1
    return rects


def draw_maze(
    slide,
    x,
    y,
    size,
    states,
    *,
    name,
    tile,
    wall,
    path=None,
    highlight=None,
    accent=AMBER,
    ends=None,
):
    """Vector drawing of a robot test case: walls from the genome, optional A* path.

    `highlight` is a 1-based element number whose wall is drawn in the accent colour.
    """
    shapes = group(slide, name)
    pad = 0.1
    unit = (size - 2 * pad) / MAZE
    ox, oy = x + pad, y + pad

    def cell_box(cx, cy, w=1, h=1):
        return (ox + cx * unit, oy + (MAZE - cy - h) * unit, w * unit, h * unit)

    def corners(cx, cy, w, h):
        left, top, width, height = cell_box(cx, cy, w, h)
        return [
            (left, top),
            (left + width, top),
            (left + width, top + height),
            (left, top + height),
        ]

    rect(shapes, (x, y, size, size), tile, radius=0.12, name=f"{name} floor")
    marked = set()
    if highlight is not None:
        marked = element_cells(*states[highlight - 1], highlight)
    cells = maze_cells(states) - marked
    filled_polygons(shapes, [corners(*r) for r in maze_rects(cells)], wall, name=f"{name} walls")
    if marked:
        filled_polygons(
            shapes, [corners(*r) for r in maze_rects(marked)], accent, name=f"{name} wall"
        )
    if path:
        centres = [(ox + (px + 0.5) * unit, oy + (MAZE - py - 0.5) * unit) for px, py in path]
        polyline(shapes, centres, accent, 2.5, cap="rnd", name=f"{name} A* path")
        if ends:
            dots(shapes, [centres[0], centres[-1]], unit * 0.9, ends, name=f"{name} start and goal")
    return lambda cx, cy: (ox + (cx + 0.5) * unit, oy + (MAZE - cy - 0.5) * unit)


def draw_road(
    slide, box, window, road, car, *, name, tile, band, centre, car_fill, grid=None, worst=None
):
    """Vector drawing of a vehicle test case inside `window` = (x0, y0, x1, y1) map units."""
    shapes = group(slide, name)
    x, y, w, h = box
    x0, y0, x1, y1 = window
    scale = w / (x1 - x0)
    check(abs(scale - h / (y1 - y0)) < 1e-6, f"{name}: window and box have different aspect ratios")

    def at(point):
        return (x + (point[0] - x0) * scale, y + (y1 - point[1]) * scale)

    rect(shapes, box, tile, radius=0.12, name=f"{name} map")
    if grid is not None:
        for value in range(0, ROAD_MAP + 1, 25):
            if x0 < value < x1:
                line(shapes, at((value, y0)), at((value, y1)), grid, 0.75)
            if y0 < value < y1:
                line(shapes, at((x0, value)), at((x1, value)), grid, 0.75)
    way = [at(point) for point in road]
    polyline(shapes, way, band, 2 * ROAD_HALF_WIDTH * scale * 72, name=f"{name} road")
    polyline(shapes, way, centre, 1.75, dash=MSO_LINE_DASH_STYLE.DASH, name=f"{name} centre-line")
    if worst is not None:
        nearest = min(road, key=lambda point: math.dist(point, car[worst]))
        line(shapes, at(car[worst]), at(nearest), RED, 2.25)
    radius = 0.055 + scale * 0.6
    if car:
        dots(shapes, [at(point) for point in car], radius, car_fill, name=f"{name} car path")
    if worst is not None:
        dots(shapes, [at(car[worst])], radius * 1.2, RED, name=f"{name} largest deviation")
    return at


# ---------------------------------------------------------------------------
# presentation scaffolding: theme, layouts, frame, notes, sections
# ---------------------------------------------------------------------------
LAYOUTS = {  # python-pptx template layout -> the name it gets in this presentation
    "Title Slide": "Cover (dark)",
    "Section Header": "Section (dark)",
    "Title Only": "Content (light)",
    "Title and Content": "Content (dark)",
}
KICKER_BOX = (M, 0.46, CW, 0.3)
TITLE_BOX = (M, 0.76, CW, 0.8)
SOURCE_BOX = (M, 6.98, 10.9, 0.3)
NUMBER_BOX = (W - M - 0.8, 6.98, 0.8, 0.3)
SECTION_TITLE_BOX = (M, 4.2, 7.2, 0.85)
SECTION_TEXT_BOX = (M, 5.15, 7.2, 0.9)
COVER_TITLE_BOX = (M, 1.5, 6.7, 1.3)
COVER_TEXT_BOX = (M, 2.95, 6.3, 1.0)
SECTIONS = [  # PowerPoint sections: (name, first slide, last slide)
    ("Opening", 1, 2),
    ("Part 1 - Problem, framework, method", 3, 11),
    ("Part 2 - Case studies, results, demo", 12, 18),
    ("References and close", 19, 20),
]
STAMP = dt.datetime(2026, 12, 5, 0, 0, 0)  # fixed document time -> reproducible bytes
WIDESCREEN = (12192000, 6858000)  # 13.333 x 7.5 in, in EMU - PowerPoint's 16:9 size
APP_NS = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
VT_NS = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"


def apply_theme(prs) -> None:
    """Write palette and fonts into the theme part, so every scheme colour resolves to it."""
    part = prs.slide_master.part.part_related_by(RT.THEME)
    theme = parse_xml(part.blob)
    theme.set("name", "AmbieGen")
    scheme = theme.find(f".//{qn('a:clrScheme')}")
    scheme.set("name", "Asphalt and amber")
    for slot, rgb in THEME_COLORS.items():
        node = scheme.find(qn(f"a:{slot}"))
        for child in list(node):
            node.remove(child)
        node.append(parse_xml(f'<a:srgbClr xmlns:a="{A_NS}" val="{rgb}"/>'))
    fonts = theme.find(f".//{qn('a:fontScheme')}")
    fonts.set("name", SANS)
    for tag in ("a:majorFont", "a:minorFont"):
        fonts.find(qn(tag)).find(qn("a:latin")).set("typeface", SANS)
    part.blob = serialize_part_xml(theme)


def style_placeholder(ph, box, size, color, *, bold=True, align="l", anchor=MSO_ANCHOR.TOP) -> None:
    """Position a master / layout placeholder and give it its level-1 text style."""
    ph.left, ph.top, ph.width, ph.height = box_emu(box)
    tf = ph.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    styles = ph.element.txBody.find(qn("a:lstStyle"))
    for child in list(styles):
        styles.remove(child)
    styles.append(
        parse_xml(
            f'<a:lvl1pPr xmlns:a="{A_NS}" marL="0" indent="0" algn="{align}">'
            f'<a:lnSpc><a:spcPct val="95000"/></a:lnSpc><a:buNone/>'
            f'<a:defRPr sz="{round(size * 100)}" b="{int(bold)}" cap="none">'
            f"<a:solidFill>{scheme_xml(color)}</a:solidFill></a:defRPr></a:lvl1pPr>"
        )
    )


def prepare_layouts(prs) -> dict:
    """Keep four layouts, rename them and restyle their placeholders for 16:9."""
    for layout in list(prs.slide_layouts):
        if layout.name in LAYOUTS:
            layout.name = LAYOUTS[layout.name]
        else:
            prs.slide_layouts.remove(layout)
    layouts = {layout.name: layout for layout in prs.slide_layouts}
    title_kinds = (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE)
    for name, layout in layouts.items():
        dark = name.endswith("(dark)")
        layout.background.fill.solid()
        paint(layout.background.fill.fore_color, ASPHALT if dark else PAPER)
        for ph in list(layout.placeholders):
            kind = ph.placeholder_format.type
            if kind in title_kinds and name == "Cover (dark)":
                style_placeholder(ph, COVER_TITLE_BOX, 72, PAPER, anchor=MSO_ANCHOR.BOTTOM)
            elif kind in title_kinds and name == "Section (dark)":
                style_placeholder(ph, SECTION_TITLE_BOX, 44, PAPER)
            elif kind in title_kinds:
                style_placeholder(ph, TITLE_BOX, 36, PAPER if dark else INK)
            elif kind == PP_PLACEHOLDER.SUBTITLE:
                style_placeholder(ph, COVER_TEXT_BOX, 26, MIST, bold=False)
            elif kind == PP_PLACEHOLDER.BODY:
                style_placeholder(ph, SECTION_TEXT_BOX, 20, MIST, bold=False)
            elif kind == PP_PLACEHOLDER.SLIDE_NUMBER:
                style_placeholder(
                    ph, NUMBER_BOX, 10.5, MIST if dark else MUTED, bold=False, align="r"
                )
            else:  # date, footer and the content placeholder of "Title and Content"
                ph.element.getparent().remove(ph.element)
    layouts["Content (dark)"].element.set("type", "titleOnly")
    master = prs.slide_master
    for ph in master.placeholders:
        kind = ph.placeholder_format.type
        if kind == PP_PLACEHOLDER.TITLE:
            style_placeholder(ph, TITLE_BOX, 36, INK)
        elif kind == PP_PLACEHOLDER.BODY:
            ph.left, ph.top, ph.width, ph.height = box_emu((M, TOP, CW, BOTTOM - TOP))
        elif kind == PP_PLACEHOLDER.SLIDE_NUMBER:
            ph.left, ph.top, ph.width, ph.height = box_emu(NUMBER_BOX)
        elif kind == PP_PLACEHOLDER.DATE:
            ph.left, ph.top, ph.width, ph.height = box_emu((M, 6.98, 2.4, 0.3))
        else:  # footer
            ph.left, ph.top, ph.width, ph.height = box_emu((M + 2.6, 6.98, 6.0, 0.3))
    return layouts


def add_slide_number(slide) -> None:
    """Slide-number placeholder with a live field; its text style comes from the layout."""
    tree = slide.shapes.element
    shape_id = max(int(value) for value in tree.xpath(".//p:cNvPr/@id")) + 1
    x, y, w, h = box_emu(NUMBER_BOX)
    tree.append(
        parse_xml(
            f'<p:sp xmlns:p="{P_NS}" xmlns:a="{A_NS}"><p:nvSpPr>'
            f'<p:cNvPr id="{shape_id}" name="Slide Number"/>'
            f'<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
            f'<p:nvPr><p:ph type="sldNum" sz="quarter" idx="12"/></p:nvPr></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm></p:spPr>'
            f"<p:txBody><a:bodyPr/><a:lstStyle/><a:p>"
            f'<a:fld id="{{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}}" type="slidenum">'
            f'<a:rPr lang="en-US"/><a:t>&#8249;#&#8250;</a:t></a:fld>'
            f'<a:endParaRPr lang="en-US"/></a:p></p:txBody></p:sp>'
        )
    )


def track(text_box, hundredths: int) -> None:
    """Letter-spacing for small caps-style labels (no python-pptx API for it)."""
    for props in text_box.element.xpath(".//a:rPr"):
        props.set("spc", str(hundredths))


class Talk:
    """The presentation being built, plus the evidence its slides quote."""

    def __init__(self, ev: dict):
        self.ev = ev
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = WIDESCREEN
        self.prs.element.sldSz.attrib.pop("type", None)  # the template says "screen4x3"
        apply_theme(self.prs)
        self.layouts = prepare_layouts(self.prs)
        props = self.prs.core_properties
        props.title = "AmbieGen - search-based test generation for autonomous systems"
        props.subject = (
            "TSS (Testarea Sistemelor Software), FMI Master IS 2026-2027 - course topic 4"
        )
        props.author = ", ".join(TEAM)
        props.keywords = "AmbieGen; search-based testing; NSGA-II; autonomous systems; Pymoo"
        props.last_modified_by = "build_deck.py"
        props.created = props.modified = STAMP
        props.revision = 2
        for rel in list(self.prs.part.rels.values()):  # template leftovers
            if rel.reltype == RT.PRINTER_SETTINGS:
                self.prs.part.drop_rel(rel.rId)
        package = self.prs.part.package
        for rel in [r for r in package.iter_rels() if r.reltype == RT.THUMBNAIL]:
            package.drop_rel(rel.rId)

    def _slide(self, layout: str, notes: list[str]):
        slide = self.prs.slides.add_slide(self.layouts[layout])
        slide.notes_slide.notes_text_frame.text = "\n".join(notes)
        return slide

    @staticmethod
    def _fill(placeholder, text: str, box) -> None:
        placeholder.text_frame.text = text
        placeholder.left, placeholder.top, placeholder.width, placeholder.height = box_emu(box)

    def cover(self, title: str, subtitle: str, notes: list[str]):
        slide = self._slide("Cover (dark)", notes)
        self._fill(slide.shapes.title, title, COVER_TITLE_BOX)
        self._fill(slide.placeholders[1], subtitle, COVER_TEXT_BOX)
        return slide

    def section(self, number: str, kicker: str, title: str, text: str, notes: list[str]):
        slide = self._slide("Section (dark)", notes)
        self._fill(slide.shapes.title, title, SECTION_TITLE_BOX)
        self._fill(slide.placeholders[1], text, SECTION_TEXT_BOX)
        label = add_text(
            slide.shapes, (M, 1.5, 6.0, 0.3), kicker, size=12, bold=True, color=AMBER, name="Kicker"
        )
        track(label, 60)
        add_text(
            slide.shapes, (M, 1.85, 4.0, 2.2), number, size=130, bold=True, color=AMBER, name="Part"
        )
        add_slide_number(slide)
        return slide

    def content(self, kicker: str, title: str, notes: list[str], *, source: str = "", dark=False):
        check(len(title) <= TITLE_CHARS, f"title longer than {TITLE_CHARS} characters: {title!r}")
        slide = self._slide("Content (dark)" if dark else "Content (light)", notes)
        self._fill(slide.shapes.title, title, TITLE_BOX)
        label = add_text(
            slide.shapes,
            KICKER_BOX,
            kicker,
            size=12,
            bold=True,
            color=AMBER if dark else AMBER_DEEP,
            name="Kicker",
        )
        track(label, 60)
        if source:
            add_text(
                slide.shapes,
                SOURCE_BOX,
                source,
                size=10.5,
                color=MIST if dark else MUTED,
                name="Source",
            )
        add_slide_number(slide)
        return slide

    def _refresh_app_properties(self) -> None:
        """Replace the template's stale docProps/app.xml (4:3, zero slides) with real figures."""
        titles = [slide.shapes.title.text_frame.text for slide in self.prs.slides]
        parts = "".join(
            f"<vt:lpstr>{html.escape(text, quote=False)}</vt:lpstr>"
            for text in ["AmbieGen", *titles]
        )
        part = self.prs.part.package.part_related_by(RT.EXTENDED_PROPERTIES)
        part.blob = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<Properties xmlns="{APP_NS}" xmlns:vt="{VT_NS}"><TotalTime>0</TotalTime>'
            "<Application>python-pptx</Application><PresentationFormat>Widescreen</PresentationFormat>"
            f"<Slides>{len(titles)}</Slides><Notes>{len(titles)}</Notes><HiddenSlides>0</HiddenSlides>"
            '<HeadingPairs><vt:vector size="4" baseType="variant">'
            "<vt:variant><vt:lpstr>Theme</vt:lpstr></vt:variant><vt:variant><vt:i4>1</vt:i4></vt:variant>"
            "<vt:variant><vt:lpstr>Slide Titles</vt:lpstr></vt:variant>"
            f"<vt:variant><vt:i4>{len(titles)}</vt:i4></vt:variant></vt:vector></HeadingPairs>"
            f'<TitlesOfParts><vt:vector size="{len(titles) + 1}" baseType="lpstr">{parts}</vt:vector>'
            "</TitlesOfParts></Properties>"
        ).encode()

    def _list_notes_master(self) -> None:
        """Name the notes master in presentation.xml, as PowerPoint itself does.

        python-pptx creates the notes-master part with the first notes slide but leaves
        ``p:notesMasterIdLst`` out of the presentation part. PowerPoint opens such a file;
        stricter readers (Apple's previews among them) may not.
        """
        root = self.prs.element
        if root.find(qn("p:notesMasterIdLst")) is not None:
            return
        masters = [rel for rel in self.prs.part.rels.values() if rel.reltype == RT.NOTES_MASTER]
        check(len(masters) == 1, "expected exactly one notes master in the package")
        listing = parse_xml(
            f"<p:notesMasterIdLst {nsdecls('p', 'r')}>"
            f'<p:notesMasterId r:id="{masters[0].rId}"/></p:notesMasterIdLst>'
        )
        root.insert_element_before(
            listing, "p:handoutMasterIdLst", "p:sldIdLst", "p:sldSz", "p:notesSz"
        )

    def save(self, path: Path) -> None:
        self._refresh_app_properties()
        self._list_notes_master()
        ids = [str(item.id) for item in self.prs.element.sldIdLst.sldId_lst]
        body = ""
        for number, (name, first, last) in enumerate(SECTIONS, start=1):
            refs = "".join(f'<p14:sldId id="{i}"/>' for i in ids[first - 1 : last])
            body += (
                f'<p14:section name="{name}" id="{{0C4B8C63-D3CA-41FF-BDF7-{number:012d}}}">'
                f"<p14:sldIdLst>{refs}</p14:sldIdLst></p14:section>"
            )
        self.prs.element.append(
            parse_xml(
                f'<p:extLst xmlns:p="{P_NS}"><p:ext uri="{{521415D9-36F7-43E2-AB2F-B90AF26B5E84}}">'
                f'<p14:sectionLst xmlns:p14="{P14_NS}">{body}</p14:sectionLst></p:ext></p:extLst>'
            )
        )
        raw = io.BytesIO()
        self.prs.save(raw)
        path.write_bytes(normalise_zip(raw.getvalue()))


def normalise_zip(data: bytes) -> bytes:
    """Re-pack a zip with fixed entry times (recursing into the charts' embedded workbooks)."""
    stamp = STAMP.strftime("%Y-%m-%dT%H:%M:%SZ").encode()
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(out, "w") as dst:
        for item in src.infolist():
            blob = src.read(item.filename)
            if item.filename.endswith(".xlsx"):
                blob = normalise_zip(blob)
            elif item.filename == "docProps/core.xml":
                blob = re.sub(
                    rb"(<dcterms:(?:created|modified)[^>]*>)[^<]*", rb"\g<1>" + stamp, blob
                )
            info = zipfile.ZipInfo(item.filename, date_time=STAMP.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            dst.writestr(info, blob)
    return out.getvalue()


# ---------------------------------------------------------------------------
# composite helpers: cards, callouts, stats, charts, tables, evidence images
# ---------------------------------------------------------------------------
ROAD_BAND_DARK = (_T.TEXT_2, 0.3)
ROAD_BAND_LIGHT = (_T.ACCENT_3, 0.2)
WALL_DARK = (_T.ACCENT_3, -0.2)
DOT_QUIET = (_T.ACCENT_3, 0.35)
COLUMN = (CW - GAP) / 2  # width of one of two columns


def card(shapes, box, fill=CARD, **style):
    return rect(shapes, box, fill, radius=0.12, **style)


def callout(shapes, box, runs, *, size=15.0):
    """Amber-tinted band for the one sentence a slide wants remembered."""
    x, y, w, h = box
    rect(shapes, box, AMBER_TINT, radius=0.1, name="Callout")
    add_text(shapes, (x + 0.25, y, w - 0.5, h), [runs], size=size, anchor=MSO_ANCHOR.MIDDLE)


def arrow(shapes, a, b, color=MUTED, width_pt=1.75):
    return line(shapes, a, b, color, width_pt, tail="triangle")


def stat(shapes, box, value, label, *, accent=False):
    """Stat tile: one big number and what it measures."""
    x, y, w, h = box
    card(shapes, box)
    add_text(
        shapes,
        (x + 0.22, y + 0.1, w - 0.44, 0.56),
        value,
        size=28,
        bold=True,
        color=AMBER_DEEP if accent else INK,
    )
    add_text(shapes, (x + 0.22, y + h - 0.42, w - 0.44, 0.32), label, size=12.5, color=MUTED)


def genome(element) -> str:
    return "[" + ",".join(str(value) for value in element) + "]"


def describe_wall(element) -> str:
    kind, size, pos = element
    return f"{'horizontal' if kind == 0 else 'vertical'} wall, size {size}, x = {pos}"


def describe_segment(element) -> str:
    kind, length, angle = element
    return f"straight {length}" if kind == 0 else f"{'right' if kind == 1 else 'left'} {angle}°"


def axis_text(axis, *, size=12.0, color=MUTED, title=None):
    axis.tick_labels.font.size = Pt(size)
    paint(axis.tick_labels.font.color, color)
    if title:
        axis.has_title = True
        axis.axis_title.text_frame.text = title
        font = axis.axis_title.text_frame.paragraphs[0].runs[0].font
        font.name = SANS  # a chart title run without a typeface is drawn in Arial
        font.size = Pt(12)
        font.bold = False
        paint(font.color, MUTED)


def value_axis(chart, low, high, step, number_format):
    axis = chart.value_axis
    axis.minimum_scale, axis.maximum_scale, axis.major_unit = low, high, step
    axis.has_major_gridlines = True
    paint(axis.major_gridlines.format.line.color, HAIR)
    axis.major_gridlines.format.line.width = Pt(0.75)
    axis.format.line.fill.background()
    axis.tick_labels.number_format = number_format
    axis.tick_labels.number_format_is_linked = False
    return axis


def bar_chart(slide, box, categories, values, fills, top, alt):
    """Native column chart, one series, one colour per column, value on top."""
    data = CategoryChartData(number_format="0")
    data.categories = categories
    data.add_series("Average failures revealed", values)
    frame = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, *box_emu(box), data)
    chart = frame.chart
    chart.has_legend = False
    chart.has_title = False
    chart.font.size = Pt(12)
    plot = chart.plots[0]
    plot.gap_width = 60
    plot.vary_by_categories = False
    plot.has_data_labels = True
    labels = plot.data_labels
    labels.position = XL_LABEL_POSITION.OUTSIDE_END
    labels.font.size = Pt(18)
    labels.font.bold = True
    paint(labels.font.color, INK)
    for point, fill in zip(plot.series[0].points, fills, strict=False):
        point.format.fill.solid()
        paint(point.format.fill.fore_color, fill)
    axis_text(chart.category_axis, size=14, color=INK)
    chart.category_axis.has_major_gridlines = False
    paint(chart.category_axis.format.line.color, HAIR)
    axis = value_axis(chart, 0, top, top / 4, "0")
    # every column carries its value, so no gridline runs through the labels and no scale is shown
    axis.has_major_gridlines = False
    axis.tick_label_position = XL_TICK_LABEL_POSITION.NONE
    alt_text(frame, alt)
    return chart


def convergence_chart(
    slide,
    box,
    best,
    bar,
    *,
    low,
    high,
    step,
    number_format,
    axis_format,
    best_name,
    bar_name,
    alt,
    end_label_fill=False,
):
    """Native line chart: best-so-far fitness per generation against the failure bar.

    Choose `step` so no gridline runs through the label of the last point; where no step
    does, `end_label_fill` puts the label on a paper-coloured box that hides the gridline.
    """
    data = CategoryChartData(number_format=number_format)
    data.categories = [str(generation) for generation in range(1, len(best) + 1)]
    data.add_series(best_name, best)
    data.add_series(bar_name, [bar] * len(best))
    frame = slide.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, *box_emu(box), data)
    chart = frame.chart
    chart.has_title = False
    chart.font.size = Pt(12)
    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart.legend.include_in_layout = False
    chart.legend.font.size = Pt(12)
    paint(chart.legend.font.color, INK)
    best_series, bar_series = chart.plots[0].series
    best_series.smooth = False
    paint(best_series.format.line.color, AMBER)
    best_series.format.line.width = Pt(3)
    best_series.marker.style = XL_MARKER_STYLE.CIRCLE
    best_series.marker.size = 7
    best_series.marker.format.fill.solid()
    paint(best_series.marker.format.fill.fore_color, AMBER)
    paint(best_series.marker.format.line.color, AMBER)
    last = best_series.points[len(best) - 1].data_label
    last.position = XL_LABEL_POSITION.ABOVE
    last.font.size = Pt(14)
    last.font.bold = True
    paint(last.font.color, INK)
    if end_label_fill:
        label = last._get_or_add_dLbl()
        fill = FillFormat.from_fill_parent(label.get_or_add_spPr())
        fill.solid()
        paint(fill.fore_color, PAPER)
        body = label.get_or_add_txPr().find(qn("a:bodyPr"))
        for inset in ("lIns", "tIns", "rIns", "bIns"):  # the box hugs the text, so it hides
            body.set(inset, "0")  # the gridline behind the digits and no other
    bar_series.smooth = False
    paint(bar_series.format.line.color, RED)
    bar_series.format.line.width = Pt(2.25)
    bar_series.format.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    bar_series.marker.style = XL_MARKER_STYLE.NONE
    axis_text(chart.category_axis, title="generation (20 evaluations each)")
    chart.category_axis.has_major_gridlines = False
    paint(chart.category_axis.format.line.color, HAIR)
    axis_text(value_axis(chart, low, high, step, axis_format))
    alt_text(frame, alt)
    return chart


def table(slide, box, rows, widths, *, size=14.0, mono=(), strong=()):
    """Native table: slate header row, plain body rows; `strong` = (row, col) cells in amber."""
    frame = slide.shapes.add_table(len(rows), len(rows[0]), *box_emu(box))
    grid = frame.table
    grid.first_row = True
    grid.horz_banding = False
    for column, width in zip(grid.columns, widths, strict=False):
        column.width = Inches(width)
    for r, row in enumerate(rows):
        grid.rows[r].height = Inches(box[3] / len(rows))
        for c, text in enumerate(row):
            cell = grid.cell(r, c)
            cell.fill.solid()
            marked = (r, c) in strong
            paint(
                cell.fill.fore_color,
                SLATE if r == 0 else AMBER_TINT if marked else CARD if r % 2 else PAPER,
            )
            cell.margin_left = cell.margin_right = Inches(0.14)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            paragraph = cell.text_frame.paragraphs[0]
            paragraph.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
            run = paragraph.add_run()
            run.text = text
            run.font.size = Pt(size)
            run.font.bold = r == 0 or marked
            if c in mono and r > 0:
                run.font.name = MONO
            paint(run.font.color, PAPER if r == 0 else INK)
    return frame


def evidence_image(slide, box, path: Path, crop, alt, *, zoom=1):
    """Embed a crop (pixel box) of an evidence PNG, optionally enlarged, with a hairline frame."""
    with Image.open(path) as image:
        part = image.convert("RGB").crop(crop)
    if zoom != 1:
        part = part.resize((part.width * zoom, part.height * zoom), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    part.save(buffer, format="PNG", optimize=True)
    buffer.seek(0)
    picture = slide.shapes.add_picture(buffer, *box_emu(box))
    paint(picture.line.color, HAIR)
    picture.line.width = Pt(1)
    alt_text(picture, alt)
    return picture


def robot_crop():
    """Pixel box of the plot area in the tool's 1200 x 1200 robot images.

    The axes are 1 px lines at x 150 and 1080 and at y 144 and 1068, each with a light
    anti-aliased pixel on either side. The box is the largest square inside them, centred
    across, so neither the axes nor the tick marks outside them show: the picture's frame
    is the only border.
    """
    return (155, 146, 1076, 1067)


def road_crop(window):
    """Pixel box of a map window (x0, y0, x1, y1) in the 800 x 800 team road images."""
    x0, y0, x1, y1 = window
    return (
        round(100 + x0 * 3.1),
        round(712 - y1 * 3.08),
        round(100 + x1 * 3.1),
        round(712 - y0 * 3.08),
    )


# ---------------------------------------------------------------------------
# slides - opening and part 1
# ---------------------------------------------------------------------------
def slide_01_cover(talk: Talk) -> None:
    team = talk.ev["team"]
    slide = talk.cover(
        "AmbieGen",
        "Search-based test generation for autonomous systems",
        [
            (
                "[0:00] Welcome. Course topic 4: automatic, search-based test generation "
                "for autonomous systems with AmbieGen."
            ),
            (
                "The picture on the right is not decoration. It is test case 0 of our own run: the "
                "seven triples in the chips are the whole test, and the tool turned them into this road. "
                "The red tick is where the simulated car drifted furthest from the centre-line."
            ),
            (
                "Plan: Andrei presents part 1 - the problem, the framework and the method (10 "
                "minutes); Antonio presents part 2 - the paper's results, two case studies run "
                "live, and what we learned (10 minutes). Team contribution: 50 per cent each."
            ),
        ],
    )
    shapes = slide.shapes
    label = add_text(
        shapes,
        (M, 1.0, 7.0, 0.3),
        "TSS · TESTAREA SISTEMELOR SOFTWARE · COURSE TOPIC 4",
        size=12,
        bold=True,
        color=AMBER,
        name="Course",
    )
    track(label, 60)
    add_text(
        shapes,
        (M, 4.22, 6.6, 0.28),
        "One test case is one short list of numbers — test case 0 of our team run:",
        size=12,
        color=MIST,
    )
    x = M
    for element in team["tcs"][0]:
        x += (
            chip(shapes, x, 4.55, genome(element), fill=CARD_DARK, color=PAPER, size=12, w=0.87)
            + 0.07
        )
    add_text(  # who presents which part - the assignment has each student present their work
        shapes,
        (M, 6.02, 6.7, 0.72),
        [
            [
                (TEAM[0], {"bold": True, "color": PAPER}),
                (" — part 1 · problem, framework, method", {}),
            ],
            [
                (TEAM[1], {"bold": True, "color": PAPER}),
                (" — part 2 · case studies, results, live demo", {}),
            ],
        ],
        size=13.5,
        color=MIST,
        name="Team",
        after=3,
    )
    add_text(
        shapes,
        (M, 6.76, 6.7, 0.28),
        f"FMI · Master IS · 2026–2027 · team contribution 50{NBSP}% + 50{NBSP}%",
        size=12,
        color=MIST,
    )

    box = (7.75, 0.7, 4.98, 5.9)
    height_units = 108.0
    half_width = height_units * box[2] / box[3] / 2
    at = draw_road(
        slide,
        box,
        (86 - half_width, 6.0, 86 + half_width, 6.0 + height_units),
        ROAD_TC0,
        CAR_TC0,
        name="Road of team test case 0",
        tile=CARD_DARK,
        band=ROAD_BAND_DARK,
        centre=AMBER,
        car_fill=PAPER,
        grid=GRID_DARK,
        worst=CAR_TC0_WORST,
    )
    wx, wy = at(CAR_TC0[CAR_TC0_WORST])
    add_text(
        shapes,
        (wx - 1.88, wy - 0.17, 1.55, 0.34),  # right edge clear of the road band's diagonal edge
        f"{team['fitness'][0]:.2f}",
        size=18,
        bold=True,
        color=PAPER,
        align=PP_ALIGN.RIGHT,
    )
    add_text(
        shapes,
        (6.4, 6.72, 6.33, 0.28),
        f"Test case 0 of our “Mountain Pass” run · largest lane deviation {team['fitness'][0]:.2f}",
        size=12,
        color=MIST,
        align=PP_ALIGN.RIGHT,
    )


def slide_02_agenda(talk: Talk) -> None:
    robot, team = talk.ev["robot"], talk.ev["team"]
    slide = talk.content(
        "20-MINUTE TALK · TWO PARTS",
        "From the testing problem to a live demo",
        [
            "[0:40] Twenty minutes, two halves. The bar is the clock of the talk.",
            (
                f"Part 1, presented by {TEAM[0].title()}, is theory: the problem, the idea, how a test "
                "is encoded, how it is scored and how the search works. Part 2, presented by "
                f"{TEAM[1].title()}, is practice: the paper's numbers, then two live runs - demo A at "
                f"minute 11 takes about {robot['wall_s']:.0f} seconds, demo B at minute 15 about "
                f"{team['wall_s']:.0f} seconds. The timings are from our logged runs "
                "(evidence/builtin/run_log.txt and evidence/team/run_log.txt)."
            ),
            (
                "House rule for the whole presentation: every number comes from the paper, from the tool's "
                "source code with file and line, or from our own logged runs in the evidence folder."
            ),
        ],
        source="Every claim in this presentation is backed by an artifact: the paper, the tool’s code "
        "(file:line) or our logged runs in evidence/.",
    )
    shapes = slide.shapes
    minute = CW / 20
    y, h = 2.42, 0.56
    for start, end, fill, color, text in (
        (0, 10, SLATE, PAPER, "Part 1 · How AmbieGen works"),
        (10, 17.5, INK, PAPER, "Part 2 · AmbieGen at work"),
        (17.5, 20, HAIR, INK, "Q&A"),
    ):
        gap = 0.05 if end < 20 else 0.0  # the last segment ends on the content edge, like the cards
        bar = rect(
            shapes, (M + start * minute, y, (end - start) * minute - gap, h), fill, radius=0.08
        )
        shape_text(bar, text, size=14, color=color)
    for clock, letter, seconds in ((11, "A", robot["wall_s"]), (15, "B", team["wall_s"])):
        cx = M + clock * minute
        line(shapes, (cx, y - 0.2), (cx, y), AMBER, 2.0)
        marker = rect(shapes, (cx - 0.2, y - 0.6, 0.4, 0.4), AMBER, shape=MSO_SHAPE.OVAL)
        shape_text(marker, letter, size=14, color=INK)
        add_text(
            shapes,
            (cx + 0.28, y - 0.56, 2.2, 0.3),
            f"live · about {seconds:.0f} s",
            size=13,
            bold=True,
            color=AMBER_DEEP,
        )
    for clock, text, align in (
        (0, "0:00", PP_ALIGN.LEFT),
        (10, "10:00", PP_ALIGN.CENTER),
        (11, "11:00", PP_ALIGN.CENTER),
        (15, "15:00", PP_ALIGN.CENTER),
        (17.5, "17:30", PP_ALIGN.CENTER),
        (20, "20:00", PP_ALIGN.RIGHT),
    ):
        left = (
            M
            + clock * minute
            - {PP_ALIGN.LEFT: 0, PP_ALIGN.CENTER: 0.5, PP_ALIGN.RIGHT: 1.0}[align]
        )
        add_text(shapes, (left, y + h + 0.08, 1.0, 0.26), text, size=12, color=MUTED, align=align)
    parts = (
        (
            "01",
            "Problem · framework · method",
            f"Minutes 0–10 · {TEAM[0]}",
            [
                "Why testing autonomous systems is hard",
                "The idea: evolve scenarios on a cheap model",
                "How a test is encoded, scored and searched",
                "Operators, defaults and what a run writes",
            ],
        ),
        (
            "02",
            "Case studies · results · demo",
            f"Minutes 10–20 · {TEAM[1]}",
            [
                "Paper results: guided search against random",
                "Demo A — the built-in robot mazes, live",
                "Demo B — our own “Mountain Pass” roads, live",
                "Strengths, limits and four takeaways",
            ],
        ),
    )
    top = 3.62
    for i, (number, title, who, items) in enumerate(parts):
        x = M + i * (COLUMN + GAP)
        card(shapes, (x, top, COLUMN, BOTTOM - top))
        number_chip(shapes, x + 0.3, top + 0.28, number, size=0.62, pt=20)
        add_text(shapes, (x + 1.12, top + 0.24, COLUMN - 1.4, 0.38), title, size=19, bold=True)
        add_text(
            shapes,
            (x + 1.12, top + 0.62, COLUMN - 1.4, 0.3),
            who,
            size=13,
            bold=True,
            color=AMBER_DEEP,
        )
        add_text(
            shapes,
            (x + 0.32, top + 1.18, COLUMN - 0.6, 1.85),
            items,
            size=16,
            bullet=AMBER,
            after=8,
        )


def slide_03_part_one(talk: Talk) -> None:
    robot = talk.ev["robot"]
    slide = talk.section(
        "01",
        f"PART 1 · MINUTES 0–10 · {TEAM[0]}",
        "How AmbieGen works",
        f"The problem, the framework{BREAK}and the method behind the search",
        [
            (
                f"[1:20] Part 1, about ten minutes, presented by {TEAM[0].title()}: "
                "why testing autonomous systems is hard, the idea behind AmbieGen, and how a test, "
                "a fitness and a search are defined."
            ),
            (
                "The maze is test case 0 of the built-in robot study we ran: the walls come from the "
                "genome, the amber line is the path the robot is forced to take. Path length "
                f"{robot['fitness'][0]:.1f} from evidence/builtin/16-10-2026_stats_nsga2."
            ),
        ],
    )
    draw_maze(
        slide,
        7.93,
        1.2,
        4.8,
        robot["tcs"][0],
        name="Maze of built-in test case 0",
        tile=CARD_DARK,
        wall=WALL_DARK,
        path=ROBOT_TC0_PATH,
        ends=PAPER,
    )
    add_text(
        slide.shapes,
        (6.9, 6.12, 5.83, 0.28),
        f"Robot test case 0 of our run · forced path of length {robot['fitness'][0]:.1f}",
        size=12,
        color=MIST,
        align=PP_ALIGN.RIGHT,
    )


def slide_04_problem(talk: Talk) -> None:
    slide = talk.content(
        "PART 1 · THE PROBLEM",
        "Failures hide in a huge scenario space",
        [
            (
                "[1:40] An autonomous system is tested in a simulator, scenario by "
                "scenario. A scenario is an environment: a road shape, an obstacle layout."
            ),
            (
                "Three facts make this hard. One: the space of scenarios is far too large to simulate "
                "exhaustively - the paper's starting point. Two: the scenarios that actually break the "
                "system are rare - in the paper random search reveals 2 robot failures in two hours on "
                "average, the guided search 9. Three: writing such scenarios by hand is tedious and biased towards "
                "the typical cases."
            ),
            (
                "The figure is an illustration, not data: many candidate scenarios, very few that "
                "reveal a failure."
            ),
            "AmbieGen's answer is the sentence at the bottom - the rest of part 1 unpacks it.",
            "Source of the 2-vs-9 figure: paper §3 (average failures per run, 30 runs, 2-hour budget).",
        ],
        source="Humeniuk, Khomh, Antoniol, Science of Computer Programming 230 (2023) — abstract and §3.",
    )
    shapes = slide.shapes
    y = TOP + 0.08
    for number, lead, text in (
        (
            "1",
            "Too many scenarios to simulate",
            "Road shapes, obstacle layouts, sensor ranges — simulating every combination is infeasible.",
        ),
        (
            "2",
            "The critical ones are rare",
            "In the paper, random search reveals 2 robot failures in two hours on average; the guided search 9.",
        ),
        (
            "3",
            "Designing them by hand does not scale",
            "Engineers write the typical cases. The failures live in the atypical ones.",
        ),
    ):
        number_chip(shapes, M, y + 0.02, number)
        add_text(shapes, (M + 0.7, y - 0.02, 5.4, 0.38), lead, size=18, bold=True)
        add_text(shapes, (M + 0.7, y + 0.4, 5.4, 0.66), text, size=14.5, color=MUTED, spacing=1.05)
        y += 1.22
    fx, fw, fh = 7.0, W - M - 7.0, 3.5
    card(shapes, (fx, TOP, fw, fh))
    columns, rows, pitch = 19, 9, 0.28
    gx, gy = fx + (fw - (columns - 1) * pitch) / 2, TOP + 0.42
    hot = {(4, 2), (5, 2), (5, 3), (14, 6), (15, 6)}
    quiet = [
        (gx + c * pitch, gy + r * pitch)
        for r in range(rows)
        for c in range(columns)
        if (c, r) not in hot
    ]
    dots(shapes, quiet, 0.045, DOT_QUIET, name="Candidate scenarios")
    dots(
        shapes,
        [(gx + c * pitch, gy + r * pitch) for c, r in sorted(hot)],
        0.09,
        AMBER,
        name="Failures",
    )
    add_text(
        shapes,
        (fx + 0.3, TOP + fh - 0.5, fw - 0.6, 0.3),
        "Each dot: a candidate scenario · amber: reveals a failure",
        size=12.5,
        color=MUTED,
        align=PP_ALIGN.CENTER,
    )
    callout(
        shapes,
        (M, 5.72, CW, 0.82),
        [
            ("AmbieGen’s answer: ", {"bold": True, "color": AMBER_DEEP}),
            (
                "let an evolutionary search explore the space, and score every candidate on a fast, "
                "simplified model of the system."
            ),
        ],
        size=16,
    )


def slide_05_idea(talk: Talk) -> None:
    robot, team = talk.ev["robot"], talk.ev["team"]
    evaluations = robot["evals"][-1]
    slide = talk.content(
        "PART 1 · THE IDEA",
        "Evolve scenarios against a cheap model",
        [
            (
                "[2:50] This is the whole method on one slide. Start from random but "
                "valid scenarios. Run each one on a simplified model of the system - a kinematic car "
                "following way-points, or an A* planner in a maze. Score it: how close to a failure, "
                "and how different from the best ones. Let NSGA-II select, recombine and mutate. Repeat."
            ),
            (
                "Vocabulary: model-in-the-loop testing means exercising a model of the system in a "
                "simulator. AmbieGen generates the scenarios for that stage - and inside its own search "
                "it goes one step cheaper: a simplified model stands in for the simulator, and only the "
                "final suite is run in the real one."
            ),
            (
                f"Our own timing shows why this matters: {evaluations} evaluations took "
                f"{robot['search_s']:.1f} s for the robot and {team['search_s']:.1f} s for the vehicle "
                "on a laptop (search time from the run logs, without image rendering)."
            ),
            (
                "If asked: in the paper the generated scenarios are then executed in Player/Stage and "
                "BeamNG.tech, and the failures counted there."
            ),
        ],
        source="Paper §2–§3 · timings: evidence/builtin/run_log.txt and evidence/team/run_log.txt.",
    )
    shapes = slide.shapes
    steps = (
        ("Sample", "random valid scenarios"),
        ("Simulate", "on a simplified model: kinematic car, A* planner"),
        ("Score", "fitness + novelty (difference from the rest)"),
        ("Evolve", "NSGA-II: select, cross over, mutate"),
        ("Deliver", "the best scenarios, for the full simulator"),
    )
    gap = 0.36
    bw, bh = (CW - 4 * gap) / 5, 1.72
    y = TOP + 0.15
    for i, (head, text) in enumerate(steps):
        x = M + i * (bw + gap)
        final = i == len(steps) - 1
        card(shapes, (x, y, bw, bh), AMBER if final else CARD)
        number_chip(
            shapes,
            x + 0.18,
            y + 0.18,
            str(i + 1),
            fill=INK if final else AMBER,
            color=PAPER if final else INK,
            size=0.36,
            pt=13,
        )
        add_text(shapes, (x + 0.66, y + 0.17, bw - 0.8, 0.38), head, size=18, bold=True)
        add_text(
            shapes,
            (x + 0.18, y + 0.72, bw - 0.36, 0.86),
            text,
            size=14,
            color=INK if final else MUTED,
        )
        if i:
            arrow(shapes, (x - gap + 0.06, y + bh / 2), (x - 0.06, y + bh / 2))
    left, right = M + (bw + gap) + bw / 2, M + 3 * (bw + gap) + bw / 2
    drop = y + bh + 0.3
    polyline(
        shapes,
        [(right, y + bh + 0.04), (right, drop), (left, drop), (left, y + bh + 0.06)],
        MUTED,
        1.75,
        tail="triangle",
        name="Loop",
    )
    add_text(
        shapes,
        (left, drop + 0.05, right - left, 0.28),
        [["repeat for ", ("n_gen", {"font": MONO}), " generations"]],
        size=13,
        color=MUTED,
        align=PP_ALIGN.CENTER,
    )
    add_text(  # plain-language key to the two names the pipeline uses without defining them
        shapes,
        (M, 4.46, CW, 0.44),
        [
            [
                ("NSGA-II", {"bold": True, "color": INK}),
                " (Non-dominated Sorting Genetic Algorithm II): evolve a population, keeping the "
                "candidates good on either objective.",
            ],
            [
                ("One candidate, three names: ", {"bold": True, "color": INK}),
                "test case = genome = scenario · the simplified model = the cheap model = the surrogate.",
            ],
        ],
        size=13,
        color=MUTED,
        spacing=1.0,
        after=2,
    )
    top = BOTTOM - 1.72
    facts = (
        (
            "Why a simplified model?",
            "Full simulators (BeamNG.tech, Player/Stage) are too slow for thousands of candidates. "
            f"Our runs: {evaluations} evaluations in {robot['search_s']:.1f} s (robot) and "
            f"{team['search_s']:.1f} s (vehicle) of search time.",
        ),
        (
            "What reaches the real simulator?",
            "Only the final test suite. The paper runs the generated scenarios there and counts "
            "the failures they reveal.",
        ),
    )
    for i, (head, text) in enumerate(facts):
        x = M + i * (COLUMN + GAP)
        card(shapes, (x, top, COLUMN, BOTTOM - top))
        add_text(shapes, (x + 0.3, top + 0.2, COLUMN - 0.6, 0.38), head, size=18, bold=True)
        add_text(
            shapes,
            (x + 0.3, top + 0.64, COLUMN - 0.6, 1.05),
            text,
            size=15,
            color=MUTED,
            spacing=1.03,
        )


def slide_06_framework(talk: Talk) -> None:
    slide = talk.content(
        "PART 1 · THE FRAMEWORK",
        "AmbieGen: a modular tool built on Pymoo",
        [
            (
                "[4:00] The tool is a thin, modular layer over Pymoo, the Python "
                "optimisation library. Pymoo supplies the algorithms; AmbieGen supplies everything that "
                "is specific to testing."
            ),
            (
                "To support a new system under test you implement four classes: a Problem (objectives "
                "and the failure constraint), a Sampling (the first population), Crossover and Mutation "
                "(the search operators) and a Solution (fitness, novelty, image). Two systems ship: the "
                "robot maze and the lane-keeping vehicle."
            ),
            (
                "Lineage on the right: the approach was published in 2022 with three case studies - "
                "a smart thermostat, the robot and the vehicle; the same year the tool won the "
                "cyber-physical track of the SBST tool competition; the 2023 tool paper is our main "
                "source. The open-source tool ships only the robot and the vehicle."
            ),
            (
                "If asked about the smart thermostat: it is in the 2022 approach paper [2], not in the "
                "tool repository - which is why our team case study builds on the vehicle."
            ),
        ],
        source="Tool README (“Adding a new problem”) · ambiegen/__init__.py:1-9 · references [1]–[3] on slide 19.",
    )
    shapes = slide.shapes
    sw = 6.55
    card(shapes, (M, TOP, sw, BOTTOM - TOP))
    ix, iw = M + 0.3, sw - 0.6
    y = TOP + 0.2
    head = add_text(
        shapes,
        (ix, y, iw, 0.28),
        "AMBIEGEN-TOOL · V0.1.0 · MIT LICENCE",
        size=11.5,
        bold=True,
        color=MUTED,
    )
    track(head, 60)
    y += 0.36
    for fill, name, role, color in (
        (PAPER, "optimize.py + config.py", "   CLI and parameters", INK),
        (SLATE, "Pymoo core", "   Genetic Algorithm (GA) · NSGA-II · random search", PAPER),
    ):
        rect(shapes, (ix, y, iw, 0.5), fill, radius=0.08)
        add_text(
            shapes,
            (ix + 0.2, y, iw - 0.4, 0.5),
            [[(name, {"bold": True, "font": MONO if fill == PAPER else None}), role]],
            size=14.5,
            color=color,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        y += 0.59
    add_text(
        shapes,
        (ix, y + 0.04, iw, 0.28),
        "Four classes to implement for a new system under test",
        size=13,
        color=MUTED,
    )
    y += 0.4
    half = (iw - 0.12) / 2
    for i, (name, role) in enumerate(
        (
            ("Problem", "objectives + constraint"),
            ("Sampling", "the first population"),
            ("Crossover + Mutation", "the search operators"),
            ("Solution", "fitness, novelty, image"),
        )
    ):
        bx, by = ix + (i % 2) * (half + 0.12), y + (i // 2) * 0.78
        rect(shapes, (bx, by, half, 0.7), PAPER, outline=AMBER, outline_pt=1.25, radius=0.08)
        add_text(shapes, (bx + 0.18, by + 0.08, half - 0.36, 0.3), name, size=14.5, bold=True)
        add_text(shapes, (bx + 0.18, by + 0.38, half - 0.36, 0.26), role, size=12.5, color=MUTED)
    y += 1.62
    add_text(shapes, (ix, y + 0.02, iw, 0.28), "Shipped systems under test", size=13, color=MUTED)
    y += 0.38
    for i, (name, role) in enumerate(
        (("robot", "   obstacle maze"), ("vehicle", "   lane keeping"))
    ):
        bx = ix + i * (half + 0.12)
        rect(shapes, (bx, y, half, 0.5), PAPER, radius=0.08)
        add_text(
            shapes,
            (bx + 0.18, y, half - 0.36, 0.5),
            [[(name, {"bold": True, "font": MONO}), role]],
            size=14,
            anchor=MSO_ANCHOR.MIDDLE,
        )

    lx = M + sw + 0.45
    lw = W - M - lx
    add_text(shapes, (lx, TOP + 0.02, lw, 0.38), "Where it comes from", size=18, bold=True)
    events = (
        (
            "2022",
            "Approach paper",
            "NSGA-II with a novelty objective; three case studies, a smart thermostat among them [2]",
        ),
        (
            "2022",
            "SBST tool competition",
            "wins the Search-Based Software Testing (SBST) cyber-physical track [3]",
        ),
        (
            "2023",
            "Tool paper",
            "the framework as open source: robot and vehicle, three algorithms [1]",
        ),
        ("2026", "Our session", f"cloned, executed and measured on 16{NBSP}October{NBSP}2026"),
    )
    y0, pitch = TOP + 0.72, 1.04
    line(shapes, (lx + 0.36, y0 + 0.17), (lx + 0.36, y0 + 3 * pitch + 0.17), HAIR, 2.0)
    for i, (year, name, text) in enumerate(events):
        ey = y0 + i * pitch
        tag = rect(shapes, (lx, ey, 0.72, 0.34), AMBER if i < 3 else INK, radius=0.08)
        shape_text(tag, year, size=13, color=INK if i < 3 else PAPER)
        add_text(shapes, (lx + 0.95, ey - 0.02, lw - 0.95, 0.34), name, size=15.5, bold=True)
        add_text(
            shapes, (lx + 0.95, ey + 0.32, lw - 0.95, 0.56), text, size=14, color=MUTED, spacing=1.0
        )


def slide_07_representation(talk: Talk) -> None:
    robot, team = talk.ev["robot"], talk.ev["team"]
    maze, road = robot["tcs"][0], team["tcs"][0]
    lengths = sorted(len(tc) for tc in team["tcs"])
    marked = 10  # element whose wall is highlighted
    check(
        [segment[0] for segment in road[:2]] == [1, 2] and road[3][0] == 0 and road[3][2] > 0,
        "slide 7 notes: team test case 0 no longer opens right-left with an unused angle on "
        "segment 4",
    )
    slide = talk.content(
        "PART 1 · TEST REPRESENTATION",
        "A test case is a list of map elements",
        [
            (
                "[5:00] The key design decision: a test case is just a list of small "
                "elements, each a triple of integers. Both drawings are real - they are test case 0 of "
                "our two runs, redrawn from the saved genomes."
            ),
            (
                f"Robot: an element is [type, size, x]. Type 0 is a horizontal wall, 1 a vertical one. "
                f"Element number n sits in map row n, so a genome has {len(maze)} elements - one wall per "
                f"row of the 40 by 40 map. The second dimension comes from the row: a wall is centred on "
                f"x and spans roughly size cells of that row (a vertical wall runs across rows at fixed "
                f"x). Element {marked} here is {genome(maze[marked - 1])}: "
                f"a {describe_wall(maze[marked - 1])} - the amber wall."
            ),
            (
                "Vehicle: an element is [type, length, angle]. Type 0 is a straight, 1 a right turn, "
                f"2 a left turn. Our test case 0 opens with a {road[0][2]} degree right and a "
                f"{road[1][2]} degree left turn. A straight ignores its angle field, which is why "
                f"segment 4 still carries a {road[3][2]}."
            ),
            (
                f"Vehicle genomes vary in length - {lengths[0]} to {lengths[-1]} segments in our suite - "
                "because a road ends when it reaches the map border."
            ),
        ],
        source="Tool README (“Representation of the test cases”) · robot_map.py:44-102 · genomes: "
        "evidence/builtin and evidence/team, test case 0.",
    )
    shapes = slide.shapes
    panel_h = 4.2
    left, right = M, M + COLUMN + GAP
    for x in (left, right):
        card(shapes, (x, TOP, COLUMN, panel_h))

    add_text(
        shapes,
        (left + 0.28, TOP + 0.2, COLUMN - 0.56, 0.38),
        "Robot — one wall per map row",
        size=18,
        bold=True,
    )
    add_text(
        shapes,
        (left + 0.28, TOP + 0.66, 2.15, 0.3),
        "[type, size, x]",
        size=15,
        bold=True,
        font=MONO,
    )
    add_text(
        shapes,
        (left + 0.28, TOP + 0.94, 2.3, 0.68),
        [
            "type 0 = horizontal wall",
            "type 1 = vertical wall",
            "in row n, centred on x, spanning ≈ size cells",
        ],
        size=11.5,
        color=MUTED,
        spacing=1.0,
    )
    size = 3.0
    mx, my = left + COLUMN - 0.28 - size, TOP + 0.72
    cell = draw_maze(
        slide,
        mx,
        my,
        size,
        maze,
        name="Maze of built-in test case 0",
        tile=PAPER,
        wall=SLATE,
        highlight=marked,
    )
    row_y = TOP + 1.64
    for number in range(marked - 2, marked + 3):
        hot = number == marked
        add_text(  # the chip's own height, centred like the chip text: one baseline per row
            shapes,
            (left + 0.28, row_y, 0.34, 0.36),
            str(number),
            size=12.5,
            color=MUTED,
            align=PP_ALIGN.RIGHT,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        width = chip(
            shapes,
            left + 0.72,
            row_y,
            genome(maze[number - 1]),
            fill=AMBER if hot else PAPER,
            color=INK,
            size=13,
            w=1.2,
        )
        if hot:
            length, pos = maze[number - 1][1:]
            wall_x, wall_y = cell(pos - (round(length / 2) - 1), number)
            line(
                shapes,
                (left + 0.72 + width + 0.05, row_y + 0.18),
                (wall_x - 0.1, wall_y),
                AMBER_DEEP,
                1.5,
                tail="triangle",
            )
        row_y += 0.42
    add_text(
        shapes,
        (left + 0.72, row_y + 0.03, 1.5, 0.28),
        f"… {len(maze)} elements",
        size=12.5,
        color=MUTED,
    )

    add_text(
        shapes,
        (right + 0.28, TOP + 0.2, COLUMN - 0.56, 0.38),
        "Vehicle — a chain of road segments",
        size=18,
        bold=True,
    )
    add_text(
        shapes,
        (right + 0.28, TOP + 0.66, 3.1, 0.3),
        "[type, length, angle]",
        size=15,
        bold=True,
        font=MONO,
    )
    add_text(
        shapes,
        (right + 0.28, TOP + 0.98, 3.0, 0.3),
        "0 = straight · 1 = right · 2 = left",
        size=12,
        color=MUTED,
    )
    rw, rh = 2.3, 3.36
    units = 104.0
    half_width = units * rw / rh / 2
    draw_road(
        slide,
        (right + COLUMN - 0.28 - rw, TOP + 0.66, rw, rh),
        (86 - half_width, 8.0, 86 + half_width, 8.0 + units),
        ROAD_TC0,
        [],
        name="Road of team test case 0",
        tile=PAPER,
        band=ROAD_BAND_LIGHT,
        centre=AMBER_DEEP,
        car_fill=INK,
        grid=HAIR,
    )
    row_y = TOP + 1.42
    for number, element in enumerate(road, start=1):  # 7 rows
        add_text(  # number and description share the chip's box and centring, as on the left
            shapes,
            (right + 0.28, row_y, 0.24, 0.33),
            str(number),
            size=12.5,
            color=MUTED,
            align=PP_ALIGN.RIGHT,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        chip(
            shapes,
            right + 0.62,
            row_y,
            genome(element),
            fill=PAPER,
            color=INK,
            size=13,
            w=1.02,
            h=0.33,
        )
        add_text(
            shapes,
            (right + 1.76, row_y, 1.4, 0.33),
            describe_segment(element),
            size=13,
            color=INK,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        row_y += 0.38
    add_text(
        shapes,
        (M, TOP + panel_h + 0.2, CW, 0.3),
        f"Vehicle genomes vary in length ({lengths[0]}–{lengths[-1]} segments in our suite); "
        f"a robot genome always has {len(maze)} elements.",
        size=14,
    )


def slide_08_algorithms(talk: Talk) -> None:
    longest = talk.ev["robot"]["fitness"][0]  # best robot path, the example in the text
    slide = talk.content(
        "PART 1 · THE SEARCH",
        "Three algorithms, one Pymoo core",
        [
            (
                "[6:10] The tool registers three Pymoo algorithms under three keys. "
                "Random search is the baseline. The genetic algorithm optimises one objective, the "
                "fault-revealing fitness. NSGA-II, the default, optimises two: fitness and novelty."
            ),
            (
                "One implementation detail matters when you read the logs: Pymoo minimises, so the "
                "tool stores both objectives negated - read it in two steps. A logged fitness of "
                f"minus {longest:.1f} is a path of length {longest:.1f}; and lower - more negative - "
                "means more fault-revealing (or more novel)."
            ),
            (
                "The command at the bottom is the real interface. Note the flag: the README example "
                "says --algo, but that flag does not exist - the parser defines --algorithm. We checked "
                "it with --help and in optimize.py, line 58."
            ),
            (
                "If asked what NSGA-II adds: non-dominated sorting plus crowding distance, so it "
                "keeps a whole front of trade-offs between the two objectives instead of one winner."
            ),
        ],
        source="ambiegen/__init__.py:1-9 (registry) · optimize.py:57-62 (flags) · optimize.py:86-120 (wiring).",
    )
    shapes = slide.shapes
    width = (CW - 2 * GAP) / 3
    height = 2.5
    for i, (key, name, objectives, count, role) in enumerate(
        (
            (
                "random",
                "Random search",
                "no objective guides it",
                0,
                "The baseline for every comparison.",
            ),
            (
                "ga",
                "Genetic algorithm",
                "1 objective: fitness",
                1,
                "Finds fault-revealing scenarios, with no pressure to differ.",
            ),
            (
                "nsga2",
                "NSGA-II — the default",
                "2 objectives: fitness + novelty",
                2,
                "A front of trade-offs, not one winner: suites both fault-revealing and diverse.",
            ),
        )
    ):
        x = M + i * (width + GAP)
        best = key == "nsga2"
        card(shapes, (x, TOP, width, height), AMBER_TINT if best else CARD)
        chip(
            shapes,
            x + 0.28,
            TOP + 0.26,
            key,
            fill=AMBER if best else PAPER,
            color=INK,
            size=15,
            w=1.25,
            h=0.42,
        )
        for k in range(2):
            rect(
                shapes,
                (x + width - 0.94 + k * 0.36, TOP + 0.33, 0.28, 0.28),
                (AMBER_DEEP if best else SLATE) if k < count else None,
                outline=AMBER_DEEP if best else SLATE,
                outline_pt=1.5,
                shape=MSO_SHAPE.OVAL,
            )
        add_text(shapes, (x + 0.28, TOP + 0.86, width - 0.56, 0.38), name, size=19, bold=True)
        add_text(
            shapes,
            (x + 0.28, TOP + 1.26, width - 0.56, 0.3),
            objectives,
            size=14,
            bold=True,
            color=AMBER_DEEP if best else SLATE,
        )
        add_text(
            shapes,
            (x + 0.28, TOP + 1.62, width - 0.56, 0.7),
            role,
            size=14,
            color=MUTED,
            spacing=1.05,
        )
    y = TOP + height + 0.3
    rect(shapes, (M, y, CW, 0.85), INK, radius=0.1, name="Command")
    add_text(
        shapes,
        (M + 0.3, y, CW - 0.6, 0.85),
        [
            [
                ("$ ", {"color": AMBER}),
                "python optimize.py --problem robot --algorithm nsga2 --runs 1 --seed 42",
            ]
        ],
        size=16,
        color=PAPER,
        font=MONO,
        anchor=MSO_ANCHOR.MIDDLE,
    )
    add_text(
        shapes,
        (M, y + 1.1, CW, 0.32),
        [
            [
                ("Checked with ", {"bold": True}),
                ("--help", {"bold": True, "font": MONO}),
                (": ", {"bold": True}),
                "the README shows ",
                ("--algo", {"font": MONO}),
                ", which does not exist; the flag is ",
                ("--algorithm", {"font": MONO}),
                " (optimize.py:58).",
            ]
        ],
        size=14.5,
    )
    add_text(
        shapes,
        (M, y + 1.5, CW, 0.56),
        [
            [
                ("Pymoo minimises, so fitness is stored negated: ", {"bold": False}),
                (
                    f"fitness −{longest:.1f} means a path of length {longest:.1f}",
                    {"font": MONO, "color": INK},
                ),
                ".",
            ],
            "Lower — more negative — means more fault-revealing (or more novel).",
        ],
        size=14.5,
        color=MUTED,
        spacing=1.0,
    )


def slide_09_fitness(talk: Talk) -> None:
    robot, team = talk.ev["robot"], talk.ev["team"]
    bar = team["config"]
    slide = talk.content(
        "PART 1 · OBJECTIVE 1",
        "Fitness: how badly the model misbehaves",
        [
            (
                "[7:00] Objective one asks: how close does this scenario bring the "
                "system to a failure - measured on the simplified model."
            ),
            (
                "Robot: the genome is turned into walls, then an A* planner finds the shortest route "
                "from the bottom-left to the top-right corner. Fitness is the length of that route, in "
                "cells of the 40 by 40 map - a longer forced detour is a harder maze. This is our test "
                f"case 0: {robot['fitness'][0]:.1f}. "
                "What goes wrong above 150: the direct corner-to-corner line is about 52 cells, so a "
                "150-cell route is nearly three times it - so much forced detouring that the tool "
                "counts the maze fault-revealing (robot_problem.py:43); in the full simulator that "
                "corresponds to the robot failing its mission (it gets stuck, paper §3)."
            ),
            (
                "Vehicle: the road is interpolated into way-points, a kinematic car model with a "
                "way-point-following controller drives it, and fitness is the largest distance between "
                "the car and the nearest way-point, in map units on the 200 by 200 map. Our test case "
                f"0: {team['fitness'][0]:.2f} - the red tick. The shipped failure bar is 5; our team "
                f"scenario raises it to {bar['failure_threshold']}."
            ),
            (
                "If asked about edge cases: an invalid road gets fitness 0; if the car's path crosses "
                "itself the per-step distance is capped at 3; the first 7 control steps are not counted."
            ),
        ],
        source="robot_solution.py:34-58 · robot_problem.py:43 · vehicle_evaluate.py:99-163 · vehicle_problem.py:64 · "
        "drawings: test case 0 of each run.",
    )
    shapes = slide.shapes
    panel_h = 4.02
    left, right = M, M + COLUMN + GAP
    for x in (left, right):
        card(shapes, (x, TOP, COLUMN, panel_h))
    callout(
        shapes,
        (M, TOP + panel_h + 0.14, CW, BOTTOM - TOP - panel_h - 0.14),
        [
            ("From fitness to verdict: ", {"bold": True, "color": AMBER_DEEP}),
            (
                "the constraint G = 150 − path in cells (robot) or G = 5 − deviation in map units "
                "(vehicle) must reach 0 or less. The log’s "
            ),
            CV_MIN,
            " is the smallest G in the population.",
        ],
        size=14.5,
    )

    size = 3.25
    rw, rh = 2.3, 3.36  # the road map beside the maze; both captions sit on one line under it
    caption_y = TOP + 0.26 + rh + 0.06
    draw_maze(
        slide,
        left + 0.28,
        TOP + 0.26,
        size,
        robot["tcs"][0],
        name="Maze and A* path of built-in test case 0",
        tile=PAPER,
        wall=SLATE,
        path=ROBOT_TC0_PATH,
        ends=INK,
    )
    add_text(
        shapes,
        (left + 0.28, caption_y, size, 0.28),
        "start: bottom-left · goal: top-right",
        size=12,
        color=MUTED,
    )
    tx = left + 0.28 + size + 0.3
    tw = left + COLUMN - 0.28 - tx
    add_text(shapes, (tx, TOP + 0.26, tw, 0.38), "Robot", size=19, bold=True)
    add_text(
        shapes,
        (tx, TOP + 0.7, tw, 0.95),
        "A* plans the shortest route around walls, in cells of the 40 × 40 map.",
        size=14,
        color=MUTED,
        spacing=1.05,
    )
    add_text(
        shapes,
        (tx, TOP + 1.62, tw, 0.6),
        [["fitness ="], ["path length"]],
        size=14,
        bold=True,
        font=MONO,
    )
    add_text(
        shapes,
        (tx, TOP + 2.34, tw, 0.36),
        f"{robot['fitness'][0]:.1f}",
        size=22,
        bold=True,
        color=AMBER_DEEP,
    )
    add_text(
        shapes,
        (tx, TOP + 2.74, tw, 0.9),
        f"this maze;{BREAK}fault\u2011revealing above 150 cells",  # U+2011: no break inside the word
        size=14,
        color=MUTED,
        spacing=1.05,
    )

    units = 104.0
    half_width = units * rw / rh / 2
    at = draw_road(
        slide,
        (right + 0.28, TOP + 0.26, rw, rh),
        (86 - half_width, 8.0, 86 + half_width, 8.0 + units),
        ROAD_TC0,
        CAR_TC0,
        name="Road and car path of team test case 0",
        tile=PAPER,
        band=ROAD_BAND_LIGHT,
        centre=AMBER_DEEP,
        car_fill=INK,
        grid=HAIR,
        worst=CAR_TC0_WORST,
    )
    wx, wy = at(CAR_TC0[CAR_TC0_WORST])
    add_text(
        shapes,
        (wx - 0.96, wy - 0.15, 0.72, 0.3),  # right edge clear of the road band
        f"{team['fitness'][0]:.2f}",
        size=14,
        bold=True,
        color=RED,
        align=PP_ALIGN.RIGHT,
    )
    add_text(
        shapes,
        (right + 0.28, caption_y, rw + 0.6, 0.28),
        "dots: car · dashes: centre-line",
        size=12,
        color=MUTED,
    )
    tx = right + 0.28 + rw + 0.3
    tw = right + COLUMN - 0.28 - tx
    add_text(shapes, (tx, TOP + 0.26, tw, 0.38), "Vehicle (LKAS)", size=19, bold=True)
    add_text(
        shapes,
        (tx, TOP + 0.7, tw, 0.95),
        "Lane Keeping Assist (LKAS): a kinematic car follows the way-points.",
        size=14,
        color=MUTED,
        spacing=1.05,
    )
    add_text(
        shapes,
        (tx, TOP + 1.62, tw, 0.6),
        [["fitness ="], ["max lane deviation"]],
        size=14,
        bold=True,
        font=MONO,
    )
    add_text(
        shapes,
        (tx, TOP + 2.34, tw, 0.36),
        f"{team['fitness'][0]:.2f}",
        size=22,
        bold=True,
        color=AMBER_DEEP,
    )
    add_text(
        shapes,
        (tx, TOP + 2.74, tw, 0.9),
        f"this road;{BREAK}fault\u2011revealing above {bar['failure_threshold_shipped_default']} units"
        f"{BREAK}(our scenario: {bar['failure_threshold']})",  # three lines, as in the robot column
        size=14,
        color=MUTED,
        spacing=1.05,
    )


def slide_10_novelty(talk: Talk) -> None:
    robot, team = talk.ev["robot"], talk.ev["team"]
    a, b = team["tcs"][0], team["tcs"][3]
    value, same = novelty(a, b)
    pairs = len(team["tcs"]) * (len(team["tcs"]) - 1) // 2
    slide = talk.content(
        "PART 1 · OBJECTIVE 2",
        "Novelty keeps the test suite diverse",
        [
            (
                "[8:10] If we only maximised fitness, the suite would be ten copies of "
                "the same nasty scenario. Objective two rewards being different."
            ),
            (
                "Novelty of two tests is a Jaccard-style distance on their genomes: one minus the "
                "share of matching elements. Two elements match when they sit at the same position, have "
                "the same type and a near-equal value - within 5 for the vehicle, within 2 for the robot."
            ),
            (
                f"Worked example with two real tests of our suite: {len(same)} of 7 positions match, so "
                f"novelty is 1 - {len(same)}/({len(a)}+{len(b)}-{len(same)}) = {value:.2f}. Averaging all "
                f"{pairs} pairs of the suite gives {team['novelty']:.3f} - exactly the 'average diversity' "
                "the tool logged. We recomputed it from the saved genomes."
            ),
            (
                "Inside the search, an individual's novelty is its mean distance to the first five "
                "solutions of the current population - the paper describes them as the five best - and "
                "near-duplicates with novelty below 0.2 are removed from the population."
            ),
        ],
        source="vehicle_solution.py:64-101 · vehicle_problem.py:49-61 · duplicate_rem.py:12-20 · values recomputed "
        "from evidence/*/…-tcs.json.",
    )
    shapes = slide.shapes
    lw = 4.75
    card(shapes, (M, TOP, lw, BOTTOM - TOP))
    add_text(
        shapes,
        (M + 0.3, TOP + 0.22, lw - 0.6, 0.38),
        "Distance between two tests",
        size=18,
        bold=True,
    )
    fy = TOP + 0.98
    add_text(
        shapes,
        (M + 0.3, fy, 2.2, 0.36),
        "novelty(a, b) = 1 −",
        size=14.5,
        bold=True,
        font=MONO,
        anchor=MSO_ANCHOR.MIDDLE,
    )
    fx, fw = M + 2.55, 1.7  # the fraction starts close to "1 −"
    add_text(  # numerator as close above the bar as the denominator sits below it
        shapes,
        (fx, fy - 0.12, fw, 0.3),
        "m",
        size=14.5,
        bold=True,
        font=MONO,
        align=PP_ALIGN.CENTER,
    )
    line(shapes, (fx, fy + 0.18), (fx + fw, fy + 0.18), INK, 1.5)
    add_text(
        shapes,
        (fx, fy + 0.26, fw, 0.3),
        "|a| + |b| − m",
        size=14.5,
        bold=True,
        font=MONO,
        align=PP_ALIGN.CENTER,
    )
    add_text(
        shapes,
        (M + 0.3, TOP + 1.95, lw - 0.6, 1.1),
        "m counts the matching elements: same position, same type and a near-equal value "
        f"(±{NBSP}5{NBSP}vehicle,{NBSP}±{NBSP}2{NBSP}robot).",  # the tolerances wrap as one unit
        size=14,
        color=MUTED,
        spacing=1.05,
    )
    add_text(
        shapes,
        (M + 0.3, TOP + 3.2, lw - 0.6, 1.4),
        [
            [
                ("In the search: ", {"bold": True, "color": INK}),
                "an individual’s novelty is its mean distance to the five best solutions.",
            ],
            [
                ("Near-duplicates ", {"bold": True, "color": INK}),
                "(novelty < 0.2) are removed.",
            ],
            [
                ("No single winner: ", {"bold": True, "color": INK}),
                "two objectives give a front of trade-offs - critical, diverse, or both.",
            ],
        ],
        size=13.5,
        color=MUTED,
        spacing=1.05,
        after=4,
    )

    rx = M + lw + GAP
    rw = W - M - rx
    add_text(
        shapes,
        (rx, TOP + 0.04, rw, 0.38),
        "Worked example — two tests of our suite",
        size=18,
        bold=True,
    )
    cx0, gap = rx + 0.62, 0.07
    chip_w = (W - M - cx0 - (len(a) - 1) * gap) / len(a)  # the last chip ends on the content edge
    pitch = chip_w + gap
    for row, (label, genome_) in enumerate((("tc0", a), ("tc3", b))):
        y = TOP + 0.72 + row * 0.52
        add_text(shapes, (rx, y + 0.04, 0.55, 0.3), label, size=14, bold=True, font=MONO)
        for i, element in enumerate(genome_):
            chip(
                shapes,
                cx0 + i * pitch,
                y,
                genome(element),
                fill=AMBER_TINT if i in same else CARD,
                color=INK,
                size=12.5,
                w=chip_w,
                h=0.38,
            )
    y = TOP + 1.84
    for i in range(len(a)):
        add_text(
            shapes,
            (cx0 + i * pitch, y, chip_w, 0.3),
            "match" if i in same else "differ",
            size=12.5,
            bold=i in same,
            color=AMBER_DEEP if i in same else MUTED,
            align=PP_ALIGN.CENTER,
        )
    callout(
        shapes,
        (rx, TOP + 2.4, rw, 0.72),
        [
            (f"{len(same)} of {len(a)} positions match:  ", {"bold": True, "color": AMBER_DEEP}),
            (
                f"1 − {len(same)} / ({len(a)} + {len(b)} − {len(same)}) = {value:.2f}",
                {"bold": True, "font": MONO},
            ),
        ],
        size=16,
    )
    add_text(
        shapes,
        (rx, TOP + 3.22, rw, 0.28),
        f"Averaged over all {pairs} pairs, this is the tool’s “average diversity”:",
        size=13,
        color=MUTED,
    )
    width = (rw - 0.25) / 2
    stat(
        shapes,
        (rx, TOP + 3.62, width, BOTTOM - TOP - 3.62),
        f"{team['novelty']:.3f}",
        "suite novelty · Mountain Pass",
        accent=True,
    )
    stat(
        shapes,
        (rx + width + 0.25, TOP + 3.62, width, BOTTOM - TOP - 3.62),
        f"{robot['novelty']:.3f}",
        "suite novelty · robot mazes",
    )


def slide_11_operators(talk: Talk) -> None:
    team = talk.ev["team"]
    ours = team["config"]["ga"]
    slide = talk.content(
        "PART 1 · OPERATORS AND OUTPUTS",
        "Operators, defaults and run outputs",
        [
            (
                "[9:10] Last slide of part 1 - the mechanics. Crossover is one-point: "
                "cut both parents at the same position and swap the tails; it is applied with "
                "probability 0.9 and works across genomes of different length."
            ),
            (
                "Mutation is applied with probability 0.4 and does one of two things, repeated a few "
                "times: exchange two elements, or change one element - flip its type and re-draw its "
                "value. The vehicle operator repeats 1 to 3 times, the robot operator 2 to 5."
            ),
            (
                "Sampling builds random but valid scenarios - for a road: random straight, left and "
                "right actions until the map border is reached, then a validity check."
            ),
            (
                "Shipped defaults are 100 individuals for 100 generations; the paper's example "
                "configuration is 150 by 200 with a suite of 30. Our live demos use "
                f"{ours['pop_size']} by {ours['n_gen']} and a suite of {ours['test_suite_size']}, "
                "so they finish in seconds."
            ),
            (
                "Every run writes three JSON files and one image per test case - exactly the files "
                "you will see in our evidence folder. That is the hand-over to part 2."
            ),
        ],
        source="vehicle_crossover.py:25-54 · vehicle_mutation.py:17-72 · robot_mutation.py:26 · config.py:2 · "
        "evidence/team/team_scenario_config.json.",
    )
    shapes = slide.shapes
    lw = 7.6
    card(shapes, (M, TOP, lw, BOTTOM - TOP))
    ix = M + 0.3
    cell_w, cell_h, step = 0.34, 0.3, 0.4
    diagram_x = ix + 2.5

    def cells(x, y, fills, ring=()):
        for i, fill in enumerate(fills):
            rect(
                shapes,
                (x + i * step, y, cell_w, cell_h),
                fill,
                outline=INK if i in ring else None,
                outline_pt=2,
                radius=0.06,
            )

    y = TOP + 0.28
    add_text(shapes, (ix, y, 2.3, 0.36), "Crossover", size=18, bold=True)
    add_text(
        shapes,
        (ix, y + 0.4, 2.3, 0.9),
        "one cut point, tails swapped · p = 0.9",
        size=14,
        color=MUTED,
        spacing=1.05,
    )
    parent_a, parent_b = [SLATE] * 5, [AMBER] * 5
    cells(diagram_x, y + 0.04, parent_a)
    cells(diagram_x, y + 0.44, parent_b)
    cut = diagram_x + 2 * step - (step - cell_w) / 2
    line(shapes, (cut, y - 0.04), (cut, y + 0.82), INK, 1.5, dash=MSO_LINE_DASH_STYLE.DASH)
    arrow(shapes, (diagram_x + 5 * step + 0.04, y + 0.39), (diagram_x + 5 * step + 0.4, y + 0.39))
    child_x = diagram_x + 5 * step + 0.5
    cells(child_x, y + 0.04, [SLATE] * 2 + [AMBER] * 3)
    cells(child_x, y + 0.44, [AMBER] * 2 + [SLATE] * 3)

    y = TOP + 1.82
    line(shapes, (ix, y - 0.24), (M + lw - 0.3, y - 0.24), HAIR, 1.0)
    add_text(shapes, (ix, y, 2.3, 0.36), "Mutation", size=18, bold=True)
    add_text(
        shapes,
        (ix, y + 0.4, 2.3, 0.9),
        "exchange two elements, or change one · p = 0.4",
        size=14,
        color=MUTED,
        spacing=1.05,
    )
    quiet = (_T.ACCENT_2, 0.55)
    cells(diagram_x, y + 0.04, [quiet, SLATE, quiet, AMBER, quiet], ring=(1, 3))
    add_text(
        shapes, (diagram_x + 5 * step + 0.1, y + 0.03, 1.5, 0.3), "exchange", size=13, color=MUTED
    )
    cells(diagram_x, y + 0.5, [quiet, quiet, AMBER, quiet, quiet], ring=(2,))
    add_text(
        shapes, (diagram_x + 5 * step + 0.1, y + 0.49, 1.5, 0.3), "change one", size=13, color=MUTED
    )

    y = TOP + 3.36
    line(shapes, (ix, y - 0.24), (M + lw - 0.3, y - 0.24), HAIR, 1.0)
    add_text(shapes, (ix, y, 2.5, 0.36), "Sampling", size=18, bold=True)
    add_text(
        shapes,
        (ix, y + 0.4, lw - 0.6, 0.9),
        "random valid scenarios for the first population; near-duplicates are removed in every generation",
        size=14,
        color=MUTED,
        spacing=1.05,
    )

    rx = M + lw + GAP
    rw = W - M - rx
    defaults = {
        "pop_size": 100,
        "n_gen": 100,
        "cross_rate": 0.9,
        "mut_rate": 0.4,
        "test_suite_size": 10,
    }  # config.py:2
    rows = [["parameter", "shipped", "demo"]] + [
        [key, str(value), str(ours[key])] for key, value in defaults.items()
    ]
    table(
        slide,
        (rx, TOP, rw, 2.5),
        rows,
        [2.0, (rw - 2.0) / 2, (rw - 2.0) / 2],
        size=14,
        mono=(0,),
        strong={(1, 2), (2, 2), (5, 2)},
    )
    add_text(shapes, (rx, TOP + 2.72, rw, 0.34), "Every run writes", size=16, bold=True)
    add_text(
        shapes,
        (rx, TOP + 3.12, rw, 1.7),
        [
            "stats JSON — suite fitness, novelty",
            "convergence JSON — best per generation",
            "test-case JSON — the genomes",
            "one PNG image per test case",
        ],
        size=14,
        bullet=AMBER,
        after=5,
    )


# ---------------------------------------------------------------------------
# slides - part 2 and close
# ---------------------------------------------------------------------------
ROBOT_BAR = 150  # robot failure constraint: path length above 150 (robot_problem.py:43)
PAPER_RESULTS = {  # average failures revealed, paper section 3 (30 runs, 2-hour budget)
    "robot": (["AmbieGen", "Random search"], [9, 2]),
    "vehicle": (["AmbieGen", "Frenetic", "Random search"], [14, 14, 9]),
}


def slide_12_part_two(talk: Talk) -> None:
    team = talk.ev["team"]
    slide = talk.section(
        "02",
        f"PART 2 · MINUTES 10–20 · {TEAM[1]}",
        "AmbieGen at work",
        f"The paper’s results, two case studies run live,{BREAK}and what we learned",
        [
            (
                f"[10:00] Part 2 is the practical half, presented by {TEAM[1].title()}: "
                "first what the authors measured, then two runs on this laptop - the built-in robot "
                "study and our own team scenario, “Mountain Pass”. The road on the right is test "
                "case 1 of that scenario."
            ),
            (
                f"Lane deviation {team['fitness'][1]:.2f} from "
                "evidence/team/16-10-2026_team_stats_nsga2. Before starting: the terminal is open "
                "in the course folder and the Python environment was checked (pymoo must print "
                "0.6.0)."
            ),
        ],
    )
    box = (7.93, 1.2, 4.8, 4.8)
    draw_road(
        slide,
        box,
        # the road band spans x 20.5-107.0 and y 3.0-103.8: centred across, and from y = 0 up
        # (a window below 0 would put the map border's grid line on the panel edge)
        (9.75, 0.0, 117.75, 108.0),
        ROAD_TC1,
        CAR_TC1,
        name="Road of team test case 1",
        tile=CARD_DARK,
        band=ROAD_BAND_DARK,
        centre=AMBER,
        car_fill=PAPER,
        grid=GRID_DARK,
    )
    add_text(
        slide.shapes,
        (6.9, 6.12, 5.83, 0.28),
        f"Test case 1 of our “Mountain Pass” run · lane deviation {team['fitness'][1]:.2f}",
        size=12,
        color=MIST,
        align=PP_ALIGN.RIGHT,
    )


def slide_13_paper_results(talk: Talk) -> None:
    slide = talk.content(
        "PART 2 · PAPER RESULTS",
        "Search finds more failures than random",
        [
            (
                "[10:15] What did the authors measure? Two systems. A Pioneer 3-AT "
                "robot with a laser range finder in the Player/Stage simulator, where a failure means "
                "the robot gets stuck and never reaches its goal. And a lane-keeping assist system in "
                "BeamNG.tech, where a failure means more than 85% of the car leaves its lane."
            ),
            (
                "Robot: with a two-hour generation budget, repeated 30 times, AmbieGen's scenarios "
                "revealed 9 failures on average, random search 2."
            ),
            (
                "Vehicle, run through the SBST 2022 competition pipeline: AmbieGen and Frenetic - "
                "another search-based road generator - both about 14 failures, random search 9."
            ),
            (
                "So AmbieGen matches Frenetic on the number of failures; it also won the 2022 "
                "competition, whose score rewards how diverse the failing roads are."
            ),
            (
                "If asked: the paper states the budget (two hours) and the 30 repetitions; it does not "
                "list the population size used in these two experiments - its example configuration is "
                "150 individuals for 200 generations."
            ),
        ],
        source="Humeniuk, Khomh, Antoniol, SCP 230 (2023), §3 “Illustrative examples” and §1 — average "
        "failures per run, 30 runs, 2-hour budget.",
    )
    shapes = slide.shapes
    height = 3.72
    scale = 16  # one value scale for both panels: equal values get equal column heights
    for i, (key, lead, tail, system, failure, fills) in enumerate(
        (
            (
                "robot",
                "9",
                "2",
                f"Robot — Pioneer 3-AT{BREAK}in Player/Stage",
                "the robot gets stuck before reaching its goal",
                (AMBER, MIST),
            ),
            (
                "vehicle",
                "14",
                "9",
                f"Lane-keeping vehicle —{BREAK}BeamNG.tech",
                "more than 85% of the car leaves its lane",
                (AMBER, SLATE, MIST),
            ),
        )
    ):
        x = M + i * (COLUMN + GAP)
        categories, values = PAPER_RESULTS[key]
        rect(shapes, (x, TOP, COLUMN, height), PAPER, outline=HAIR, outline_pt=1.25, radius=0.12)
        add_text(
            shapes,
            (x + 0.3, TOP + 0.14, 2.3, 0.7),
            [
                [
                    (lead, {"color": AMBER_DEEP}),
                    (" vs ", {"size": 18, "bold": False, "color": MUTED}),
                    tail,
                ]
            ],
            size=38,
            bold=True,
        )
        add_text(  # two heading lines + one caption line; ends just above the chart at TOP + 0.95
            shapes,
            (x + 2.55, TOP + 0.2, COLUMN - 2.8, 0.73),
            [
                [system],
                [("average failures revealed", {"color": MUTED, "bold": False, "size": 13})],
            ],
            size=15,
            bold=True,
        )
        bar_chart(
            slide,
            (x + 0.15, TOP + 0.95, COLUMN - 0.3, height - 1.42),
            categories,
            values,
            fills,
            scale,
            f"Column chart, average failures revealed: {', '.join(f'{c} {v}' for c, v in zip(categories, values, strict=False))}.",
        )
        add_text(
            shapes,
            (x + 0.3, TOP + height - 0.42, COLUMN - 0.6, 0.3),
            [[("A failure: ", {"bold": True, "color": INK}), failure]],
            size=13,
            color=MUTED,
        )
    callout(
        shapes,
        (M, TOP + height + 0.25, CW, BOTTOM - TOP - height - 0.25),
        [
            ("AmbieGen ties Frenetic ", {"bold": True}),
            "— another search-based testing tool, like AmbieGen a road generator — on failures found, "
            "and won the SBST 2022 tool competition, where the diversity of the failing roads counts too.",
        ],
        size=16,
    )


def demo_slide(
    talk: Talk, *, kicker, title, notes, source, run, tiles, chart, images, caveat
) -> None:
    """Shared layout of the two live-demo slides: stat tiles, convergence chart, two images."""
    slide = talk.content(kicker, title, notes, source=source)
    shapes = slide.shapes
    width = (CW - 3 * 0.25) / 4
    for i, (value, label, accent) in enumerate(tiles):
        stat(shapes, (M + i * (width + 0.25), TOP, width, 1.08), value, label, accent=accent)
    top = TOP + 1.3
    chart_w, image = 5.05, 3.26
    add_text(shapes, (M, top, chart_w, 0.3), chart["heading"], size=14, bold=True)
    convergence_chart(
        slide,
        (M - 0.05, top + 0.3, chart_w + 0.05, image - 0.32),
        run["best_rounded"],
        chart["bar"],
        **chart["axis"],
    )
    add_text(  # one honest line on variance; the terminal read of cv_min lives in the notes
        shapes,
        (M, top + image + 0.05, chart_w, 0.28),
        caveat,
        size=12.5,
        color=AMBER_DEEP,
        bold=True,
    )
    x = M + chart_w + 0.28
    for path, crop, zoom, caption, alt in images:
        evidence_image(slide, (x, top, image, image), path, crop, alt, zoom=zoom)
        add_text(shapes, (x, top + image + 0.05, image, 0.28), caption, size=12.5, color=MUTED)
        x += image + 0.28


def slide_14_demo_a(talk: Talk) -> None:
    robot, budget = talk.ev["robot"], talk.ev["team"]["config"]["ga"]
    fitness, cv = robot["fitness"], robot["cv_min"]
    robot["best_rounded"] = [round(value, 1) for value in robot["best"]]
    check(
        robot["evals"][-1] == budget["pop_size"] * budget["n_gen"],
        "slide 14: the robot run does not match the recorded demo budget",
    )
    demo_slide(
        talk,
        kicker="PART 2 · DEMO A · BUILT-IN CASE STUDY",
        title=f"Demo A — robot mazes in {robot['wall_s']:.0f} seconds",
        notes=[
            (
                "[10:45, launch at 11:00] Demo A is the tool's own robot problem, "
                f"unmodified, with a bounded budget: NSGA-II, population {budget['pop_size']}, "
                f"{budget['n_gen']} generations, seed {robot['seed']}. One run only - the paper's "
                "reference numbers are 30-run averages, and re-running with other seeds is on the "
                "'if we had more time' list of slide 18."
            ),
            (
                "LAUNCH NOW: .venv\\Scripts\\python.exe runners\\run_builtin_robot.py - it takes about "
                f"{robot['wall_s']:.0f} seconds."
            ),
            (
                "While it runs, read the Pymoo table with the audience: the cv_min column is the "
                f"constraint violation, 150 minus the best path length. It falls from {cv[0]:.2f} to "
                f"{cv[-1]:.2f} - the chart on this slide is the same story, best path per generation."
            ),
            (
                f"Expected last lines: 'The highest fitness found: {fitness[0]:.6f}', "
                f"'Average diversity: {robot['novelty']:.6f}', total wall time about {robot['wall_s']:.1f} s."
            ),
            (
                "Then open evidence\\builtin\\16-10-2026_tc_images_nsga2\\run0\\0.png. Each image is one "
                "generated maze: the walls plus the A* path the robot is forced to take; the title is the "
                f"path length. Our five tests: {', '.join(f'{v:.1f}' for v in fitness)} - none above 150 in "
                "this small budget, but climbing."
            ),
            (
                "Fallback: if the run hangs for more than two minutes, stop it and use the two images "
                "and the chart on this slide - they come from exactly that log."
            ),
        ],
        source="evidence/builtin/run_log.txt · 16-10-2026_stats_nsga2/ · images: crops of "
        "16-10-2026_tc_images_nsga2/run0/0.png and 4.png.",
        run=robot,
        tiles=(
            (f"{robot['wall_s']:.1f} s", f"wall clock · seed {robot['seed']}", False),
            (
                str(robot["evals"][-1]),
                f"evaluations ({budget['pop_size']} × {budget['n_gen']})",
                False,
            ),
            (f"{fitness[0]:.1f}", f"best A* path · bar {ROBOT_BAR} cells", True),
            (f"{robot['novelty']:.3f}", f"suite novelty ({len(fitness)} tests)", False),
        ),
        chart={
            "heading": "Best path length per generation",
            "bar": ROBOT_BAR,
            "axis": {
                "low": 80,
                "high": 160,
                "step": 40,  # no gridline through the end label (a 140 line would underline it)
                "number_format": "0.0",
                "axis_format": "0",
                "best_name": "best A* path length",
                "bar_name": f"failure bar ({ROBOT_BAR})",
                "alt": "Line chart: best A* path length per generation, rising from "
                f"{robot['best'][0]:.1f} to {fitness[0]:.1f}, below the failure bar of {ROBOT_BAR}.",
            },
        },
        images=[
            (
                robot["images"] / f"{index}.png",
                robot_crop(),
                1,
                f"tc{index} · path length {fitness[index]:.1f} cells",
                f"Generated maze, test case {index}: black walls and the red A* path of length {fitness[index]:.1f}.",
            )
            for index in (0, 4)
        ],
        caveat=f"Single run, seed {robot['seed']} — the paper averages 30 runs.",
    )


def slide_15_mountain_pass(talk: Talk) -> None:
    config = talk.ev["team"]["config"]
    ours, shipped = config["vehicle_env"], config["vehicle_env_shipped_defaults"]
    bar, shipped_bar = config["failure_threshold"], config["failure_threshold_shipped_default"]
    slide = talk.content(
        "PART 2 · TEAM CASE STUDY",
        "Our scenario: “Mountain Pass”",
        [
            (
                "[13:30] The course asks for a case study of our own. Ours is a new "
                "scenario for the shipped lane-keeping vehicle: a mountain road."
            ),
            (
                f"Three changes. Straights are capped at {ours['max_len']} instead of "
                f"{shipped['max_len']}, so the lane-keeper never gets a long stable stretch. Every turn "
                f"rotates at least {ours['min_angle']} degrees instead of {shipped['min_angle']}, which "
                "gives sustained, hairpin-like curvature. And we raise the failure bar from "
                f"{shipped_bar} to {bar}, so a failure is harder to reveal."
            ),
            (
                "How: no file of the tool is modified. The road parameters are the tool's own "
                "vehicle_env dictionary, patched at runtime; the stricter bar is one subclass, "
                "MountainVehicleProblem2Obj, registered under the key the optimiser looks up."
            ),
            (
                "Scope, stated plainly: this is a new scenario for an existing system under test, not "
                "a new system. Adding a new system needs the four classes from part 1 - we mapped that "
                "route in research.md, section 6, and list it under 'if we had more time' on slide 18."
            ),
            "The research question is at the bottom - demo B answers it.",
        ],
        source="runners/run_team_vehicle.py · evidence/team/team_scenario_config.json · config.py:5-11 · "
        "vehicle_problem.py:64.",
    )
    shapes = slide.shapes
    lw, lh = 7.05, 3.28
    card(shapes, (M, TOP, lw, lh))
    track_x, track_w = M + 2.95, 2.75
    rows = (
        (
            "max_len",
            "longest straight",
            30,
            (shipped["min_len"], shipped["max_len"]),
            (ours["min_len"], ours["max_len"]),
            "{}–{}",
        ),
        (
            "min_angle",
            "turn angle, degrees",
            80,
            (shipped["min_angle"], shipped["max_angle"]),
            (ours["min_angle"], ours["max_angle"]),
            "{}°–{}°",
        ),
        # the key of team_scenario_config.json, in mono like the two vehicle_env keys above
        (
            "failure_threshold",
            "failing deviation (units)",
            8,
            (shipped_bar, 8),
            (bar, 8),
            "above {}",
        ),
    )
    for i, (name, meaning, top, default, new, pattern) in enumerate(rows):
        y = TOP + 0.3 + i * 1.0
        add_text(shapes, (M + 0.3, y - 0.02, 2.5, 0.32), name, size=15, bold=True, font=MONO)
        add_text(shapes, (M + 0.3, y + 0.32, 2.5, 0.3), meaning, size=12.5, color=MUTED)
        for k, (span, fill) in enumerate(((default, MIST), (new, AMBER))):
            by = y + 0.02 + k * 0.34
            rect(shapes, (track_x, by + 0.1, track_w, 0.03), HAIR)
            rect(
                shapes,
                (track_x + track_w * span[0] / top, by, track_w * (span[1] - span[0]) / top, 0.23),
                fill,
                radius=0.05,
            )
            add_text(
                shapes,
                (track_x + track_w + 0.2, by - 0.03, 1.1, 0.3),
                pattern.format(*span[: pattern.count("{}")]),
                size=13.5,
                bold=k == 1,
                color=INK if k == 1 else MUTED,
            )
    legend_y = TOP + lh - 0.02
    rx = M + lw + GAP
    rw = W - M - rx
    card(shapes, (rx, TOP, rw, lh))
    add_text(
        shapes, (rx + 0.28, TOP + 0.2, rw - 0.56, 0.34), "Why these changes", size=16, bold=True
    )
    add_text(
        shapes,
        (rx + 0.28, TOP + 0.6, rw - 0.56, 1.25),
        [
            "short straights: the lane-keeper never settles",
            "every turn is sharp: hairpin-like curvature",
            "higher bar: a failure is harder to reveal",
        ],
        size=14,
        bullet=AMBER,
        after=4,
    )
    add_text(
        shapes,
        (rx + 0.28, TOP + 1.92, rw - 0.56, 0.34),
        "How — no tool file modified",
        size=16,
        bold=True,
    )
    add_text(
        shapes,
        (rx + 0.28, TOP + 2.32, rw - 0.56, 0.9),
        [
            [("vehicle_env", {"font": MONO}), " patched at runtime"],
            [("MountainVehicleProblem2Obj", {"font": MONO, "size": 13}), " subclass"],
        ],
        size=14,
        bullet=AMBER,
        after=4,
    )
    add_text(
        shapes,
        (M, legend_y + 0.1, CW, 0.28),
        [
            [
                ("grey", {"bold": True}),
                " = shipped default  ·  ",
                ("amber", {"bold": True, "color": AMBER_DEEP}),
                " = Mountain Pass  ·  unchanged: ",
                ("map_size", {"font": MONO}),
                f" {ours['map_size']}, ",
                ("min_len", {"font": MONO}),
                f" {ours['min_len']}, ",
                ("max_angle", {"font": MONO}),
                f" {ours['max_angle']}°",
            ]
        ],
        size=12.5,
        color=MUTED,
    )
    add_text(
        shapes,
        (M, legend_y + 0.42, CW, 0.3),
        [
            [
                ("Scope, stated plainly: ", {"bold": True}),
                "a new scenario for the shipped LKAS system — not a new system under test.",
            ]
        ],
        size=14,
    )
    callout(
        shapes,
        (M, 5.9, CW, BOTTOM - 5.9),
        [
            ("Research question: ", {"bold": True, "color": AMBER_DEEP}),
            "can the search still push the simplified LKAS out of its lane"
            f"{BREAK}on tight geometry and a higher failure bar?",
        ],
        size=16,
    )


def slide_16_demo_b(talk: Talk) -> None:
    team = talk.ev["team"]
    fitness, cv, bar = team["fitness"], team["cv_min"], team["config"]["failure_threshold"]
    team["best_rounded"] = [round(value, 2) for value in team["best"]]
    # 108-unit squares; tc1's starts at y 0.5 so the road's lower end keeps a margin while the
    # axis line of the image (pixel row 712) stays outside the crop
    windows = ((32.0, 6.0, 140.0, 114.0), (8.0, 0.5, 116.0, 108.5))
    demo_slide(
        talk,
        kicker="PART 2 · DEMO B · TEAM CASE STUDY",
        title=f"Mountain Pass: {fitness[0]:.2f} against a bar of {bar}",
        notes=[
            (
                f"[15:00] LAUNCH NOW: .venv\\Scripts\\python.exe runners\\run_team_vehicle.py "
                f"- same search, our scenario; it finishes in about {team['wall_s']:.0f} seconds. "
                f"As with demo A: one run at seed {team['seed']} - the paper's reference numbers are "
                "30-run averages."
            ),
            (
                f"Expected last lines: 'The highest fitness found: {fitness[0]:.6f}', "
                f"'Average diversity: {team['novelty']:.6f}', '[team] images saved in "
                "16-10-2026_team_tc_images_nsga2'."
            ),
            (
                f"Reading the table: cv_min falls from {cv[0]:.3f} to {cv[-1]:.3f}. That is the "
                f"distance to our failure bar: {bar} minus the best lane deviation. The best deviation "
                f"rose from {team['best'][0]:.2f} to {fitness[0]:.2f} and never regressed, but it did not "
                f"cross {bar} within 300 evaluations - the expected effect of a stricter bar and a tiny budget."
            ),
            (
                "Open evidence\\team\\16-10-2026_team_tc_images_nsga2\\run0\\0.png: the grey band is the "
                "road, the yellow dots its centre-line way-points, the blue dots the car drifting through "
                "the bends."
            ),
            (
                "Honest answer to the research question: in this budget the search gets to "
                f"{fitness[0] / bar:.0%} of the bar and is still improving; with the shipped bar of 5 it "
                "would also still be short. A longer run is on the 'if we had more time' list."
            ),
        ],
        source="evidence/team/run_log.txt · 16-10-2026_team_stats_nsga2/ · images: zoomed crops of "
        "16-10-2026_team_tc_images_nsga2/run0/0.png and 1.png.",
        run=team,
        tiles=(
            (f"{team['wall_s']:.1f} s", f"wall clock · {team['evals'][-1]} evaluations", False),
            (f"{fitness[0]:.3f}", f"best lane deviation · bar {bar} units", True),
            (f"{cv[0]:.2f} → {cv[-1]:.2f}", [[CV_MIN, f" over {len(cv)} generations"]], False),
            (f"{team['novelty']:.3f}", f"suite novelty ({len(fitness)} tests)", False),
        ),
        chart={
            "heading": "Best lane deviation per generation",
            "bar": bar,
            "axis": {
                "low": 3,
                "high": 6.5,
                "step": 0.5,
                "number_format": "0.00",
                "axis_format": "0.0",
                "best_name": "best lane deviation",
                "bar_name": f"failure bar ({bar})",
                "alt": "Line chart: best lane deviation per generation, rising from "
                f"{team['best'][0]:.2f} to {fitness[0]:.2f}, below the failure bar of {bar}.",
                "end_label_fill": True,  # every 0.5 step has a 5.0 line through the 4.65 label
            },
        },
        images=[
            (
                team["images"] / f"{index}.png",
                road_crop(windows[index]),
                3,
                [  # colour key in the image's own colours (matplotlib "b" and "y" in the tool);
                    # short enough for one line in qa_deck's width estimate too
                    [
                        f"tc{index} · {fitness[index]:.2f} units · ",
                        ("●", {"rgb": "0000FF"}),
                        " car ",
                        ("●", {"rgb": "BFBF00"}),
                        " road",
                    ]
                ],
                f"Generated road, test case {index}: grey road band, yellow way-points, blue car "
                f"positions; largest lane deviation {fitness[index]:.2f}.",
            )
            for index in (0, 1)
        ],
        caveat=f"Single run, seed {team['seed']} — the paper averages 30 runs.",
    )


def slide_17_discussion(talk: Talk) -> None:
    robot, team = talk.ev["robot"], talk.ev["team"]
    slide = talk.content(
        "PART 2 · DISCUSSION",
        "What we learned: strengths and limits",
        [
            "[16:00] What we take from using the tool, not just reading about it.",
            (
                "Strengths: the modularity is real - our scenario needed a runtime patch and one "
                f"subclass. The fitness is cheap - {robot['evals'][-1]} evaluations in seconds. "
                "Diversity is an objective of the search, not an afterthought. And runs are "
                "reproducible: seeds, per-run statistics, convergence logs."
            ),
            (
                "Limits: the fitness is a surrogate - a 2D kinematic model, no pedestrians, traffic or "
                "other cars; the authors list those as future work. Closing the loop from slide 5: our "
                "own two runs stop at the simplified model - the open-source tool ships no working "
                "full-simulator pipeline (its BeamNG code is commented out) and we set none up, so we "
                "have no full-simulator validation of our scenarios; the paper's failure counts come "
                "from the full simulators. That is a gap relative to the paper's pipeline. The problem "
                "zoo is small. The dependencies are fragile: a newer pymoo (0.6.2 in our test) crashes "
                "the tool, and three imported packages are missing from requirements.txt. And the "
                "README lags the code."
            ),
            (
                "All four limits were reproduced on this machine on 16 October 2026; the exact errors "
                "are in demo-run.md."
            ),
        ],
        source="research.md §5 and §7 · demo-run.md §0 and §3 · paper §6 (future plans).",
    )
    shapes = slide.shapes
    height = BOTTOM - TOP
    groups = (
        (
            "Strengths",
            AMBER,
            (
                ("Modularity is real", "our scenario needed one runtime patch, one subclass"),
                (
                    "Cheap fitness",
                    # search time from the run logs (no image rendering), not the wall clock of
                    # slides 14 and 16
                    f"{robot['evals'][-1]} evaluations in {team['search_s']:.0f}–{robot['search_s']:.0f} s "
                    "of search on a laptop",
                ),
                ("Diversity is an objective", "novelty sits inside NSGA-II, not after it"),
                (
                    "Reproducible runs",
                    ["seeds, per-run stats, convergence logs, ", ("compare.py", {"font": MONO})],
                ),
            ),
        ),
        (
            "Limits",
            SLATE,
            (
                (
                    "A surrogate, not reality",
                    "our runs stop at the simplified model; the BeamNG pipeline ships commented out",
                ),
                ("Small problem zoo", "two systems under test, three algorithms"),
                (
                    "Fragile dependencies",
                    [
                        f"pymoo must stay at 0.6.0;{BREAK}three imports are not in ",
                        ("requirements.txt", {"font": MONO}),
                    ],
                ),
                (
                    "The README lags the code",
                    [
                        "it shows ",
                        ("--algo", {"font": MONO}),
                        "; the flag is ",
                        ("--algorithm", {"font": MONO}),
                    ],
                ),
            ),
        ),
    )
    for i, (heading, mark, items) in enumerate(groups):
        x = M + i * (COLUMN + GAP)
        card(shapes, (x, TOP, COLUMN, height))
        add_text(shapes, (x + 0.3, TOP + 0.2, COLUMN - 0.6, 0.4), heading, size=20, bold=True)
        y = TOP + 0.86
        for lead, text in items:
            badge = rect(shapes, (x + 0.3, y + 0.02, 0.28, 0.28), mark, radius=0.06)
            if i == 0:
                polyline(
                    shapes,
                    [(x + 0.365, y + 0.165), (x + 0.42, y + 0.22), (x + 0.515, y + 0.105)],
                    INK,
                    2.0,
                    cap="rnd",
                )
            else:
                shape_text(badge, "!", size=13, color=PAPER)
            add_text(shapes, (x + 0.78, y - 0.02, COLUMN - 1.08, 0.34), lead, size=16, bold=True)
            add_text(
                shapes,
                (x + 0.78, y + 0.33, COLUMN - 1.08, 0.56),
                text if isinstance(text, str) else [text],  # one paragraph of runs
                size=14,
                color=MUTED,
                spacing=1.0,
            )
            y += 0.98


def slide_18_takeaways(talk: Talk) -> None:
    robot = talk.ev["robot"]
    slide = talk.content(
        "PART 2 · CONCLUSIONS",
        "Four takeaways",
        [
            "[16:45] Four sentences to remember.",
            (
                "One: guided search finds failures that random search misses - 9 against 2, 14 "
                "against 9. Two: the recipe is a cheap model plus a novelty objective. Three: the tool is "
                "extensible in practice - we built a new scenario without touching its files. Four: read "
                "the code, not just the README - and remember that the fitness is a model."
            ),
            (
                "If we had more time we would run the full default budget - about 45 to 50 minutes, "
                f"estimated from our measured {robot['wall_s']:.1f} seconds, not measured - build a "
                "genuinely new system "
                "under test with the four-class recipe, and compare NSGA-II against random search with "
                "the tool's compare.py."
            ),
        ],
        source="Paper §3 · our runs in evidence/ · research.md §6 · demo-run.md §3 (the 45–50 min figure is an estimate).",
    )
    shapes = slide.shapes
    items = (
        (
            "Search beats random",
            "9 against 2 robot failures, 14 against 9 on the vehicle — 30 runs, 2-hour budget.",
        ),
        (
            "Cheap model + novelty objective",
            "Fast evaluations make the loop affordable; the second objective keeps the suite diverse.",
        ),
        (
            "Extensible in practice",
            "“Mountain Pass” was built without modifying a single file of the tool.",
        ),
        (
            "Read the code, not just the README",
            "Pin pymoo to 0.6.0, add the missing packages — and remember the fitness is a model.",
        ),
    )
    height = 1.62
    for i, (lead, text) in enumerate(items):
        x, y = M + (i % 2) * (COLUMN + GAP), TOP + (i // 2) * (height + 0.25)
        card(shapes, (x, y, COLUMN, height))
        number_chip(shapes, x + 0.3, y + 0.3, str(i + 1), size=0.56, pt=20)
        add_text(shapes, (x + 1.1, y + 0.22, COLUMN - 1.4, 0.38), lead, size=18, bold=True)
        add_text(
            shapes,
            (x + 1.1, y + 0.66, COLUMN - 1.4, 0.82),
            text,
            size=14.5,
            color=MUTED,
            spacing=1.05,
        )
    y = TOP + 2 * height + 0.5
    callout(
        shapes,
        (M, y, CW, BOTTOM - y),
        [
            ("If we had more time:  ", {"bold": True, "color": AMBER_DEEP}),
            "the full 100 × 100 run (about 45–50 min, estimated) · a brand-new system under test"
            f"{BREAK}NSGA-II against random with ",  # the third item starts its own line
            ("compare.py", {"font": MONO}),
        ],
        size=15,
    )


REFERENCES = (  # a no-break space keeps each "·" with the identifier before it
    (
        "[1]",
        "Humeniuk D., Khomh F., Antoniol G. AmbieGen: A search-based framework for autonomous systems testing. "
        f"Science of Computer Programming 230 (2023) 102990. doi:10.1016/j.scico.2023.102990{NBSP}· arXiv:2301.01234",
    ),
    (
        "[2]",
        "Humeniuk D., Khomh F., Antoniol G. A search-based framework for automatic generation of testing environments "
        "for cyber-physical systems. Information and Software Technology 149 (2022) 106936. "
        f"doi:10.1016/j.infsof.2022.106936{NBSP}· arXiv:2203.12138",
    ),
    (
        "[3]",
        "Humeniuk D., Antoniol G., Khomh F. AmbieGen tool at the SBST 2022 tool competition, pp. 43–46; Gambi A., "
        "Jahangirova G., Riccio V., Zampetti F. SBST tool competition 2022, pp. 25–32. Both in Proc. 15th Workshop on "
        f"Search-Based Software Testing (SBST 2022), ACM. doi:10.1145/3526072.3527531{NBSP}· doi:10.1145/3526072.3527538",
    ),
    (
        "[4]",
        f"AmbieGen-tool, v0.1.0, MIT licence. github.com/swat-lab-optimization/AmbieGen-tool (commit{NBSP}30b452f) — "
        "cloned and executed 16 Oct 2026; every code claim cites file:line.",
    ),
    (
        "[5]",
        "Blank J., Deb K. pymoo: Multi-objective optimization in Python. IEEE Access 8 (2020) 89497–89509; Deb K., "
        "Pratap A., Agarwal S., Meyarivan T. A fast and elitist multiobjective genetic algorithm: NSGA-II. IEEE "
        "Trans. Evolutionary Computation 6(2) (2002) 182–197.",
    ),
)


def slide_19_references(talk: Talk) -> None:
    seeds = {talk.ev[name]["seed"] for name in ("robot", "team")}
    check(len(seeds) == 1, "slide 19: the two logged runs no longer share one seed")
    seed = seeds.pop()
    slide = talk.content(
        "BOTH PARTS · BIBLIOGRAPHY",
        "References and AI usage",
        [
            (
                "[17:30] Sources. [1] is the tool paper and our main source; [2] is the "
                "earlier approach paper with the three case studies; [3] the competition entry and the "
                "competition report; [4] the repository we cloned and ran; [5] the two building blocks, "
                "Pymoo and NSGA-II."
            ),
            (
                "AI usage, as the course requires: the work was done with AI coding agents under our "
                "direction, and every use is logged in AI_USAGE.md with tool, purpose, prompt, result, "
                "our edits and how it was validated. What is not AI-generated: the results - they are "
                f"NSGA-II runs of the unmodified tool with seed {seed} - and the design of the scenario."
            ),
            "Be ready to open AI_USAGE.md and evidence/ if asked for a receipt.",
        ],
        source="Our artifacts: research.md · runners/ · evidence/builtin and evidence/team · demo-run.md · "
        "demo-script.md · AI_USAGE.md.",
    )
    shapes = slide.shapes
    lw = 8.15
    y = TOP
    per_line = int(
        (lw - 0.55) / (12.5 * 0.5 / 72)
    )  # characters per line, as qa_deck estimates them
    for tag, text in REFERENCES:
        height = math.ceil(len(text) / per_line) * 12.5 * 1.26 / 72 + 0.08
        add_text(shapes, (M, y, 0.5, 0.3), tag, size=13, bold=True, color=AMBER_DEEP, font=MONO)
        add_text(shapes, (M + 0.55, y, lw - 0.55, height), text, size=12.5, spacing=1.03)
        y += height + 0.2
    rx = M + lw + GAP
    rw = W - M - rx
    card(shapes, (rx, TOP, rw, BOTTOM - TOP))
    add_text(shapes, (rx + 0.28, TOP + 0.2, rw - 0.56, 0.38), "AI usage", size=18, bold=True)
    add_text(
        shapes,
        (rx + 0.28, TOP + 0.68, rw - 0.56, 4.0),
        [
            [
                ("ZCode agent (GLM model) ", {"bold": True, "color": INK}),
                f"— source research, runner scripts, first presentation; October{NBSP}2026.",
            ],
            [
                ("Claude (Anthropic) ", {"bold": True, "color": INK}),
                "— presentation redesign and re-check of every figure against the evidence; "
                f"December{NBSP}2026.",
            ],
            [
                ("Not AI-generated: ", {"bold": True, "color": INK}),
                f"the results (NSGA-II runs of the unmodified tool, seed {seed}) and the scenario design.",
            ],
            [
                ("Logged in AI_USAGE.md ", {"bold": True, "color": AMBER_DEEP}),
                f"— tool, purpose, prompt, result, edits,{NBSP}validation.",
            ],
        ],
        size=13.5,
        color=MUTED,
        spacing=1.05,
        after=9,
    )


def slide_20_close(talk: Talk) -> None:
    robot, team = talk.ev["robot"], talk.ev["team"]
    check(
        robot["evals"][-1] == team["evals"][-1],
        "slide 20 notes: the two runs no longer share one evaluation budget",
    )
    slide = talk.content(
        "PART 2 · APPENDIX",
        "Reproduce our runs — the exact commands",
        [
            (
                "[18:00] Appendix after the close: everything you saw can be reproduced with two "
                "commands from the course folder, after the one-time setup in demo-run.md: clone the "
                "tool next to the runners and install pymoo 0.6.0 with the other packages."
            ),
            "Thank you - questions? Buffer until minute 20.",
            (
                "Contribution: Andrei Mihai Visalon 50 per cent (part 1 - the problem, the framework, "
                "the method) · Antonio Lipan 50 per cent (part 2 - the case studies, the results, the "
                "live demo); declared total 100 per cent, decided 16 December 2026."
            ),
            (
                "Likely questions. Why not the full simulator? It is not shipped - the BeamNG pipeline "
                "is commented out in the open-source tool. Why did no test cross the bar? Budget: "
                f"{robot['evals'][-1]} evaluations instead of the default 10,000. Is the team study "
                "a new system? No - a new "
                "scenario; the scope is stated on slide 15."
            ),
        ],
        source="Commands and timings: demo-run.md and demo-script.md · logs: evidence/builtin/run_log.txt, "
        "evidence/team/run_log.txt.",
        dark=True,
    )
    shapes = slide.shapes
    height = 1.3
    for i, (letter, name, run, command, folder) in enumerate(
        (
            ("A", "Built-in robot study", robot, "runners\\run_builtin_robot.py", "builtin"),
            ("B", "“Mountain Pass” scenario", team, "runners\\run_team_vehicle.py", "team"),
        )
    ):
        y = TOP + i * (height + 0.22)
        card(shapes, (M, y, CW, height), CARD_DARK)
        number_chip(shapes, M + 0.3, y + 0.3, letter, size=0.56, pt=20)
        add_text(shapes, (M + 1.1, y + 0.22, 3.9, 0.38), name, size=18, bold=True, color=PAPER)
        add_text(
            shapes,
            (M + 1.1, y + 0.66, 3.9, 0.3),
            [
                [
                    f"about {run['wall_s']:.0f} s · ",
                    CV_MIN,
                    f" {run['cv_min'][0]:.2f} → {run['cv_min'][-1]:.2f}",
                ]
            ],
            size=13.5,
            bold=True,
            color=AMBER,
        )
        cx = M + 5.2
        rect(shapes, (cx, y + 0.2, CW - 5.5, 0.56), ASPHALT, radius=0.08, name="Command")
        add_text(
            shapes,
            (cx + 0.22, y + 0.2, CW - 5.94, 0.56),
            [[("> ", {"color": AMBER}), f".venv\\Scripts\\python.exe {command}"]],
            size=14,
            color=PAPER,
            font=MONO,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        add_text(
            shapes,
            (cx + 0.02, y + 0.86, CW - 5.54, 0.3),
            f"then open the images in evidence\\{folder}\\…\\run0",
            size=13,
            color=MIST,
        )
    y = TOP + 2 * height + 0.62
    add_text(shapes, (M, y, CW, 0.9), "Thank you — questions?", size=44, bold=True, color=PAPER)
    add_text(
        shapes,
        (M, y + 0.98, CW, 0.32),
        "Run both from the course folder after the one-time setup in demo-run.md §0 (clone AmbieGen-tool, install pymoo 0.6.0).",
        size=14,
        color=MIST,
    )


SLIDES = (
    slide_01_cover,
    slide_02_agenda,
    slide_03_part_one,
    slide_04_problem,
    slide_05_idea,
    slide_06_framework,
    slide_07_representation,
    slide_08_algorithms,
    slide_09_fitness,
    slide_10_novelty,
    slide_11_operators,
    slide_12_part_two,
    slide_13_paper_results,
    slide_14_demo_a,
    slide_15_mountain_pass,
    slide_16_demo_b,
    slide_17_discussion,
    slide_18_takeaways,
    slide_19_references,
    slide_20_close,
)


def build(path: Path = OUT) -> Path:
    """Build the presentation; it replaces ``path`` only after the repository's own QA gate passes."""
    evidence = load_evidence()
    verify_geometry(evidence)
    talk = Talk(evidence)
    for make in SLIDES:
        make(talk)
    draft = path.with_name(f"{path.stem}.unaudited{path.suffix}")
    try:
        talk.save(draft)
        slides, issues = qa_deck.audit_presentation(draft)
        check(slides == len(SLIDES), f"expected {len(SLIDES)} slides, the file has {slides}")
        check(not issues, "qa_deck found issues:\n  " + "\n  ".join(issues))
        draft.replace(path)
    finally:
        draft.unlink(missing_ok=True)
    return path


if __name__ == "__main__":
    print(f"built {build().name}: {len(SLIDES)} slides, qa_deck clean")

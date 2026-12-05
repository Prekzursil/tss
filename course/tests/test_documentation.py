"""Tests for the team documentation — it must agree with the evidence and with the folder.

``TSS_Course_Documentation.md`` is the text; the ``.docx`` and ``.pdf`` are copies of it.
The figures it quotes are formatted here from ``evidence/`` and looked up in the text, the
files it lists must exist, and the Word copy has to contain the same words.
"""

from __future__ import annotations

import html
import re
import sys
import zipfile
from pathlib import Path

COURSE_ROOT = Path(__file__).resolve().parent.parent
if str(COURSE_ROOT) not in sys.path:
    sys.path.insert(0, str(COURSE_ROOT))

import build_presentation  # noqa: E402

NAME = "TSS_Course_Documentation"
TEXT = (COURSE_ROOT / f"{NAME}.md").read_text(encoding="utf-8")


def test_run_figures_match_the_evidence():
    evidence = build_presentation.load_evidence()
    robot, team = evidence["robot"], evidence["team"]
    config = team["config"]
    budget, road = config["ga"], config["vehicle_env"]
    shipped, bar = config["vehicle_env_shipped_defaults"], config["failure_threshold"]
    figures = [
        (
            f"{budget['pop_size']} tests per generation, {budget['n_gen']} generations, "
            f"{robot['evals'][-1]} evaluations, seed {robot['seed']}"
        ),
        f"| Duration | {robot['wall_s']:.1f} s | {team['wall_s']:.1f} s |",
        f"Route length {robot['fitness'][0]:.1f}; the bar is {build_presentation.ROBOT_BAR}",
        f"Lane deviation {team['fitness'][0]:.3f}; our bar is {bar}",
        f"Falls from {robot['cv_min'][0]:.2f} to {robot['cv_min'][-1]:.2f}",
        f"Falls from {team['cv_min'][0]:.2f} to {team['cv_min'][-1]:.2f}",
        f"| {robot['novelty']:.3f} | {team['novelty']:.3f} |",
        f"at most {road['max_len']} units long instead of {shipped['max_len']}",
        f"at least {road['min_angle']} degrees instead of {shipped['min_angle']}",
        f"a deviation of {bar} instead of {config['failure_threshold_shipped_default']}",
        f"falling from {robot['cv_min'][0]:.2f} to {robot['cv_min'][-1]:.2f}",
        f"point at {team['fitness'][0]:.2f} against the bar of {bar}",
        f"has {len(build_presentation.SLIDES)} slides",
    ]
    missing = [figure for figure in figures if figure not in TEXT]
    assert missing == [], "these figures, formatted from evidence/, are not in the documentation"


def test_every_listed_file_exists():
    section = TEXT.split("## 8. Where things are", 1)[1].split("\n## ", 1)[0]
    listed = [
        name
        for row in section.splitlines()
        if row.startswith("| `")
        for name in re.findall(r"`([^`]+)`", row.split("|")[1])
    ]
    assert len(listed) >= 10
    missing = [name for name in listed if not (COURSE_ROOT / name).exists()]
    assert missing == [], "the file map lists files that are not in course/"


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text)


def _word_text(document_xml: str) -> str:
    """The text of a Word document, one line per paragraph.

    Word splits a paragraph into runs wherever it likes, even inside a word, so the runs of a
    paragraph are joined without a separator; tabs and line breaks count as spaces.
    """
    paragraphs = []
    for chunk in document_xml.split("</w:p>"):
        pieces = re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>|<w:(?:tab|br|cr)\b[^>]*/>", chunk)
        paragraphs.append("".join(piece or " " for piece in pieces))
    return html.unescape("\n".join(paragraphs))


def _first_difference(left: list[str], right: list[str]) -> int:
    """Index of the first word that differs (the shorter length when one list starts the other)."""
    common = min(len(left), len(right))
    return next((index for index in range(common) if left[index] != right[index]), common)


def test_word_copy_has_the_same_words():
    with zipfile.ZipFile(COURSE_ROOT / f"{NAME}.docx") as package:
        word = _words(_word_text(package.read("word/document.xml").decode("utf-8")))
    lines = [
        line for line in TEXT.splitlines() if not line.startswith("The same text is available")
    ]
    plain = re.sub(r"^\d+\. ", "", "\n".join(lines), flags=re.MULTILINE)  # Word numbers the steps
    text = _words(plain.replace("\\*", "*"))
    at = _first_difference(word, text)
    assert word == text, (
        f"{NAME}.docx and {NAME}.md differ; change both (see CONTRIBUTING.md). "
        f"Word: {' '.join(word[max(at - 4, 0) : at + 6])!r} / "
        f"Markdown: {' '.join(text[max(at - 4, 0) : at + 6])!r}"
    )
    assert (COURSE_ROOT / f"{NAME}.pdf").read_bytes().startswith(b"%PDF-")


def test_a_difference_between_the_copies_is_located():
    assert _first_difference(["a", "b", "c"], ["a", "x", "c"]) == 1
    assert _first_difference(["a", "b"], ["a", "b", "c"]) == 2
    assert (
        _word_text(
            '<w:p><w:r><w:t>Moun</w:t></w:r><w:r><w:t xml:space="preserve">tain </w:t>'
            "</w:r><w:r><w:tab/><w:t>Pass &amp; co</w:t></w:r></w:p><w:p><w:r><w:t>x</w:t>"
            "</w:r></w:p>"
        )
        == "Mountain  Pass & co\nx\n"
    )

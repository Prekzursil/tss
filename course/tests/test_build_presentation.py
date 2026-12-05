"""Tests for the presentation generator — it must rebuild from the evidence on any machine.

``build_presentation.py`` sits outside the measured coverage scope (it is a one-shot artifact
generator), so it is exercised end to end instead: a fresh build has to audit clean with
the repository's own QA gate, carry a title and speaker notes on every slide, come out
byte-identical when built twice, take the figures of our runs from the evidence, and
match the committed ``TSS_Course_Presentation.pptx`` part for part.
"""

from __future__ import annotations

import re
import shutil
import sys
import zipfile
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT

COURSE_ROOT = Path(__file__).resolve().parent.parent
if str(COURSE_ROOT) not in sys.path:
    sys.path.insert(0, str(COURSE_ROOT))

import build_presentation  # noqa: E402
import qa_presentation  # noqa: E402


@pytest.fixture(scope="module")
def fresh_build(tmp_path_factory) -> Path:
    return build_presentation.build(tmp_path_factory.mktemp("build") / "presentation.pptx")


def test_fresh_build_audits_clean(fresh_build):
    slides, issues = qa_presentation.audit_presentation(fresh_build)
    assert slides == len(build_presentation.SLIDES) == 20
    assert issues == []


def test_every_slide_has_a_title_and_speaker_notes(fresh_build):
    prs = Presentation(str(fresh_build))
    for number, slide in enumerate(prs.slides, start=1):
        title = slide.shapes.title
        assert title is not None and title.text_frame.text.strip(), f"slide {number}: no title"
        assert slide.has_notes_slide, f"slide {number}: no notes"
        notes = slide.notes_slide.notes_text_frame
        assert notes is not None and notes.text.strip(), f"slide {number}: empty notes"


def test_build_is_reproducible(fresh_build, tmp_path):
    again = build_presentation.build(tmp_path / "again.pptx")
    assert again.read_bytes() == fresh_build.read_bytes()


def test_cover_names_the_team_and_no_slide_assigns_a_presenter(fresh_build):
    # Team decision: the presentation names its two members once, on the cover, and labels the
    # parts by number and minutes only - no "Presenter 1 / Presenter 2" on slides or notes.
    prs = Presentation(str(fresh_build))
    cover = prs.slides[0].element.xml
    for member in build_presentation.TEAM:
        assert member in cover, f"cover does not name {member}"
    for number, slide in enumerate(prs.slides, start=1):
        text = (slide.element.xml + slide.notes_slide.element.xml).lower()
        assert "presenter" not in text, f"slide {number}: presenter label"


def test_run_figures_in_titles_follow_the_evidence(tmp_path, monkeypatch):
    # Titles and notes quote the logged runs. Feed the build a copy of the evidence whose
    # robot run took longer: the slide title must change without touching the generator.
    evidence = tmp_path / "evidence"
    shutil.copytree(build_presentation.EVIDENCE, evidence)
    log = evidence / "builtin" / "run_log.txt"
    slower, hits = re.subn(
        r"total wall time: [\d.]+s", "total wall time: 91.2s", log.read_text(encoding="utf-8")
    )
    assert hits == 1
    log.write_text(slower, encoding="utf-8")
    monkeypatch.setattr(build_presentation, "EVIDENCE", evidence)
    prs = Presentation(str(build_presentation.build(tmp_path / "presentation.pptx")))
    title = prs.slides[13].shapes.title
    assert title is not None
    assert title.text_frame.text == "Demo A — robot mazes in 91 seconds"


def test_notes_master_is_listed_in_the_presentation_part(fresh_build):
    # python-pptx creates the notes master but does not name it in presentation.xml;
    # the generator adds the list itself so that strict readers open the file.
    prs = Presentation(str(fresh_build))
    listed = prs.element.xpath("p:notesMasterIdLst/p:notesMasterId/@r:id")
    assert len(listed) == 1
    assert prs.part.rels[listed[0]].reltype == RT.NOTES_MASTER


def _parts(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as package:
        return {name: package.read(name) for name in package.namelist()}


def test_committed_presentation_is_what_the_generator_builds(fresh_build):
    # The committed file must be the generator's output for the committed evidence. Every XML part
    # (slide text and geometry, notes, chart data, theme, properties) has to match a fresh
    # build; binary parts - the PNG crops and the charts' embedded workbooks - are only
    # matched by name, because their compressed bytes depend on the zlib build in use.
    committed, fresh = _parts(build_presentation.OUT), _parts(fresh_build)
    assert sorted(committed) == sorted(fresh)
    stale = [
        name
        for name in sorted(committed)
        if name.endswith((".xml", ".rels")) and committed[name] != fresh[name]
    ]
    assert stale == [], "the presentation is stale: run `python course/build_presentation.py`"


def test_a_failed_audit_leaves_the_existing_file_untouched(tmp_path, monkeypatch):
    target = tmp_path / "presentation.pptx"
    target.write_bytes(b"the previous build")
    monkeypatch.setattr(
        qa_presentation,
        "audit_presentation",
        lambda path: (len(build_presentation.SLIDES), ["slide 1: text overflows"]),
    )
    with pytest.raises(ValueError, match="qa_presentation found issues"):
        build_presentation.build(target)
    assert target.read_bytes() == b"the previous build"
    assert list(tmp_path.iterdir()) == [target]

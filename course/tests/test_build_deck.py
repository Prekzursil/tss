"""Tests for the deck generator — the deck must rebuild from the evidence on any machine.

``build_deck.py`` sits outside the measured coverage scope (it is a one-shot artifact
generator), so it is exercised end to end instead: a fresh build has to audit clean with
the repository's own QA gate, carry a title and speaker notes on every slide, and come
out byte-identical when built twice.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from pptx import Presentation

COURSE_ROOT = Path(__file__).resolve().parent.parent
if str(COURSE_ROOT) not in sys.path:
    sys.path.insert(0, str(COURSE_ROOT))

import build_deck  # noqa: E402
import qa_deck  # noqa: E402


@pytest.fixture(scope="module")
def fresh_deck(tmp_path_factory) -> Path:
    return build_deck.build(tmp_path_factory.mktemp("deck") / "deck.pptx")


def test_fresh_build_audits_clean(fresh_deck):
    slides, issues = qa_deck.audit_deck(fresh_deck)
    assert slides == len(build_deck.SLIDES) == 20
    assert issues == []


def test_every_slide_has_a_title_and_speaker_notes(fresh_deck):
    prs = Presentation(str(fresh_deck))
    for number, slide in enumerate(prs.slides, start=1):
        title = slide.shapes.title
        assert title is not None and title.text_frame.text.strip(), f"slide {number}: no title"
        assert slide.has_notes_slide, f"slide {number}: no notes"
        notes = slide.notes_slide.notes_text_frame
        assert notes is not None and notes.text.strip(), f"slide {number}: empty notes"


def test_build_is_reproducible(fresh_deck, tmp_path):
    again = build_deck.build(tmp_path / "again.pptx")
    assert again.read_bytes() == fresh_deck.read_bytes()


def test_cover_names_the_team_and_no_slide_assigns_a_presenter(fresh_deck):
    # Team decision: the deck names its two members once, on the cover, and labels the
    # parts by number and minutes only - no "Presenter 1 / Presenter 2" on slides or notes.
    prs = Presentation(str(fresh_deck))
    cover = prs.slides[0].element.xml
    for member in build_deck.TEAM:
        assert member in cover, f"cover does not name {member}"
    for number, slide in enumerate(prs.slides, start=1):
        text = (slide.element.xml + slide.notes_slide.element.xml).lower()
        assert "presenter" not in text, f"slide {number}: presenter label"

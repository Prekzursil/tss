"""Mutation-hardening suite for ``pricing.py``.

Derived from the surviving-mutant analysis of the combined EP + BVA + CEG +
MC/DC + property run (mutmut 3.8.0, 176 mutants; lab/docs/mutation-analysis.md
measured the suites separately — this file closes the gaps their union left).
Each test names the survivor class it kills; every expected value is stated as
an independent SPEC-derived oracle, never read back from the implementation.

Two fault classes survived all 251 example/property tests:

M1 — rounding-mode propagation. The composition must forward the caller's
     rounding mode to EVERY quantization site it performs. Mutants that
     substitute the half_up default (``rounding=None`` / dropped keyword) are
     invisible to every suite that only checks half_up outputs, because the
     unknown-mode fallback of ``quantize_money`` is HALF_UP. Killed by pinning
     exact outputs for non-default modes at the two forwarded sites whose
     result can actually round: the subtotal quantize and the VAT product.

M2 — canonical zero. Every zero-valued money field must be canonical
     non-negative zero: sign bit clear, ``str() == "0.00"``, never the
     negative zero ``Decimal("-0.00")`` that a mutated guard (``<= 0`` →
     ``< 0``) lets slip into the quantize path. A money reader that renders
     "-0.00" on an invoice is a real fault, so the sign of zero is part of
     the contract. Killed by feeding ``Decimal("-0.00")`` into each guarded
     input and asserting the canonical zero comes out.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from pricing import compute_totals

NEG_ZERO = Decimal("-0.00")
CANONICAL_ZERO = Decimal("0.00")


def _totals(**overrides: Any):
    """compute_totals with neutral defaults (everything off/zero, half_up).

    Same harness as the EP suite: each test overrides exactly the inputs whose
    behavior it pins, so every test is independent and scenario-neutral.
    """
    args: dict[str, Any] = dict(
        subtotal=Decimal("0"),
        discount=Decimal("0"),
        shipping=Decimal("0"),
        fee_enabled=False,
        fee_type="flat",
        fee_value=Decimal("0"),
        vat_enabled=False,
        vat_rate_percent=Decimal("0"),
        vat_apply_to_shipping=False,
        vat_apply_to_fee=False,
        rounding="half_up",
        vat_override=None,
    )
    args.update(overrides)
    return compute_totals(**args)


# ── M1: rounding-mode propagation ───────────────────────────────────────────


def test_m1_subtotal_quantized_in_callers_rounding_mode():
    """Invariant M1a — the subtotal is quantized in the CALLER's rounding mode.

    SPEC R3 (rounding modes apply to every money conversion): with
    rounding="down" a subtotal of 2.345 must report 2.34. A mutant that
    forwards the half_up default instead (``rounding=None`` or a dropped
    keyword at the subtotal quantize site) reports 2.35 and fails.
    """
    bd = _totals(subtotal=Decimal("2.345"), rounding="down")
    assert bd.subtotal == Decimal("2.34")


def test_m1_vat_computed_in_callers_rounding_mode():
    """Invariant M1b — the VAT product is quantized in the CALLER's rounding mode.

    2.00 at 17.25% is the exact tie 0.345: half_even must report 0.34 (ties to
    the even cent), while any mutant that forwards the half_up default into
    the compute_vat call (``rounding=None`` / dropped keyword) reports 0.35
    and fails.
    """
    bd = _totals(
        subtotal=Decimal("2.00"),
        vat_enabled=True,
        vat_rate_percent=Decimal("17.25"),
        rounding="half_even",
    )
    assert bd.vat == Decimal("0.34")


# ── M2: canonical zero ──────────────────────────────────────────────────────


def _assert_canonical_zero(value: Decimal, field: str) -> None:
    """Zero money fields are canonical non-negative zero, never ``-0.00``."""
    assert value == CANONICAL_ZERO, f"{field}: {value!r} != 0.00"
    assert value.as_tuple().sign == 0, f"{field}: negative zero leaked: {value!r}"
    assert str(value) == "0.00", f"{field}: renders as {str(value)!r}, not '0.00'"


def test_m2_negative_zero_flat_fee_is_canonical_zero():
    """Invariant M2a — a flat fee of -0.00 charges canonical 0.00.

    Kills the ``fee_value <= 0`` → ``< 0`` guard mutant: -0.00 is not < 0, so
    the mutant quantizes it straight through and reports fee "-0.00".
    """
    bd = _totals(subtotal=Decimal("1.00"), fee_enabled=True, fee_value=NEG_ZERO)
    _assert_canonical_zero(bd.fee, "fee")


def test_m2_negative_zero_vat_rate_is_canonical_zero():
    """Invariant M2b — a VAT rate of -0.00 charges canonical 0.00 VAT.

    Kills the ``vat_rate_percent <= 0`` → ``< 0`` guard mutant: with a
    positive base the mutant computes base * -0.00 / 100 = -0.00 and reports
    vat "-0.00".
    """
    bd = _totals(subtotal=Decimal("1.00"), vat_enabled=True, vat_rate_percent=NEG_ZERO)
    _assert_canonical_zero(bd.vat, "vat")


def test_m2_negative_zero_vat_base_is_canonical_zero():
    """Invariant M2c — a VAT base of -0.00 (taxable -0.00) charges canonical 0.00.

    subtotal -0.001 quantizes (half_up) to taxable -0.00, so the VAT base is
    exactly -0.00 with nothing else applied. Kills the ``base <= 0`` →
    ``< 0`` guard mutant, which computes -0.00 * rate / 100 = -0.00.
    """
    bd = _totals(subtotal=Decimal("-0.001"), vat_enabled=True, vat_rate_percent=Decimal("19"))
    _assert_canonical_zero(bd.vat, "vat")


def test_m2_negative_zero_discount_is_canonical_zero():
    """Invariant M2d — a discount of -0.00 reports canonical 0.00.

    Kills the ``discount > 0`` → ``>= 0`` boundary mutant: -0.00 satisfies
    ``>= 0``, so the mutant quantizes it through and reports discount "-0.00".
    """
    bd = _totals(subtotal=Decimal("1.00"), discount=NEG_ZERO)
    _assert_canonical_zero(bd.discount, "discount")


def test_m2_negative_zero_shipping_is_canonical_zero():
    """Invariant M2e — shipping of -0.00 reports canonical 0.00.

    Kills the ``shipping > 0`` → ``>= 0`` boundary mutant (same mechanism as
    the discount: -0.00 quantizes to "-0.00").
    """
    bd = _totals(subtotal=Decimal("1.00"), shipping=NEG_ZERO)
    _assert_canonical_zero(bd.shipping, "shipping")


def test_m2_negative_zero_vat_override_is_canonical_zero():
    """Invariant M2f — a VAT override of -0.00 reports canonical 0.00 VAT.

    Kills the ``vat_override > 0`` → ``>= 0`` boundary mutant: -0.00 passes
    ``>= 0`` and is quantized to vat "-0.00" instead of the 0.00 clamp.
    """
    bd = _totals(subtotal=Decimal("1.00"), vat_enabled=True, vat_override=NEG_ZERO)
    _assert_canonical_zero(bd.vat, "vat")

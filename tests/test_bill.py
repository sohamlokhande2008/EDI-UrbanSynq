"""Tests for urbansynq.bill.compute_bill.

compute_bill(kwh, max_demand_kva, power_factor, tariff) -> BillBreakdown
with fields: energy_charge, demand_charge, fixed_charge, pf_adjustment, total.

Layout of this file
  A. Hand-checked cases (round numbers you can verify with a calculator)
  B. Hypothesis property tests (hold for ANY valid input)
  C. Power-factor and bad-input behaviour (agree these rules with the owner
     of bill.py; edit or delete a test if the agreed rule is different)
"""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from urbansynq.bill import compute_bill
from urbansynq.tariff_models import Tariff


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_tariff(**overrides) -> Tariff:
    """Example tariff with round numbers. Power-factor rates are 0 by default so
    that pf_adjustment is 0 and the hand calculations stay simple."""
    params = {
        "category": "test tariff",
        "energy_charge_per_kwh": 8.0,          # per kWh
        "demand_charge_per_kva_month": 400.0,  # per kVA per month
        "fixed_charge_per_month": 1000.0,
        "pf_threshold": 0.90,
        "pf_penalty_rate": 0.0,
        "pf_incentive_rate": 0.0,
        "metering": "gross",
        "source_url": None,
        "assumed": True,
    }
    params.update(overrides)
    return Tariff(**params)


TOL = 0.01  # allow for rounding to 2 decimal places inside compute_bill


# ---------------------------------------------------------------------------
# A. Hand-checked cases
# ---------------------------------------------------------------------------

def test_hand_case_typical_month():
    # energy = 10000 kWh x 8      = 80,000
    # demand =   100 kVA x 400    = 40,000
    # fixed                       =  1,000
    # total                       = 121,000
    bill = compute_bill(10_000, 100, 0.95, make_tariff())
    assert bill.energy_charge == pytest.approx(80_000, abs=TOL)
    assert bill.demand_charge == pytest.approx(40_000, abs=TOL)
    assert bill.fixed_charge == pytest.approx(1_000, abs=TOL)
    assert bill.pf_adjustment == pytest.approx(0, abs=TOL)
    assert bill.total == pytest.approx(121_000, abs=TOL)


def test_hand_case_double_the_energy():
    # energy = 20000 x 8 = 160,000 ; demand and fixed unchanged
    # total  = 160,000 + 40,000 + 1,000 = 201,000
    bill = compute_bill(20_000, 100, 0.95, make_tariff())
    assert bill.energy_charge == pytest.approx(160_000, abs=TOL)
    assert bill.total == pytest.approx(201_000, abs=TOL)


def test_hand_case_demand_charge_only_depends_on_kva():
    # 50 kVA x 400 = 20,000, whatever the kWh
    assert compute_bill(1, 50, 0.95, make_tariff()).demand_charge == pytest.approx(20_000, abs=TOL)
    assert compute_bill(99_999, 50, 0.95, make_tariff()).demand_charge == pytest.approx(20_000, abs=TOL)


def test_hand_case_zero_usage_still_pays_fixed_charge():
    # No energy, no demand: only the fixed charge of 1,000 remains.
    bill = compute_bill(0, 0, 1.0, make_tariff())
    assert bill.energy_charge == pytest.approx(0, abs=TOL)
    assert bill.demand_charge == pytest.approx(0, abs=TOL)
    assert bill.total == pytest.approx(1_000, abs=TOL)


def test_hand_case_different_tariff_numbers():
    # energy = 2500 x 6.5 = 16,250 ; demand = 40 x 250 = 10,000 ; fixed = 500
    # total  = 26,750
    tariff = make_tariff(
        energy_charge_per_kwh=6.5,
        demand_charge_per_kva_month=250.0,
        fixed_charge_per_month=500.0,
    )
    bill = compute_bill(2_500, 40, 0.98, tariff)
    assert bill.total == pytest.approx(26_750, abs=TOL)


# ---------------------------------------------------------------------------
# B. Hypothesis property tests
# ---------------------------------------------------------------------------

kwh_st = st.floats(min_value=0, max_value=1e7, allow_nan=False, allow_infinity=False)
kva_st = st.floats(min_value=0, max_value=1e4, allow_nan=False, allow_infinity=False)
pf_st = st.floats(min_value=0.5, max_value=1.0, allow_nan=False, allow_infinity=False)

tariff_st = st.builds(
    make_tariff,
    energy_charge_per_kwh=st.floats(min_value=0, max_value=100, allow_nan=False, allow_infinity=False),
    demand_charge_per_kva_month=st.floats(min_value=0, max_value=2_000, allow_nan=False, allow_infinity=False),
    fixed_charge_per_month=st.floats(min_value=0, max_value=1e5, allow_nan=False, allow_infinity=False),
)

PROP = settings(max_examples=200, deadline=None)


@PROP
@given(kwh_st, kva_st, pf_st, tariff_st)
def test_total_is_never_negative(kwh, kva, pf, tariff):
    assert compute_bill(kwh, kva, pf, tariff).total >= 0


@PROP
@given(kwh_st, kva_st, pf_st, tariff_st)
def test_total_equals_sum_of_parts(kwh, kva, pf, tariff):
    b = compute_bill(kwh, kva, pf, tariff)
    parts = b.energy_charge + b.demand_charge + b.fixed_charge + b.pf_adjustment
    assert b.total == pytest.approx(parts, abs=0.05)


@PROP
@given(kwh_st, kva_st, pf_st, tariff_st)
def test_doubling_kwh_never_lowers_energy_charge(kwh, kva, pf, tariff):
    low = compute_bill(kwh, kva, pf, tariff).energy_charge
    high = compute_bill(2 * kwh, kva, pf, tariff).energy_charge
    assert high >= low - TOL


@PROP
@given(kwh_st, kva_st, pf_st, tariff_st)
def test_energy_charge_scales_with_kwh(kwh, kva, pf, tariff):
    # Flat-rate tariff: twice the kWh means twice the energy charge.
    one = compute_bill(kwh, kva, pf, tariff).energy_charge
    two = compute_bill(2 * kwh, kva, pf, tariff).energy_charge
    assert two == pytest.approx(2 * one, rel=1e-6, abs=0.05)


@PROP
@given(kwh_st, kwh_st, kva_st, pf_st, tariff_st)
def test_more_kwh_never_costs_less_energy(kwh_a, kwh_b, kva, pf, tariff):
    lo, hi = sorted((kwh_a, kwh_b))
    assert (
        compute_bill(hi, kva, pf, tariff).energy_charge
        >= compute_bill(lo, kva, pf, tariff).energy_charge - TOL
    )


@PROP
@given(kwh_st, kwh_st, kva_st, pf_st, tariff_st)
def test_demand_and_fixed_charges_do_not_depend_on_kwh(kwh_a, kwh_b, kva, pf, tariff):
    a = compute_bill(kwh_a, kva, pf, tariff)
    b = compute_bill(kwh_b, kva, pf, tariff)
    assert a.demand_charge == pytest.approx(b.demand_charge, abs=TOL)
    assert a.fixed_charge == pytest.approx(b.fixed_charge, abs=TOL)


@PROP
@given(kwh_st, kva_st, kva_st, pf_st, tariff_st)
def test_higher_demand_never_lowers_demand_charge(kwh, kva_a, kva_b, pf, tariff):
    lo, hi = sorted((kva_a, kva_b))
    assert (
        compute_bill(kwh, hi, pf, tariff).demand_charge
        >= compute_bill(kwh, lo, pf, tariff).demand_charge - TOL
    )


@PROP
@given(kwh_st, kwh_st, kva_st, pf_st, tariff_st)
def test_with_no_pf_rates_more_kwh_never_lowers_total(kwh_a, kwh_b, kva, pf, tariff):
    # make_tariff() sets both PF rates to 0, so only energy changes the total.
    lo, hi = sorted((kwh_a, kwh_b))
    assert (
        compute_bill(hi, kva, pf, tariff).total
        >= compute_bill(lo, kva, pf, tariff).total - TOL
    )


# ---------------------------------------------------------------------------
# C. Power factor and bad input (agree these rules with the bill.py owner)
# ---------------------------------------------------------------------------
# Assumed sign convention: pf_adjustment > 0 is a penalty (extra charge),
# pf_adjustment < 0 is an incentive (discount).

def test_low_power_factor_adds_a_penalty():
    tariff = make_tariff(pf_penalty_rate=0.02)
    base = compute_bill(10_000, 100, 0.95, tariff)
    poor = compute_bill(10_000, 100, 0.80, tariff)  # below the 0.90 threshold
    assert base.pf_adjustment <= 0
    assert poor.pf_adjustment > 0
    assert poor.total > base.total


def test_good_power_factor_never_gets_a_penalty():
    tariff = make_tariff(pf_penalty_rate=0.02)
    for pf in (0.90, 0.95, 1.0):  # at or above the threshold
        assert compute_bill(10_000, 100, pf, tariff).pf_adjustment <= 0


@PROP
@given(kwh_st, kva_st, pf_st, pf_st)
def test_lower_power_factor_never_lowers_total(kwh, kva, pf_a, pf_b):
    tariff = make_tariff(pf_penalty_rate=0.02, pf_incentive_rate=0.01)
    lo, hi = sorted((pf_a, pf_b))
    assert (
        compute_bill(kwh, kva, lo, tariff).total
        >= compute_bill(kwh, kva, hi, tariff).total - TOL
    )


@pytest.mark.parametrize(
    "kwh, kva, pf",
    [
        (-1, 100, 0.95),    # negative energy
        (1000, -5, 0.95),   # negative demand
        (1000, 100, 0.0),   # power factor must be > 0
        (1000, 100, 1.5),   # power factor must be <= 1
    ],
)
def test_invalid_inputs_raise(kwh, kva, pf):
    with pytest.raises(ValueError):
        compute_bill(kwh, kva, pf, make_tariff())

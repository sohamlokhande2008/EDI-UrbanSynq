"""Monthly electricity bill (contract sections 5 and 6). Owner: Mahajan.

The result is a modelled estimate. The power-factor rule is the contract's
placeholder form and must be checked against the regulator's order.
"""

from __future__ import annotations

import math

from urbansynq.contracts import BillBreakdown
from urbansynq.tariff_models import Tariff, TimeSlab


def _energy_rate(rate: float | list[TimeSlab]) -> float:
    """Return one rate in INR per unit.

    For time-of-day slabs, only the monthly total is known here, so we ASSUME
    use is spread evenly over the day and weight each rate by its hours.
    """
    if not isinstance(rate, list):
        return rate

    previous_end = 0.0
    for slab in sorted(rate, key=lambda s: s.start_hour):
        if slab.start_hour != previous_end:
            raise ValueError("time-of-day slabs must not overlap or leave gaps")
        previous_end = slab.end_hour
    if previous_end != 24:
        raise ValueError("time-of-day slabs must cover all 24 hours")

    return sum(s.rate * (s.end_hour - s.start_hour) for s in rate) / 24


def compute_bill(
    kwh: float, max_demand_kva: float, power_factor: float, tariff: Tariff
) -> BillBreakdown:
    """Compute one month's bill in INR.

    energy_charge includes the wheeling charge, if the tariff has one.
    pf_adjustment is positive for a penalty and negative for an incentive.
    """
    if not math.isfinite(kwh) or kwh < 0:
        raise ValueError("kwh must be 0 or more")
    if not math.isfinite(max_demand_kva) or max_demand_kva < 0:
        raise ValueError("max_demand_kva must be 0 or more")
    if not 0 < power_factor <= 1:
        raise ValueError("power_factor must be above 0 and at most 1")

    # Some tariffs bill kVAh (apparent energy) instead of kWh.
    units = kwh / power_factor if tariff.billing_unit == "kVAh" else kwh

    rate = _energy_rate(tariff.energy_charge_per_kwh) + tariff.wheeling_charge_per_unit
    energy = units * rate
    demand = max_demand_kva * tariff.demand_charge_per_kva_month
    fixed = tariff.fixed_charge_per_month

    # Number of 0.01 steps above (+) or below (-) the threshold.
    step = (power_factor - tariff.pf_threshold) / 0.01
    pf_rate = tariff.pf_penalty_rate if step < 0 else tariff.pf_incentive_rate
    pf_adjustment = -pf_rate * energy * step

    return BillBreakdown(
        energy_charge=energy,
        demand_charge=demand,
        fixed_charge=fixed,
        pf_adjustment=pf_adjustment,
        total=energy + demand + fixed + pf_adjustment,
    )

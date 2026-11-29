"""Checks that the shared constants match the contract (docs/contracts_v1.md)."""
import pytest

from urbansynq import contracts


def test_constants():
    assert contracts.CONTRACT_VERSION == "1"
    assert abs(contracts.WEEKS_PER_MONTH - 52 / 12) < 1e-12
    assert contracts.LIMITS["monthly"] == (5.0, 15.0)
    assert contracts.LIMITS["hourly"] == (10.0, 30.0)
    assert "solar" in contracts.NODE_TYPES
    assert "ac" in contracts.LOAD_TYPES
    assert "existing_solar" in contracts.SCENARIO_NAMES


def test_bill_breakdown_is_immutable():
    bill = contracts.BillBreakdown(1.0, 2.0, 3.0, -0.5, 5.5)
    with pytest.raises(AttributeError):
        bill.total = 0.0  # type: ignore[misc]

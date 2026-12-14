# Battery peak shaving: future work

Not built. It needs 15 to 30 minute load data, which we do not have.
Hourly data hides short peaks, so battery savings would be unreliable.

Plan once data exists: a linear programme (CVXPY with the HiGHS solver) that
chooses charge and discharge in each interval to lower maximum demand, within
battery capacity, power limit and efficiency. Compare the demand-charge saving
with the battery cost using simple payback. All results would be modelled.

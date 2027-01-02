# Plan: Studio and UrbanPulse

## Built (first version)
- Studio page: a 2D plan image becomes 3D walls; loads are placed by hand and switched live.
- UrbanPulse: ridge regression trained on the 5 training buildings; forecasts daily and monthly kWh from uploaded bills.

## Next
1. Verify the source of the training data.
2. Test UrbanPulse on real college bills.
3. Detect rooms and electrical symbols automatically from drawings.
4. Accept PDF bills.

## Limits
- The 3D view is a connected-load simulation, not an electrical power-flow study.
- Daily values are estimates; monthly bills hold no daily readings.

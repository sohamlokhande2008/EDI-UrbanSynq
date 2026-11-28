# Layout validation (D7): a second building with no code changes

**Claim:** any building can be loaded by writing one JSON file. No Python,
HTML or JavaScript changes are needed.

**All values in both example buildings are `assumed`** (invented for testing).

## What was tested

| | College example | Office example |
|---|---|---|
| File | `data/building.example.json` | `data/building.office_example.json` |
| Nodes | 16 | 20 |
| Deepest path (edges) | 4 | 5 |
| Solar | yes (50 kWp) | no |
| Sub-panel inside a panel | no | yes (`floor1_ac_board`) |
| Load attached directly to the main panel | no | yes (`lifts`) |
| 24-hour loads | no | yes (server room) |
| Connected load | 51.86 kW | 139.74 kW |

The office is deliberately different from the college building: a deeper tree,
no solar, and a different mix of loads.

## Code changed between the two runs

None. Both buildings use the same files:
`urbansynq/config_models.py`, `urbansynq/layout.py`,
`app/components/circuit_view.py` and `app/components/circuit_view.html`.

## How to reproduce

```
python -m app.components.circuit_view data/building.example.json college.html
python -m app.components.circuit_view data/building.office_example.json office.html
python -m pytest tests/test_office_example.py -v
```

## What the tests check

- Both files load as a valid tree (one root, no cycles, every parent exists).
- The office has no solar, and the loader accepts that.
- The office tree is deeper than the college tree.
- Totals match hand calculations (for example `floor1` = 2.7 + 14.4 + 18 = 35.1 kW).
- The server room (24 h/day on a 40 kVA panel) shows about 66% loading (amber), and no panel is over its rating.
- The diagram has one box per node and none overlap.

## Limits

- Loading % uses an assumed diversity factor (0.7) and power factor (0.9).
- Only the structure is validated here. The numbers are placeholders until real data arrives.
- A config with a mistake (missing parent, cycle, negative rating, unknown field) is rejected with a clear message. This is covered by `tests/test_config_models.py` and `tests/test_layout.py`.
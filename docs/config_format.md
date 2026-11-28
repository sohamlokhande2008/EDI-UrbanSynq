# Building config format (v1)

A building is described by one JSON file. The wiring is a **tree**: every node has
one parent, except the root (`utility`). No code changes are needed to load a new
building; only this file changes.

All values in `building.example.json` are **assumed** (not measured).

## Top-level fields

| Field | Required | Meaning |
|---|---|---|
| `building.name` | yes | Display name |
| `building.floor_area_m2` | no | Floor area, for kWh/m2 comparisons |
| `building.location.lat`, `.lon` | yes | Used for the solar model |
| `tariff_file` | yes | Path to the tariff YAML |
| `emissions_factor_kg_per_kwh` | yes | kg CO2 per kWh (0.82 is a placeholder) |
| `emissions_factor_assumed` | yes | `true` until the official figure is used |
| `solar` | no | Rooftop solar: `capacity_kwp`, `tilt_deg`, `azimuth_deg`, `install_year`, `assumed` |
| `nodes` | yes | List of nodes (below) |

## Node types

| `type` | Required fields | Meaning |
|---|---|---|
| `utility` | `id` | Grid connection; the root. Exactly one. |
| `transformer` | `id`, `parent`, `rating_kva` | Steps voltage down |
| `panel` | `id`, `parent`, `rating_kva` | Distribution board; its children are panels or loads |
| `solar` | `id`, `parent`, `capacity_kwp` | Rooftop PV connected to a panel |
| `load` | `id`, `parent`, `load_type`, `count`, `rating_w`, `hours_per_day`, `days_per_week` | A group of identical appliances |

`load_type` is one of: lighting, fans, ac, computers, lab, other.
Every node may also carry `"assumed": true` if its values are not verified.

## Rules (checked when loading)

1. `id` values are unique.
2. Exactly one root (`utility`, no `parent`).
3. Every `parent` refers to an existing node.
4. No cycles.
5. Loads must be leaves (they have no children).

## Minimal example

```json
{"id": "blockA", "type": "panel", "parent": "main", "rating_kva": 60, "assumed": true},
{"id": "blockA_lights", "type": "load", "parent": "blockA", "load_type": "lighting",
 "count": 120, "rating_w": 36, "hours_per_day": 8, "days_per_week": 6, "assumed": true}
```

Connected load of this group = count x rating_w = 120 x 36 W = 4.32 kW.
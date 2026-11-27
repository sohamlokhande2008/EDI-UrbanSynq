# Shared contracts v2

Change only with the group leader's approval, and update all four team READMEs if you do.


**Repository layout**
```
urbansynq/
  pyproject.toml  requirements.txt  README.md  .gitignore
  .github/workflows/ci.yml
  data/        templates/  bdg2_processed/  building.example.json  tariff.example.yaml   (college files: private, gitignored)
  urbansynq/   schemas.py config_models.py tariff_models.py metrics.py zones.py calibrate.py
               layout.py bill.py solar.py scenarios.py payback.py sensitivity.py optimise.py report.py
               data_sources/  synthetic.py  bdg2.py  college.py
  app/         Home.py  data_loader.py  pages/  components/
  scripts/     prepare_bdg2.py  baseline.py
  tests/  docs/  reports/  demo/
```

**Data-source adapter (same interface for synthetic, BDG2 and college data)**
```python
class DataSource(Protocol):
    name: str
    is_real: bool                       # False for synthetic or assumed data
    def get_bills(self) -> pd.DataFrame            # validated by schemas.BillsSchema
    def get_inventory(self) -> pd.DataFrame | None  # validated by schemas.InventorySchema
    def get_hourly_load(self) -> pd.DataFrame | None
    def get_building(self) -> BuildingConfig
    def get_tariff(self) -> Tariff
```

**Bills table columns:** `month` (YYYY-MM), `kwh_import`, `kwh_export` (optional), `solar_generation_kwh` (optional), `max_demand_kva`, `power_factor`, `energy_charge`, `demand_charge`, `fixed_charge`, `other_charges`, `total_bill`, `source` (`real` or `assumed`).

**Inventory table columns:** `block`, `load_type` (lighting, fans, ac, computers, lab, other), `count`, `rating_w`, `hours_per_day`, `days_per_week`, `notes`.

**Tariff (YAML, validated by a Pydantic model):** `category`, `energy_charge_per_kwh` (number or time-of-day slabs), `demand_charge_per_kva_month`, `fixed_charge_per_month`, `pf_threshold`, `pf_penalty_rate`, `pf_incentive_rate`, `metering` (`net`, `gross` or `unknown`), `source_url`, `assumed`.

**Building config (JSON, validated by a Pydantic model):**
```json
{
  "building": {"name": "Example building", "floor_area_m2": null,
               "location": {"lat": null, "lon": null}},
  "tariff_file": "data/tariff.example.yaml",
  "emissions_factor_kg_per_kwh": 0.82, "emissions_factor_assumed": true,
  "solar": {"capacity_kwp": null, "tilt_deg": null, "azimuth_deg": null,
            "install_year": null, "assumed": true},
  "nodes": [
    {"id": "grid", "type": "utility"},
    {"id": "tx1", "type": "transformer", "parent": "grid", "rating_kva": 250},
    {"id": "main", "type": "panel", "parent": "tx1", "rating_kva": 200},
    {"id": "blockA", "type": "panel", "parent": "main", "rating_kva": 60},
    {"id": "blockA_lights", "type": "load", "parent": "blockA", "load_type": "lighting",
     "count": 120, "rating_w": 36, "hours_per_day": 8, "days_per_week": 6}
  ]
}
```
(The emissions factor 0.82 is a placeholder; replace it with the official figure.)

**Function signatures**
- `metrics.nmbe(measured, simulated, p=1) -> float` and `metrics.cv_rmse(measured, simulated, p=1) -> float` (percent)
- `zones.zone_monthly_kwh(inventory_df) -> DataFrame`
- `calibrate.calibrate(inventory_df, bills_df, tariff) -> CalibrationResult` (`scale_factors`, `simulated_monthly`, `nmbe`, `cv_rmse`)
- `layout.load_building(path) -> networkx.DiGraph`; `layout.rollup_loads(G) -> dict[node_id, {"kw", "kwh_month", "loading_pct"}]`
- `bill.compute_bill(kwh, max_demand_kva, power_factor, tariff) -> BillBreakdown` (`energy_charge`, `demand_charge`, `fixed_charge`, `pf_adjustment`, `total`)
- `solar.solar_hourly(capacity_kwp, lat, lon, tilt, azimuth) -> pandas.Series` (kWh per hour)
- `scenarios.apply_*` return a dict: `new_monthly_kwh`, `new_max_demand_kva`, `new_bill`, `annual_saving`, `co2_saved_kg`, `assumptions`
- `payback.payback_years(cost, annual_saving) -> float`; `payback.rank_scenarios(list_of_dicts) -> DataFrame`
- `report.build_report(results: dict, out_path: str) -> None`

**Git rules (simple version, GitHub Desktop):** press Fetch/Pull before you start; edit only the files you own; commit with a short message starting with your task ID (for example `R3: add metrics`); Push to `main`; pull again before every push. A task counts as submitted when its file is pushed to `main` on or before the date in the table. If the automatic check turns red after your push, fix it the same day. Never commit college data.

from pydantic import BaseModel, HttpUrl


class Tariff(BaseModel):
    category: str
    energy_charge_per_kwh: float
    demand_charge_per_kva_month: float
    fixed_charge_per_month: float
    pf_threshold: float
    pf_penalty_rate: float
    pf_incentive_rate: float
    metering: str
    source_url: HttpUrl
    assumed: bool
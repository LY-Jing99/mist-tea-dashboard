from __future__ import annotations

from pydantic import BaseModel, Field


class DataFreshness(BaseModel):
    data_status: str
    latest_order_date: str | None
    orders: int
    tables_ready: bool
    schema_version: int | None
    phase: str
    simulation_period: dict[str, str]
    note: str


class FilterOption(BaseModel):
    id: int | str
    label: str


class FilterOptions(BaseModel):
    available: bool
    regions: list[FilterOption] = Field(default_factory=list)
    branches: list[FilterOption] = Field(default_factory=list)
    stores: list[FilterOption] = Field(default_factory=list)
    channels: list[FilterOption] = Field(default_factory=list)
    ownership_types: list[FilterOption] = Field(default_factory=list)
    note: str


class KpiDefinition(BaseModel):
    kpi_id: str
    label: str
    unit: str
    formula: str
    caveat: str | None = None


class KpiCatalog(BaseModel):
    version: str
    items: list[KpiDefinition] = Field(default_factory=list)
    note: str

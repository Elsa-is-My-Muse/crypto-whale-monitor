from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Exchange = Literal["Binance", "Coinbase", "OKX", "Kraken", "Bitfinex"]
Flow = Literal["inflow", "outflow", "internal", "exchange_transfer", "transfer", "mint", "burn"]


class RuleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100)
    enabled: bool = True
    notify: bool = True
    min_usd: Decimal | None = Field(default=None, ge=0, lt=Decimal("1e22"), decimal_places=8)
    min_amount: Decimal | None = Field(default=None, ge=0, lt=Decimal("1e22"), decimal_places=18)
    symbols: list[str] = Field(default_factory=list, max_length=100)
    tx_types: list[Literal["transfer", "mint", "burn"]] = Field(default_factory=list)
    flows: list[Flow] = Field(default_factory=list)
    exchanges: list[Exchange] = Field(default_factory=list)
    min_score: int = Field(default=0, ge=0, le=100)
    include_internal: bool = False

    @field_validator("symbols")
    @classmethod
    def symbols_upper(cls, values):
        if any(not v.isalnum() or len(v) > 16 for v in values):
            raise ValueError("Invalid asset symbol")
        return list(dict.fromkeys(v.upper() for v in values))

    @model_validator(mode="after")
    def amount_needs_asset(self):
        if self.min_amount is not None and len(self.symbols) != 1:
            raise ValueError("An amount threshold requires exactly one asset")
        return self


class WatchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    blockchain: str = Field(min_length=2, max_length=32, pattern=r"^[a-zA-Z0-9_-]+$")
    address: str = Field(min_length=8, max_length=200, pattern=r"^[a-zA-Z0-9:_-]+$")
    label: str = Field(min_length=1, max_length=100)
    enabled: bool = True
    notify: bool = True
    dormant_days: int = Field(default=180, ge=1, le=10000)


class LabelInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    blockchain: str = Field(min_length=2, max_length=32, pattern=r"^[a-zA-Z0-9_-]+$")
    address: str = Field(min_length=8, max_length=200, pattern=r"^[a-zA-Z0-9:_-]+$")
    owner: str = Field(min_length=1, max_length=100)
    exchange: Exchange | None = None

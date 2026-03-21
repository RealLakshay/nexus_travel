from __future__ import annotations

from datetime import date
from typing import Any

from config.settings import settings
from nexustravel.apis.base_client import BaseAPIClient
from nexustravel.models.schemas import CurrencyRate
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)


class FrankfurterClient(BaseAPIClient):
    """Frankfurter currency exchange rate API client.

    Docs: https://www.frankfurter.app/docs/
    Free, no API key. Data sourced from European Central Bank.
    """

    BASE_URL = "https://api.frankfurter.app"
    RATE_LIMIT: float = settings.rate_limit_frankfurter

    async def get_latest(
        self,
        base: str = "USD",
        targets: list[str] | None = None,
    ) -> list[CurrencyRate]:
        """Fetch latest exchange rates from a base currency."""
        params: dict[str, str] = {"from": base}
        if targets:
            params["to"] = ",".join(targets)

        data: dict[str, Any] = await self.get("latest", params=params)
        return self._parse_rates(data, base)

    async def get_historical(
        self,
        on_date: date,
        base: str = "USD",
        targets: list[str] | None = None,
    ) -> list[CurrencyRate]:
        """Fetch exchange rates for a specific historical date."""
        params: dict[str, str] = {"from": base}
        if targets:
            params["to"] = ",".join(targets)

        data: dict[str, Any] = await self.get(
            on_date.isoformat(), params=params
        )
        return self._parse_rates(data, base)

    async def get_currencies(self) -> dict[str, str]:
        """Fetch the list of available currencies {code: name}."""
        return await self.get("currencies")

    async def convert(
        self,
        amount: float,
        from_currency: str,
        to_currency: str,
    ) -> float:
        """Convert an amount between two currencies using latest rates."""
        data: dict[str, Any] = await self.get(
            "latest",
            params={
                "from": from_currency,
                "to": to_currency,
                "amount": str(amount),
            },
        )
        rates = data.get("rates", {})
        return float(rates.get(to_currency, amount))

    @staticmethod
    def _parse_rates(data: dict[str, Any], base: str) -> list[CurrencyRate]:
        rates_dict = data.get("rates", {})
        ts = data.get("date", "")
        return [
            CurrencyRate(base=base, target=target, rate=rate, timestamp=ts)
            for target, rate in rates_dict.items()
        ]

"""CoinGecko v3 client for the Solana pool guard.

Endpoints used (public demo server api.coingecko.com, or pro.pro-api.coingecko.com
when COINGECKO_API_KEY is set):

  - /coins/markets        megafilter-style market screen of newly listed coins
  - /coins/{id}           token info (price, market cap, last_updated)
  - /coins/{id}/tickers   recent trade activity per market (last_traded_at)

No third-party packages: standard library only so the README runs end to end
with a plain `python3` and an optional COINGECKO_API_KEY.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any


class CoinGeckoError(Exception):
    pass


class CoinGeckoClient:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: int = 20,
        retries: int = 3,
        backoff: float = 2.0,
    ) -> None:
        self.api_key = api_key
        if base_url:
            self.base_url = base_url.rstrip("/")
        elif api_key:
            self.base_url = "https://pro-api.coingecko.com/api/v3"
        else:
            self.base_url = "https://api.coingecko.com/api/v3"
        self.timeout = timeout
        self.retries = retries
        self.backoff = backoff

    def _headers(self) -> dict[str, str]:
        headers = {
            "User-Agent": "solana-pool-guard/1.0",
            "Accept": "application/json",
        }
        if self.api_key:
            # Demo keys use x-cg-demo-api-key on api.coingecko.com,
            # paid/pro keys use x-cg-pro-api-key on pro-api.coingecko.com.
            if "pro-api" in self.base_url:
                headers["x-cg-pro-api-key"] = self.api_key
            else:
                headers["x-cg-demo-api-key"] = self.api_key
        return headers

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        url = self.base_url + path
        if params:
            query = "&".join(f"{k}={v}" for k, v in params.items())
            url += "?" + query
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                req = urllib.request.Request(url, headers=self._headers())
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    body = resp.read().decode("utf-8")
                    return json.loads(body)
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code == 429 and attempt < self.retries:
                    # Public demo keys are throttled per minute; wait out the
                    # window instead of burning the retry budget in seconds.
                    time.sleep(max(15.0, self.backoff ** (attempt + 1)))
                    continue
                raise CoinGeckoError(
                    f"HTTP {exc.code} for {path}: {exc.read().decode(errors='replace')[:300]}"
                ) from exc
            except Exception as exc:  # network hiccups: retry once
                last_error = exc
                if attempt < self.retries:
                    time.sleep(self.backoff)
                    continue
                raise CoinGeckoError(f"request failed for {path}: {exc}") from exc
        assert last_error is not None
        raise CoinGeckoError(str(last_error))

    def screen_markets(
        self,
        vs_currency: str = "usd",
        per_page: int = 50,
        page: int = 1,
        category: str | None = "solana-ecosystem",
    ) -> list[dict[str, Any]]:
        """Megafilter-style screen: newest coins first (gecko_desc) with market data.

        `category="solana-ecosystem"` restricts the screen to Solana assets so the
        Solana mint lookup (`platforms["solana"]` in /coins/{id}) actually applies.
        Pass `category=None` for an unfiltered global screen.
        """
        params: dict[str, Any] = {
            "vs_currency": vs_currency,
            "order": "gecko_desc",
            "per_page": per_page,
            "page": page,
            "sparkline": "false",
        }
        if category:
            params["category"] = category
        return self.get("/coins/markets", params)

    def token_info(self, coin_id: str) -> dict[str, Any]:
        return self.get(f"/coins/{coin_id}", {"localization": "false"})

    def recent_tickers(self, coin_id: str, per_page: int = 10) -> list[dict[str, Any]]:
        payload = self.get(
            f"/coins/{coin_id}/tickers", {"order": "descending", "per_page": per_page}
        )
        return payload.get("tickers", []) if isinstance(payload, dict) else []

"""Screening rules applied to Coingecko data for the Solana pool guard.

Sponsor prompt: "Screens new Solana pools against your rules, drops obvious risks
(mint authority still live, thin liquidity) and posts a short daily brief with its
reasons to Telegram or Discord. Data: megafilter, Token Info, recent trades."

Every rule returns a RuleResult carrying the rule id, the action taken, the
endpoint used and a UTC timestamp so the daily brief is auditable per number.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

R_THIN_LIQUIDITY = "R-001"
R_MINT_AUTHORITY_LIVE = "R-002"
R_STALE_TRADES = "R-003"

DEFAULT_MARKET_CAP_FLOOR_USD = 50_000
DEFAULT_VOLUME_FLOOR_USD = 5_000
DEFAULT_STALE_TRADE_HOURS = 24


@dataclass
class RuleResult:
    rule_id: str
    name: str
    action: str  # "drop" | "flag" | "pass" | "unknown"
    detail: str
    endpoint: str
    checked_at: str


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)


def thin_liquidity(
    market: dict,
    cap_floor_usd: int = DEFAULT_MARKET_CAP_FLOOR_USD,
    vol_floor_usd: int = DEFAULT_VOLUME_FLOOR_USD,
) -> RuleResult:
    """Drops coins whose market cap or 24h volume is below the floor.

    Backed by /coins/markets (megafilter). This is the on-chain proxy for
    "thin liquidity" until a Solana RPC liquidity account is wired in.
    """
    checked_at = now_iso()
    cap = market.get("market_cap") or 0
    vol = market.get("total_volume") or 0
    reasons: list[str] = []
    if cap < cap_floor_usd:
        reasons.append(f"market_cap ${cap:,} < floor ${cap_floor_usd:,}")
    if vol < vol_floor_usd:
        reasons.append(f"volume ${vol:,} < floor ${vol_floor_usd:,}")
    if reasons:
        return RuleResult(
            R_THIN_LIQUIDITY, "thin_liquidity", "drop", "; ".join(reasons),
            "/coins/markets?vs_currency=usd&order=gecko_desc", checked_at,
        )
    return RuleResult(
        R_THIN_LIQUIDITY, "thin_liquidity", "pass",
        f"market_cap ${cap:,}, volume ${vol:,}",
        "/coins/markets?vs_currency=usd&order=gecko_desc", checked_at,
    )


def mint_authority_live(
    coin_id: str,
    rpc_result: dict | None = None,
    mint_address: str = "",
    endpoint: str | None = None,
) -> RuleResult:
    """Verifies the SPL mint authority for a coin (tri-state, never a silent pass).

    CoinGecko exposes the Solana mint under `platforms["solana"]` in /coins/{id};
    the authority itself lives on-chain and is read with Solana RPC
    getAccountInfo (encoding jsonParsed).

    Actions:
      - "pass"    `mintAuthority` is explicitly null (revoked)
      - "flag"    `mintAuthority` is a non-empty pubkey (still live)
      - "unknown" anything else: no RPC result, RPC failure, missing
                  `mintAuthority` field, missing Solana mint address or a
                  CoinGecko error -> manual check required
    """
    checked_at = now_iso()
    cg_endpoint = f"/coins/{coin_id} (token info)"
    if endpoint is None:
        endpoint = cg_endpoint + " + solana-rpc getAccountInfo (jsonParsed)"
    mint_note = f"; mint={mint_address}" if mint_address else ""
    reason = ""
    if isinstance(rpc_result, dict):
        has_field = "mint_authority" in rpc_result
        rpc_ok = rpc_result.get("ok") is True
        authority = rpc_result.get("mint_authority")
        if has_field and rpc_ok and authority is None:
            return RuleResult(
                R_MINT_AUTHORITY_LIVE, "mint_authority_live", "pass",
                f"mint authority explicitly revoked (null) for {coin_id}{mint_note}",
                endpoint, checked_at,
            )
        if rpc_ok and isinstance(authority, str) and authority.strip():
            return RuleResult(
                R_MINT_AUTHORITY_LIVE, "mint_authority_live", "flag",
                f"mint authority active/live: {authority.strip()} "
                f"for {coin_id}{mint_note}",
                endpoint, checked_at,
            )
        reason = str(rpc_result.get("error") or "").strip()
        if not reason:
            if not has_field:
                reason = "rpc result missing mint_authority field"
            else:
                reason = "unexpected rpc result shape"
    elif rpc_result is None:
        reason = "no Solana RPC result (set SOLANA_RPC_URL or pass --rpc-url)"
    else:
        reason = "malformed Solana RPC result (expected a dict)"
    if not mint_address and "no Solana mint address" not in reason:
        reason = f"{reason}; no Solana mint address (platforms.solana missing)"
    return RuleResult(
        R_MINT_AUTHORITY_LIVE, "mint_authority_live", "unknown",
        f"cannot verify mint authority; requires manual check for {coin_id}: "
        f"{reason}{mint_note}",
        endpoint, checked_at,
    )


def stale_trades(
    tickers: list[dict] | None,
    stale_hours: int = DEFAULT_STALE_TRADE_HOURS,
) -> RuleResult:
    """Drops coins with no recent trade activity.

    Backed by /coins/{id}/tickers (recent trades); last_traded_at per market.
    """
    checked_at = now_iso()
    stamps: list[datetime] = []
    for ticker in (tickers or []):
        traded_at = ticker.get("last_traded_at")
        if traded_at:
            try:
                stamps.append(_parse_iso(traded_at))
            except ValueError:
                continue
    endpoint = "/coins/{id}/tickers"
    if not stamps:
        return RuleResult(
            R_STALE_TRADES, "stale_trades", "drop",
            "no recent ticker/trade data", endpoint, checked_at,
        )
    latest = max(stamps)
    age_hours = (datetime.now(timezone.utc) - latest).total_seconds() / 3600.0
    if age_hours > stale_hours:
        return RuleResult(
            R_STALE_TRADES, "stale_trades", "drop",
            f"latest trade {latest.isoformat()} is {age_hours:.1f}h old "
            f"(> {stale_hours}h)", endpoint, checked_at,
        )
    return RuleResult(
        R_STALE_TRADES, "stale_trades", "pass",
        f"latest trade {latest.isoformat()} ({age_hours:.1f}h ago)", endpoint, checked_at,
    )

#!/usr/bin/env python3
"""Solana pool guard agent.

Screens new Solana coins against Coingecko data (megafilter markets screen,
token info, recent trades), drops obvious risks (thin liquidity, stale trades)
and verifies the on-chain SPL mint authority for every candidate:

    /coins/{id} -> platforms["solana"] -> Solana RPC getAccountInfo (jsonParsed)

R-002 is tri-state: pass only when `mintAuthority` is explicitly null, flag when
a live authority is present, and unknown (manual check) whenever the data cannot
be verified. The result is printed as a short daily brief and can be posted to
Telegram or Discord (dry-run prints to stdout when no credentials are set).

Usage:
    python3 pool_guard.py --once --dry-run
    python3 pool_guard.py --once --limit 20   # uses COINGECKO_API_KEY when set
    python3 pool_guard.py --once --notify   # sends via Discord/Telegram if configured
    python3 pool_guard.py --coin-id jupiter-exchange-solana
    python3 pool_guard.py --mint JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN
    SOLANA_RPC_URL=https://api.mainnet-beta.solana.com python3 pool_guard.py --once

Endpoints (Coingecko v3):
    /coins/markets?vs_currency=usd&category=solana-ecosystem   Solana market screen
    /coins/{id}?localization=false                            token info (platforms.solana)
    /coins/{id}/tickers?order=descending                      recent trades
Endpoints (Solana JSON-RPC):
    getAccountInfo [mint, {"encoding": "jsonParsed"}]         SPL mint authority
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime, timezone

from brief import build_brief
from coingecko import CoinGeckoClient, CoinGeckoError
from notify import send_brief
from rules import (
    R_STALE_TRADES,
    RuleResult,
    mint_authority_live,
    stale_trades,
    thin_liquidity,
)
from solana_rpc import fetch_mint_authority, resolve_rpc_url

RATE_SLEEP_SECONDS = 1.5  # stay well under the public demo rate limit
SOLANA_CATEGORY = "solana-ecosystem"


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def market_from_token_info(info: dict) -> dict:
    """Adapt /coins/{id} market_data to the /coins/markets shape R-001 expects."""
    market_data = info.get("market_data") or {}
    market_cap = ((market_data.get("market_cap") or {}).get("usd")) or 0
    total_volume = ((market_data.get("total_volume") or {}).get("usd")) or 0
    return {"id": info.get("id"), "market_cap": market_cap, "total_volume": total_volume}


def screen_candidate(
    client: CoinGeckoClient,
    market: dict,
    cap_floor_usd: int,
    vol_floor_usd: int,
    stale_hours: int,
    rpc_url: str,
    info: dict | None = None,
) -> list:
    """Run R-001..R-003 for one market row (Solana mint resolved and checked on-chain)."""
    results = []
    coin_id = market.get("id")

    # R-001 thin liquidity from the megafilter market screen.
    results.append(thin_liquidity(market, cap_floor_usd, vol_floor_usd))

    # R-002 mint authority: CoinGecko does not expose it. Resolve the Solana mint
    # from token info, then read the authority on-chain via Solana RPC. Every
    # failure path becomes an explicit "unknown", never a silent pass.
    mint_address = ""
    rpc_result = None
    if info is None:
        try:
            info = client.token_info(coin_id)
        except CoinGeckoError as exc:
            rpc_result = {
                "ok": False,
                "mint_address": "",
                "error": f"CoinGecko token info failed: {exc}",
            }
    if info is not None:
        mint_address = (info.get("platforms") or {}).get("solana") or ""
        if not mint_address:
            rpc_result = {
                "ok": False,
                "mint_address": "",
                "error": "no Solana mint address (platforms.solana missing)",
            }
        elif not rpc_url:
            rpc_result = {
                "ok": False,
                "mint_address": mint_address,
                "error": "Solana RPC disabled (--no-rpc)",
            }
        else:
            rpc_result = fetch_mint_authority(mint_address, rpc_url=rpc_url)
    results.append(
        mint_authority_live(coin_id, rpc_result=rpc_result, mint_address=mint_address)
    )

    # R-003 stale trades from recent tickers.
    try:
        tickers = client.recent_tickers(coin_id)
    except CoinGeckoError as exc:
        results.append(
            RuleResult(
                R_STALE_TRADES, "stale_trades", "flag",
                f"ticker fetch failed: {exc}",
                "/coins/{id}/tickers", now_iso(),
            )
        )
    else:
        results.append(stale_trades(tickers, stale_hours))

    return results


def _deliver(brief: str, notify: bool, dry_run: bool) -> int:
    if notify or not dry_run:
        ok, message = send_brief(brief)
        print(f"[notify] {message}")
        if not ok:
            return 1
    return 0


def _screen_markets(client: CoinGeckoClient, limit: int) -> list | None:
    """Solana-ecosystem screen first, unfiltered fallback only if it yields nothing."""
    try:
        markets = client.screen_markets(per_page=max(limit, 10), category=SOLANA_CATEGORY)
    except CoinGeckoError as exc:
        print(f"WARN: Solana category screen failed ({exc}); retrying unfiltered",
              file=sys.stderr)
        markets = []
    if markets:
        return markets
    try:
        markets = client.screen_markets(per_page=max(limit, 10), category=None)
    except CoinGeckoError as exc:
        print(f"ERROR: market screen failed: {exc}", file=sys.stderr)
        return None
    print("WARN: category filter returned no rows; screening unfiltered markets "
          "(non-Solana coins will be marked unknown by R-002)", file=sys.stderr)
    return markets


def run_once(limit: int, cap_floor_usd: int, vol_floor_usd: int,
             stale_hours: int, rpc_url: str, delay: float,
             notify: bool, dry_run: bool) -> int:
    client = CoinGeckoClient(api_key=os.environ.get("COINGECKO_API_KEY"))
    markets = _screen_markets(client, limit)
    if markets is None:
        return 2

    print(f"[screen] {len(markets[:limit])} Solana-ecosystem candidates | "
          f"rpc={'on' if rpc_url else 'off'}", file=sys.stderr)
    all_results = []
    screened = 0
    for market in markets[:limit]:
        screened += 1
        try:
            all_results.extend(screen_candidate(client, market, cap_floor_usd,
                                                vol_floor_usd, stale_hours, rpc_url))
        except CoinGeckoError as exc:
            print(f"WARN: skipping {market.get('id')}: {exc}", file=sys.stderr)
        time.sleep(delay)

    brief = build_brief(all_results, now_iso(), screened)
    print(brief)
    return _deliver(brief, notify, dry_run)


def run_coin(coin_id: str, cap_floor_usd: int, vol_floor_usd: int,
             stale_hours: int, rpc_url: str, notify: bool, dry_run: bool) -> int:
    client = CoinGeckoClient(api_key=os.environ.get("COINGECKO_API_KEY"))
    try:
        info = client.token_info(coin_id)
    except CoinGeckoError as exc:
        print(f"ERROR: token info failed for {coin_id}: {exc}", file=sys.stderr)
        return 2
    print(f"[screen] coin-id={coin_id} | rpc={'on' if rpc_url else 'off'}",
          file=sys.stderr)
    market = market_from_token_info(info)
    results = screen_candidate(client, market, cap_floor_usd, vol_floor_usd,
                               stale_hours, rpc_url, info=info)
    brief = build_brief(results, now_iso(), 1)
    print(brief)
    return _deliver(brief, notify, dry_run)


def run_mint(mint: str, rpc_url: str, notify: bool, dry_run: bool) -> int:
    if rpc_url:
        rpc_result = fetch_mint_authority(mint, rpc_url=rpc_url)
    else:
        rpc_result = {
            "ok": False,
            "mint_address": mint,
            "error": "Solana RPC disabled (--no-rpc)",
        }
    print(f"[screen] mint={mint} | rpc={'on' if rpc_url else 'off'}", file=sys.stderr)
    results = [mint_authority_live(
        mint,
        rpc_result=rpc_result,
        mint_address=mint,
        endpoint="solana-rpc getAccountInfo (jsonParsed)",
    )]
    brief = build_brief(results, now_iso(), 1)
    print(brief)
    return _deliver(brief, notify, dry_run)


def main() -> int:
    parser = argparse.ArgumentParser(description="Solana pool guard agent")
    parser.add_argument("--once", action="store_true", help="run a single screen and exit")
    parser.add_argument("--limit", type=int, default=20, help="max candidates to screen")
    parser.add_argument("--coin-id", help="screen one CoinGecko coin id on demand")
    parser.add_argument("--mint", help="check one Solana SPL mint address on-chain")
    parser.add_argument("--rpc-url",
                        help="Solana RPC endpoint (default: SOLANA_RPC_URL or public mainnet)")
    parser.add_argument("--no-rpc", action="store_true",
                        help="disable Solana RPC checks (R-002 becomes unknown)")
    parser.add_argument("--cap-floor", type=int, default=50_000,
                        help="market cap floor in USD (R-001)")
    parser.add_argument("--vol-floor", type=int, default=5_000,
                        help="24h volume floor in USD (R-001)")
    parser.add_argument("--stale-hours", type=int, default=24,
                        help="trade staleness threshold in hours (R-003)")
    parser.add_argument("--delay", type=float, default=RATE_SLEEP_SECONDS,
                        help="seconds between candidates (raise it for the "
                             "rate-limited public demo API)")
    parser.add_argument("--notify", action="store_true",
                        help="send the brief via Discord/Telegram if credentials are set")
    parser.add_argument("--dry-run", action="store_true", default=True,
                        help="print brief to stdout instead of sending (default)")
    args = parser.parse_args()

    rpc_url = "" if args.no_rpc else resolve_rpc_url(args.rpc_url)
    if args.mint:
        return run_mint(args.mint.strip(), rpc_url, args.notify, args.dry_run)
    if args.coin_id:
        return run_coin(args.coin_id.strip(), args.cap_floor, args.vol_floor,
                        args.stale_hours, rpc_url, args.notify, args.dry_run)
    if not args.once:
        parser.error("pass --once (with --limit N), or --coin-id <id>, or --mint <address>")
    return run_once(args.limit, args.cap_floor, args.vol_floor,
                    args.stale_hours, rpc_url, args.delay, args.notify, args.dry_run)


if __name__ == "__main__":
    sys.exit(main())

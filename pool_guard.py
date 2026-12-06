#!/usr/bin/env python3
"""Solana pool guard agent.

Screens new coins against Coingecko data (megafilter markets screen, token info,
recent trades), drops obvious risks (thin liquidity, stale trades) and flags
mint-authority-live coins for review, then posts a short daily brief to Telegram
or Discord (dry-run prints to stdout when no credentials are configured).

Usage:
    python3 pool_guard.py --once --dry-run
    COINGECKO_API_KEY=... python3 pool_guard.py --once --limit 20
    python3 pool_guard.py --once --notify   # sends via Discord/Telegram if configured

Endpoints (Coingecko v3):
    /coins/markets?vs_currency=usd&order=gecko_desc   megafilter market screen
    /coins/{id}?localization=false                    token info
    /coins/{id}/tickers?order=descending              recent trades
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
    R_MINT_AUTHORITY_LIVE,
    R_STALE_TRADES,
    R_THIN_LIQUIDITY,
    RuleResult,
    mint_authority_live,
    stale_trades,
    thin_liquidity,
)

RATE_SLEEP_SECONDS = 1.5  # stay well under the public demo rate limit


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def screen_candidate(
    client: CoinGeckoClient,
    market: dict,
    cap_floor_usd: int,
    vol_floor_usd: int,
    stale_hours: int,
) -> list:
    results = []
    coin_id = market.get("id")

    # R-001 thin liquidity from the megafilter market screen.
    results.append(thin_liquidity(market, cap_floor_usd, vol_floor_usd))

    # R-002 mint authority: CoinGecko does not expose it; consult Solana RPC if
    # configured, otherwise flag for manual review.
    results.append(mint_authority_live(coin_id))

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


def run_once(limit: int, cap_floor_usd: int, vol_floor_usd: int,
             stale_hours: int, notify: bool, dry_run: bool) -> int:
    api_key = os.environ.get("COINGECKO_API_KEY")
    client = CoinGeckoClient(api_key=api_key)

    try:
        markets = client.screen_markets(per_page=max(limit, 10))
    except CoinGeckoError as exc:
        print(f"ERROR: market screen failed: {exc}", file=sys.stderr)
        return 2

    all_results = []
    screened = 0
    for market in markets[:limit]:
        screened += 1
        try:
            all_results.extend(screen_candidate(client, market, cap_floor_usd,
                                                vol_floor_usd, stale_hours))
        except CoinGeckoError as exc:
            print(f"WARN: skipping {market.get('id')}: {exc}", file=sys.stderr)
        time.sleep(RATE_SLEEP_SECONDS)

    run_at = now_iso()
    brief = build_brief(all_results, run_at, screened)
    print(brief)

    if notify or not dry_run:
        ok, message = send_brief(brief)
        print(f"[notify] {message}")
        if not ok:
            return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Solana pool guard agent")
    parser.add_argument("--once", action="store_true", help="run a single screen and exit")
    parser.add_argument("--limit", type=int, default=20, help="max candidates to screen")
    parser.add_argument("--cap-floor", type=int, default=50_000,
                        help="market cap floor in USD (R-001)")
    parser.add_argument("--vol-floor", type=int, default=5_000,
                        help="24h volume floor in USD (R-001)")
    parser.add_argument("--stale-hours", type=int, default=24,
                        help="trade staleness threshold in hours (R-003)")
    parser.add_argument("--notify", action="store_true",
                        help="send the brief via Discord/Telegram if credentials are set")
    parser.add_argument("--dry-run", action="store_true", default=True,
                        help="print brief to stdout instead of sending (default)")
    args = parser.parse_args()

    if not args.once:
        parser.error("only --once is implemented in this release")
    return run_once(args.limit, args.cap_floor, args.vol_floor,
                    args.stale_hours, args.notify, args.dry_run)


if __name__ == "__main__":
    sys.exit(main())

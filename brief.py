"""Builds the short daily brief posted to Telegram/Discord (or printed dry-run).

Each numbered line names a rule id, the endpoint behind the number, and a UTC
timestamp, so every number in the brief is traceable to a source and a moment.
"""
from __future__ import annotations

from typing import Iterable

from rules import RuleResult


def brief_header(run_at: str, screened_candidates: int, dropped: int, flagged: int) -> str:
    lines = [
        "# Solana Pool Guard - Daily Brief",
        f"Run at: {run_at} (UTC)",
        f"Screened: {screened_candidates}  |  Dropped: {dropped}  |  Flagged for review: {flagged}",
        "",
        "Rules: R-001 thin_liquidity (/coins/markets)  R-002 mint_authority_live "
        "(/coins/{id} + solana-rpc)  R-003 stale_trades (/coins/{id}/tickers)",
        "",
    ]
    return "\n".join(lines)


def brief_line(number: int, result: RuleResult) -> str:
    return (
        f"{number}. [{result.rule_id}] {result.name} -> {result.action.upper()}: "
        f"{result.detail} | endpoint: {result.endpoint} | checked_at: {result.checked_at}"
    )


def build_brief(results: Iterable[RuleResult], run_at: str, screened_candidates: int) -> str:
    results = list(results)
    dropped = sum(1 for r in results if r.action == "drop")
    flagged = sum(1 for r in results if r.action == "flag")
    lines = [brief_header(run_at, screened_candidates, dropped, flagged)]
    for index, result in enumerate(results, start=1):
        lines.append(brief_line(index, result))
    lines.append("")
    lines.append("End of brief. Drop = filtered out; Flag = needs on-chain/manual review.")
    return "\n".join(lines)

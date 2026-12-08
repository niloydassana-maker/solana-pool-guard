"""Minimal Solana JSON-RPC client for the pool guard (standard library only).

Calls `getAccountInfo` with `encoding: "jsonParsed"` on an SPL token mint and
extracts the `mintAuthority` field from the parsed account state:

  - `mintAuthority: null`   -> the mint authority is revoked (safe to pass)
  - `mintAuthority: <key>`  -> the mint authority is still live (flag)
  - anything else           -> cannot verify (unknown), never a silent pass

No third-party packages: urllib + json only, matching coingecko.py. The result
is always a structured dict; nothing here raises into the caller.
"""
from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

DEFAULT_SOLANA_RPC_URL = "https://api.mainnet-beta.solana.com"

# jsonParsed labels the token program this way; accept both SPL Token and
# Token-2022 mints because both expose `mintAuthority` in parsed form.
SPL_TOKEN_PROGRAMS = ("spl-token", "spl-token-2022")


def resolve_rpc_url(rpc_url: str | None = None) -> str:
    """Explicit --rpc-url > SOLANA_RPC_URL env var > public mainnet-beta default."""
    return (rpc_url or os.environ.get("SOLANA_RPC_URL") or DEFAULT_SOLANA_RPC_URL).strip()


def _error(mint: str, message: str) -> dict:
    return {"ok": False, "mint_address": mint, "error": message}


def _rpc_post(url: str, payload: dict, timeout: int) -> Any:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "solana-pool-guard/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_mint_authority(mint: str, rpc_url: str | None = None, timeout: int = 20) -> dict:
    """Return structured mint-authority state for `mint`. Never raises.

    Success:
      {"ok": True, "mint_address": mint,
       "mint_authority": None | "<pubkey>", "rpc_url": "<endpoint>"}

    Failure (missing account, network timeout, RPC error, non-SPL/non-parsed
    account, or missing `mintAuthority` field):
      {"ok": False, "mint_address": mint, "error": "<reason>"}
    """
    if not mint or not mint.strip():
        return _error(mint, "empty mint address")
    mint = mint.strip()
    url = resolve_rpc_url(rpc_url)
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getAccountInfo",
        "params": [mint, {"encoding": "jsonParsed"}],
    }
    try:
        body = _rpc_post(url, payload, timeout)
    except Exception as exc:  # noqa: BLE001 - network/JSON faults become reportable state
        return _error(mint, f"rpc request failed: {exc}")

    if not isinstance(body, dict):
        return _error(mint, "rpc response is not a json object")
    rpc_error = body.get("error")
    if rpc_error:
        return _error(mint, f"rpc error: {rpc_error}")

    result = body.get("result")
    if not isinstance(result, dict):
        return _error(mint, "rpc response missing result")
    value = result.get("value")
    if value is None:
        return _error(mint, "account not found on this RPC endpoint")
    if not isinstance(value, dict):
        return _error(mint, "unexpected account payload")

    data = value.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("parsed"), dict):
        return _error(mint, "account data is not jsonParsed SPL data")
    parsed = data["parsed"]
    program = data.get("program") or ""
    if program and program not in SPL_TOKEN_PROGRAMS:
        return _error(mint, f"not an SPL token mint (program={program})")

    info = parsed.get("info")
    if not isinstance(info, dict):
        return _error(mint, "parsed account data has no info object")
    if "mintAuthority" not in info:
        return _error(mint, "mintAuthority field missing from parsed account data")

    authority = info["mintAuthority"]
    if authority is None:
        return {"ok": True, "mint_address": mint, "mint_authority": None, "rpc_url": url}
    if isinstance(authority, str) and authority.strip():
        return {
            "ok": True,
            "mint_address": mint,
            "mint_authority": authority.strip(),
            "rpc_url": url,
        }
    return _error(mint, f"unexpected mintAuthority value: {authority!r}")

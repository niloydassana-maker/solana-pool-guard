"""Offline unit tests for the Solana pool guard.

Covers both verified gaps:
  - Gap A: CoinGecko token info -> platforms["solana"] -> Solana RPC wiring
  - Gap B: R-002 tri-state (pass only on explicit null; unknown on missing data)

Run:  python3 -m unittest discover -s tests -v
      python3 -m pytest tests -q
"""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pool_guard
import solana_rpc
from brief import build_brief
from coingecko import CoinGeckoClient, CoinGeckoError
from rules import R_MINT_AUTHORITY_LIVE, RuleResult, mint_authority_live

MINT = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"
RPC_URL = "https://rpc.example.invalid"


def rpc_ok(authority, mint=MINT):
    return {
        "ok": True,
        "mint_address": mint,
        "mint_authority": authority,
        "rpc_url": RPC_URL,
    }


class MintAuthorityRuleTests(unittest.TestCase):
    """Gap B: the rule must never pass on missing or malformed RPC data."""

    def test_live_authority_flags(self):
        result = mint_authority_live("jup", rpc_ok("9xQeWvAuthorityPubkey"), mint_address=MINT)
        self.assertEqual(result.rule_id, R_MINT_AUTHORITY_LIVE)
        self.assertEqual(result.action, "flag")
        self.assertIn("mint authority active/live", result.detail)
        self.assertIn("9xQeWvAuthorityPubkey", result.detail)
        self.assertIn(f"mint={MINT}", result.detail)
        self.assertIn("solana-rpc", result.endpoint)
        self.assertTrue(result.checked_at.endswith("Z"))

    def test_explicit_null_passes(self):
        result = mint_authority_live("jup", rpc_ok(None), mint_address=MINT)
        self.assertEqual(result.action, "pass")
        self.assertIn("explicitly revoked", result.detail)
        self.assertIn(f"mint={MINT}", result.detail)

    def test_missing_mint_authority_key_is_unknown(self):
        result = mint_authority_live(
            "jup", {"ok": True, "mint_address": MINT}, mint_address=MINT
        )
        self.assertEqual(result.action, "unknown")
        self.assertIn("requires manual check", result.detail)
        self.assertIn("missing mint_authority", result.detail)

    def test_error_result_is_unknown(self):
        result = mint_authority_live(
            "jup",
            {"ok": False, "mint_address": MINT, "error": "account not found"},
            mint_address=MINT,
        )
        self.assertEqual(result.action, "unknown")
        self.assertIn("account not found", result.detail)

    def test_no_rpc_result_is_unknown_not_flag(self):
        result = mint_authority_live("jup", rpc_result=None, mint_address=MINT)
        self.assertEqual(result.action, "unknown")
        self.assertIn("no Solana RPC result", result.detail)

    def test_missing_mint_address_is_unknown(self):
        result = mint_authority_live("bitcoin", rpc_result=None)
        self.assertEqual(result.action, "unknown")
        self.assertIn("no Solana mint address", result.detail)
        self.assertNotIn("mint=", result.detail)

    def test_ok_without_field_is_unknown(self):
        result = mint_authority_live("jup", {"ok": True}, mint_address=MINT)
        self.assertEqual(result.action, "unknown")
        self.assertIn("missing mint_authority", result.detail)

    def test_empty_string_authority_is_unknown(self):
        result = mint_authority_live(
            "jup", {"ok": True, "mint_authority": "   "}, mint_address=MINT
        )
        self.assertEqual(result.action, "unknown")

    def test_custom_endpoint_is_used(self):
        result = mint_authority_live(
            "jup",
            rpc_ok(None),
            mint_address=MINT,
            endpoint="solana-rpc getAccountInfo (jsonParsed)",
        )
        self.assertEqual(result.action, "pass")
        self.assertEqual(result.endpoint, "solana-rpc getAccountInfo (jsonParsed)")

    def test_malformed_dict_is_unknown(self):
        result = mint_authority_live("jup", ["not", "a", "dict"], mint_address=MINT)
        self.assertEqual(result.action, "unknown")
        self.assertIn("malformed", result.detail)

class _FakeResponse:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def mint_payload(authority=None, include_field=True, program="spl-token"):
    info = {"decimals": 6, "isInitialized": True, "supply": "1000000"}
    if include_field:
        info["mintAuthority"] = authority
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {
            "context": {"slot": 1},
            "value": {
                "data": {
                    "parsed": {"info": info, "type": "mint"},
                    "program": program,
                    "space": 82,
                },
                "executable": False,
                "lamports": 1461600,
                "owner": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
                "rentEpoch": 0,
                "space": 82,
            },
        },
    }


class SolanaRpcTests(unittest.TestCase):
    """Gap A: getAccountInfo jsonParsed parsing, every failure path structured."""

    def _fetch(self, payload=None, side_effect=None, **kwargs):
        mock_kwargs = {}
        if payload is not None:
            mock_kwargs["return_value"] = _FakeResponse(payload)
        if side_effect is not None:
            mock_kwargs["side_effect"] = side_effect
        with mock.patch(
            "solana_rpc.urllib.request.urlopen", **mock_kwargs
        ) as urlopen:
            result = solana_rpc.fetch_mint_authority(MINT, rpc_url=RPC_URL, **kwargs)
        return result, urlopen

    def test_null_authority_is_ok_none(self):
        result, _ = self._fetch(mint_payload(None))
        self.assertTrue(result["ok"])
        self.assertIsNone(result["mint_authority"])
        self.assertEqual(result["mint_address"], MINT)
        self.assertEqual(result["rpc_url"], RPC_URL)

    def test_string_authority_is_ok_string(self):
        result, _ = self._fetch(mint_payload("9xQeWvAuthorityPubkey"))
        self.assertTrue(result["ok"])
        self.assertEqual(result["mint_authority"], "9xQeWvAuthorityPubkey")

    def test_missing_field_is_error(self):
        result, _ = self._fetch(mint_payload(None, include_field=False))
        self.assertFalse(result["ok"])
        self.assertIn("mintAuthority field missing", result["error"])
        self.assertEqual(result["mint_address"], MINT)

    def test_account_not_found_is_error(self):
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"context": {"slot": 1}, "value": None},
        }
        result, _ = self._fetch(payload)
        self.assertFalse(result["ok"])
        self.assertIn("account not found", result["error"])

    def test_rpc_error_is_error(self):
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "error": {"code": -32602, "message": "Invalid param: wrongSize"},
        }
        result, _ = self._fetch(payload)
        self.assertFalse(result["ok"])
        self.assertIn("Invalid param", result["error"])

    def test_network_timeout_is_error(self):
        result, _ = self._fetch(side_effect=TimeoutError("timed out"))
        self.assertFalse(result["ok"])
        self.assertIn("rpc request failed", result["error"])

    def test_non_spl_program_is_error(self):
        result, _ = self._fetch(mint_payload(None, program="bpf-loader"))
        self.assertFalse(result["ok"])
        self.assertIn("not an SPL token mint", result["error"])

    def test_non_parsed_data_is_error(self):
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {
                "context": {"slot": 1},
                "value": {"data": ["AQID", "base64"], "owner": "Tokenkeg"},
            },
        }
        result, _ = self._fetch(payload)
        self.assertFalse(result["ok"])
        self.assertIn("not jsonParsed", result["error"])

    def test_env_rpc_url_is_used(self):
        with mock.patch.dict(
            os.environ, {"SOLANA_RPC_URL": "https://env-rpc.example"}, clear=False
        ):
            with mock.patch(
                "solana_rpc.urllib.request.urlopen",
                return_value=_FakeResponse(mint_payload(None)),
            ) as urlopen:
                result = solana_rpc.fetch_mint_authority(MINT)
        request = urlopen.call_args[0][0]
        self.assertEqual(request.full_url, "https://env-rpc.example")
        self.assertTrue(result["ok"])

    def test_empty_mint_is_error(self):
        result = solana_rpc.fetch_mint_authority("   ", rpc_url=RPC_URL)
        self.assertFalse(result["ok"])
        self.assertIn("empty mint address", result["error"])


class FakeCoinGeckoClient:
    def __init__(self, info=None, info_error=None, tickers=None):
        self.info = info
        self.info_error = info_error
        self.tickers = tickers if tickers is not None else []

    def token_info(self, coin_id):
        if self.info_error:
            raise CoinGeckoError(self.info_error)
        return self.info

    def recent_tickers(self, coin_id, per_page=10):
        return self.tickers

class ScreenCandidateIntegrationTests(unittest.TestCase):
    """Gap A: CoinGecko token info -> platforms.solana -> Solana RPC, end to end."""

    def setUp(self):
        self.market = {
            "id": "jupiter-exchange-solana",
            "market_cap": 1_000_000,
            "total_volume": 250_000,
        }

    def test_rpc_null_passes_end_to_end(self):
        client = FakeCoinGeckoClient(
            info={"platforms": {"solana": MINT}},
            tickers=[{"last_traded_at": "2099-01-01T00:00:00Z"}],
        )
        with mock.patch(
            "pool_guard.fetch_mint_authority", return_value=rpc_ok(None)
        ) as fetch:
            results = pool_guard.screen_candidate(
                client, self.market, 50_000, 5_000, 24, RPC_URL
            )
        fetch.assert_called_once_with(MINT, rpc_url=RPC_URL)
        by_rule = {result.rule_id: result for result in results}
        self.assertEqual(by_rule["R-002"].action, "pass")
        self.assertIn(f"mint={MINT}", by_rule["R-002"].detail)
        self.assertEqual(by_rule["R-001"].action, "pass")
        self.assertEqual(by_rule["R-003"].action, "pass")

    def test_live_authority_flags_end_to_end(self):
        client = FakeCoinGeckoClient(info={"platforms": {"solana": MINT}})
        with mock.patch(
            "pool_guard.fetch_mint_authority",
            return_value=rpc_ok("LiveMintAuthorityKey"),
        ):
            results = pool_guard.screen_candidate(
                client, self.market, 50_000, 5_000, 24, RPC_URL
            )
        r002 = next(result for result in results if result.rule_id == "R-002")
        self.assertEqual(r002.action, "flag")
        self.assertIn("LiveMintAuthorityKey", r002.detail)
        self.assertIn(f"mint={MINT}", r002.detail)

    def test_missing_solana_platform_is_unknown_and_skips_rpc(self):
        client = FakeCoinGeckoClient(info={"platforms": {"ethereum": "0xabc"}})
        with mock.patch("pool_guard.fetch_mint_authority") as fetch:
            results = pool_guard.screen_candidate(
                client, self.market, 50_000, 5_000, 24, RPC_URL
            )
        fetch.assert_not_called()
        r002 = next(result for result in results if result.rule_id == "R-002")
        self.assertEqual(r002.action, "unknown")
        self.assertIn("platforms.solana missing", r002.detail)

    def test_token_info_error_is_unknown(self):
        client = FakeCoinGeckoClient(info_error="HTTP 429 rate limited")
        with mock.patch("pool_guard.fetch_mint_authority") as fetch:
            results = pool_guard.screen_candidate(
                client, self.market, 50_000, 5_000, 24, RPC_URL
            )
        fetch.assert_not_called()
        r002 = next(result for result in results if result.rule_id == "R-002")
        self.assertEqual(r002.action, "unknown")
        self.assertIn("CoinGecko token info failed", r002.detail)

    def test_rpc_disabled_is_unknown(self):
        client = FakeCoinGeckoClient(info={"platforms": {"solana": MINT}})
        with mock.patch("pool_guard.fetch_mint_authority") as fetch:
            results = pool_guard.screen_candidate(
                client, self.market, 50_000, 5_000, 24, rpc_url=""
            )
        fetch.assert_not_called()
        r002 = next(result for result in results if result.rule_id == "R-002")
        self.assertEqual(r002.action, "unknown")
        self.assertIn("RPC disabled", r002.detail)

    def test_prefetched_info_is_not_refetched(self):
        class NoFetchClient(FakeCoinGeckoClient):
            def token_info(self, coin_id):
                raise AssertionError("token_info must not be called twice")

        client = NoFetchClient()
        with mock.patch(
            "pool_guard.fetch_mint_authority", return_value=rpc_ok(None)
        ):
            results = pool_guard.screen_candidate(
                client,
                self.market,
                50_000,
                5_000,
                24,
                RPC_URL,
                info={"platforms": {"solana": MINT}},
            )
        r002 = next(result for result in results if result.rule_id == "R-002")
        self.assertEqual(r002.action, "pass")

    def test_market_from_token_info(self):
        market = pool_guard.market_from_token_info(
            {
                "id": "jup",
                "market_data": {
                    "market_cap": {"usd": 1234},
                    "total_volume": {"usd": 56},
                },
            }
        )
        self.assertEqual(market, {"id": "jup", "market_cap": 1234, "total_volume": 56})

class BriefCountsTests(unittest.TestCase):
    def test_header_counts_all_four_actions(self):
        results = [
            RuleResult("R-001", "thin_liquidity", "drop", "cap low",
                       "/coins/markets", "2026-12-08T00:00:00Z"),
            RuleResult("R-002", "mint_authority_live", "flag", "live",
                       "solana-rpc", "2026-12-08T00:00:00Z"),
            RuleResult("R-002", "mint_authority_live", "unknown", "cannot verify",
                       "solana-rpc", "2026-12-08T00:00:00Z"),
            RuleResult("R-003", "stale_trades", "pass", "fresh",
                       "/coins/{id}/tickers", "2026-12-08T00:00:00Z"),
        ]
        brief = build_brief(results, "2026-12-08T00:00:00Z", 2)
        self.assertIn("Screened: 2", brief)
        self.assertIn("Dropped: 1", brief)
        self.assertIn("Flagged for review: 1", brief)
        self.assertIn("Unknown / Manual: 1", brief)
        self.assertIn("[R-002] mint_authority_live -> UNKNOWN", brief)
        self.assertIn("Unknown = could not verify", brief)


class ScreenMarketsCategoryTests(unittest.TestCase):
    def test_default_category_is_solana_ecosystem(self):
        client = CoinGeckoClient(base_url="https://example.invalid/api/v3")
        with mock.patch.object(client, "get", return_value=[{"id": "jup"}]) as get_mock:
            client.screen_markets(per_page=5)
        params = get_mock.call_args[0][1]
        self.assertEqual(params.get("category"), "solana-ecosystem")

    def test_category_none_omits_filter(self):
        client = CoinGeckoClient(base_url="https://example.invalid/api/v3")
        with mock.patch.object(client, "get", return_value=[]) as get_mock:
            client.screen_markets(per_page=5, category=None)
        params = get_mock.call_args[0][1]
        self.assertNotIn("category", params)


if __name__ == "__main__":
    unittest.main()




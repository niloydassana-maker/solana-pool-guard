# Solana Pool Guard

A repo-linkable AI agent for the Superteam Earn **"Long Tail: AI Agents with
Coingecko Data"** track. It screens newly listed Solana assets from CoinGecko's
market screen, drops obvious risks (thin liquidity, stale trades), resolves each
token's Solana mint address from CoinGecko token info, and verifies the mint
authority on-chain against Solana RPC. The result is a short daily brief where
every numbered line carries the rule id, the action taken, the Solana mint
address, the endpoint behind the number and a UTC timestamp - ready to post to
Telegram or Discord.

**Data powered by [CoinGecko](https://www.coingecko.com/en/api).** This project
is not affiliated with CoinGecko; it calls the public v3 API (or the pro API when
a key is configured) and redistributes no market data.

## What the agent does, end to end

1. **Screen** - `GET /coins/markets?category=solana-ecosystem&order=gecko_desc`
   pulls the newest Solana-ecosystem listings. If the category returns nothing,
   the agent falls back to the unfiltered screen and marks non-Solana coins
   `unknown` instead of pretending they passed.
2. **Drop** - R-001 *thin liquidity* (market cap / 24h volume floors) and R-003
   *stale trades* (newest `last_traded_at`) remove obvious risks.
3. **Resolve the mint** - `GET /coins/{id}?localization=false` gives
   `platforms["solana"]`, the SPL mint address for that asset.
4. **Verify on-chain** - `getAccountInfo` with `encoding: "jsonParsed"` against
   the configured Solana RPC reads the mint account's `mintAuthority`.
5. **Brief + notify** - a numbered brief is printed (dry run) or posted to
   Telegram / Discord when credentials are set.

## How CoinGecko data works

| Purpose | Endpoint | Notes |
|---|---|---|
| Solana market screen | `GET /coins/markets?vs_currency=usd&category=solana-ecosystem&order=gecko_desc&per_page=N` | the `category` filter keeps the screen on Solana assets |
| Token info | `GET /coins/{id}?localization=false` | `platforms["solana"]` is the SPL mint address |
| Recent trades | `GET /coins/{id}/tickers?order=descending&per_page=10` | `last_traded_at` per market drives R-003 |

- **No key:** the public demo server `api.coingecko.com` is used. It is rate
  limited, so the client waits out HTTP 429 and retries; pass `--delay 20` to
  `--once` for a fully clean run.
- **With `COINGECKO_API_KEY`:** the pro server `pro-api.coingecko.com` is used
  and the key travels as `x-cg-pro-api-key`. The key is never printed, logged
  or committed (`.env.example` documents variables only).
- Only the three endpoints above are called; no CoinGecko data is stored or
  redistributed.

## How Solana integration works

```
CoinGecko /coins/{id}  ->  platforms["solana"]  ->  Solana RPC getAccountInfo
      (mint address)                                    (jsonParsed)
                                   |
                                   v
                    R-002 mint_authority_live (tri-state)
```

R-002 is deliberately **tri-state**, and only one of the three outcomes can ever
be a pass:

| On-chain state | Action | Meaning in the brief |
|---|---|---|
| `mintAuthority` is explicitly `null` | `pass` | authority revoked |
| `mintAuthority` is a non-empty pubkey | `flag` | authority still live |
| missing account, missing `mintAuthority` field, RPC error, timeout, missing Solana mint or CoinGecko error | `unknown` | manual check required |

`unknown` is not a pass: missing or malformed data can never satisfy the rule
(this replaces an earlier false-pass bug where an empty result silently became
`pass`). `solana_rpc.py` returns structured results - `ok`, `mint_address`,
`mint_authority`, `rpc_url` on success; `ok`, `mint_address`, `error` on failure -
and never raises into the caller. RPC selection: `--rpc-url` >
`SOLANA_RPC_URL` > public default `https://api.mainnet-beta.solana.com`;
`--no-rpc` disables the check and every R-002 becomes `unknown`.

## Rules

| Rule | Name | Actions | Evidence |
|---|---|---|---|
| R-001 | thin_liquidity | drop / pass | market cap or 24h volume below floor (`/coins/markets`) |
| R-002 | mint_authority_live | pass / flag / unknown | `/coins/{id}` `platforms.solana` + `getAccountInfo` `jsonParsed` |
| R-003 | stale_trades | drop / pass / flag | no recent ticker / last trade older than 24h (`/coins/{id}/tickers`) |

## Quick start

```bash
git clone https://github.com/niloydassana-maker/solana-pool-guard
cd solana-pool-guard
cp .env.example .env     # optional: COINGECKO_API_KEY, SOLANA_RPC_URL, Discord/Telegram
python3 pool_guard.py --once --limit 5
```

Standard library only - no `pip install` is required.

## Judge reproduction commands

```bash
# 1. Full screen: CoinGecko solana-ecosystem markets + Solana RPC (jsonParsed)
python3 pool_guard.py --once --limit 5

# 2. One CoinGecko coin -> platforms.solana -> on-chain mint authority
python3 pool_guard.py --coin-id jupiter-exchange-solana

# 3. One Solana mint checked directly on-chain
python3 pool_guard.py --mint JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN

# 4. Offline test suite (30 tests, no network)
python3 -m unittest discover -s tests -v
python3 -m pytest tests -q          # same tests, if pytest is installed
```

Tip for the unauthenticated public API: add `--delay 20` to `--once` to stay
under the per-minute rate limit without any 429s.

## Screenshots (from the live runs below)

![Full screen run - CoinGecko solana-ecosystem + Solana RPC](assets/screenshot_screen.png)

![Targeted mint check - JUP mintAuthority revoked](assets/screenshot_mint_check.png)

![Offline test suite - 30 tests OK](assets/screenshot_tests.png)

## Demo video

[`demo/solana_pool_guard_demo.mp4`](demo/solana_pool_guard_demo.mp4) - 38 s,
1280x720, rendered terminal-only from the captured output of the runs below
(no browser tabs, no desktop, no personal data).

Direct playable links:

- Release asset (v1.0): https://github.com/niloydassana-maker/solana-pool-guard/releases/download/v1.0/solana_pool_guard_demo.mp4
- Raw file: https://raw.githubusercontent.com/niloydassana-maker/solana-pool-guard/master/demo/solana_pool_guard_demo.mp4

Timeline:

- 0:00 what the agent does
- 0:07 `--once --limit 5` - real Solana-ecosystem candidates, R-002 FLAGs
- 0:22 `--mint <JUP mint>` - `mintAuthority` explicitly `null` -> PASS
- 0:28 offline test suite - 30 tests OK

## Real output (`sample_brief.md`)

`sample_brief.md` is the captured stdout of the live run at
`2026-12-08T11:23:08Z` (5 candidates, 4 FLAGs, 1 UNKNOWN, zero 429s). Verbatim
excerpt:

```
Run at: 2026-12-08T11:23:08Z (UTC)
Screened: 5  |  Dropped: 0  |  Flagged for review: 4  |  Unknown / Manual: 1

2. [R-002] mint_authority_live -> FLAG: mint authority active/live: Q6XprfkF8RQQKoQVG33xT88H7wi8Uk1B1CC7YAs69Gi for tether; mint=Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB | endpoint: /coins/tether (token info) + solana-rpc getAccountInfo (jsonParsed) | checked_at: 2026-12-08T11:20:28Z
8. [R-002] mint_authority_live -> UNKNOWN: cannot verify mint authority; requires manual check for solana: no Solana mint address (platforms.solana missing) | endpoint: /coins/solana (token info) + solana-rpc getAccountInfo (jsonParsed) | checked_at: 2026-12-08T11:21:33Z
```

`sample_brief_coin_id.md` is the targeted CoinGecko -> Solana pair check
(`--coin-id jupiter-exchange-solana`): `mintAuthority` for
`JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN` was explicitly `null` -> `PASS` at
`2026-12-08T11:15:12Z`.

## Files

- `pool_guard.py` - agent entry point (screen, verify, brief, notify)
- `coingecko.py` - CoinGecko v3 client (stdlib urllib, 429-aware retry/backoff)
- `solana_rpc.py` - Solana JSON-RPC client (`getAccountInfo` `jsonParsed`)
- `rules.py` - R-001 / R-002 (tri-state) / R-003
- `brief.py` - numbered brief with rule id, action, endpoint, mint, UTC timestamp
- `notify.py` - Discord webhook / Telegram sendMessage / dry-run print
- `tests/test_pool_guard.py` - 30 offline tests (rule states, RPC parsing, wiring, brief counts)
- `sample_brief.md`, `sample_brief_coin_id.md` - captured live outputs
- `assets/` - screenshots embedded above
- `demo/` - terminal-only demo video
- `.env.example` - configuration template (variable names only, no secrets)

## Notes

- Standard library only; Python 3.10+ (uses `X | None` type hints).
- No API keys, emails, RPC keys or personal files are committed; `.env.example`
  documents variable names only.
- **Data powered by [CoinGecko](https://www.coingecko.com/en/api).** This
  project is not affiliated with CoinGecko; it calls the public v3 API (or the
  pro API when a key is configured) and redistributes no market data.
- Submission note: this repository is the deliverable for the Superteam Earn
  Long Tail track. "Submit Now" is human-authenticated.



# Solana Pool Guard

Repo-linkable Solana pool guard agent for the Superteam Earn "Long Tail: AI
Agents with Coingecko Data" track. Screens newly listed coins against Coingecko
data, drops obvious risks (thin liquidity, stale trades), flags coins whose mint
authority may still be live, and posts a short daily brief with its reasons to
Telegram or Discord.

**Submission note:** this repository is the deliverable. Track A submission on
Superteam Earn is human-authenticated (a bot may not submit on the owner's
behalf): open the listing, click "Submit Now" and paste this repo URL before
2026-12-15T23:59:59Z.

## Data sources (Coingecko v3)

| Purpose | Endpoint |
|---|---|
| Megafilter market screen (new coins first) | `/coins/markets?vs_currency=usd&order=gecko_desc&per_page=N` |
| Token info | `/coins/{id}?localization=false` |
| Recent trades | `/coins/{id}/tickers?order=descending&per_page=N` |

Without `COINGECKO_API_KEY` the agent calls the public demo server
`api.coingecko.com`. With a Coingecko Analyst/Pro key it calls
`pro-api.coingecko.com` and sends the key as `x-cg-pro-api-key`.

## Rules

| Rule | Name | Action | Evidence |
|---|---|---|---|
| R-001 | thin_liquidity | drop | market cap or 24h volume below floor (`/coins/markets`) |
| R-002 | mint_authority_live | flag | mint authority still live; CoinGecko does not expose it, so this rule consults Solana RPC (`SOLANA_RPC_URL`) when configured, otherwise flags for manual review |
| R-003 | stale_trades | drop | no recent ticker / last trade older than 24h (`/coins/{id}/tickers`) |

## Run end to end

```bash
# 1. Copy the example env (optional: add COINGECKO_API_KEY / DISCORD_WEBHOOK_URL / TELEGRAM_*)
cp .env.example .env
# edit .env as needed

# 2. Run a single screen against live Coingecko data (dry run: prints brief, no outbound calls)
python3 pool_guard.py --once --limit 20 --dry-run

# 3. Send for real (only if Discord/Telegram credentials are configured)
python3 pool_guard.py --once --limit 20 --notify
```

`--once` runs one screen and exits (suitable for a daily cron). No `pip install`
is required: standard library only.

## Sample brief

See `sample_brief.md` (generated from a live run). Every numbered line shows the
rule id, the endpoint behind the number, and a UTC timestamp:

```
1. [R-001] thin_liquidity -> DROP: market_cap $1,200 < floor $50,000 | endpoint: /coins/markets?... | checked_at: 2026-12-06T01:30:00Z
2. [R-003] stale_trades -> PASS: latest trade 2026-12-06T01:27:57+00:00 (0.1h ago) | endpoint: /coins/{id}/tickers | checked_at: 2026-12-06T01:30:00Z
```

## Files

- `pool_guard.py` — agent entry point (discover, screen, brief, notify)
- `coingecko.py` — Coingecko v3 client (stdlib urllib, retry/backoff)
- `rules.py` — R-001/R-002/R-003 screening rules
- `brief.py` — numbered daily brief with rule id, endpoint, timestamp per line
- `notify.py` — Discord webhook / Telegram sendMessage / dry-run print
- `sample_brief.md` — example output from a live run
- `.env.example` — configuration template

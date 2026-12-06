# Solana Pool Guard - Daily Brief
Run at: 2026-12-06T01:32:02Z (UTC)
Screened: 4  |  Dropped: 0  |  Flagged for review: 4

Rules: R-001 thin_liquidity (/coins/markets)  R-002 mint_authority_live (/coins/{id} + solana-rpc)  R-003 stale_trades (/coins/{id}/tickers)

1. [R-001] thin_liquidity -> PASS: market_cap $873,864,959,913, volume $82,548,217,220 | endpoint: /coins/markets?vs_currency=usd&order=gecko_desc | checked_at: 2026-12-06T01:31:55Z
2. [R-002] mint_authority_live -> FLAG: mint authority not exposed by Coingecko for bitcoin; requires on-chain Solana RPC verification (set SOLANA_RPC_URL) | endpoint: /coins/bitcoin (token info) + solana-rpc getAccountInfo | checked_at: 2026-12-06T01:31:55Z
3. [R-003] stale_trades -> PASS: latest trade 2026-12-06T01:29:58+00:00 (0.0h ago) | endpoint: /coins/{id}/tickers | checked_at: 2026-12-06T01:31:55Z
4. [R-001] thin_liquidity -> PASS: market_cap $172,537,422,704, volume $118,168,598,446 | endpoint: /coins/markets?vs_currency=usd&order=gecko_desc | checked_at: 2026-12-06T01:31:57Z
5. [R-002] mint_authority_live -> FLAG: mint authority not exposed by Coingecko for tether; requires on-chain Solana RPC verification (set SOLANA_RPC_URL) | endpoint: /coins/tether (token info) + solana-rpc getAccountInfo | checked_at: 2026-12-06T01:31:57Z
6. [R-003] stale_trades -> PASS: latest trade 2026-12-06T01:29:58+00:00 (0.0h ago) | endpoint: /coins/{id}/tickers | checked_at: 2026-12-06T01:31:57Z
7. [R-001] thin_liquidity -> PASS: market_cap $164,625,002,504, volume $33,954,083,513 | endpoint: /coins/markets?vs_currency=usd&order=gecko_desc | checked_at: 2026-12-06T01:31:59Z
8. [R-002] mint_authority_live -> FLAG: mint authority not exposed by Coingecko for ethereum; requires on-chain Solana RPC verification (set SOLANA_RPC_URL) | endpoint: /coins/ethereum (token info) + solana-rpc getAccountInfo | checked_at: 2026-12-06T01:31:59Z
9. [R-003] stale_trades -> PASS: latest trade 2026-12-06T01:29:58+00:00 (0.0h ago) | endpoint: /coins/{id}/tickers | checked_at: 2026-12-06T01:31:59Z
10. [R-001] thin_liquidity -> PASS: market_cap $68,766,714,041, volume $26,903,691,268 | endpoint: /coins/markets?vs_currency=usd&order=gecko_desc | checked_at: 2026-12-06T01:32:00Z
11. [R-002] mint_authority_live -> FLAG: mint authority not exposed by Coingecko for usd-coin; requires on-chain Solana RPC verification (set SOLANA_RPC_URL) | endpoint: /coins/usd-coin (token info) + solana-rpc getAccountInfo | checked_at: 2026-12-06T01:32:00Z
12. [R-003] stale_trades -> PASS: latest trade 2026-12-06T01:29:58+00:00 (0.0h ago) | endpoint: /coins/{id}/tickers | checked_at: 2026-12-06T01:32:01Z

End of brief. Drop = filtered out; Flag = needs on-chain/manual review.

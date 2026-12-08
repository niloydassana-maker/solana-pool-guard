# Solana Pool Guard - Daily Brief
Run at: 2026-12-08T11:23:08Z (UTC)
Screened: 5  |  Dropped: 0  |  Flagged for review: 4  |  Unknown / Manual: 1

Rules: R-001 thin_liquidity (/coins/markets)  R-002 mint_authority_live (/coins/{id} + solana-rpc getAccountInfo)  R-003 stale_trades (/coins/{id}/tickers)

1. [R-001] thin_liquidity -> PASS: market_cap $171,845,710,367, volume $54,014,053,893 | endpoint: /coins/markets?vs_currency=usd&order=gecko_desc | checked_at: 2026-12-08T11:20:27Z
2. [R-002] mint_authority_live -> FLAG: mint authority active/live: Q6XprfkF8RQQKoQVG33xT88H7wi8Uk1B1CC7YAs69Gi for tether; mint=Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB | endpoint: /coins/tether (token info) + solana-rpc getAccountInfo (jsonParsed) | checked_at: 2026-12-08T11:20:28Z
3. [R-003] stale_trades -> PASS: latest trade 2026-12-08T11:18:57+00:00 (0.0h ago) | endpoint: /coins/{id}/tickers | checked_at: 2026-12-08T11:20:29Z
4. [R-001] thin_liquidity -> PASS: market_cap $69,383,098,590, volume $17,235,692,221 | endpoint: /coins/markets?vs_currency=usd&order=gecko_desc | checked_at: 2026-12-08T11:20:59Z
5. [R-002] mint_authority_live -> FLAG: mint authority active/live: BJE5MMbqXjVwjAF7oxwPYXnTXDyspzZyt4vwenNw5ruG for usd-coin; mint=EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v | endpoint: /coins/usd-coin (token info) + solana-rpc getAccountInfo (jsonParsed) | checked_at: 2026-12-08T11:21:01Z
6. [R-003] stale_trades -> PASS: latest trade 2026-12-08T11:20:07+00:00 (0.0h ago) | endpoint: /coins/{id}/tickers | checked_at: 2026-12-08T11:21:02Z
7. [R-001] thin_liquidity -> PASS: market_cap $35,805,260,507, volume $3,515,096,347 | endpoint: /coins/markets?vs_currency=usd&order=gecko_desc | checked_at: 2026-12-08T11:21:32Z
8. [R-002] mint_authority_live -> UNKNOWN: cannot verify mint authority; requires manual check for solana: no Solana mint address (platforms.solana missing) | endpoint: /coins/solana (token info) + solana-rpc getAccountInfo (jsonParsed) | checked_at: 2026-12-08T11:21:33Z
9. [R-003] stale_trades -> PASS: latest trade 2026-12-08T11:20:07+00:00 (0.0h ago) | endpoint: /coins/{id}/tickers | checked_at: 2026-12-08T11:21:34Z
10. [R-001] thin_liquidity -> PASS: market_cap $7,234,344,901, volume $582,576,437 | endpoint: /coins/markets?vs_currency=usd&order=gecko_desc | checked_at: 2026-12-08T11:22:04Z
11. [R-002] mint_authority_live -> FLAG: mint authority active/live: BEvTHkTyXooyaJzP8egDUC7WQK8cyRrq5WvERZNWhuah for usds; mint=USDSwr9ApdHk5bvJKMjzff41FfuX8bSxdKcR81vTwcA | endpoint: /coins/usds (token info) + solana-rpc getAccountInfo (jsonParsed) | checked_at: 2026-12-08T11:22:05Z
12. [R-003] stale_trades -> PASS: latest trade 2026-12-08T11:21:10+00:00 (0.0h ago) | endpoint: /coins/{id}/tickers | checked_at: 2026-12-08T11:22:06Z
13. [R-001] thin_liquidity -> PASS: market_cap $5,774,697,146, volume $197,434,417 | endpoint: /coins/markets?vs_currency=usd&order=gecko_desc | checked_at: 2026-12-08T11:22:36Z
14. [R-002] mint_authority_live -> FLAG: mint authority active/live: BCk1GxBKRdoPX3hGXfKxbe6cLENAikuMts9eLxsM7A9S for chainlink; mint=LinkhB3afbBKb2EQQu7s7umdZceV3wcvAUJhQAfQ23L | endpoint: /coins/chainlink (token info) + solana-rpc getAccountInfo (jsonParsed) | checked_at: 2026-12-08T11:22:37Z
15. [R-003] stale_trades -> PASS: latest trade 2026-12-08T11:21:12+00:00 (0.0h ago) | endpoint: /coins/{id}/tickers | checked_at: 2026-12-08T11:22:38Z

End of brief. Drop = filtered out; Flag = mint authority live; Unknown = could not verify, manual check required.

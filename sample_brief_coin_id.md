# Solana Pool Guard - Daily Brief
Run at: 2026-12-08T11:15:13Z (UTC)
Screened: 1  |  Dropped: 0  |  Flagged for review: 0  |  Unknown / Manual: 0

Rules: R-001 thin_liquidity (/coins/markets)  R-002 mint_authority_live (/coins/{id} + solana-rpc getAccountInfo)  R-003 stale_trades (/coins/{id}/tickers)

1. [R-001] thin_liquidity -> PASS: market_cap $666,624,638, volume $37,675,534 | endpoint: /coins/markets?vs_currency=usd&order=gecko_desc | checked_at: 2026-12-08T11:15:12Z
2. [R-002] mint_authority_live -> PASS: mint authority explicitly revoked (null) for jupiter-exchange-solana; mint=JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN | endpoint: /coins/jupiter-exchange-solana (token info) + solana-rpc getAccountInfo (jsonParsed) | checked_at: 2026-12-08T11:15:12Z
3. [R-003] stale_trades -> PASS: latest trade 2026-12-08T11:13:48+00:00 (0.0h ago) | endpoint: /coins/{id}/tickers | checked_at: 2026-12-08T11:15:13Z

End of brief. Drop = filtered out; Flag = mint authority live; Unknown = could not verify, manual check required.

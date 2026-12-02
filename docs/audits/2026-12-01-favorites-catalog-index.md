# Favorites control catalog index: December 1, 2026

Authenticated dashboard verification passed at 00:06 UTC December 2 (December 1 Pacific): Bitcoin detailed research loaded populated cohorts. API logs show 339,822 decoded bytes / 78,042 wire bytes / one bot. The previous combined folder exceeded 9 MB. All 75 regular Favorites bots were running. Historical-report degradation remains separately visible.

## Internal database evidence

Use the existing Render worker Web Shell, not an expanded external database allowlist. Read-only transactions with a three-second statement timeout measured the actual catalog SELECT on the existing running instance b9dpb. No table data or role privileges were changed.

The existing unique idempotency-key index returns 602 controls but visits 22,266 neighboring history keys because the database collation places them in the range. EXPLAIN ANALYZE: 18,879 shared buffer hits, no disk reads in this warm sample, 77.625 ms execution. The table has approximately 4,626,701 live rows. This confirms unnecessary work on every catalog poll; it does not establish that every observed five-second timeout has the same sole cause. A forced generic prepared plan also uses the same broad unique-index range, rather than a sequential scan.

Three control-read timeouts were logged from 23:04 through 00:06 UTC. Each correctly blocks new entries pending a complete fresh configuration read. The 23:20:15 suspension restored all 75 bots at 23:20:18. No router recovery or Render server_failed/server_restarted events were found in that window. Memory at 00:05 was 396,627,970 bytes (18.5% of 2 GiB).

## Fix and operator boundary

A small partial B-tree index contains only exact demo/shadow/bot/ controls. Install it explicitly with tools/install_shadow_catalog_index.py --apply using the existing database-owner internal URL at its hidden prompt in a Render shell. Never grant DDL to runtime roles or put owner credentials in environment variables or command history. The runtime role was verified not to own the table and not to have public-schema CREATE permission.

Installation uses CREATE INDEX CONCURRENTLY, a dedicated autocommit connection, a two-second lock timeout, a 120-second statement timeout and 16 MiB maintenance memory. No research, financial, control or settlement rows are rewritten. Existing invalid or differently defined indexes fail closed for operator review; the tool never drops or rebuilds them automatically. This operator index is intentionally outside transactional application migrations, whose current runner cannot execute concurrent index creation.

The application query retains exact namespace selection, complete-catalog overflow detection, and all paused/retired controls. A literal exact-prefix predicate makes the new partial index available even to generic prepared plans. Other namespaces retain their existing parameterized path. The existing deployed custom-plan query can use the new index without restarting the worker; verify this before calling the optimization active. Keep [skip render] in the merge title to preserve uninterrupted trading. The literal-predicate source change will enter running workers at their next necessary code deployment; do not claim it is already loaded into the old process.

## Verification required

Hosted PostgreSQL coverage creates the index concurrently, verifies idempotent installation and generic-plan index selection, checks all 602 seeded controls remain visible and all 6,000 seeded history rows remain stored, then cleans up only disposable test data/index. Local unit coverage checks that invalid index definitions and runtime ownership failures perform no DDL. Before production installation, hosted checks must pass.

After installation: capture the old deployed query's EXPLAIN ANALYZE, compare all selected control IDs before/after, confirm index validity/size, and compare buffer traffic and latency. Recheck actual control-read interruptions and trading activity over an extended workload. Discovery queue backpressure and optional historical-report scans remain separate outstanding work.

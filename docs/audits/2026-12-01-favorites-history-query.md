# Historical report aggregation optimization

Internal, read-only profiling compared the current API financial aggregation with a flat-record variant against the same live snapshot/current-cycle/revision/reset parameters. Original: 2,502.87 ms, 54 rows. Flat record: 251.39 ms, 54 rows. Result digest identical: 2181ef0361ba111c6618ef8d570fdcb84f796bbe81382e31e7b98e294191e807. This is a paired live sample, not a peak-load or long-duration guarantee.

The original query repeatedly extracts monetary/quality fields from potentially large JSONB reports across five window rows. Project the required fields once using jsonb_to_record, materialize only those flat text fields, and then aggregate. Retain the original historical predicates, current-cycle overrides, source rows, parameter order, numeric/boolean casts, revision checks, quality exclusions and financial loss inclusion. Text projection preserves short-circuit casts for legacy current-cycle validity/revision fields. No cache, history truncation or new financial approximation is introduced.

Regression coverage uses large report bodies and checks losses, fees, separate quality metrics, reset/snapshot boundaries, current-cycle overrides, old revisions, 1H/6H/24H windows, null denominators and full-history short-circuit behavior. Existing hosted financial reconciliation tests remain required. Local dashboard/history transport checks pass; actual PostgreSQL checks and live API deployment/owner verification are pending.

This is API-only read-path work. Keep [skip render] in the merge title and manually deploy only the API after checks pass. The existing processing run must continue. The API deployment also loads PR #379's literal catalog-predicate guard; the worker already benefits from the installed index through its old custom plan. Verify historical-report degradation actually clears, and check period-performance SQL separately if it remains delayed.


## Deployed behavior and source-filter follow-up

PR #380 passed 2,253 API/PostgreSQL tests and merged as 7ad83e9e78299c621e328e5a555b370361531e72. API-only deploy dep-dc7pm6rm8hqs73d7sue0 became live December 2 at 04:15:15 UTC. The signed-in dashboard still reported delayed history: the new API instance sgtmj logged a financial_metrics cancellation at 04:15:37. Later successful financial reads took 2.6-4.6 seconds, with another five-second cancellation at 04:20:10. Financial reconciliation on successful reads remained zero difference. A successful warm internal profile and hosted checks were not sufficient proof of resolution.

Read-only profiling from the ACTUAL API instance confirmed the same database, public research_job relation, existing catalog index, no row-level-security filter, work_mem 6617 kB and 16,061 reports in the legacy range. An eight-second bounded EXPLAIN ANALYZE also canceled. The SQL still extracted ticker/time directly from the full JSON source before projecting the financial fields.

A further variant projects flat text fields through a lateral record before both historical filtering and per-window aggregation. It completed in 2,041.53 ms on the API role, returning the same 54 rows and digest 2181ef0361ba111c6618ef8d570fdcb84f796bbe81382e31e7b98e294191e807. Preserve original parameter order/types, time/reset boundaries, current-cycle override logic and lazy casts. Guard non-object legacy JSON with an empty record so original null-field behavior remains intact; do not mutate or delete those stored values. Only flat fields enter the materialized window input.

Follow-up hosted regression checks and API deployment are required. Keep processing running and retain its memory/rate/eligibility/fencing safeguards. Post-catalog-index control-read checks remained clear through 04:14 UTC; continue the longer verification window. No new scheduled monitoring was created.


## Heap access follow-up (December 2 UTC / December 1 Pacific)

PR #381 passed hosted CI and merged as 8f6e99351a3978669e7e970957258aa7793d111b. API-only deploy dep-dc7pvid9el5s738snlp0 became live at 04:35:19 UTC. Its first financial query still canceled at five seconds, with another cancellation at 04:40:07. Do not treat the report delay as resolved by #380 or #381.

On the actual API role, the deployed query took 6,025.34 ms under an eight-second read-only diagnostic ceiling. Removing the legacy-object guard still took 4,539.33 ms; removing compatibility handling would not provide adequate headroom. Both returned the unchanged 54-row digest 2181ef0361ba111c6618ef8d570fdcb84f796bbe81382e31e7b98e294191e807.

The database estimates ONE row for the legacy key range, versus 16,061 actual rows. A count/storage scan with the default index plan exceeded three seconds. The report payloads occupy 20,092,349 bytes total, maximum 1,331 bytes per row; a large payload is not required for this failure. Report rows are scattered across 14,431 heap blocks. With enable_indexscan disabled only inside the diagnostic transaction, PostgreSQL used Bitmap Heap Scan / Bitmap Index Scan with zero lossy pages. The complete financial query returned identical results in 1,099.83 ms. A subsequent bitmap count took 420.843 ms (8,351 shared hits / 6,311 reads). These samples implicate severely underestimated, scattered heap access, as well as JSON work, rather than proving any universal latency guarantee.

The follow-up wraps only the financial query in a transaction-local planner scope that allows bitmap/sequence access. It restores the previous enable_indexscan setting on success, and transaction/savepoint rollback restores it on query failure. It changes no timeouts, source rows, financial predicates, eligibility, database privileges or durable records. Regression checks cover the actual bitmap plan, financial semantics, failure recovery, existing off settings and subsequent pool reuse. No global planner setting is changed.

At 04:34 UTC, API provider events contained no server_failed/server_restarted in the checked 24-hour window. Current API memory samples at 04:20-04:30 were 229-256 MB of 512 MiB; the preceding instance had been 349-439 MB. Processing had no provider crashes/internal router recoveries since 23:04:30 and no control-read suspensions in the 03:56:30-04:34 window. Cloudflare staging metrics at approximately 04:30 showed zero CPU-limit failures/Worker exceptions in 2.64k invocations over 24 hours, P99 CPU 3.78 ms, with 120 upstream API 5xx responses tracked separately. This is staging evidence, not an account-wide or extended-duration acceptance claim.

Hosted checks, API-only deployment and actual deployed response validation remain required for the planner follow-up. Dashboard browser inspection encountered CDP timeouts after reload; API logs independently confirmed the remaining financial-query cancellation. Preserve the processing run and do not create scheduled monitoring.

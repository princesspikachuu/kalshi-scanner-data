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

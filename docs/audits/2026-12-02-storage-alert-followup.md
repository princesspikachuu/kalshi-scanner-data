# Storage and email alert follow-up — December 2, 2026

## Existing email delivery

The user selected the existing email alert destination. Read-only dashboard inspection confirmed workspace Notification Destination = Email and Default Service Notifications = Only failure notifications. Processing srv-dbhcqr0473hc739kj4pg inherits Use workspace default (Only failure notifications). No configuration change was necessary or saved. The deleted Codex recurring monitor remains off.

Render documents email support for a running service becoming unhealthy: https://render.com/docs/notifications. This verifies configuration, not inbox delivery or a one-to-one guarantee for every short-lived OOM/server_failed event. No intentional crash or test email was generated. The overlapping-lookback/event-ID evaluator in tools/favorites_worker_alerts.py still has no continuous replacement runner. Native webhooks support server_failed, but require a Pro workspace or higher (https://render.com/docs/webhooks); do not upgrade or introduce cost to obtain them.

## Storage measurements and isolation

Provider dashboard: 88.47% of the existing 15 GB disk used, autoscaling disabled. PostgreSQL logical size was 11,889,698,483 bytes, then 11,891,910,323 during preview. Logical size and provider physical usage are different measurements; passing the existing 12 GB logical guard does not establish physical/WAL headroom.

Largest measured relations: research_job total 8,942,149,632 bytes (heap 4,172,472,320; indexes 1,378,369,536); research_dataset total 1,351,368,704; collection_page 445,038,592; raw_archive 304,660,480; research_campaign_work 277,192,704. Estimates, samples and exact relation sizes must not be confused with complete historical event counts.

The existing isolated collector rtndb runs commit 32b01b1fa00b337c1310278e272f39e534e38b4b. Its held-retention configuration, execution context and dedicated scoped role checks passed using its already-configured private maintenance URL. No active retention advisory lease was found. Processing has no maintenance URL, preserving role isolation. No new grants, credentials, external database access or paid resources were introduced.

The deployed run_held_worker catches errors, prints held_retention_stopped with only the exception class, closes resources, then parks until stopped. An alive process therefore does not establish functioning archive maintenance. The original stopping exception was not recovered from available logs; do not attribute it to a particular guard or restart blindly.

## Read-only verification

One bounded CLI preview (one page, raw size 100 / packed size 2) ran with PostgreSQL default_transaction_read_only and R2 write credentials removed from the child environment. It scanned 102 rows, selected one eligible row and archived/deleted zero. This is not an eligibility census or complete pass.

Using an existing manifest and the existing verification helper, a separate read-only diagnostic successfully read and verified an R2 archive containing all 100 original records, manifest created 2026-11-15T03:37:41.359693+00:00. No original event payload, object key or credential was printed. This proves that one sample is readable; it is not a complete archive audit or current write permission test.

The current R2 overview showed 656.59k objects / 3.29 GB and no billable usage. Current monthly operation headroom and storage class still need verification before enabling writes under the no-cost constraint. No archive/reclaim execution, SQL deletion, database restart, VACUUM FULL or trading-worker restart occurred in this follow-up.

## Outstanding acceptance work

Diagnose the stopped maintenance path with sanitized stage/reason diagnostics; verify current physical/WAL and R2 operation headroom before any bounded lossless archival. Detect parked maintenance independently of process crashes. Complete an event-ID-based external delivery path without recreating the removed Codex schedule or raising hosting cost. Confirm actual inbox delivery non-disruptively. Preserve all observations, finance, settlements, safety gates and eligibility rules; LIVE remains disabled.

## Parked-maintenance observability fix

The follow-up change adds source-owned execution stages, the existing sanitized failure classifier (no arbitrary exception text), and a specific logical-capacity guard reason. After resources close, failed held retention emits held_retention_parked every 300 seconds and remains parked until shutdown. This adds no database query, R2 request, reclamation retry or trading execution. It preserves the existing error hold and lease behavior.

The offline evaluator accepts archive_retention_expected=true only when its caller explicitly collects the isolated collector's logs. Parked/stopped maintenance raises tier 2, stale telemetry (>660 seconds) or preview-only evidence raises tier 1; a fresh successful execute-cycle receipt resolves the signal. Default callers are unchanged. These signals are evaluated separately from provider server_failed events.

Local focused validation: 23 tests passed, one disposable-PostgreSQL test skipped locally. Coverage includes repeated parked status without I/O, stop handling, secret redaction, failure stage, lease loss, no automatic reclaim retry, stale telemetry, preview not proving execution, and recovery transitions. Production deployment remains gated: deploying the held collector with its currently enabled archive flag would resume writes, so publishing this code alone must not be described as an active production monitor or resolved storage incident.

## Approved bounded production trial

The user explicitly approved a single bounded trial, capped at 100 raw and two packed diagnostic rows older than 24 hours, retaining complete originals in private R2 before exact SQL removal. Continuous cleanup remains off. The refreshed Render dashboard showed 88.51% physical storage usage. The R2 account overview showed current billing period November 27–December 27: 43 Class A / 76 Class B operations, 3.29 GB stored, $0 billable usage; bucket default class Standard. The sole lifecycle rule aborts unfinished multipart uploads after seven days; no completed-object expiration rule was configured. These observations clear R2 headroom for this small trial, not unlimited archival.

The trial ran in an independent, nice-19 diagnostic process on the isolated collector's existing image and existing scoped credential. It validated held-worker settings and the scoped role, acquired the existing advisory lease exclusively, rechecked configuration/lease before work, previewed one page and executed exactly one page. No new grants, credentials, persistent loop or trading-worker restart was introduced.

Preview: 102 keys scanned, one eligible row. Execution: one packed source row / two original diagnostic events archived; 1,415 source JSON bytes / 1,329 compressed archive bytes. The scoped SQL fence committed the manifest and removed the exact source row after verified readback. Logical database size changed from 11,895,408,307 to 11,895,416,499 bytes (+8,192); this is NOT physical disk reclamation and does not resolve storage growth.

An independent read-only postcheck read the committed manifest (created 2026-12-02T17:48:29.395329+00:00), verified the complete archive again, confirmed both original events, zero matching source rows remaining, and zero active retention leases after the trial. No financial, trading-control or settlement records were selected or changed. A quoting error in the first postcheck caused a Python SyntaxError before any code executed; the corrected read-only postcheck succeeded. The trial was not repeated.

PR #387: https://github.com/princesspikachuu/kalshi-scanner-data/pull/387. Exact code head 96954b101b732dc94ef30ca638e59ddb42cd56d3 passed hosted validation https://github.com/princesspikachuu/kalshi-scanner-data/actions/runs/46934340959 including 2,257 API/PostgreSQL tests, focused statistics, alert evaluator and gateway/browser checks. Merged with [skip render]; the new parked-status logging is not yet deployed to the held collector and the external evaluator still has no continuous replacement runner. The original historical parking failure remains unidentified; the currently working one-page path does not establish why it stopped or authorize unattended resumption.

Processing health through 17:42 UTC: no provider server_failed/server_restarted since December 1 23:04:30, no router recovery or deferred control read in the 17:00–17:42 check; five-minute memory samples 527,118,340–528,060,400 bytes (~24.6% of 2 GiB), unchanged instance b9dpb. Longer soak, peak traffic, actual email delivery and stable database growth remain outstanding acceptance requirements.

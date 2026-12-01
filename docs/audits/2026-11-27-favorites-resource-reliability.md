# Regular High Probability Favorites resource and reliability audit

All times below are Pacific unless marked UTC. Scope is regular Favorites in DEMO, its dashboard, and shared infrastructure required to preserve its observations and operation. Traceability is through PR #365, the Render Deploys and Events views, and the Cloudflare Worker metrics and monitor pages.

## Live baseline

| Signal | Observed before changes |
| --- | --- |
| Render worker failures | 97 `server_failed` events with `oomKilled` and a 2 GiB limit, November 18–20. Latest at 11:14:30 p.m. November 20. One restart became available in roughly one second, between memory samples. No further failure observed through the November 27 investigation. |
| Render memory | On November 27, 2,074 of 2,089 half-minute processing-worker samples exceeded 75%. Peak was 96.16% at 12:42 p.m. Discovery reported a continuous memory-pressure pause, even with an empty input queue. Research worker used about 80 MiB of 512 MiB and showed no failure events in the incident window. |
| Peak attribution | The Python process stayed near 1.81 GB RSS through the Render peak. Multipart backup hit its 1 GiB staging budget in the `shadow_bots` scope after staging 15,517 rows. Identical failures recurred roughly every five minutes. This timing implicates backup work during the container peak. Existing data does not establish the amount due to PostgreSQL client buffers, file cache or the base Python heap. |
| Status publishing | About 12.5 MB uncompressed and 3.3 MB stored per publication, approximately every five seconds. Logged preparation around 150–167 ms and writes around 137–397 ms in the sampled late-afternoon window. Financial checkpoints were separate and around 14.4 MB uncompressed in the sampled earlier window. |
| Cloudflare | `pocket-analytics-staging` recorded **612 `exceededCpu`** outcomes and roughly 5.2k invocations over the dashboard's last seven days. Both other Workers showed zero invocations and zero CPU failures in that view. A late-November 27 24-hour view showed 24 CPU failures across 226 staging invocations. Staging settings showed no Cron triggers and disabled invocation logs. The custom November 22–24 PST view showed zero CPU failures, so the precise November 23 email period and individual endpoint attribution remain unreconciled. |

## Findings and fixes

- **Backup scans:** The multipart query used a collation-sensitive indexed range without a literal prefix predicate. `demo/shadow/bot-performance-history/` and related keys can sort inside the `demo/shadow/bot/` range and feed minute-by-minute history back into each mutable-control backup. Apply `starts_with` to the bounded SQL scan and the matching audit census. The existing upper-tail guard, consistent transaction, R2 full readback, previous receipts and source history remain in place. The disposable PostgreSQL regression puts a neighboring history row inside a widened range and verifies that both backup modes under test capture only the declared namespace and leave the history row in PostgreSQL. Render's external DB route is private. Compare the next successful backup's scope count and verify its root through the existing receipt process before concluding this accounts for the entire spike.
- **Market discovery and fees:** The 30-second series/event metadata and 60-second per-market feed authorization checks already refuse stale entries, but the raw rows and three sets of per-key locks could outlive their markets indefinitely. Evict expired values and release locks as soon as their last active caller or waiter exits. No additional fee requests are issued by expiry itself. Same-series and same-event requests still share verified reads, and zero-maker-fee checks still cover the whole eligibility interval.
- **Market data and engines:** PR #285 already bounded print deduplication to the valid replay overlap, and PR #259 removed redundant evidence aggregation. Both are ancestors of the observed staging revision. There is one shared feed. Existing idle/paused engine checks skip hot book and clock fan-out except for exposure and finalization. Existing expiry maintenance releases closed depth, keeps unsettled positions and moves completed accounting to durable aggregates. There is no evidence that pending settlement caused the November 27 sampled peak. PR #247 overlaps subscription fan-out, PR #124 overlaps checkpoint scheduling, PR #125 overlaps fee refresh and PR #157 overlaps diagnostic batching. None was merged by this audit. The open PRs #361, #363 and #364 own trading discovery changes and remain separate.
- **Repeated state and database work:** Release the old derived dashboard snapshot at publication completion so it cannot coexist with the next full build. Financial checkpoints, status precision and the existing report cadence are preserved. Sample cgroup charge, anonymous memory and file cache alongside process RSS at the existing pipeline log cadence. These measurements distinguish the next backup/cgroup spike from long-term process retention. No changes to archived records, worker roles, subscriptions, instance plans or admission thresholds.
- **Cloudflare:** Keep the existing origin-authenticated workspace stream and extend its bounded, byte-preserving strategy to the regular Favorites folder research response. The API publishes a route-specific contract marker after constructing the existing validated shape. Older API versions continue through the existing gateway validation, and other routes cannot opt in using this marker. Pause automatic dashboard polling in hidden tabs and refresh as soon as the tab becomes visible. Observability on the staging Worker enables invocation logs and keeps traces disabled. Cloudflare runs the gateway and static UI. Render continues to own authenticated database reads, settlement and paper execution.

## Verification and alert ownership

- The source checkout is based on deployed processing revision `0fdfee5`. PR #365 stages the changes on `build/google-auth-foundation` after API/PostgreSQL and one-contract Favorites checks. Confirm Render worker and API revisions independently. The staging Cloudflare workflow checks the published asset bytes against the release commit. Keep all real-order and parked-strategy controls in place.
- `tools/favorites_worker_alerts.py` is an independent evaluator. It uses separate Render event, memory and operational log evidence, with a one-hour minimum event lookback and 15 minutes of overlap after the last complete poll, deduplication by event ID, and no advance for failed event pages. A sampled memory incident escalates at 90% and 95%, or after 30 minutes above 75%. It flags a missing worker heartbeat, a persistent discovery break, stale books for active markets, overdue regular Favorites settlements, and sustained low submissions or fill activity with available evidence. One live read-only evaluation caught tier-two memory pressure and a 29-minute discovery interruption. The recurring Render check is a local Codex heartbeat every ten minutes, independent of the Render worker process. Local scheduling depends on the Codex host being available.
- The pre-existing Favorites Worker Alerts chat reports only the processing worker and activated after the crash burst. Its newer “zero new crashes” messages agree with the checked event history. Its threshold-crossing-only summaries can remain quiet for many hours during an open incident. The new heartbeat covers the escalation and crash signals. Review or retire the older schedule from its own chat if duplicate notices become noisy.
- Cloudflare's enabled native monitor **Money Tree staging Worker CPU limit** checks `events.workersInvocations` for `scriptName = 'pocket-analytics-staging'` and `status = 'exceededCpu'` every minute and emails the account owner. It is independent of Render and does not require deployment of the code changes. For automated reads from outside Cloudflare, use Workers Metadata Read-Only scoped to staging plus Account Analytics Read for the account-scoped Analytics SQL API. The active dashboard session was sufficient for the audit and native monitor. Report request route and `invocationType` from new invocation logs when available. No historical logs can be recovered for intervals with logging disabled.
- A local Node replay exercised 40 requests through each path against the same 1,085,889-byte load of 75 synthetic Favorites bots and checked a SHA-256 digest on every response. Mean local process CPU was 12.13 ms on the old parse path and 2.35 ms on the streaming path. Local measurements include Node stream handling and are not Cloudflare runtime quantiles. A production edge comparison still requires post-release metrics, comparable dashboard traffic and route-level evidence.

## Acceptance still to verify

Compare equal pre/post market windows and at least one overnight period and scheduled backup cycle. Require sustained memory below 70%, measured peak headroom, new Render crash count, regular discovery admissions and fresh books, attempt and actual fill counts, overdue versus vendor-pending settlements, and independent historical outcome/statistical agreement. Require the native Cloudflare monitor to continue running, route attribution for residual failures, and zero CPU-limit outcomes under comparable normal load. A successful short release or synthetic replay does not certify that sustained targets are met.

## Release and test evidence

- PR #365 passed the one-contract Favorites check and the hosted API suite with PostgreSQL. The exact head hosted run executed 2,239 API tests, plus gateway, owner-policy and four Render alert regression tests. The Windows local API run also executed 2,239 tests with platform test shims and skipped 361 database/platform-dependent tests. The hosted suite supplied the PostgreSQL coverage.
- An isolated 60,000-market rollout simulated 3 hours and 20 minutes of fee metadata churn at five markets per second. Traced live heap was 49.48 MB before and 0.30 MB after. Retained series/event lock keys went from 60,001 to zero between calls. CPU in the traced, mocked-provider run was 8.52 seconds before and 15.42 seconds after. This measures synchronization and cleanup overhead without real REST/SQL and is not a whole-worker RSS guarantee.
- The existing offline feed profile replayed 10,000 sequenced updates across 28 synthetic books, excluding provider and audit I/O. It completed in 0.69 local seconds with profiling enabled. `Engine.handle`, the strategy step, fee preparation, and `Book.apply` were the main timed functions. Posted settlement and financial correctness are covered by the hosted tests and need a live comparison under market activity.
- `3321c907908176ba9e760be0524e135ec28e0793` shipped to the Render staging API and Cloudflare staging Worker. Render API deployment `dep-dc53a3mi0phs73c81j5g` completed at 5:58:25 p.m. with readiness HTTP 200 and direct `/auth/me` denial HTTP 403. Cloudflare's dedicated release run `46095651296` verified four live asset files against that revision and reported Worker version `927f97bd-4471-4f4b-b247-2f4f47f64df4`.
- The older legacy GitHub workflow independently published the same staging Worker and then failed its unauthenticated root sign-in probe with HTTP 403. PR #366 removes that duplicate staging publication and keeps the old legacy publisher restricted to its separate `main` target. The dedicated staging publication checks and authentication tests remain. The failing legacy smoke did not establish a regression in authenticated access. The desktop browser could not independently verify the native authenticated Money Tree tab because its URL could not be safely resolved.
- Immediately before release, regular Favorites reported 6,283 distinct verified outcome IDs from 74,884.12 cohort contracts, of which 73,272.09 were settled. It reported 75 running Favorites bots, zero active/fresh books during the memory pause, zero five-minute submissions and fills, and no expired pending settlements in the sampled window. These are comparison statistics, not source row checksums.
- PR #366 passed both exact branch jobs after merge. Processing deploy `dep-dc53fnojo6nc73ccps1g` went live at 6:10:45 p.m. on commit `c5378e28c5d320c16350c9baa23775cbf2f744a5`. The replacement took the existing paper-execution lock by 6:12:55 p.m. Both the staging API and edge retained their denial boundaries. Live unauthenticated Favorites research returned HTTP 401 and the disallowed staging order route returned HTTP 404.
- At 6:14:01 p.m. the new worker published a verified, independently discoverable R2 backup. It staged 726 controls in 3,982,170 bytes, including 602 literal shadow bot controls, compared with the previous failed attempt at 1,073,719,995 staged bytes and 15,517 total records. The new receipt was fresh. The fix leaves neighboring historical records and old backup receipts in place.
- By 6:16:05 p.m. regular Favorites reported 37 DEMO submission attempts, fills across 10 distinct events in the rolling five-minute observer, eight distinct additional verified outcomes (6,283 → 6,291), and no pending expired Favorites settlements. Venue confirmation logs recorded eight final results queued to the audited consumer. The 73,272.09 pre-release settled cohort contracts advanced to 73,290.10. These logs report observed data and `real_orders_enabled=false`.
- During the initial active run, cgroup use rose during warm-up from about 196 MB to 782 MB (36.4% of 2 GiB). Near the first settlement window, the new counters showed most of the increase as anonymous resident memory, with file cache around 12 MB. The backup-query fix is verified independently and does not establish which remaining runtime allocations account for the full post-start rise. Continue to compare samples through multiple market windows; do not infer the steady-state limit from the startup reading.

## November 30 follow-up: continued low activity and perceived crashes

- Before the next release, the original worker still charged roughly 1.75 GB (82% of its 2 GiB limit). Memory-based discovery admission remained a real interruption despite the earlier backup and cache fixes. Those fixes did not satisfy the sustained-memory acceptance target.
- PR #367 isolates large durable checkpoint and status allocations on one reused `paper-durability` thread instead of distributing those allocations across the shared provider I/O pool. It preserves context propagation, serialized state mutation and the cancellation fence that waits for database completion. Allocator retention across pool threads is a hypothesis for remaining resident growth, not yet a proven complete explanation. Exact source head `334597ba279ee2d5a5962a8f127252f0a1e7e30c` passed hosted API/PostgreSQL workflow `46516965745`; merge is `d2fc5340bb8e0ce722231d768800a9633fabd350`.
- A manual deployment `dep-dc6ur7l9fdbs738u3fu0` was followed by automatic deployment `dep-dc6ut7qjnfac73b9mqqg` of the same merge. The latter became live at 21:47:26 UTC; active worker instance is `hcstx`. This duplicate rollout was avoidable: leave subsequent checks-pass releases to automatic deployment. The event query from 21:40 UTC through 21:57 UTC returned no `server_failed` or `server_restarted` events. Deployment replacement is separate from a crash.
- At 21:57 UTC Render charged 298,467,330 bytes (13.9%) to the active instance. At 22:00:15 UTC the application reported 318,234,624 cgroup bytes (14.8%) and 318,504,960 RSS bytes, with 284,618,752 anonymous bytes and 11,411,456 file bytes. This is only an early post-start observation, not an overnight or steady-state result. Intermittent backlog admission pauses still occurred around 0.56–0.58 estimated queue seconds and cleared on subsequent samples; do not relax the safety thresholds to manufacture activity.
- Regular Favorites at 21:57:21 UTC had 75 running bots and 40 active markets, all 40 with fresh books. Rolling five-minute quote telemetry at 21:57:51 UTC recorded 130 submitted orders, 45 orders receiving their first fill, and 21 distinct first-filled events. The 21:59:24 UTC sample recorded 118 submissions, 40 first-filled orders and 19 events; at 22:00:25 UTC it recorded 83, 34 and 18 respectively. These overlapping windows must not be added together or treated as independent outcome counts. Actual DEMO execution has resumed, but this does not establish expected coverage across every category or sustained activity.
- Settlement polling at 21:59:32 UTC retained one regular Favorites market pending for 3,572 seconds. Its venue status was `closed`, with `venue_not_final` returned on the latest polls. Preserve the pending position and await authoritative final settlement; elapsed time alone cannot authorize payout.
- The nine async durability regressions passed again locally. Native Windows cannot import Linux `resource`; this local rerun supplied an import-only resource shim with dummy peak-RSS telemetry. It verifies cancellation, failure acknowledgement, state fencing and responsiveness, not memory behavior. The Linux hosted suite remains the PostgreSQL/platform validation.
- Cloudflare sign-in now reaches a security-key verification prompt. Post-release Cloudflare CPU counts and route attribution remain unverified until that authentication step is completed. No credentials, permissions or paid plan were changed. Open scanner PRs #361/#363/#364 and dashboard PR #359 remain separate; #363 changes weather eligibility and is outside this audit's preserve-eligibility constraint.

Still required: an extended active-worker memory run through multiple rollover/settlement and backup cycles, a comparable activity/coverage baseline, historical reconciliation, and current Cloudflare invocation CPU/error evidence. Do not mark the audit complete based on these short healthy samples.

## Authenticated Cloudflare follow-up, November 30

The last-24-hour staging metrics at approximately 14:03 Pacific showed 62 invocations, zero exceeded-CPU outcomes, and 21 uncaught exceptions on version `927f97bd`. Traffic is too sparse to certify normal-load CPU acceptance. CPU median was 16.45 ms and P90 45.95 ms; zero recorded CPU-limit failures does not mean all invocations were below 10 ms. Observability showed paired fetch/error records for the 21 exceptions (42 error log events), all visible failures on `/api/demo/shadow/research-folder/favorites`. The exception was `RangeError: body limit` at `apps/gateway/index.mjs:33`, including 11:18:35 Pacific. This is an independently observed dashboard failure, distinct from a Render process crash.

The Favorites detail response still sent accumulated research as raw JSON through a 2 MiB wire limit. The proposed follow-up negotiates the same gzip/base64 plus SHA-256 transport already used by the dashboard workspace. Compression runs on Render; the edge streams bytes without JSON parsing, compression or aggregation; the browser verifies length and digest before accepting evidence. The 2 MiB edge wire limit remains. The browser's existing 8 MiB decoded budget remains. Oversized origin responses fail cleanly with HTTP 503 before starting a response stream. Small uncompressed responses remain compatible. No rows, observations, statistics, trade gates or financial records are changed. Larger decoded research will still require pagination if it outgrows the existing dashboard budget.

The new browser-to-edge regression failed before the implementation and passed after. A Python fixture carrying 3,240,209 decoded bytes compressed to 10,883 wire bytes and round-tripped every research field with matching SHA-256; this highly repetitive fixture is not a production compression ratio. Local gateway tests passed 72/72, folder UI tests 91/91 and workspace/transport Python tests 15/15. Windows UI harness execution required normalizing CRLF source text to LF in-memory because the existing import-stripping regex expects LF; Python required the previously documented resource import shim. Hosted Linux/PostgreSQL validation and actual API/edge release verification are required before declaring the follow-up deployed.

At 22:06:17 UTC the unchanged trading worker charged 337,321,984 cgroup bytes (15.7%). The 22:06:33 UTC rolling five-minute observer reported 96 submissions, 22 first-filled orders and eight first-filled events. This extends the observation window, but remains short-run evidence.

### Follow-up release checkpoint

- PR #368 merged as `8ce608731c6431b8f5d7c5b25211f85ed797d5e3` after exact-head hosted workflow `46523863662` passed all 2,242 API tests with PostgreSQL, including the endpoint compression negotiation regression. The new browser-to-gateway integration and existing authentication/transport tests passed in hosted Linux as well.
- API deployment `dep-dc6v9f15efls73cen7t0` became live at 22:13:14 UTC. `/health/ready` returned 200 and direct `/auth/me` returned 403. No migration files changed relative to its previous deployed source.
- Dedicated Cloudflare release `46524632758` succeeded, publishing version `e53d7f28-87bb-483d-91d6-62a400a4d39e`. Its existing four-file static verification passed. Those four files do not include the changed `demo-client.mjs`; an independent desktop HTTP read returned 403 and the browser blocked direct navigation to that module. Do not describe this as independent exact-byte verification of the changed client. Authenticated rendered-UI validation remains required.
- The merge's `[skip render]` marker prevented an unrelated processing-worker restart; Render recorded `commit_ignored` at 22:12:34 UTC. The worker retained its ongoing instance and PR #367 runtime. At 22:14:18 UTC it reported 349,433,856 RSS bytes (16.3%), a transient backlog-based discovery pause, 104 five-minute submissions, 20 first-filled orders and six first-filled events. No failure/restart events were returned in the 21:40–22:10 UTC check.
- A second native Cloudflare monitor, **Money Tree staging Worker exceptions**, is enabled alongside the CPU monitor. It checks staging `events.workersInvocations` with `status = 'exception'`, threshold at least one over a minute, every minute, one-hour repeat, owner email destination. Monitor ID `d556a88fa4fc445a8a433ef6aa7fed01`. Its query preview succeeded; delivery under a real future exception remains untested. No plan or paid resource changed.
- Current scanner samples include hourly crypto listings rejected by existing quote rules, daily weather outside its configured entry window, and sampled sports events not live. They do not establish that the outstanding crypto-sleep PR #361 is the cause of the current sampled no-admission cycles. Do not merge that stale-base change or PR #363's eligibility expansion simply to increase counts.
- Cloudflare authentication is restored. Money Tree has a separate Google sign-in boundary in the in-app browser. Until the owner signs in there, production research decoded/wire sizes, digest verification and rendered evidence cannot be confirmed; if the decoded payload exceeds the existing 8 MiB dashboard budget, implement lossless pagination rather than dropping historical evidence or declaring the transport fix sufficient.

### Signed-in verification and remaining gateway omissions

After owner Google sign-in, the detailed regular Favorites price/time matrix rendered, including Crypto 15m evidence for all nine configured bots and 8,818 cohort observations. These are cohort appearances, not distinct independent events. The frontend decoder only publishes downloaded research after its length and SHA-256 checks pass. API logs at 22:17:18 UTC confirmed all 75 bots, 7,517,625 decoded bytes and 1,761,191 wire bytes. This verifies the deployed compression path; it also shows limited remaining payload headroom. The worker remained on the same instance, charging 413,458,432 cgroup bytes (19.3%) at 22:17:21 UTC; the long-run target is still under observation.

The rendered restart panel still said `Restart count unavailable`. The existing `/demo/shadow/restarts` and `/demo/shadow/portfolio-snapshot` GET endpoints were absent from the gateway allowlist. A new gateway regression reproduced HTTP 404 before the route fix. Allow only these exact existing reads through the same owner-authenticated proxy, preserve upstream authentication failures, and deny POST/unknown suffix routes. The restart count includes acquired worker starts from deployments/router recoveries and is not a count of Render OOM events; independent `server_failed` monitoring remains necessary.

The proposed follow-up also removes `wide_events` only from the regular Favorites detail response **after** exact held-return derivation. No browser module reads that field; detailed tables consume the derived per-event outcomes/returns, while wide/single tables consume independent worker summaries already in the workspace. The original fill-level source remains in durable state. A regression proves exact held cost/net computation occurs before omission, all other derived fields are identical and the original input is unchanged. This is a projection of duplicate internal calculation inputs, not truncation of market coverage or historical source data. Post-release response-size and rendered-table comparisons are still required.

Deployment verification is extended to include `demo-client.mjs` alongside the four existing frontend asset comparisons. Local gateway tests pass 73/73 and Python transport tests 16/16; hosted checks and release verification for this follow-up remain pending.

An authenticated Cloudflare invocation at 14:20:27 Pacific returned HTTP 200 and `outcome=ok` for Favorites research, but reported **74 ms CPU / 1,349 ms wall time**. Thus zero recent CPU-limit failures does not certify the 10 ms target. The follow-up uses the documented Workers `FixedLengthStream` primitive for known-length authenticated dashboard responses, enforcing both overflow and premature EOF without a JavaScript callback per chunk. The API declares its exact serialized wire length separately from decoded length; older origins/runtime environments retain the existing counted fallback. Dashboard fetches request HTTP identity encoding because the envelope is already gzip-compressed, and responses select manual encoding to avoid redundant runtime encoding. See Cloudflare's [FixedLengthStream](https://developers.cloudflare.com/workers/runtime-apis/streams/transformstream/), [Fetch compression behavior](https://developers.cloudflare.com/workers/runtime-apis/fetch/) and [Response encodeBody](https://developers.cloudflare.com/workers/runtime-apis/response/) references. Gateway regressions test exact bytes, underflow and overflow for both dashboard routes. Actual Workers runtime and deployed CPU measurements remain required.

### Final November 30 deployment verification

- PR #369 merged as `7f960f9714b062d51c151c5489662bb9190e433b`. Exact-head workflow `46526827599` passed 2,243 API tests with PostgreSQL, alongside gateway/browser checks. Local gateway suite passed 74 tests. An isolated official Wrangler/workerd run transferred exactly 1,760,032 bytes through the real native `FixedLengthStream`; both one-byte underrun and overrun produced interrupted-response errors. The local server and synthetic fixtures were removed afterward.
- API deployment `dep-dc6vhpvavr4c73bvme60` became live at 22:32:03 UTC. Edge release `46527666758` published version `271c05aa-4533-426d-acaa-bf159bee3707`, with all **five** frontend asset byte comparisons passing against the merge SHA. The unchanged processing worker recorded `commit_ignored` instead of restarting.
- At 22:32:51 UTC, the API served 75 regular Favorites bots in 6,927,211 decoded / 1,596,959 wire bytes. The earlier raw response was about 7.52 MB / 1.76 MB encoded. Data continued evolving between samples, so this is an observed reduction rather than an exact same-snapshot ratio. The browser rendered all nine Crypto 15m bots and 8,860 cohort observations, versus 8,818 in the earlier view; no research-download error appeared. Original source records and the independently published wide/single summaries remain intact.
- The signed-in restart panel now reports **2**, with `Rolling 24h · includes deployments`; the previous unavailable state is resolved. These starts are distinct from Render `server_failed` evidence. No failure/restart event was returned for the processing worker in the 21:40–22:34 UTC check. All current regular Favorites bots remain running and other strategy groups remain paused.
- The first sampled research invocation on the completed API/edge combination returned HTTP 200, `outcome=ok`, **1 ms CPU / 1,413 ms wall time**. A sampled main workspace invocation returned HTTP 200, `outcome=ok`, **2 ms CPU / 3,777 ms wall time**. An earlier invocation during the edge/API transition still cost 52 ms; do not mix rollout samples into the final-version comparison. The displayed one-hour invocation-log view showed 140 successes and zero errors. These are directly observed samples, not sustained P90/P99 or an overnight load certification.
- At 22:34:25 UTC the continuously running worker charged 498,802,688 cgroup bytes (23.2% of 2 GiB); it had risen from startup and is not established as a steady-state plateau. The 22:34:19 UTC rolling observer reported 118 submissions, 23 first-filled orders and 13 first-filled events over five minutes. At 22:35:20 UTC quality telemetry reported 6,691 distinct verified outcomes, 52 timestamped verified outcomes in the last hour, 74,757.17 settled cohort contracts and zero unverified-entry contracts. These aggregate counters are not independent database row checksums; older unknown-time outcomes still make some rolling counts lower bounds.

Acceptance remains open for overnight/extended worker memory accumulation and representative-load CPU/error distributions. Detailed research remains a growing dataset; its finite decoded/wire budgets still require eventual lossless pagination if growth exhausts the recovered headroom. Preserve source history instead of truncating it. The recurring crash/memory/discovery/activity evaluator and separate native Cloudflare CPU/exception monitors remain the detection paths while those checks continue.

## User-directed continuation after removing the schedule

At 22:39 UTC the user requested deletion of the scheduled task. Automation `money-tree-render-reliability-alerts` was deleted successfully. Do not recreate it or interpret this as permission to schedule a replacement. The native Cloudflare CPU/exception monitors were not changed; the Render evaluator can still be run manually in this audit.

The settlement alert's use of `overdue` was stronger than the available evidence justified. Public venue records independently agree with the worker: `KXINXU-26NOV30H1600-T7354.9999` is closed with an empty result and no settlement timestamp; `KXTEMPCHIHS-26NOV3017-T39.99` is determined with result `no`, no settlement timestamp and a 3,600-second post-determination settlement timer. Worker polls continue successfully. These are pending authoritative venue finalization, not evidence that the consumer has missed an available final result. Preserve final-settlement requirements and do not invent payouts. Kalshi's [settlement FAQ](https://help.kalshi.com/en/articles/13823821-market-faqs) distinguishes trading close from final settlement and describes potentially multi-hour waits for official results.

At 22:39:56 UTC cgroup memory was 509,296,640 bytes (23.7%), with 52 active/fresh regular Favorites markets and 170 expired retained markets. The rise continues despite the lower initial footprint, so the dedicated durability executor is not yet certified as the complete fix. The next profiling step adds aggregate CPython allocated-block/GC counters and GNU malloc system/free/mmap totals across **all** allocator arenas at the existing process-metrics cadence. It uses read-only `malloc_info` into a temporary in-memory stream, frees that stream, and logs only fixed-size numeric totals; no object traversal, snapshots of private data, forced GC, heap trimming, allocator tuning or new background task. [malloc_info](https://man7.org/linux/man-pages/man3/malloc_info.3.html) covers secondary arenas unlike `mallinfo2`; [open_memstream](https://man7.org/linux/man-pages/man3/open_memstream.3.html) supports the temporary buffer. These counters separate rising live allocations from free memory retained by the allocator, while acknowledging that direct CPython mmap arenas are not all represented by glibc totals.

Local CPython live-object growth/release validation passed. Actual Linux/glibc validation, diagnostics overhead and deployed attribution remain pending. This instrumentation requires a worker code rollout; that rollout is for diagnosis, not a restart claimed as a memory fix.
# November 30 allocator retention experiment

The deployed all-arena profiler observed 21 glibc arenas, 215,945,216 bytes of
arena system allocation and 132,998,891 bytes of free chunks at 23:17:58 UTC.
Python allocated blocks were approximately stable at 1.44 million over the last
two samples; this identifies retained allocator capacity, not proof that all
remaining memory growth is allocator fragmentation.

PR #371 Linux CI run 46535684369 compared identical 3,000-market JSON pages over
16 threads and four synchronized rounds. Both children processed all 64 pages
with identical SHA256. Default versus MALLOC_ARENA_MAX=2: 17 versus 2 arenas;
quiescent RSS 61,677,568 versus 49,377,280 bytes; free chunks 18,471,683 versus
8,050,193 bytes; peak RSS unchanged at 113,147,904 bytes; wall 0.550 versus 0.520
seconds; CPU 0.719 versus 0.678 seconds. These synthetic timings are observations,
not a performance gate or production load guarantee. GC is forced only in this
offline experiment. The processing Blueprint records the candidate setting;
live configuration and post-deploy arena/memory/trading verification remain
pending until explicitly recorded below. No market limits, eligibility changes,
hosting-plan changes or LIVE trading changes are included.

## Verified allocator deployment (November 30)

PR #370 instrumentation passed Linux CI (including native secondary-thread
allocation/release checks) and was deployed as 65006a23. PR #371 then passed
2,246 API tests, PostgreSQL regressions, gateway/browser checks and Blueprint
schema validation in run 46536536804. A second isolated benchmark reproduced
the reduction: RSS 62,689,280 to 46,383,104 bytes with identical page count and
SHA256, unchanged peak RSS and no observed CPU/wall regression.

Immediately before rollout, the live profiler recorded 39 arenas, 314,765,312
system bytes and 245,349,099 free chunk bytes at RSS 492,265,472 (23:32:08 UTC).
Merged commit 2cbb2ade used `[skip render]`; the Render environment API then
merged only `MALLOC_ARENA_MAX=2`, with `replace=false`, into the processing
service. This automatically triggered exactly one configuration deploy,
`dep-dc70eu7lot8c73cc1du0`, live at 23:32:50 UTC. No extra manual deploy.
The replacement instance `lpg94` acquired the execution lock and reported ready
at 23:34:52, with first pipeline telemetry at 23:35:28.

Actual telemetry verifies **two arenas**. RSS was 289,665,024 at 23:35:58,
289,832,960 at 23:36:58 and 316,178,432 at 23:37:29, with 19,637–30,947 inputs
per 30-second sample and approximately 0.40–0.48 CPU cores. Favorites cumulative
generated orders advanced 145,293 to 145,410; positions continued to change.
These are generated orders, not an asserted number of fills. Real orders stayed
disabled. No `server_failed` or `server_restarted` event was returned in the
checked rollout window. Initial low memory after a rollout is not proof of
sustained improvement; extended warm memory and peak workload verification,
plus complete financial and market coverage reconciliation, remain outstanding.

The requested Codex scheduled task remains deleted; no replacement schedule was
created. Native Cloudflare CPU and exception monitors remain enabled. Render
event-aware evaluator code remains available, but deleting its scheduled runner
means that runner no longer supplies unattended Render alerts.

## Follow-up observation and settlement alert interpretation

At 23:47 UTC the same two-arena instance had processed 552,086 inputs across
24 telemetry samples since 23:35:28, including the 23:45 market rollover.
RSS plateaued near 327 MB before a rollover high of 344 MB (16% of 2 GiB);
the latest queue sample returned to zero. This is a 12-minute observation,
not overnight acceptance. No crash/restart event appeared in the checked window.
Regular Favorites evidence and settled cohort quantities continued advancing;
these counters do not by themselves certify whole-history reconciliation.

Authenticated Cloudflare Metrics isolated the active version 271c05aa:
56 invocations with zero errors in its available deployment history. The recent
one-hour subset had nine invocations, zero CPU-limit failures or exceptions,
CPU P50 1.65 ms and P90/P99 3.34 ms. The small sample and older rollout samples
must not be mistaken for representative high-load acceptance. The 21 exceptions
in the all-version 24-hour view belonged to the older 927f97bd version.

The offline Render evaluator formerly treated any held market 30 minutes after
close as a consumer backlog, even with successful `venue_not_final` polls.
It now distinguishes sampled polling errors/unknown evidence from venue waiting.
A confirmed settlement must remain queued for the same sampled market for five
minutes before a processing-backlog signal. Venue waiting produces a separate
review signal after 12 hours; this is not a payout deadline or proof of fault.
Evidence is explicitly limited to the oldest examples, not every held market.
No payout, venue finality requirement, scheduled task or hosted worker changes.

## Confirmed missed hourly crypto discovery (November 30, 16:40 Pacific)

The allocator instance remained running over an hour: 365 MB RSS, two arenas,
approximately 0.40–0.45 CPU, and no Render crash events. Provider memory samples
from 23:55–00:40 UTC were 348–353 MB. Latest five-minute regular Favorites
telemetry recorded 83 submitted orders and first fills on 19 events, with all
75 regular bots running and real orders disabled. This establishes continued
activity, not whole-history financial or full opportunity coverage acceptance.

A distinct discovery defect is now demonstrated: at 00:37 UTC KXBTCD had a
73,359-second retry and matching persisted discovery wake, and KXETHD a matching
scheduled sleep. Independent public bounded listings at approximately 00:41
returned complete single pages: Bitcoin 268 rows / 188 current-window markets /
10 two-sided quotes; Ethereum 340 / 300 / 6. The Treasury comparison returned
zero rows. Two-sided quotes alone do not establish fee-verified eligibility.
The old future-entry hint suppresses later newly listed crypto opportunities.

Reconcile existing PR #361 into the current staging base, retaining its nine
configured crypto-series scope. Clear persisted crypto sleep hints and prohibit
new crypto entry-window sleeps. Also remove an ordinary retry timestamp ONLY
when it exactly equals the removed sleep hint; preserve genuine retries and
shared provider cooldowns. Noncrypto scheduling, listing pagination, price/time
eligibility, fee verification, funding, risk and authoritative settlement gates
remain unchanged. Focused tests cover all nine hints, unrelated retries/wakes,
and discovering a newly eligible current-hour market after a future listing.
Hosted CI and actual post-deploy discovery/fill/resource verification are required.

### Hourly crypto recovery deployed and first BUY fill verified

PR #374 reconciled #361 with the additional exact retry-alias correction.
Current-head CI 46547598760 passed all 2,246 API/PostgreSQL tests plus gateway,
browser and Blueprint checks; both merged-commit runs 46548446358/46548456529
passed. Merge 1f8016c2 deployed automatically once as
`dep-dc71ltqjnfac73fl8p20`, live at December 1 00:56:35 UTC (November 30 Pacific).
No manual duplicate rollout. New instance `q6qc5` acquired the exclusive lock
and reported ready at 00:58:42, then emitted pipeline telemetry at 00:59:14.

Both Bitcoin and Ethereum logged `available_for_selection`, retry zero and no
discovery wake. The first scan saw only future markets; after the hourly rollover,
crypto scans at 01:00:43 and 01:01:09 respectively found 300/188 current-window
markets, 10/13 price candidates and one fee-verified admission each. Quote and
fee rejections remained enforced. At 01:01:51 a committed audit explicitly
recorded a new Bitcoin hourly BUY FILL for the current-hour market. This verifies
restored discovery through a durable fill, not every eligible opportunity or an
authoritative final outcome for that new fill.

The previous allocator instance ran approximately 80 minutes, ending near
386 MB RSS (18% of 2 GiB), two arenas and queue zero without a detected crash.
Replacement RSS at 01:02:15 was 330,911,744 bytes, with two arenas and 0.30 CPU.
No `server_failed` or `server_restarted` event appeared during the checked rollout.
Extended warm load with renewed hourly coverage and eventual venue-final
settlement of the new fills remain outstanding. The requested scheduled task
stays deleted; all other strategies and LIVE trading stay disabled.

## December 1 dashboard restart reconciliation and local fix

The dashboard restart count includes acquired worker fences, including
deployments and same-process router recoveries; it is not a Render crash count.
At approximately 22:38 UTC, six starts remained in the rolling 24-hour window:
three deployment starts and three internal recoveries. The earlier count of
eight included two additional November 30 deployment starts at 21:45/21:49 UTC,
which subsequently aged out. The current instance did not change.

Internal router recovery events at December 1 01:59:05, 16:17:33 and 17:34:51 UTC
all show KeyError in ExperimentSuite.prepare, line 368, followed approximately
five seconds later by new worker-start markers. Empty Render server_failed and
server_restarted event lists therefore did not establish uninterrupted trading
execution. The earlier read-only report overlooked these internal recoveries.

The local regression reproduces the same KeyError after flat regular Favorites
cleanup deletes an expired order while retaining its delayed cancel. Proposed
fix retires only pending actions referencing the removed terminal order IDs and
restores heap ordering. Other-market delayed actions, wallet cash and original
audit records remain intact. Reproduction fails on the old path and passes with
the change; 31 related local tests pass using the Windows resource shim.

The GitHub connector returned HTTP 403 with "Your account was suspended" on
December 1. The user then explicitly requested publishing through their personal
account and completed GitHub's ordinary device authorization. The CLI verified
that account's legitimate repository push permission; the suspended connector
is not used for publishing. The local change was reconciled with staging.
Hosted Linux/PostgreSQL CI and deployment remain pending until recorded.

The offline alert evaluator now separately detects `trading_router_recovery`,
deduplicating log IDs (timestamp fallback) without requiring a Render failure.
Regression coverage includes multiple same-instance recoveries, repeated
overlapping inputs and no false classification as provider crashes. No new
scheduled task, LIVE, financial, cost or eligibility changes are included.


### December 1: research download growth and bounded UI requests

API logs at 22:49 UTC show `favorites_research_oversize`: 9,097,699 decoded bytes exceed the existing 8,388,608-byte safety boundary. Cloudflare recorded upstream 5xx separately from CPU failures. This is an API payload failure, not evidence of a Render process crash.

The regular Favorites overview already receives complete category matrices in the workspace collector summaries. Stop downloading all 75 bots raw event evidence on every poll. Fetch complete raw research only for open individual market cards, with serialized requests and a 30-second refresh interval. Select the requested bot before held-return derivation and serialization; retain owner authentication, identifier validation, wire/decoded caps and compressed response checksums. Preserve the legacy full-folder endpoint for compatibility. Historical storage and trading eligibility are unchanged. Failed refreshes explicitly label retained detail as previously loaded.

Reproduction: a synthetic three-bot 9.3 MB folder returns 503, while each complete 3.1 MB bot response succeeds through the existing gzip/base64 transport (4,371 wire bytes for this compressible fixture). All source values remain unchanged. This synthetic compression ratio does not represent production data. Local verification: 25 API tests (Windows resource-module shim), 92 strategy UI tests (in-memory CRLF normalization), and 74 gateway/client tests. UI coverage includes refresh failure, request serialization, and cancellation of queued requests for closed cards. Hosted Linux suite and deployed API/UI verification remain required.

Processing PR #376 is live on instance `b9dpb` since 23:04:31 UTC; no `trading_router_recovery` logs were found through 23:18 UTC. This short interval does not prove extended stability. Remaining investigation includes discovery backpressure/read cooldown and optional financial-history query timeouts. API must deploy before the new frontend. Use `[skip render]` to avoid restarting the processing worker for this read-path-only release.


Research request follow-up: a fake-clock test reproduced an immediate repeat request when a response takes longer than the 30-second interval. Start the next retry/refresh interval at completion (including failures), so a slow API cannot turn open cards into continuous polling. API PR #377 passed 2,249 hosted Linux API tests and seven worker-alert tests; API deploy `dep-dc7led49v7es73ehu5a0` targets commit `286275a8d2cc787408474e39d913d6bcfcf830ce`. Automatic frontend run `46769433869` was canceled during publication to sequence the API first; publication and exact five-asset verification must be rerun after the API is live.

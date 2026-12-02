"""Decode flat financial fields before both source filters and window aggregation.

Only flat text fields are materialized. Existing numeric/boolean casts remain
inside their original predicates and aggregates. Non-object legacy values keep
the old null-field behavior rather than failing record expansion.
"""
from contextlib import contextmanager


@contextmanager
def report_scan_plan(connection):
    """Avoid scattered heap reads for the severely underestimated report range.

    Keep this local to the financial read. A nested transaction restores the
    previous setting on failure; successful reads restore it explicitly before
    releasing their savepoint. Pool users and other dashboard queries retain
    their original planner settings.
    """
    with connection.transaction():
        previous=connection.execute('SHOW enable_indexscan').fetchone()['enable_indexscan']
        connection.execute('SET LOCAL enable_indexscan=off')
        yield
        connection.execute("SELECT set_config('enable_indexscan',%s,true)",(previous,))


FINANCIAL_METRICS_SQL = """WITH history AS (
    SELECT decoded.*,true AS reported FROM research_job j
    CROSS JOIN LATERAL jsonb_to_record(
        CASE WHEN jsonb_typeof(j.progress)='object' THEN j.progress ELSE '{}'::jsonb END
    ) AS decoded(ticker text,bot_id text,bot_revision text,"at" text,data_valid text,
        gross_profit text,total_fees_paid text,net_realized_pnl text,
        winning_contracts text,closed_contracts text)
    WHERE j.idempotency_key>='demo/shadow/report/' AND j.idempotency_key<'demo/shadow/report/zzzz'
    AND NOT (decoded.ticker=ANY(%s::text[]))
    AND (decoded."at")::numeric<=%s AND (decoded."at")::numeric>=%s),
    r AS MATERIALIZED (
        SELECT bot_id,bot_revision,"at" AS observed_at,data_valid,gross_profit,
            total_fees_paid,net_realized_pnl,winning_contracts,closed_contracts,reported
        FROM history
        UNION ALL
        SELECT decoded.bot_id,decoded.bot_revision,decoded."at" AS observed_at,
            decoded.data_valid,decoded.gross_profit,decoded.total_fees_paid,
            decoded.net_realized_pnl,decoded.winning_contracts,decoded.closed_contracts,false
        FROM jsonb_each(%s::jsonb) e
        CROSS JOIN LATERAL jsonb_to_record(
            CASE WHEN jsonb_typeof(e.value)='object' THEN e.value ELSE '{}'::jsonb END
        ) AS decoded(ticker text,bot_id text,bot_revision text,"at" text,data_valid text,
            gross_profit text,total_fees_paid text,net_realized_pnl text,
            winning_contracts text,closed_contracts text)),
    windows(period,seconds,full_history) AS (VALUES ('account',NULL::integer,true),
        ('all',NULL::integer,false),('1H',3600,false),('6H',21600,false),('24H',86400,false))
    SELECT bot_id AS bot,period,
    count(*) FILTER(WHERE reported AND (data_valid)::boolean) AS cycles,
    count(*) FILTER(WHERE reported AND NOT (data_valid)::boolean) AS excluded_cycles,
    coalesce(sum((gross_profit)::numeric),0)::text AS gross_profit,
    coalesce(sum((total_fees_paid)::numeric),0)::text AS fees,
    coalesce(sum((net_realized_pnl)::numeric),0)::text AS net_realized_pnl,
    (100*sum((winning_contracts)::numeric)/nullif(sum((closed_contracts)::numeric),0))::text AS win_rate,
    coalesce(sum((gross_profit)::numeric) FILTER(WHERE reported AND (data_valid)::boolean),0)::text AS quality_gross_profit,
    coalesce(sum((total_fees_paid)::numeric) FILTER(WHERE reported AND (data_valid)::boolean),0)::text AS quality_fees,
    coalesce(sum((net_realized_pnl)::numeric) FILTER(WHERE reported AND (data_valid)::boolean),0)::text AS quality_net_realized_pnl,
    (100*sum((winning_contracts)::numeric) FILTER(WHERE reported AND (data_valid)::boolean)/
     nullif(sum((closed_contracts)::numeric) FILTER(WHERE reported AND (data_valid)::boolean),0))::text AS quality_win_rate
    FROM r CROSS JOIN windows
    WHERE (full_history OR %s OR (bot_revision)::integer=coalesce((%s::jsonb->>(bot_id))::integer,-1))
    AND (seconds IS NULL OR (observed_at)::numeric>=%s-seconds)
    GROUP BY bot_id,period"""

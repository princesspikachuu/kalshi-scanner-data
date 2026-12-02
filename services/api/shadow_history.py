"""Lossless aggregation with one flat record before the window product.

Materialize only the flat text fields; keep numeric/boolean casts in their
original filtered expressions so legacy nulls and lazy revision checks retain
the existing semantics. Full report documents never enter the window product.
"""
FINANCIAL_METRICS_SQL = """WITH history AS (
    SELECT progress AS p,true AS reported FROM research_job
    WHERE idempotency_key>='demo/shadow/report/' AND idempotency_key<'demo/shadow/report/zzzz'
    AND NOT ((progress->>'ticker')=ANY(%s::text[]))
    AND (progress->>'at')::numeric<=%s AND (progress->>'at')::numeric>=%s),
    r AS MATERIALIZED (SELECT decoded.bot_id,decoded.bot_revision,decoded."at" AS observed_at,
    decoded.data_valid,decoded.gross_profit,decoded.total_fees_paid,decoded.net_realized_pnl,
    decoded.winning_contracts,decoded.closed_contracts,src.reported
    FROM (SELECT * FROM history UNION ALL SELECT value,false FROM jsonb_each(%s::jsonb)) src
    CROSS JOIN LATERAL jsonb_to_record(src.p) AS decoded(bot_id text,bot_revision text,"at" text,
        data_valid text,gross_profit text,total_fees_paid text,net_realized_pnl text,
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

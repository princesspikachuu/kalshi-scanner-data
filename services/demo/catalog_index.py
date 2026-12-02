"""Explicit operator-only concurrent index; never called by trading runtime."""
INDEX='research_job_demo_bot_catalog'
PREDICATE="starts_with(idempotency_key, 'demo/shadow/bot/'::text)"
CREATE="""CREATE INDEX CONCURRENTLY research_job_demo_bot_catalog
ON public.research_job USING btree (idempotency_key)
WHERE starts_with(idempotency_key, 'demo/shadow/bot/')"""


def inspect(connection):
    row=connection.execute("""SELECT i.indisvalid,i.indisready,
        pg_get_indexdef(i.indexrelid),pg_get_expr(i.indpred,i.indrelid)
        FROM pg_index i WHERE i.indexrelid=to_regclass(%s)""",
        ('public.'+INDEX,)).fetchone()
    if row is None:return dict(index=INDEX,state='missing')
    valid,ready,definition,predicate=row
    if (not valid or not ready or predicate!=PREDICATE or
        'ON public.research_job USING btree (idempotency_key)' not in definition):
        raise ValueError('Catalog index exists but is invalid or has a different definition; operator review required')
    return dict(index=INDEX,state='ready')


def install(connection):
    if not connection.autocommit:raise ValueError('Concurrent index requires a dedicated autocommit connection')
    state=inspect(connection)
    if state['state']=='ready':return state
    owns=connection.execute("""SELECT pg_has_role(current_user,relowner,'USAGE')
        FROM pg_class WHERE oid='public.research_job'::regclass""").fetchone()
    if not owns or not owns[0]:raise ValueError('Use the existing database owner; do not expand runtime-role permissions')
    connection.execute(CREATE,prepare=False)
    return inspect(connection)

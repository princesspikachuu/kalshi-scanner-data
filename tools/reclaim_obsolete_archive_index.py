"""Owner-only, reversible index/maintenance cleanup; no historical row deletion.

Run in the explicitly held Render collector. The existing owner URL is entered
without echo and is retained only for this process. Default mode is read-only.
"""
import argparse
import getpass
import json
import os
import psycopg
from psycopg.rows import dict_row

INDEX='research_job_shadow_archive_candidates_v1'
LEASE=723741933
PREDICATE="""((status = 'succeeded'::text) AND
    (idempotency_key >= 'demo/shadow/event/'::text) AND
    (idempotency_key < 'demo/shadow/event/zzzz'::text) AND
    (NOT (progress ? 'archive'::text)))"""
KINDS=('FAVORITE_STAT_DECISION','FAVORITE_ENTRY_DECISION','FAVORITE_REPEAT_OPPORTUNITY',
       'FAVORITE_ENTRY_COHORT','FAVORITE_TRIAL_QUALITY','SCALPER_OBSERVATION_BATCH')
REPLACEMENT_PREDICATE=(PREDICATE[:-1]+" AND ((progress ->> 'event'::text) = ANY (ARRAY["
                       +', '.join("'"+kind+"'::text" for kind in KINDS)+"])))")
OPTIONS=('autovacuum_vacuum_scale_factor=0.02','autovacuum_vacuum_threshold=1000',
         'autovacuum_analyze_scale_factor=0.02','autovacuum_analyze_threshold=1000',
         'autovacuum_vacuum_cost_limit=100','autovacuum_vacuum_cost_delay=5')
TUNE='ALTER TABLE public.research_job SET ('+', '.join(OPTIONS)+')'
DROP='DROP INDEX CONCURRENTLY public.'+INDEX


def held_environment(env):
    expected=dict(WORKER_ROLE='collector',COLLECTION_ENABLED='false',
                  MT_STORAGE_RECOVERY_HOLD='true',RUNTIME_DB_PROFILE='research',
                  MT_DIAGNOSTIC_RETENTION_ENABLED='false',
                  MT_DIAGNOSTIC_RETENTION_HELD_WORKER='true',STAGING_ACCEPTANCE='off',
                  STAGING_OPERATOR_ACTION='off')
    if any(env.get(k)!=v for k,v in expected.items()):
        raise ValueError('Use the explicitly held, archival-disabled collector')


def inspect(c):
    state=c.execute("""SELECT current_database() AS database,
        pg_get_userbyid(t.relowner)=current_user AS owns_table,t.reloptions,
        pg_database_size(current_database()) AS database_bytes,
        (SELECT stats_reset IS NULL OR stats_reset<now()-interval '7 days'
         FROM pg_stat_database WHERE datname=current_database()) AS observed_window,
        EXISTS(SELECT 1 FROM pg_index WHERE indexrelid=to_regclass(
            'public.research_job_shadow_archive_events_v2') AND indisvalid AND indisready
            AND indrelid='public.research_job'::regclass AND indnatts=2
            AND NOT indisunique AND NOT indisprimary
            AND strpos(pg_get_indexdef(indexrelid),
                'ON public.research_job USING btree (created_at, id) WHERE ')>0
            AND regexp_replace(pg_get_expr(indpred,indrelid),'[[:space:]]+',' ','g')=%s) AS replacement_ready
        FROM pg_class t WHERE t.oid='public.research_job'::regclass""",
        (' '.join(REPLACEMENT_PREDICATE.split()),)).fetchone()
    if not state or state['database'] not in ('pocket_staging','pocket_test'):
        raise ValueError('Unexpected database')
    index=c.execute("""SELECT i.indisvalid,i.indisready,i.indisprimary,i.indisunique,
        i.indisexclusion,i.indisreplident,i.indnatts,
        pg_get_indexdef(i.indexrelid) AS definition,pg_get_expr(i.indpred,i.indrelid) AS predicate,
        pg_relation_size(i.indexrelid) AS bytes,s.idx_scan,
        s.last_idx_scan IS NULL OR s.last_idx_scan<now()-interval '7 days' AS unused_recently,
        EXISTS(SELECT 1 FROM pg_constraint WHERE conindid=i.indexrelid) AS constraint_backing,
        EXISTS(SELECT 1 FROM pg_depend WHERE classid='pg_class'::regclass
            AND objid=i.indexrelid AND deptype='e') AS extension_backing
        FROM pg_index i JOIN pg_stat_user_indexes s ON s.indexrelid=i.indexrelid
        WHERE i.indexrelid=to_regclass('public.research_job_shadow_archive_candidates_v1')
        AND i.indrelid='public.research_job'::regclass""").fetchone()
    return dict(state=state,index=index)


def validate(receipt,tune=False):
    state,index=receipt['state'],receipt['index']
    if state['owns_table'] is not True:
        raise ValueError('Use the existing owner; do not expand runtime privileges')
    if state['replacement_ready'] is not True or state['observed_window'] is not True:
        raise ValueError('Replacement index or observation window is unverified')
    if tune and state['reloptions'] is not None and set(state['reloptions'])!=set(OPTIONS):
        raise ValueError('Existing table options require operator reconciliation')
    if index is None:return
    normalize=lambda value:' '.join((value or '').split())
    if (index['indisvalid'] is not True or index['indisready'] is not True
            or any(index[k] for k in ('indisprimary','indisunique','indisexclusion',
                                     'indisreplident','constraint_backing','extension_backing'))
            or index['indnatts']!=2 or index['unused_recently'] is not True
            or index['idx_scan'] is None or index['idx_scan']>1
            or normalize(index['predicate'])!=normalize(PREDICATE)
            or 'ON public.research_job USING btree (created_at, id)' not in index['definition']):
        raise ValueError('Obsolete-index identity or usage changed; refusing cleanup')


def apply(c,tune=False):
    if not c.autocommit:raise ValueError('Dedicated autocommit connection required')
    if not c.execute('SELECT pg_try_advisory_lock(%s) AS acquired',(LEASE,)).fetchone()['acquired']:
        raise ValueError('Another archive maintenance process is active')
    try:
        before=inspect(c);validate(before,tune)
        # Print the reversible metadata before mutation; never print row data.
        print(json.dumps(dict(event='archive_index_maintenance_before',receipt=before),default=str),flush=True)
        if before['index'] is not None:c.execute(DROP,prepare=False)
        if tune:c.execute(TUNE,prepare=False)
        after=inspect(c)
        if after['index'] is not None:raise RuntimeError('Obsolete index still present')
        if tune and set(after['state']['reloptions'] or ())!=set(OPTIONS):
            raise RuntimeError('Maintenance options did not verify')
        return dict(event='archive_index_maintenance_completed',
                    index_bytes_before=before['index']['bytes'] if before['index'] else 0,
                    database_bytes_before=before['state']['database_bytes'],
                    database_bytes_after=after['state']['database_bytes'],
                    vacuum_options=after['state']['reloptions'],historical_rows_deleted=0,
                    continuous_archival_enabled=False)
    finally:c.execute('SELECT pg_advisory_unlock(%s)',(LEASE,))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--tune-vacuum',action='store_true')
    args=parser.parse_args();url=None
    try:
        held_environment(os.environ)
        url=getpass.getpass('Existing internal database-owner URL (hidden): ')
        options='-c statement_timeout=120000 -c lock_timeout=1000 -c maintenance_work_mem=16384'
        if not args.apply:options+=' -c default_transaction_read_only=on'
        with psycopg.connect(url,autocommit=True,row_factory=dict_row,connect_timeout=5,options=options) as c:
            if args.apply:result=apply(c,args.tune_vacuum)
            else:
                result=inspect(c);validate(result,args.tune_vacuum)
            print(json.dumps(result,default=str),flush=True)
        return 0
    except Exception as error:
        print(json.dumps(dict(event='archive_index_maintenance_failed',
                              error_type=type(error).__name__)),flush=True)
        return 1
    finally:url=None


if __name__=='__main__':raise SystemExit(main())

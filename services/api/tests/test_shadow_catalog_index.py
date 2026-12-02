"""Prove the operator index preserves the complete control catalog."""
import os
import unittest
from unittest.mock import Mock
from uuid import uuid4
from services.demo.catalog_index import INDEX,PREDICATE,inspect,install


class CatalogIndexTests(unittest.TestCase):
    def test_missing_and_ready_index_are_explicit(self):
        c=Mock();c.execute.return_value.fetchone.return_value=None
        self.assertEqual(inspect(c)['state'],'missing')
        c.execute.return_value.fetchone.return_value=(True,True,
            'CREATE INDEX x ON public.research_job USING btree (idempotency_key)',PREDICATE)
        self.assertEqual(install(c)['state'],'ready')
        self.assertEqual(c.execute.call_count,2,'already-ready index is never rebuilt')

    def test_invalid_index_or_runtime_role_never_triggers_ddl(self):
        c=Mock();c.autocommit=True
        for row in ((False,False,'bad',PREDICATE),(True,True,'wrong table',PREDICATE)):
            c.reset_mock();c.execute.return_value.fetchone.return_value=row
            with self.assertRaises(ValueError):install(c)
            self.assertEqual(c.execute.call_count,1)
        c.reset_mock();c.execute.return_value.fetchone.side_effect=[None,(False,)]
        with self.assertRaisesRegex(ValueError,'do not expand runtime'):install(c)
        self.assertEqual(c.execute.call_count,2)


@unittest.skipUnless(os.environ.get('POCKET_TEST_DATABASE_URL'),'Requires disposable pocket_test PostgreSQL')
class CatalogIndexPostgresTests(unittest.TestCase):
    def test_concurrent_index_and_generic_plan_keep_every_control_and_history_row(self):
        from urllib.parse import urlparse
        import psycopg
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool
        from services.api.manage import migrate
        from services.demo.store import DemoStore
        url=os.environ['POCKET_TEST_DATABASE_URL']
        if urlparse(url).path!='/pocket_test':raise RuntimeError('Disposable pocket_test only')
        migrate(url);tag=uuid4().hex
        controls=['demo/shadow/bot/test_'+tag+'_'+str(i) for i in range(602)]
        history=['demo/shadow/bot-performance-history/test_'+tag+'_'+str(i) for i in range(6000)]
        keys=controls+history
        created=False
        try:
            with psycopg.connect(url,autocommit=True) as c:
                created=inspect(c)['state']=='missing'
                with c.cursor() as cur:
                    cur.executemany("INSERT INTO research_job(id,asset,idempotency_key,parameters,progress,status) VALUES(%s,'crypto',%s,'{}','{}','succeeded')",
                        [(uuid4(),key) for key in keys])
                self.assertEqual(install(c)['state'],'ready')
                self.assertEqual(install(c)['state'],'ready')
                c.execute('SET plan_cache_mode=force_generic_plan')
                c.execute("""PREPARE catalog_index_test(text,text,int) AS SELECT id::text,idempotency_key,parameters,progress,created_at,finished_at
                    FROM research_job WHERE idempotency_key >= $1 AND idempotency_key < $2
                    AND starts_with(idempotency_key,'demo/shadow/bot/') ORDER BY idempotency_key LIMIT $3""")
                plan=c.execute("EXPLAIN (FORMAT JSON) EXECUTE catalog_index_test('demo/shadow/bot/','demo/shadow/bot/zzzz',4097)").fetchone()[0]
                def indexes(node):
                    return [node.get('Index Name')]+[v for child in node.get('Plans',[]) for v in indexes(child)]
                self.assertIn(INDEX,indexes(plan[0]['Plan']))
                self.assertEqual(c.execute('SELECT count(*) FROM research_job WHERE idempotency_key=ANY(%s)',(history,)).fetchone()[0],len(history))
            with ConnectionPool(url,min_size=1,max_size=1,kwargs=dict(row_factory=dict_row)) as pool:
                rows=DemoStore(pool).bot_catalog(4097)
                selected={r['idempotency_key'] for r in rows}
                self.assertTrue(set(controls)<=selected)
                self.assertFalse(set(history)&selected)
        finally:
            with psycopg.connect(url,autocommit=True) as c:
                c.execute('DELETE FROM research_job WHERE idempotency_key=ANY(%s)',(keys,))
                if created:c.execute('DROP INDEX IF EXISTS public.research_job_demo_bot_catalog')

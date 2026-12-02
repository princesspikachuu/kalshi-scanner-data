"""The operator cleanup must never remove records or weaken runtime privileges."""
import unittest
from unittest.mock import MagicMock,patch
from uuid import uuid4
from tools import reclaim_obsolete_archive_index as m
from services.api.tests import test_demo_postgres as fixture


def receipt():
    return dict(state=dict(owns_table=True,replacement_ready=True,observed_window=True,reloptions=None),
        index=dict(indisvalid=True,indisready=True,indisprimary=False,indisunique=False,
            indisexclusion=False,indisreplident=False,constraint_backing=False,extension_backing=False,
            indnatts=2,unused_recently=True,idx_scan=1,predicate=m.PREDICATE,
            definition='CREATE INDEX x ON public.research_job USING btree (created_at, id)'))


class MaintenanceGuards(unittest.TestCase):
    def test_owner_replacement_usage_and_constraint_guards_prevent_ddl(self):
        for section,key,value in (('state','owns_table',False),('state','replacement_ready',False),
                ('state','observed_window',False),('index','indisprimary',True),
                ('index','indisunique',True),('index','constraint_backing',True),
                ('index','extension_backing',True),('index','unused_recently',False),
                ('index','idx_scan',2),('index','predicate','unrelated predicate'),
                ('index','definition','wrong table')):
            data=receipt();data[section][key]=value
            c=MagicMock();c.autocommit=True
            c.execute.return_value.fetchone.return_value=dict(acquired=True)
            with self.subTest(key=key),patch.object(m,'inspect',return_value=data),self.assertRaises(ValueError):
                m.apply(c,True)
            self.assertFalse(any(call.args[0] in (m.DROP,m.TUNE) for call in c.execute.call_args_list))

    def test_existing_custom_table_options_and_non_autocommit_are_rejected(self):
        data=receipt();data['state']['reloptions']=['autovacuum_enabled=false']
        with self.assertRaises(ValueError):m.validate(data,True)
        c=MagicMock();c.autocommit=False
        with self.assertRaises(ValueError):m.apply(c)
        c.execute.assert_not_called()

    def test_runtime_environment_cannot_request_cleanup(self):
        with self.assertRaises(ValueError):m.held_environment(dict(WORKER_ROLE='demo'))


@unittest.skipUnless(fixture.URL,'Disposable PostgreSQL pocket_test required')
class RealMaintenance(unittest.TestCase):
    setUp=fixture.DemoPostgres.setUp
    tearDown=fixture.DemoPostgres.tearDown
    @classmethod
    def setUpClass(cls):fixture.DemoPostgres.setUpClass.__func__(cls)
    @classmethod
    def tearDownClass(cls):fixture.DemoPostgres.tearDownClass.__func__(cls)

    def test_only_obsolete_index_is_removed_and_every_source_row_survives(self):
        import psycopg
        from psycopg.rows import dict_row
        ids=[uuid4(),uuid4()]
        with psycopg.connect(fixture.URL,autocommit=True,row_factory=dict_row) as c:
            replacement_missing=c.execute("SELECT to_regclass('public.research_job_shadow_archive_events_v2') AS r").fetchone()['r'] is None
            try:
                c.execute('CREATE INDEX research_job_shadow_archive_candidates_v1 ON public.research_job USING btree (created_at,id) WHERE '+m.PREDICATE)
                if replacement_missing:
                    c.execute('CREATE INDEX research_job_shadow_archive_events_v2 ON public.research_job(created_at,id) WHERE '+m.REPLACEMENT_PREDICATE)
                for ident,event in zip(ids,('FILL','FAVORITE_ENTRY_DECISION')):
                    c.execute("""INSERT INTO research_job(id,asset,status,idempotency_key,parameters,progress)
                        VALUES(%s,'crypto','succeeded',%s,'{}',jsonb_build_object('event',%s::text))""",
                        (ident,'demo/shadow/event/'+str(ident),event))
                original=c.execute('SELECT id,progress FROM research_job WHERE id=ANY(%s::uuid[]) ORDER BY id',(ids,)).fetchall()
                result=m.apply(c,True)
                self.assertEqual(result['historical_rows_deleted'],0)
                self.assertIsNone(m.inspect(c)['index'])
                self.assertEqual(c.execute('SELECT id,progress FROM research_job WHERE id=ANY(%s::uuid[]) ORDER BY id',(ids,)).fetchall(),original)
                self.assertEqual(m.apply(c,True)['index_bytes_before'],0)
            finally:
                c.execute('ALTER TABLE public.research_job RESET ('+', '.join(x.split('=')[0] for x in m.OPTIONS)+')')
                c.execute('DROP INDEX IF EXISTS public.research_job_shadow_archive_candidates_v1')
                if replacement_missing:c.execute('DROP INDEX IF EXISTS public.research_job_shadow_archive_events_v2')

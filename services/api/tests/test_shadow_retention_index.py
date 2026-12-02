"""Eligible-index selection must preserve policy, pagination and fail-closed bounds."""
from datetime import datetime, timezone
import unittest
from unittest.mock import MagicMock, patch
from uuid import UUID

from services.demo import shadow_diagnostic_retention as r
from services.api.tests import test_demo_postgres as fixture


class RawSelectionTests(unittest.TestCase):
    def test_missing_index_stops_before_reading_candidates(self):
        pool=MagicMock()
        c=pool.connection.return_value.__enter__.return_value
        c.execute.return_value.fetchone.return_value=None
        with self.assertRaisesRegex(RuntimeError,'index is missing'):
            r.select_raw_page(pool,None,now=1)
        self.assertFalse(any('SELECT id::text' in call.args[0]
                             for call in c.execute.call_args_list))
        self.assertIn('READ ONLY',c.execute.call_args_list[0].args[0])

    def test_invalid_bounds_and_cursor_stop_before_io(self):
        pool=MagicMock()
        for after,kwargs in ((None,dict(page_size=101)),(None,dict(age_hours=23)),
                             ('old-key',{}),((datetime.now(),str(UUID(int=1))),{})):
            with self.subTest(after=after),self.assertRaises(ValueError):
                r.select_raw_page(pool,after,now=1,**kwargs)
        pool.connection.assert_not_called()


@unittest.skipUnless(fixture.URL,'Disposable PostgreSQL pocket_test required')
class RealRawSelection(unittest.TestCase):
    setUp=fixture.DemoPostgres.setUp
    tearDown=fixture.DemoPostgres.tearDown

    @classmethod
    def setUpClass(cls):
        fixture.DemoPostgres.setUpClass.__func__(cls)
        # This operator-created index is intentionally absent from runtime
        # migrations. Install its real predicate only in disposable pocket_test.
        with cls.store.pool.connection() as c:
            cls.created_index=c.execute("SELECT to_regclass('public.research_job_shadow_archive_events_v2') AS relation").fetchone()['relation'] is None
            c.execute("""CREATE INDEX IF NOT EXISTS research_job_shadow_archive_events_v2
                ON research_job(created_at,id) WHERE status='succeeded'
                AND idempotency_key>='demo/shadow/event/'
                AND idempotency_key<'demo/shadow/event/zzzz'
                AND NOT(progress ? 'archive') AND progress->>'event' IN (
                  'FAVORITE_STAT_DECISION','FAVORITE_ENTRY_DECISION',
                  'FAVORITE_REPEAT_OPPORTUNITY','FAVORITE_ENTRY_COHORT',
                  'FAVORITE_TRIAL_QUALITY','SCALPER_OBSERVATION_BATCH')""")

    @classmethod
    def tearDownClass(cls):
        if cls.created_index:
            with cls.store.pool.connection() as c:
                c.execute('DROP INDEX research_job_shadow_archive_events_v2')
        fixture.DemoPostgres.tearDownClass.__func__(cls)

    def add(self,n,kind='FAVORITE_ENTRY_DECISION',*,age=48,asset='crypto',archived=False,key=None):
        from psycopg.types.json import Jsonb
        progress=dict(event=kind)
        if archived:progress['archive']={}
        with self.store.pool.connection() as c:
            c.execute("""INSERT INTO research_job
                (id,asset,status,idempotency_key,parameters,progress,created_at)
                VALUES (%s,%s,'succeeded',%s,'{}'::jsonb,%s,to_timestamp(%s))""",
                (UUID(int=n),asset,key or r.PREFIX+str(UUID(int=n)),Jsonb(progress),self.now-age*3600))

    def test_protected_history_cannot_starve_eligible_rows_or_duplicate_equal_timestamps(self):
        self.now=1796234400
        for n in range(1,21):self.add(n,'FILL')
        for n in (101,102,103):self.add(n)
        self.add(104,age=1)
        self.add(105,archived=True)
        self.add(106,asset='sports')
        cursor=None;seen=[]
        for _ in range(2):
            rows,cursor,_,complete=r.select_raw_page(self.store.pool,cursor,now=self.now,page_size=2)
            seen.extend(row['id'] for row in rows)
        self.assertEqual(seen,[str(UUID(int=n)) for n in (101,102,103)])
        self.assertTrue(complete);self.assertIsNone(cursor)
        with self.store.pool.connection() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM research_job WHERE id=ANY(%s::uuid[])',
                ([UUID(int=n) for n in (101,102,103)],)).fetchone()['count'],3)

    def test_bare_or_high_suffix_still_prevents_a_completion_claim(self):
        self.now=1796234400
        self.add(1,key=r.PREFIX)
        with self.assertRaisesRegex(ValueError,'Bare index prefix'):
            r.select_raw_page(self.store.pool,None,now=self.now)
        with self.store.pool.connection() as c:
            c.execute('DELETE FROM research_job WHERE id=%s',(UUID(int=1),))
        self.add(2,key=r.PREFIX+'zzzzzzzz')
        with self.assertRaisesRegex(ValueError,'Out-of-range'):
            r.select_raw_page(self.store.pool,None,now=self.now)

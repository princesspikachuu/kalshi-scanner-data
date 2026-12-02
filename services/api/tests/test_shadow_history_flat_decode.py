"""Preserve financial semantics when large reports are decoded once."""
import unittest
from decimal import Decimal as D
from psycopg.types.json import Jsonb
from services.api.tests import test_demo_postgres as fixture
from services.api.shadow_history import FINANCIAL_METRICS_SQL,report_scan_plan
from services.paper_demo.shadow.storage import put


@unittest.skipUnless(fixture.URL,'Disposable PostgreSQL is required')
class FlatHistoryPostgres(unittest.TestCase):
    setUp=fixture.DemoPostgres.setUp
    tearDown=fixture.DemoPostgres.tearDown
    @classmethod
    def setUpClass(cls):fixture.DemoPostgres.setUpClass.__func__(cls)
    @classmethod
    def tearDownClass(cls):fixture.DemoPostgres.tearDownClass.__func__(cls)

    def test_large_reports_keep_losses_fees_versions_windows_and_current_overrides(self):
        base=dict(bot_id='btc',bot_revision=1,at=199000,data_valid=True,
            gross_profit='5',total_fees_paid='1',net_realized_pnl='4',
            closed_contracts='2',winning_contracts='2',detail='x'*100000)
        reports={
            'recent':base,
            'gap':dict(base,at=190000,data_valid=False,gross_profit='-7',net_realized_pnl='-8',closed_contracts='3',winning_contracts='0'),
            'prior':dict(base,at=170000,bot_revision=0,gross_profit='3',total_fees_paid='.5',net_realized_pnl='2.5',closed_contracts='1',winning_contracts='1'),
            'old':dict(base,at=100000,gross_profit='2',total_fees_paid='.25',net_realized_pnl='1.75',winning_contracts='1'),
            'held':dict(base,gross_profit='999',net_realized_pnl='999'),
            'future':dict(base,at=201000,net_realized_pnl='999'),
            'before_reset':dict(base,at=900,net_realized_pnl='999'),
            'null':dict(base,bot_id='eth',data_valid=None,gross_profit=None,total_fees_paid=None,net_realized_pnl=None,closed_contracts=None,winning_contracts=None)}
        current={'held':dict(base,at=199900,data_valid='not-a-boolean',
            gross_profit='1.2',total_fees_paid='.2',net_realized_pnl='1',
            closed_contracts='1',winning_contracts='1')}
        with self.demo.pool.connection() as c:
            for ticker,report in reports.items():
                put(c,'demo/shadow/report/'+ticker,{},dict(report,ticker=ticker))
            put(c,'demo/shadow/report/legacy-nonobject',{},[])
            def run(full=False,cycles=None):
                cycles=current if cycles is None else cycles
                with report_scan_plan(c):
                    rows=c.execute(FINANCIAL_METRICS_SQL,(list(cycles),200000,1000,
                        Jsonb(cycles),full,Jsonb({'btc':1,'eth':1,'edge':1}),200000)).fetchall()
                return {(r['bot'],r['period']):r for r in rows}
            latest=run();all_time=latest['btc','all']
            self.assertEqual(D(all_time['net_realized_pnl']),D('-1.25'))
            self.assertEqual(D(all_time['fees']),D('2.45'))
            self.assertEqual(D(all_time['quality_net_realized_pnl']),D('5.75'))
            self.assertEqual((all_time['cycles'],all_time['excluded_cycles']),(2,1))
            self.assertEqual(D(all_time['win_rate']),50)
            for period,net in (('account','1.25'),('1H','5'),('6H','-3'),('24H','-3')):
                self.assertEqual(D(latest['btc',period]['net_realized_pnl']),D(net))
            self.assertEqual(D(latest['eth','all']['net_realized_pnl']),0)
            self.assertIsNone(latest['eth','all']['win_rate'])
            # Full-history filters bypass revision casts as before, and current
            # cycles never enter reported data-validity counts/casts.
            full=run(True,dict(current,edge=dict(current['held'],bot_id='edge',bot_revision='legacy'),nonobject=[]))
            self.assertEqual(D(full['btc','all']['net_realized_pnl']),D('1.25'))
            self.assertEqual(D(full['btc','24H']['net_realized_pnl']),D('-.5'))
            self.assertEqual(full['edge','all']['cycles'],0)
            self.assertEqual(D(full[None,'all']['net_realized_pnl']),0)
            self.assertNotIn((None,'1H'),full)
            self.assertEqual(c.execute("SELECT length(progress->>'detail') AS n FROM research_job WHERE idempotency_key='demo/shadow/report/old'").fetchone()['n'],100000)
            self.assertEqual(c.execute("SELECT progress FROM research_job WHERE idempotency_key='demo/shadow/report/legacy-nonobject'").fetchone()['progress'],[])

    def test_report_plan_restores_settings_on_success_failure_and_pool_reuse(self):
        import psycopg
        with self.demo.pool.connection() as c:
            c.execute('SET LOCAL enable_indexscan=on')
            c.execute('SET LOCAL enable_seqscan=off')
            put(c,'demo/shadow/report/plan',{},dict(ticker='plan'))
            with report_scan_plan(c):
                self.assertEqual(c.execute('SHOW enable_indexscan').fetchone()['enable_indexscan'],'off')
                plan=c.execute("EXPLAIN (FORMAT JSON) SELECT progress FROM research_job WHERE idempotency_key>='demo/shadow/report/' AND idempotency_key<'demo/shadow/report/zzzz'").fetchone()['QUERY PLAN']
                self.assertIn('Bitmap Heap Scan',str(plan))
            self.assertEqual(c.execute('SHOW enable_indexscan').fetchone()['enable_indexscan'],'on')
            with self.assertRaises(psycopg.errors.DivisionByZero):
                with report_scan_plan(c):c.execute('SELECT 1/0')
            # The original failure survives and the outer transaction is usable.
            self.assertEqual(c.execute('SHOW enable_indexscan').fetchone()['enable_indexscan'],'on')
            c.execute('SET LOCAL enable_indexscan=off')
            with report_scan_plan(c):c.execute('SELECT 1')
            self.assertEqual(c.execute('SHOW enable_indexscan').fetchone()['enable_indexscan'],'off')
        with self.demo.pool.connection() as c:
            self.assertEqual(c.execute('SHOW enable_indexscan').fetchone()['enable_indexscan'],'on')

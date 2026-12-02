"""Large dashboard views remain strict JSON with verifiable transport bytes."""
from decimal import Decimal as D
import hashlib,json,unittest
from copy import deepcopy
from services.api.shadow import workspace_response,learning_diagnostics,favorites_research_response,favorites_research_row

class FavoritesResearchTransport(unittest.TestCase):
    def test_only_consumed_duplicate_fill_evidence_is_removed_after_exact_held_return_resolution(self):
        from services.paper_demo.shadow.regular_favorites_hold_research import regular_favorites_held_row
        row=dict(price='.80',contracts='3',cost='2.4',resolved='3',winners='3',return_policy='all_executions',
            outcome_events={'event':1},wide_events={'event':[['fill1','1','.8','-.7'],['fill2','2','1.6','-1.4']]})
        original=deepcopy(row)
        expected=regular_favorites_held_row(row)
        self.assertEqual(expected['return_events']['event'],dict(cost='2.4',net='0.6'))
        expected.pop('wide_events')
        result=favorites_research_row(row)
        self.assertEqual(result,expected)
        self.assertEqual(row,original)  # Original fill-level evidence is untouched.
        self.assertNotIn('wide_events',result)

    def test_large_evidence_is_lossless_and_within_existing_wire_budget(self):
        import base64,gzip
        from copy import deepcopy
        from fastapi import HTTPException
        payload=dict(contract='demo-v1',folder_id='favorites',real_orders_enabled=False,bots={
            'fav_btc':dict(entry_timing=[dict(outcome_events={'event':True},
                historical_evidence='verified evidence '*180000)],calibration=[dict(contracts='12.34')])})
        original=deepcopy(payload)
        with self.assertRaises(HTTPException) as error:
            favorites_research_response(payload)
        self.assertEqual(error.exception.status_code,503)  # Clean response before streaming starts.
        result=favorites_research_response(payload,compressed=True)
        envelope=json.loads(result.body)
        raw=gzip.decompress(base64.b64decode(envelope['data']))
        self.assertGreater(len(raw),2097152)
        self.assertLess(len(result.body),2097152)
        self.assertEqual(json.loads(raw),original)
        self.assertEqual(payload,original)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),envelope['sha256'])
        self.assertEqual(len(raw),envelope['bytes'])
        self.assertEqual(result.headers['x-pocket-favorites-research-contract'],'demo-v1')
        self.assertEqual(result.headers['x-pocket-workspace-encoding'],'gzip-base64-v1')
        self.assertEqual(result.headers['x-pocket-dashboard-wire-bytes'],str(len(result.body)))

    def test_small_legacy_json_is_still_supported_with_integrity_metadata(self):
        payload=dict(contract='demo-v1',folder_id='favorites',bots={})
        result=favorites_research_response(payload)
        self.assertEqual(json.loads(result.body),payload)
        self.assertNotIn('x-pocket-workspace-encoding',result.headers)
        self.assertEqual(result.headers['x-pocket-workspace-sha256'],hashlib.sha256(result.body).hexdigest())

class LearningDiagnostics(unittest.TestCase):
    def test_classification_is_truthful_and_counts_are_compact(self):
        sequential=learning_diagnostics('sequential',dict(bots={
            'a':dict(attempts=12,completed=8),'b':dict(attempts=10,completed=7)}))
        self.assertEqual(sequential['classification'],'data_learning')
        self.assertEqual(sequential['state'],'using_statistics_now')
        self.assertEqual(sequential['observations'],22)
        self.assertEqual(sequential['settled_observations'],15)
        self.assertEqual(sequential['open_observations'],7)
        self.assertIn('20 matching settled attempts',sequential['minimum'])
        maker=learning_diagnostics('market_maker',dict(bots={'m':dict(scalper=dict(
            totals=dict(observations=40,submitted=7,completed=3),cells={'x':{},'y':{}}))}))
        self.assertEqual(maker['classification'],'future_learning_candidate')
        self.assertEqual(maker['state'],'collecting_only')
        self.assertEqual(maker['observations'],40)
        self.assertEqual(maker['settled_observations'],3)
        self.assertEqual(maker['research_cells'],2)
        complete=learning_diagnostics('complete_set',dict(bots={}))
        self.assertEqual(complete['classification'],'operational_only')
        self.assertEqual(complete['state'],'not_learning')

    def test_statistics_favorites_exposes_threshold_refresh_and_reason_counts(self):
        x=learning_diagnostics('favorites_statistics',dict(bots={'s':dict(attempts=9,completed=4)},
            statistics=dict(min_samples=20,evidence_refreshed_at=123,decision_counts={'insufficient_samples':7})))
        self.assertEqual(x['sample_threshold'],20)
        self.assertEqual(x['last_refreshed_at'],123)
        self.assertEqual(x['decision_counts']['insufficient_samples'],7)

class WorkspaceTransport(unittest.TestCase):
    def test_large_card_research_is_not_derived_only_to_be_discarded(self):
        from unittest.mock import patch
        rows=[dict(price='.8',outcome_events={'event-'+str(i):1}) for i in range(9)]
        payload=dict(status={},folders=[],bots=[dict(id='fav',folder_id='favorites',
            experiment=dict(attempts=12,entry_timing=rows))])
        original=deepcopy(payload)
        with patch('services.paper_demo.shadow.regular_favorites_hold_research.regular_favorites_held_row',
                   side_effect=AssertionError('Discarded card rows must not be derived')):
            result=json.loads(workspace_response(payload).body)
        self.assertEqual(result['bots'][0]['experiment'],dict(attempts=12))
        self.assertEqual(payload,original)
        # The existing detail transport still retains every source row.
        detail=dict(folder_id='favorites',bots={'fav':dict(entry_timing=rows)})
        self.assertEqual(json.loads(favorites_research_response(detail).body),detail)

    def test_favorites_timed_crypto_aggregates_survive_compaction_with_retired_history(self):
        def entry(series,market_type,contracts):
            # Distinct confirmed settlement identities, not a synthetic
            # contract-derived observation count. The source cash remains as
            # captured, independently of read-only held-return research.
            event='settled-'+series
            return dict(series=series,market_type=market_type,clock='market_close',
                horizon='5–10m',price='.80',contracts=str(contracts),closed=str(contracts),
                resolved=str(contracts),winners=str(contracts),cost='1',net='.2',
                events=1,event_win_rate=100,
                outcome_events={event:1},
                return_events={event:dict(cost='1',net=str(D(contracts)-D(1)))},
                return_policy='hold_only')
        specs=[('btc','KXBTC15M','crypto',2,False,'15m_price'),
               ('eth','KXETH15M','crypto',4,True,'15m_price'),
               ('hour','KXBTCD','hourly',3,False,'hourly_price')]
        bots=[dict(id=id,series=series,asset=asset,retired=retired,
            experiment=dict(entry_timing=[entry(series,market_type,contracts)]))
            for id,series,asset,contracts,retired,market_type in specs]
        payload=dict(status={},bots=bots,folders=[dict(id='favorites',bots={
            bot['id']:bot['experiment'] for bot in bots})])
        before=deepcopy(payload)
        sent=json.loads(workspace_response(payload).body)
        self.assertEqual(payload,before)
        summary=sent['folders'][0]['collector_timed_summary']
        fifteen=summary['rows']['crypto-15m']
        hourly=summary['rows']['crypto-hourly']
        self.assertEqual(sum(float(r['contracts']) for r in fifteen),6)
        # Two separately observed events, not six contracts.
        self.assertEqual(sum(int(D(r['events'])) for r in fifteen),2)
        self.assertEqual(sum(D(r['event_wins']) for r in fifteen),D(2))
        self.assertEqual(sum(float(r['contracts']) for r in hourly),3)
        self.assertEqual(sum(int(D(r['events'])) for r in hourly),1)
        self.assertEqual(summary['coverage']['crypto-15m']['bots_total'],2)
        self.assertEqual(summary['coverage']['crypto-15m']['bots_with_rows'],2)
        self.assertEqual(summary['coverage']['crypto-hourly']['bots_total'],1)
        self.assertEqual(summary['coverage']['crypto-15m']['purchased'],'6')
        self.assertEqual(summary['coverage']['crypto-hourly']['purchased'],'3')

    def test_all_favorites_category_rollups_and_sports_individuals(self):
        specs=[
            ('wx','KXHIGHNY','weather','weather-hourly','weather'),
            ('daily','KXHIGHTEMP','weather_daily','weather-daily','weather_daily'),
            ('sports','KXNBAGAME','sports','sports','sports'),
            ('sports2','KXMLBGAME','sports','sports','sports'),
            ('oil','KXWTIH','hourly','commodities-hourly','hourly_price'),
            ('gold','KXGOLD15M','commodity','commodities-15m','15m_price'),
            ('fx','KXUSDCAD15M','finance','finance-15m','15m_price'),
            ('stock','KXINXH','hourly','finance-hourly','hourly_price'),
        ]
        bots=[];folder={}
        for i,(bot_id,series,asset,category,market_type) in enumerate(specs,1):
            timing=dict(price='.80',clock='market_close',horizon='5–10m',
                market_type=market_type,contracts=str(i),closed=str(i),resolved=str(i),
                winners=str(i),cost='1',net='.2')
            bots.append(dict(id=bot_id,series=series,asset=asset,experiment=dict(entry_timing=[timing])))
            folder[bot_id]=dict(entry_timing=[timing])
        payload=dict(status={},bots=bots,folders=[dict(id='favorites',bots=folder)])
        saved=json.loads(workspace_response(payload).body)['folders'][0]['collector_timed_summary']
        for bot_id,series,asset,category,_ in specs:
            self.assertIn(category,saved['rows'])
            self.assertGreater(len(saved['rows'][category]),0)
        self.assertEqual(saved['coverage']['sports']['bots_total'],2)
        self.assertEqual(saved['coverage']['sports']['purchased'],'7')
        self.assertEqual(saved['sports_by_bot']['sports'][0]['contracts'],'3')
        self.assertEqual(saved['sports_by_bot']['sports2'][0]['contracts'],'4')
        self.assertEqual(saved['coverage']['commodities-15m']['purchased'],'6')
        self.assertEqual(saved['coverage']['commodities-hourly']['purchased'],'5')
        self.assertEqual(saved['coverage']['finance-15m']['purchased'],'7')
        self.assertEqual(saved['coverage']['finance-hourly']['purchased'],'8')

    def test_large_favorite_entry_details_can_be_hidden_while_category_totals_remain(self):
        rows=[dict(series='KXBTC15M',market_type='15m_price',clock='market_close',
            horizon='5–10m',price='.80',contracts='1',closed='0',resolved='0') for _ in range(100)]
        payload=dict(status={},bots=[dict(id='btc',series='KXBTC15M',asset='crypto',
            experiment=dict(entry_timing=rows))],
            folders=[dict(id='favorites',bots={'btc':dict(entry_timing=rows)})])
        sent=json.loads(workspace_response(payload).body)
        self.assertNotIn('entry_timing',sent['bots'][0]['experiment'])
        self.assertEqual(sent['folders'][0]['collector_timed_summary']['rows']['crypto-15m'][0]['contracts'],'100')

    def test_compaction_preserves_visible_accounts_and_small_research_without_mutating_snapshot(self):
        evidence=[dict(price='0.9',net='1',label='Quoted "text" · 🌱')]
        account=dict(portfolio=dict(cash='999',total_pnl='-1'),positions=[dict(ticker='held')],
            current_cycles={'old':{'details':'x'*1100000}},bots={'fav':{'cash':'999'}},at=100)
        payload=dict(contract='demo-v1',status=dict(experiments={'favorites':dict(accounting=account)},positions=[dict(ticker='held')]),
            bots=[dict(id='fav',account=dict(cash='999'),experiment=dict(entry_timing=evidence))],
            folders=[dict(id='favorites',accounting=account,bots={'fav':dict(entry_timing=evidence)})])
        original=deepcopy(payload);response=workspace_response(payload);result=json.loads(response.body)
        self.assertEqual(payload,original)
        self.assertEqual(result['bots'][0]['id'],'fav')
        self.assertEqual(result['bots'][0]['account'],payload['bots'][0]['account'])
        self.assertEqual(result['bots'][0]['experiment']['entry_timing'],evidence)
        self.assertEqual(payload['bots'][0]['experiment']['entry_timing'],evidence)
        self.assertEqual(result['status']['positions'],payload['status']['positions'])
        self.assertEqual(result['folders'][0]['accounting']['portfolio'],account['portfolio'])
        self.assertEqual(result['folders'][0]['accounting']['positions'],account['positions'])
        # MT-036 adds an intentionally bounded four-cohort report. Preserve
        # the existing <2KB compact-account contract *apart from* that new
        # read-only report, and cap its size independently of source histories.
        forward=result['folders'][0]['collector_forward_validation']
        self.assertEqual(len(forward['cells']),4)
        forward_bytes=len(json.dumps(forward,ensure_ascii=False,
            separators=(',',':')).encode('utf-8'))
        self.assertLess(forward_bytes,2300)
        without_forward=deepcopy(result)
        without_forward['folders'][0].pop('collector_forward_validation')
        old_bytes=len(json.dumps(without_forward,ensure_ascii=False,
            separators=(',',':')).encode('utf-8'))
        self.assertLess(old_bytes,2000)
        self.assertLess(len(response.body),4300)
        self.assertEqual(response.headers['x-pocket-workspace-sha256'],hashlib.sha256(response.body).hexdigest())
        self.assertEqual(response.headers['x-pocket-workspace-bytes'],str(len(response.body)))

    def test_small_evidence_tables_survive_workspace_compaction(self):
        observations=[dict(price='0.94',net='1',label='Fresh · ✅')]
        calibration=[dict(band='90–95',trials=4)]
        payload=dict(status={},folders=[],bots=[dict(id='fav',experiment=dict(
            attempts=5,entry_timing=observations,calibration=calibration))])
        original=deepcopy(payload)
        result=json.loads(workspace_response(payload).body)
        self.assertEqual(result['bots'][0]['experiment']['entry_timing'],observations)
        self.assertEqual(result['bots'][0]['experiment']['calibration'],calibration)
        self.assertEqual(payload,original)

    def test_unused_latest_reports_do_not_inflate_initial_dashboard_snapshot(self):
        import base64,gzip
        huge='x'*1200000
        bots=[dict(id='bot-'+str(i),name='Bot '+str(i),latest_report=dict(raw_detail=huge),
            experiment=dict(attempts=i,completed=i//2)) for i in range(8)]
        payload=dict(status={},folders=[],bots=bots)
        self.assertGreater(len(json.dumps(payload)),8388608)
        response=workspace_response(payload,compressed=True)
        envelope=json.loads(response.body)
        result=json.loads(gzip.decompress(base64.b64decode(envelope['data'])))
        self.assertLess(envelope['bytes'],10000)
        self.assertTrue(all('latest_report' not in bot for bot in result['bots']))
        self.assertEqual([bot['experiment'] for bot in result['bots']],
            [bot['experiment'] for bot in bots])

    def test_oversized_bot_card_falls_back_to_bounded_experiment_summary(self):
        huge='x'*20000
        payload=dict(status={},folders=[],bots=[dict(id='fav',name='Favorite',experiment=dict(
            attempts=12,completed=7,decision=dict(reason='evidence'),message='running',
            new_future_research_blob=huge))])
        result=json.loads(workspace_response(payload).body)
        bot=result['bots'][0]
        self.assertEqual(bot['experiment']['attempts'],12)
        self.assertEqual(bot['experiment']['completed'],7)
        self.assertEqual(bot['experiment']['decision'],dict(reason='evidence'))
        self.assertNotIn('new_future_research_blob',bot['experiment'])
        self.assertLess(len(json.dumps(bot)),12000)

    def test_nonfinite_values_fail_before_response_is_sent(self):
        with self.assertRaises(ValueError):workspace_response(dict(status={},folders=[],bots=[],invalid=float('nan')))
    def test_repeated_research_above_transport_limit_is_sent_once(self):
        import base64,gzip
        research=dict(cells=[dict(net='1',dimensions=dict(underlying='BTC')) for _ in range(1000)],
            config=dict(research_note='x'*1200000))
        metric=dict(gross_profit='12',fees='2',net_realized_pnl='10',win_rate='50',cycles=20,excluded_cycles=1,
            scalper=research,entry_timing=[dict(net='10')])
        periods={p:metric for p in ('all','1H','6H','24H')}
        payload=dict(status={},folders=[],bots=[dict(id='scalper',experiment=metric,metrics=periods,financial_metrics=periods)])
        original=deepcopy(payload)
        self.assertGreater(len(json.dumps(payload)),8388608)
        response=workspace_response(payload,compressed=True)
        envelope=json.loads(response.body)
        result=json.loads(gzip.decompress(base64.b64decode(envelope['data'])))
        self.assertLess(envelope['bytes'],1500000)
        bot=result['bots'][0]
        self.assertNotIn('entry_timing',bot['experiment'])
        self.assertNotIn('cells',bot['experiment']['scalper'])
        self.assertEqual(bot['experiment']['scalper']['config'],research['config'])
        for field in ('metrics','financial_metrics'):
            for summary in bot[field].values():
                self.assertEqual(summary,dict(gross_profit='12',fees='2',net_realized_pnl='10',win_rate='50',cycles=20,excluded_cycles=1))
        self.assertEqual(payload,original)

    def test_heavy_research_arrays_are_not_in_initial_workspace(self):
        research=dict(cells=[dict(net='1',dimensions=dict(underlying='BTC')) for _ in range(1000)],
            totals=dict(net=10,completed=2),config=dict(min_price=.2))
        payload=dict(status={},folders=[],bots=[dict(id='scalper',experiment=dict(
            scalper=research,entry_timing=[dict(price=.9)]*1000,calibration=[dict(band='90-95')]*1000))])
        original=deepcopy(payload)
        body=workspace_response(payload).body
        result=json.loads(body)
        sent=result['bots'][0]['experiment']
        self.assertNotIn('entry_timing',sent)
        self.assertNotIn('calibration',sent)
        self.assertNotIn('cells',sent['scalper'])
        self.assertEqual(sent['scalper']['totals'],research['totals'])
        self.assertEqual(sent['scalper']['config'],research['config'])
        self.assertEqual(payload,original)

    def test_negotiated_compression_preserves_large_unicode_payload_and_embedded_checksum(self):
        import base64,gzip
        payload=dict(status={},folders=[],bots=[dict(id=i,label='Quoted "price" · 🌱',pnl='-0.123') for i in range(30000)])
        plain=workspace_response(payload)
        compressed=workspace_response(payload,compressed=True)
        envelope=json.loads(compressed.body)
        raw=gzip.decompress(base64.b64decode(envelope['data']))
        self.assertEqual(raw,plain.body)
        self.assertEqual(json.loads(raw),payload)
        self.assertEqual(envelope['sha256'],hashlib.sha256(raw).hexdigest())
        self.assertEqual(envelope['bytes'],len(raw))
        self.assertEqual(compressed.headers['x-pocket-workspace-encoding'],'gzip-base64-v1')
        self.assertLess(len(compressed.body),len(raw)//4)
        self.assertNotIn('x-pocket-workspace-encoding',plain.headers)

"""Flat Favorites cleanup must preserve the delayed-action/order invariant."""
import unittest
from decimal import Decimal as D
from services.api.tests import test_strategy_scope as scope
from services.api.tests.test_strategy_folders import market


class FavoritesPendingCleanup(unittest.TestCase):
    def test_expired_order_with_delayed_cancel_does_not_restart_router(self):
        suite,_=scope.ScopeTests().suite()
        engine,fleet,_=suite.portfolios['favorites']
        engine.advance(200)
        ticker='KXBTCD-cleanup'
        market(engine,ticker,yes='.79',no='.19',close=10000)
        engine.markets[ticker].update(hourly_price=True,discovered_at=-200,
                                     bot_id='fav_hour_kxbtcd')
        bot=fleet.owner(ticker)
        bot.attempts[ticker]=dict(recorded=True)
        engine.set_zero_maker_fee_verified(ticker,True)
        ident=engine.place(ticker,'yes','buy',D(1),D('.80'),expiry=200.25)
        engine.advance(200.2)
        engine.cancel(ident)
        engine.advance(200.3)
        self.assertEqual(engine.orders[ident].status,'expired')
        self.assertTrue(any(item[3]==ident for item in engine.pending))
        other='KXBTCD-retained'
        market(engine,other,yes='.79',no='.19',close=10000)
        engine.markets[other].update(hourly_price=True,discovered_at=200,
                                    bot_id='fav_hour_kxbtcd')
        engine.set_zero_maker_fee_verified(other,True)
        retained=engine.place(other,'yes','buy',D(1),D('.80'))
        before_cash=engine.wallet.cash
        before_events=list(suite.host.audit.events)
        suite.maintain()
        self.assertNotIn(ticker,engine.markets)
        self.assertNotIn(ident,engine.orders)
        suite.prepare(engine,'clock',{},201)
        self.assertFalse(any(item[3]==ident for item in engine.pending))
        self.assertTrue(any(item[3]==retained for item in engine.pending))
        self.assertEqual(engine.wallet.cash,before_cash)
        self.assertEqual(suite.host.audit.events,before_events)
        engine.advance(201)


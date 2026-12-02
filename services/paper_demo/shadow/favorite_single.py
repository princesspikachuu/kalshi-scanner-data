"""Single-bucket Favorites hold-return evidence, pooled by independent event.

All verified entry timing cohorts are eligible (including rows whose legacy
timestamps cannot be placed in a 3x3 bin). This does not affect paper orders,
wallet accounting or the existing detailed/wide research summaries.
"""
from decimal import Decimal as D, InvalidOperation

# This is a minimum for displaying the approximate held-ROI Student-t interval,
# NOT a claim that 20 events are enough to establish profitability. The 90%
# Wilson win-rate interval is computed separately for the bucket matrices.
MIN_HOLD_RETURN_UNCERTAINTY_EVENTS = 50

# Two-sided 90% Student t critical values for small samples (df 1..30).
T90 = (
    '6.3138', '2.9200', '2.3534', '2.1318', '2.0150', '1.9432',
    '1.8946', '1.8595', '1.8331', '1.8125', '1.7959', '1.7823',
    '1.7709', '1.7613', '1.7531', '1.7459', '1.7396', '1.7341',
    '1.7291', '1.7247', '1.7207', '1.7171', '1.7139', '1.7109',
    '1.7081', '1.7056', '1.7033', '1.7011', '1.6991', '1.6973',
)


def _finite_decimal(value):
    try:
        number = D(str(value))
        return number if number.is_finite() else None
    except (InvalidOperation, ValueError, TypeError):
        return None


def _critical90(df):
    if df <= len(T90):
        return D(T90[df - 1])
    z = D('1.6448536269514722')
    n = D(df)
    # Standard t-quantile expansion, accurate beyond 30 degrees of freedom.
    return z + (z**3 + z) / (4*n) + (5*z**5 + 16*z**3 + 3*z) / (96*n*n)


def _collect(target, row):
    """Every resolved event counts once; add costs and hold returns across bins."""
    _collect_many((target,),row)


def _collect_many(targets, row):
    """Parse one row once when category and bot views need the same evidence."""
    outcomes = row.get('outcome_events')
    if not isinstance(outcomes, dict):
        return
    attributed = row.get('return_events')
    attributed = attributed if isinstance(attributed, dict) else {}
    for event, outcome in outcomes.items():
        if outcome not in (0, 1, '0', '1'):
            continue
        key = str(event)
        value = attributed.get(event)
        cost = _finite_decimal(value.get('cost')) if isinstance(value,dict) else None
        net = _finite_decimal(value.get('net')) if isinstance(value,dict) else None
        valid = cost is not None and cost > 0 and net is not None
        for target in targets:
            result = target.setdefault(key, {
                'outcome': 1, 'cost': D(0), 'net': D(0),
                'missing': False, 'estimated': False
            })
            result['outcome'] = min(result['outcome'], int(outcome))
            if not valid:
                result['missing'] = True
                continue
            result['cost'] += cost
            result['net'] += net
            result['estimated'] |= bool(value.get('estimated'))


def _report(events, min_uncertainty_samples=2):
    resolved = len(events)
    return_events = [event for event in events.values()
                     if not event['missing'] and event['cost'] > 0]
    returns = [event['net'] / event['cost'] for event in return_events]
    n = len(returns)
    result = dict(
        resolved_events=resolved,
        event_wins=sum(event['outcome'] for event in events.values()),
        return_observations=n,
        incomplete_events=resolved - n,
        estimated_return_observations=sum(event['estimated'] for event in return_events),
        average_return_pct=None, uncertainty90_pct=None,
        ci90_low_pct=None, ci90_high_pct=None,
    )
    if min_uncertainty_samples > 2:
        result['uncertainty_min_samples'] = min_uncertainty_samples
    if not n:
        return result
    mean = sum(returns, D(0)) / D(n)
    result['average_return_pct'] = str(100 * mean)
    if n >= min_uncertainty_samples:
        sample_var = sum(((value - mean) ** 2 for value in returns), D(0)) / D(n - 1)
        # A zero sample variance is not zero future uncertainty: identical
        # binary-event returns can still be followed by the opposite outcome.
        # Even price-varying all-winner returns do not show the risk of a
        # losing event. Only estimate t uncertainty after both gains and
        # losses have been observed. Keep the
        # P/L observed mean, but do not present a fabricated ±0% error bar.
        if sample_var > 0 and any(value > 0 for value in returns) and any(value < 0 for value in returns):
            error = _critical90(n - 1) * (sample_var / D(n)).sqrt()
            result.update(
                uncertainty90_pct=str(100 * error),
                ci90_low_pct=str(100 * (mean - error)),
                ci90_high_pct=str(100 * (mean + error)),
            )
    return result


def summarize_single(folder_bots, profiles, category_for):
    """Compact, event-deduplicated ROI, keyed by category and by market bot."""
    categories, per_bot = {}, {}
    for bot_id, metric in folder_bots.items():
        profile = profiles.get(str(bot_id), {})
        if not profile or not isinstance(metric, dict):
            continue
        kind = category_for(profile)
        category_events = categories.setdefault(kind, {})
        bot_events = {}
        for row in metric.get('entry_timing') or []:
            if not isinstance(row, dict):
                continue
            _collect_many((category_events,bot_events),row)
        per_bot[str(bot_id)] = _report(bot_events, MIN_HOLD_RETURN_UNCERTAINTY_EVENTS)
    return dict(rows={kind: _report(events, MIN_HOLD_RETURN_UNCERTAINTY_EVENTS) for kind, events in categories.items()},
                by_bot=per_bot)



def summarize_regular_attribution_subsets(folder_bots, profiles, category_for):
    """Derived-only sensitivity for REGULAR Favorites held-return attribution.

    An event is exact only when every contributing cohort has complete,
    unestimated return attribution. Any estimated cohort moves the *whole*
    pooled event to estimated-only; missing cohorts exclude it from both.
    Separate subsets are not random samples and their nominal Student-t
    intervals do not adjust for correlation or selection bias.

    This runs only in the bounded research diagnostic path. It returns
    aggregates, never raw event identities, and cannot affect trading.
    """
    if not isinstance(folder_bots, dict) or not isinstance(profiles, dict):
        return {}
    categories = {}
    for bot_id, metric in folder_bots.items():
        profile = profiles.get(str(bot_id))
        if not isinstance(profile, dict) or not isinstance(metric, dict):
            continue
        kind = category_for(profile)
        events = categories.setdefault(kind, {})
        for row in metric.get('entry_timing') or []:
            if isinstance(row, dict):
                _collect(events, row)
    output = {}
    for kind, events in categories.items():
        subsets = {'exact_only': {}, 'estimated_only': {}}
        for identity, evidence in events.items():
            if evidence['missing'] or evidence['cost'] <= 0:
                continue
            key = 'estimated_only' if evidence['estimated'] else 'exact_only'
            subsets[key][identity] = evidence
        reports = {}
        for name, subset in subsets.items():
            reports[name] = dict(
                _report(subset, MIN_HOLD_RETURN_UNCERTAINTY_EVENTS),
                positive_return_events=sum(evidence['net'] > 0 for evidence in subset.values()),
                negative_return_events=sum(evidence['net'] < 0 for evidence in subset.values()),
                zero_return_events=sum(evidence['net'] == 0 for evidence in subset.values()),
            )
        output[kind] = reports
    return output

def summarize_statistics_holds(sources, profiles):
    """Read-only Favorites/statistics ROI evidence, separate from trade decisions.

    Resolve each event once in an exact five-cent/entry-time cohort and once
    across all cohorts of its market type. Only explicit hold-only return
    attribution qualifies for ROI; old realized exit P/L is never substituted.
    An outcome with incomplete return attribution remains visible as missing
    evidence rather than becoming a win, loss, or invented zero return.
    """
    from .favorite_statistics import PRICE_BUCKETS, TIME_BUCKETS, price_bucket

    category_events, cells = {}, {}
    for folder_bots in sources:
        if not isinstance(folder_bots, dict):
            continue
        for bot_id, bot in folder_bots.items():
            if not isinstance(bot, dict) or not isinstance(profiles.get(str(bot_id)), dict):
                continue
            for row in bot.get('entry_timing') or []:
                if not isinstance(row, dict):
                    continue
                market_type = row.get('market_type')
                time = row.get('horizon')
                price = _finite_decimal(row.get('price'))
                if not isinstance(market_type, str) or not market_type or time not in TIME_BUCKETS:
                    continue
                if price is None or not D('.70') <= price <= D('.95'):
                    continue
                bucket = price_bucket(price)
                if bucket not in PRICE_BUCKETS:
                    continue
                # Not all old "return_events" are settlement-based. Never use
                # those exit-altered values as evidence for a held trade.
                eligible = row if row.get('return_policy') == 'hold_only' else dict(row, return_events={})
                _collect(category_events.setdefault(market_type, {}), eligible)
                _collect(cells.setdefault((market_type, bucket, time), {}), eligible)

    by_cell = {}
    for (market_type, bucket, time), events in cells.items():
        by_cell.setdefault(market_type, {})[bucket + '|' + time] = _report(events)
    return dict(by_market_type={key: _report(events) for key, events in category_events.items()},
                by_cell=by_cell, basis='verified_hold_only', confidence=90)

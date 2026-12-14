#!/usr/bin/env python3
"""Build or replay a public, read-only Solana pool evidence report."""
import argparse
import concurrent.futures
import datetime as dt
import json
import math
import os
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from report import save_panels

ASSETS = {
    'USDC': ('usd-coin', 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v'),
    'SOL': ('solana', 'So11111111111111111111111111111111111111112'),
}
LIMITS = {'reserve_usd': 100_000, 'trades_1h': 5, 'volume_1h_usd': 1_000,
          'difference_bps': 50, 'max_reference_age_s': 900}


def positive(value):
    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) and parsed > 0 else 0.0
    except (TypeError, ValueError):
        return 0.0


def iso_time(epoch):
    return dt.datetime.fromtimestamp(epoch, dt.timezone.utc).isoformat(timespec='seconds')


def fetch(url, headers=None):
    request = Request(url, headers={'User-Agent': 'PoolWitness/1.0', 'Accept': 'application/json', **(headers or {})})
    with urlopen(request, timeout=20) as response:
        return json.load(response)


def collect():
    params = urlencode({'ids': ','.join(asset[0] for asset in ASSETS.values()), 'vs_currencies': 'usd',
                        'include_last_updated_at': 'true'})
    market_url = f'https://api.coingecko.com/api/v3/simple/price?{params}'
    urls = {symbol: f'https://api.geckoterminal.com/api/v2/networks/solana/tokens/{mint}/pools'
            for symbol, (_, mint) in ASSETS.items()}
    headers = {'x-cg-demo-api-key': os.environ['CG_DEMO_KEY']} if os.environ.get('CG_DEMO_KEY') else {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as workers:
        market = workers.submit(fetch, market_url, headers)
        snapshots = {symbol: workers.submit(fetch, url) for symbol, url in urls.items()}
        markets = market.result()
        pools = {symbol: task.result()['data'] for symbol, task in snapshots.items()}
    return {'schema': 1, 'captured_at': iso_time(dt.datetime.now(dt.timezone.utc).timestamp()),
            'market_url': market_url, 'pool_urls': urls, 'markets': markets, 'pools': pools}


def family_for(dex):
    aliases = {'raydium': 'Raydium', 'meteora': 'Meteora', 'orca': 'Orca',
               'whirlpool': 'Orca', 'pumpswap': 'PumpSwap', 'pump-fun': 'PumpSwap'}
    for prefix, name in aliases.items():
        if dex == prefix or dex.startswith(prefix + '-'):
            return name
    return dex


def evaluate(symbol, snap):
    gecko_id, mint = ASSETS[symbol]
    market = snap['markets'].get(gecko_id) or {}
    reference = positive(market.get('usd'))
    timestamp = positive(market.get('last_updated_at'))
    captured = dt.datetime.fromisoformat(snap['captured_at']).timestamp()
    age = round(captured - timestamp) if timestamp else None
    excluded = Counter()
    included = []
    seen = set()
    for item in snap['pools'][symbol]:
        attributes = item.get('attributes') or {}
        rel = item.get('relationships') or {}
        def relation(name):
            return ((rel.get(name) or {}).get('data') or {}).get('id', '')
        sides = [side for side in ('base_token', 'quote_token') if relation(side) == f'solana_{mint}']
        address = attributes.get('address') or ''
        dex = relation('dex')
        if len(sides) != 1 or not dex or not address:
            excluded['missing identity'] += 1
            continue
        if address in seen:
            excluded['duplicate pool'] += 1
            continue
        seen.add(address)
        side = sides[0]
        price = positive(attributes.get(side + '_price_usd'))
        liquidity = positive(attributes.get('reserve_in_usd'))
        txns = (attributes.get('transactions') or {}).get('h1') or {}
        trades = positive(txns.get('buys')) + positive(txns.get('sells'))
        volume = positive((attributes.get('volume_usd') or {}).get('h1'))
        if not price:
            excluded['missing price'] += 1
        elif liquidity < LIMITS['reserve_usd']:
            excluded['low reserve'] += 1
        elif trades < LIMITS['trades_1h']:
            excluded['too few trades'] += 1
        elif volume < LIMITS['volume_1h_usd']:
            excluded['low turnover'] += 1
        else:
            included.append({'pool': address, 'name': attributes.get('name') or address, 'dex': dex,
                             'family': family_for(dex), 'side': side, 'price': price,
                             'trades_1h': int(trades), 'volume_1h_usd': volume, 'reserve_usd': liquidity})
    grouped = defaultdict(list)
    for row in included:
        grouped[row['family']].append(row['price'])
    families = sorted([{'name': name, 'pools': len(prices), 'median': median(prices)}
                       for name, prices in grouped.items()], key=lambda v: v['name'])
    quotes = [f['median'] for f in families]
    mid = median(quotes) if quotes else None
    delta = 10_000 * (mid / reference - 1) if mid and reference else None
    spread = 10_000 * (max(quotes)-min(quotes))/mid if len(quotes) > 1 else None
    if not reference or age is None or age > LIMITS['max_reference_age_s'] or age < -60:
        verdict = 'REFERENCE UNAVAILABLE'
    elif len(quotes) < 2:
        verdict = 'THIN COVERAGE'
    elif max(abs(delta), spread) >= LIMITS['difference_bps']:
        verdict = 'REVIEW DIVERGENCE'
    else:
        verdict = 'WITHIN BAND'
    return {'symbol': symbol, 'mint': mint, 'as_of': snap['captured_at'], 'reference': reference or None,
            'reference_age_s': age, 'reference_time': iso_time(timestamp) if timestamp else None,
            'status': verdict, 'consensus': mid, 'delta_bps': delta, 'spread_bps': spread,
            'families': families, 'rows': included, 'excluded': dict(excluded),
            'total': len(snap['pools'][symbol]), 'pool_url': snap['pool_urls'][symbol],
            'market_url': snap['market_url']}


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def run():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--replay', type=Path, help='Read a recorded response bundle without network access')
    ap.add_argument('--out', type=Path, required=True, help='New directory for the report and evidence')
    args = ap.parse_args()
    if args.out.exists() and any(args.out.iterdir()):
        ap.exit(2, 'Choose a new or empty output directory. Existing reports are preserved.\n')
    try:
        snap = json.loads(args.replay.read_text()) if args.replay else collect()
        if snap.get('schema') != 1:
            raise ValueError('unrecognized snapshot version')
        rows = [evaluate(symbol, snap) for symbol in ASSETS]
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError, KeyError) as exc:
        ap.exit(1, f'No report produced: {exc}\n')
    args.out.mkdir(parents=True, exist_ok=True)
    write_json(args.out / 'sources.json', snap)
    write_json(args.out / 'report.json', {'limits': LIMITS, 'assets': rows})
    save_panels(args.out, rows, LIMITS)
    print(f"PoolWitness | Solana | {snap['captured_at']}")
    for row in rows:
        print(f"{row['symbol']:5} {row['status']:22}  {len(row['rows']):2}/{row['total']} pools  {len(row['families'])} venue families")
    print(f"Open {args.out / 'index.html'} for the observed values, pool links and decision trail.")


if __name__ == '__main__':
    run()

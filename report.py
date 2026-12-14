"""Build a small, self-contained evidence report."""
from html import escape

INK, MUTED, CANVAS, RULE = '#183830', '#49675d', '#f5f6f0', '#cbd7cd'
GREEN, AMBER = '#15664e', '#8a450e'


def safe(v):
    return escape(str(v), quote=True)


def number(v, digits=2):
    return 'unavailable' if v is None else f'{v:,.{digits}f}'


def svg_text(x, y, value, size=22, color=INK, bold=False, mono=False):
    face = 'DejaVu Sans Mono, monospace' if mono else 'DejaVu Sans, sans-serif'
    return (f'<text x="{x}" y="{y}" font-family="{face}" font-size="{size}" '
            f'font-weight="{700 if bold else 400}" fill="{color}">{safe(value)}</text>')


def line(x1, y, x2):
    return f'<path d="M{x1} {y}H{x2}" stroke="{RULE}" stroke-width="2"/>'


def base(title, stamp):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" role="img">'
            f'<title>{safe(title)}</title><rect width="1280" height="720" fill="{CANVAS}"/>',
            svg_text(56, 52, 'POOLWITNESS', 18, GREEN, True),
            svg_text(860, 52, stamp[:19].replace('T', ' ')+' UTC', 18, MUTED, mono=True),
            line(56, 72, 1224), svg_text(56, 148, title, 49, INK, True)]


def footer():
    return line(56, 649, 1224) + svg_text(56, 687, 'Data by CoinGecko API  /  GeckoTerminal onchain pools  /  Solana', 18, MUTED) + '</svg>'


def snapshot(assets):
    parts = base('Do Solana pools agree?', assets[0]['as_of'])
    parts += [svg_text(58, 197, 'One market reference and one vote per qualifying exchange family.', 25, MUTED)]
    for y, row in zip([259, 449], assets):
        good = row['status'] == 'WITHIN BAND'
        parts += [line(56, y-20, 1224), svg_text(58, y+48, row['symbol'], 54, INK, True),
                  svg_text(58, y+89, 'wrapped vault mint' if row['symbol']=='SOL' else 'native Solana mint', 18, MUTED),
                  svg_text(371, y+20, 'POOL MEDIAN', 16, MUTED, True),
                  svg_text(371, y+67, '$'+number(row['consensus'], 6), 35, INK, True),
                  svg_text(371, y+103, 'Market ref  $'+number(row['reference'], 6), 20, MUTED),
                  svg_text(843, y+20, 'OBSERVATION', 16, MUTED, True),
                  svg_text(843, y+65, row['status'], 25, GREEN if good else AMBER, True),
                  svg_text(843, y+103, str(len(row['families']))+' families  /  '+str(len(row['rows']))+' pools', 21, MUTED)]
    return ''.join(parts) + footer()


def detail(row):
    parts = base(row['symbol'] + '  /  Decision trail', row['as_of'])
    accepted, total = len(row['rows']), row['total']
    parts += [svg_text(58, 194, f'{accepted} of {total} sampled pools passed the activity and reserve checks.', 25, MUTED),
              svg_text(58, 255, 'QUALIFYING FAMILY', 16, MUTED, True),
              svg_text(562, 255, 'POOLS', 16, MUTED, True), svg_text(688, 255, 'MEDIAN (USD)', 16, MUTED, True)]
    for index, family in enumerate(row['families'][:5]):
        y = 300 + 45*index
        parts += [line(58,y-30,904), svg_text(58,y,family['name'][:34],23), svg_text(570,y,family['pools'],22),
                  svg_text(688,y,number(family['median'],6),22,mono=True)]
    beyond = max(len(row['families']) - 5, 0)
    if beyond:
        parts.append(svg_text(58, 523, f'+ {beyond} more in the evidence table',19,MUTED))
    parts += [line(58,540,1224),svg_text(58,579, 'POOL VS REFERENCE',15,MUTED,True),
              svg_text(58,620,number(row['delta_bps'],2)+' bp',28,INK,True),
              svg_text(470,579,'FAMILY SPREAD',15,MUTED,True),
              svg_text(470,620,number(row['spread_bps'],2)+' bp',28,INK,True),
              svg_text(866,579,'REFERENCE AGE',15,MUTED,True),
              svg_text(866,620,number(row['reference_age_s'],0)+' seconds',28,INK,True)]
    return ''.join(parts)+footer()


def save_panels(out, assets, limits):
    (out/'overview.svg').write_text(snapshot(assets))
    sections=[]
    for row in assets:
        symbol=row['symbol']
        fname=symbol.lower()+'.svg'
        (out/fname).write_text(detail(row))
        pools=[]
        for p in sorted(row['rows'], key=lambda p: (p['family'], p['name'])):
            link='https://www.geckoterminal.com/solana/pools/'+p['pool']
            pools.append('<tr>'+''.join([f'<td><a href="{safe(link)}">{safe(p["name"])}</a></td>',
                   f'<td>{safe(p["family"])}</td><td>{safe(p["side"].split("_")[0])}</td>',
                   f'<td>{number(p["price"],6)}</td><td>{number(p["volume_1h_usd"],0)}</td>',
                   f'<td>{p["trades_1h"]}</td><td>{number(p["reserve_usd"],0)}</td>'])+'</tr>')
        rejects=', '.join(f'{count} {reason}' for reason,count in row['excluded'].items()) or 'None'
        sections.append(f'<section id="{symbol.lower()}"><h2>{symbol} evidence</h2><img src="{fname}" '
                        f'alt="{safe(symbol)}. {safe(row["status"])}. Cross-family median {number(row["consensus"],6)} USD.">'
                        f'<p><strong>Mint</strong> <code>{safe(row["mint"])}</code><br><strong>Filtered pools</strong> {safe(rejects)}'
                        f'<br><strong>Reference updated</strong> {safe(row["reference_time"])}'
                        f'<br><strong>Sources</strong> <a href="{safe(row["market_url"])}">CoinGecko reference</a> · '
                        f'<a href="{safe(row["pool_url"])}">GeckoTerminal Solana pool sample</a></p>'
                        '<div class="scroll"><table><caption>All qualifying pools</caption><thead><tr>'
                        +''.join('<th scope="col">'+cell+'</th>' for cell in ('Pool','Family','Mint side','USD price','1h volume, USD','1h trades','Reserve, USD'))
                        +'</tr></thead><tbody>'+''.join(pools)+'</tbody></table></div></section>')
    style='''
body{max-width:1152px;margin:0 auto;padding:20px 4vw;background:#f5f6f0;color:#183830;font:17px/1.55 system-ui,sans-serif}
nav{display:flex;flex-wrap:wrap;gap:20px;align-items:center;padding-bottom:16px;border-bottom:1px solid #bdcfc5}
nav strong{margin-right:auto} a{color:#125a45}img{width:100%;display:block;border:1px solid #cbd7cd}
section{margin-top:35px}section h2{font-size:1.9em}code{overflow-wrap:anywhere}.scroll{overflow:auto}
table{min-width:780px;width:100%;border-collapse:collapse}th,td{text-align:left;font-variant-numeric:tabular-nums;border-bottom:1px solid #cbd7cd;padding:8px}
caption{text-align:left;font-weight:700;margin-bottom:8px}@media(max-width:600px){body{font-size:15px}nav{gap:10px}}'''
    filters=(f"Each mint must match the base or quote side. Eligible pools have at least ${limits['reserve_usd']:,} "
             f"in reserves, ${limits['volume_1h_usd']:,} of hourly turnover and {limits['trades_1h']} trades in the last hour. "
             "Pool addresses are deduplicated. The median is taken inside each named protocol family, then across families with equal weight. "
             f"A reference older than {limits['max_reference_age_s']//60} minutes or missing receives no verdict. "
             f"Fewer than two families gives thin coverage. A reference deviation or a family spread of at least {limits['difference_bps']} basis points triggers review.")
    (out/'index.html').write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
      'content="width=device-width,initial-scale=1"><title>PoolWitness | Solana evidence report</title><style>'+style+'</style></head><body>'
      '<nav><strong>PoolWitness</strong><a href="#usdc">USDC evidence</a><a href="#sol">SOL evidence</a>'
      '<a href="#method">Method</a><a href="report.json">JSON</a></nav><h1>Solana market evidence</h1>'
      '<img src="overview.svg" alt="Snapshot of observed Solana pool prices compared with CoinGecko market references.">'
      +''.join(sections)+'<section id="method"><h2>Method and limits</h2><p>'+safe(filters)+'</p><p>'
      'Samples include the first page of CoinGecko’s ranked pool list. Exchange-family grouping reduces the influence of sister pools. '
      'The two feeds may share underlying prices. USD observations do not establish executable size, slippage, redemption, or an independent oracle. '
      'Unknown exchange IDs are kept distinct and may be related. Each filter count records the first failed check.</p></section>'
      '<p><a href="https://www.coingecko.com/en/api">Data by CoinGecko API</a> · <a href="https://www.geckoterminal.com/">GeckoTerminal</a>'
      ' · <a href="sources.json">Recorded source responses</a></p></body></html>',encoding='utf-8')

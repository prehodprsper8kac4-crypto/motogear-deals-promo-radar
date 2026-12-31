# ::ILANG
# [TYPE:static-build][LANG:zh]
# ::RULE{从配置和官方快照生成页面 不臆测价格日期或域名}
import csv
import json
import os
import re
import shutil
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from html import escape as esc
from string import Template
from urllib.parse import urlsplit, quote
from xml.etree import ElementTree as ET
from config import settings, ROOT
from scraper import current, money

cfg, stores = settings()
src, dest = ROOT/'templates', ROOT/'site'
snapshot = json.loads((ROOT/'data/offers.json').read_text(encoding='utf8'))
base = cfg['base_url']
if base.startswith('http://localhost') and os.getenv('CF_PAGES_URL'):
    base = os.environ['CF_PAGES_URL'].rstrip('/')
brand = cfg['brand']
clock = datetime.now(timezone.utc)
cutoff = clock - timedelta(hours=int(cfg['max_age_hours']))
month = clock.strftime('%B %Y')
checks = snapshot['checks']
live = []
for row in snapshot['offers']:
    if row['provider'] not in stores or not current(row):
        continue
    home, source, _ = stores[row['provider']]
    if row['source_url'] != source or row['currency'] != cfg['currency']:
        continue
    if not all(row[k].startswith(home+'/') for k in ('offer_url','evidence_url')):
        raise ValueError('Non-official outbound URL')
    if not cutoff <= datetime.fromisoformat(row['fetched_at']) <= clock + timedelta(minutes=5):
        continue
    money(row['price'])
    row['category'] = cfg['groups'][row['provider']]
    if not re.search(r'clearance|closeout|last size|sold out', row['title'], re.I):
        live.append(row)


def slug(s):
    return re.sub('[^a-z0-9]+','-',s.lower()).strip('-')


def storepath(name):
    return '/stores/'+slug(name)+'/'


def path(r):
    return '/deals/'+slug(r['provider']+' '+r['title'])+'/'


def savings(r):
    if 'reference_price' not in r:
        return 0
    old = Decimal(money(r['reference_price']))
    return int((old-Decimal(r['price']))*100/old)


def label(r):
    return f"{r['provider']} {r['title']}"


def price(r):
    return '$'+r['price']+' USD/mo'


def context(r):
    parts = [r['term']]
    if r.get('upfront'):
        parts.append('$'+r['upfront']+' upfront')
    if r.get('renewal'):
        parts.append('Then $'+r['renewal']+'/mo')
    elif r.get('reference_price'):
        parts.append('Monthly billing $'+r['reference_price']+'/mo')
    return ' · '.join(parts)


def time(r):
    return r['fetched_at'][:16].replace('T',' ')+' UTC'


def tmpl(file, **data):
    return Template((src/file).read_text(encoding='utf8')).substitute(**data)


def product(r):
    o = dict(price=r['price'], priceCurrency=r['currency'], url=r['offer_url'],
             seller={'@type':'Organization','name':r['provider']})
    o['@type'] = 'Offer'
    o['description'] = context(r)
    o['priceSpecification'] = {'@type':'UnitPriceSpecification','price':r['price'],'priceCurrency':r['currency'],'unitCode':'MON'}
    if r.get('availability'):
        o['availability'] = 'https://schema.org/'+r['availability']
    if r.get('valid_until'):
        o['priceValidUntil'] = r['valid_until']
    if r.get('valid_from'):
        o['validFrom'] = r['valid_from']
    result = {'@type':'Product','name':label(r),'url':base+path(r),'offers':o,
              'description':f"{label(r)} is listed at {price(r)}. {context(r)}."}
    if r.get('image'):
        result['image'] = r['image']
    return result


def listing(rows):
    return {'@type':'ItemList','itemListElement':[
        {'@type':'ListItem','position':i, 'url':base+path(r)} for i,r in enumerate(rows,1)]}


def card(r):
    return (f'<a class="plan" href="{path(r)}"><span class="name">{esc(label(r))}</span>'
            f'<span class="amount">${r["price"]}<small>/mo</small></span>'
            f'<span class="meta">{esc(r["feature"])}</span><span class="terms">{esc(context(r))}</span></a>')


def cards(rows):
    return '<div class="cards">'+''.join(map(card,rows))+'</div>' if rows else empty


def page(route, title, desc, body, graph, stamp, trail):
    url = base+route
    if url in seen:
        raise ValueError('URL collision '+url)
    seen.add(url)
    if trail:
        links = [('Home','/')]+trail
        graph.append({'@type':'BreadcrumbList','itemListElement':[
            {'@type':'ListItem','name':n,'position':i,'item':base+p} for i,(n,p) in enumerate(links,1)]})
        crumbs = '<div class="trail">'+' / '.join(f'<a href="{p}">{esc(n)}</a>' for n,p in links)+'</div>'
    else:
        crumbs = ''
    schema = json.dumps({'@context':'https://schema.org','@graph':graph},ensure_ascii=False).replace('<', r'\u003c')
    html = tmpl('base.html', lang=cfg['locale'],brand=esc(brand),title=esc(title+' | '+month+' · '+brand),
                desc=esc(desc+' '+month+'.'),url=esc(url),base=esc(base),body=body,
                crumbs=crumbs,schema=schema,disclosure=disclosure)
    folder = dest / route.strip('/')
    folder.mkdir(exist_ok=True, parents=True)
    (folder/'index.html').write_text(html, encoding='utf8')
    node = ET.SubElement(xml,'url')
    ET.SubElement(node,'loc').text = url
    if stamp:
        ET.SubElement(node,'lastmod').text = stamp


def summary(rows):
    if not rows:
        return 'Official pricing'
    return 'From $'+min([r['price'] for r in rows],key=Decimal)+'/mo'


def partner(name, link):
    affiliate = stores[name][2]
    return affiliate.replace('{url}', quote(link,safe='')) if affiliate else link


if cfg['order']=='savings':
    live.sort(key=lambda r:-savings(r))
elif cfg['order']=='price':
    live.sort(key=lambda r:Decimal(r['price']))
if dest.exists():
    shutil.rmtree(dest)
dest.mkdir()
for asset in ('style.css','lid.svg'):
    shutil.copyfile(src/asset,dest/asset)
from social import render
render(dest/'share.png', len(live), len(stores))
seen = set()
xml = ET.Element('urlset',xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
empty = '<p>No confirmed promotional rate. See the provider’s current pricing.</p>'
disclosure = ('Affiliate disclosure: We may earn a commission if you buy through a marked affiliate link.'
              if any(v[2] for v in stores.values()) else
              'Affiliate disclosure: Current links go directly to providers. Any future affiliate links will be labeled and may earn us a commission.')
categories = cfg['categories']
ts = max((c['checked_at'] for c in checks.values()),default=None)
for name, (home, source, aff) in stores.items():
    rows = [r for r in live if r['provider']==name]
    group = cfg['groups'][name]
    category = categories[group]
    url = storepath(name)
    status = checks.get(name,{})
    stamp = status.get('checked_at') if status.get('url')==source else None
    note = 'Last check: '+stamp[:16].replace('T',' ')+' UTC.' if stamp else 'Awaiting first check.'
    if status.get('status')!='read':
        note += ' Source unavailable at last check.'
    target = partner(name,source)
    link = (f'<p>We may earn a commission through this affiliate link.</p><a class="button" rel="sponsored nofollow" href="{esc(target)}">Visit {esc(name)} ↗</a>' if aff else '')
    body = tmpl(cfg['provider'], name=esc(name),category=esc(category),note=note,source=esc(source),partner=link,cards=cards(rows))
    graph = [product(r) for r in rows]
    service = {'@type':'Service','name':name+' '+category,'url':base+url}
    if len(rows)>1:
        prices=sorted([r['price'] for r in rows],key=Decimal)
        service['offers']={'@type':'AggregateOffer','lowPrice':prices[0],'highPrice':prices[-1],
                           'offerCount':len(rows),'priceCurrency':cfg['currency'],'offers':[p['offers'] for p in graph]}
    elif rows:
        service['offers']=graph[0]['offers']
    page(url, name+' · '+category+' · '+summary(rows), name+' '+category+'. '+summary(rows)+'. '+note,
         body, [service]+graph, stamp, [(name,url)])
    for r in rows:
        body = tmpl(cfg['deal'],category=esc(category),model=esc(label(r)),price=esc(r['price']),feature=esc(r['feature']),
                    terms=esc(context(r)),source=esc(source),target=esc(partner(name,r['offer_url'])),
                    cta=('Affiliate link · ' if aff else '')+'View at '+esc(name),rel='rel="sponsored nofollow"' if aff else '',
                    disclosure='We may earn a commission through this affiliate link.' if aff else '',
                    time=time(r),expiry='Valid through '+r['valid_until'] if r.get('valid_until') else 'No confirmed end date.')
        page(path(r),label(r)+' · '+category+' · '+price(r),
             product(r)['description']+' '+r['feature']+'.',body,[product(r)],r['fetched_at'],[(name,url),(r['title'],path(r))])

panels, tables, names, ordered = [], [], [], []
for group,category in categories.items():
    rows=[r for r in live if r['category']==group]
    ordered.extend(rows)
    providers=[n for n in stores if cfg['groups'][n]==group]
    chips=''.join(f'<a href="{storepath(n)}">{esc(n)} ↗</a>' for n in providers)
    if rows:
        names.append(rows[0]['provider'])
    top=card(rows[0]) if rows else empty
    rest=cards(rows[1:]) if len(rows)>1 else ''
    panels.append(f'<section id="{group}" class="panel {group}"><header><i></i><h2>{esc(category)}</h2><b>{len(rows)} plans</b></header>'
                  f'<div class="feature">{top}</div><div class="chips">{chips}</div>{rest}</section>')
    trs=''.join(f'<tr data-price="{r["price"]}"><td><a href="{path(r)}">{esc(label(r))}</a></td>'
                f'<td>${r["price"]}</td><td>{esc(context(r))}</td><td>{time(r)}</td></tr>' for r in rows)
    tables.append(f'<h2>{esc(category)}</h2><div class="scroll"><table><thead><tr><th>Provider / Plan</th><th>USD/mo</th><th>Billing</th><th>Checked</th></tr></thead><tbody>{trs}</tbody></table></div>')
title = ' & '.join(categories.values())+' · '+', '.join(names)
desc = f'Compare {len(live)} US promotional rates for '+cfg['niche']+'. Check initial terms, annual billing and renewals.'
page('/',title,desc,tmpl(cfg['index'],panels=''.join(panels),count=len(live),providers=len(stores),
                          stamp=ts[:16].replace('T',' ')+' UTC' if ts else 'Awaiting update'),[listing(ordered)],ts,[])
page('/compare/','Compare '+title,desc+' Download the price sheet.',tmpl(cfg['compare'],tables=''.join(tables)),
     [listing(ordered)],ts,[('Compare','/compare/')])
with (dest/'offers.csv').open('w',newline='',encoding='utf-8-sig') as f:
    writer = csv.writer(f)
    writer.writerow(cfg['fields'])
    for r in live:
        writer.writerow([("'" if str(r.get(k,'')).lstrip().startswith(('=','+','-','@')) else '')+str(r.get(k,'')) for k in cfg['fields']])
ET.ElementTree(xml).write(dest/'sitemap.xml',encoding='utf-8',xml_declaration=True)
(dest/'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: '+base+'/sitemap.xml\n',encoding='utf8')
(dest/'404.html').write_text('<title>Listing unavailable</title><h1>Listing unavailable</h1><a href="/">Current offers</a>',encoding='utf8')
print(len(live),'listings,',len(seen),'sitemap URLs,',base)

# ::ILANG
# [TYPE:verification][LANG:zh]
# ::RULE{核对每页 canonical 和结构化数据 清点真实优惠}
import re
import csv
import io
from concurrent.futures import ThreadPoolExecutor
import json
import sys
from xml.etree import ElementTree as ET
from urllib.request import Request, urlopen
from config import ROOT, settings, JOB

cfg, stores = settings()
assert "cron: '"+cfg['cron']+"'" in JOB.read_text(encoding='utf8')
base = cfg['base_url']
site = ROOT/'site'
online = '--online' in sys.argv


def read(path):
    if online:
        assert base.startswith('https://')
        req = Request(base+path, headers={'User-Agent': f"{cfg['brand']}-SiteCheck/1.0 (+{base}/)"})
        with urlopen(req,timeout=30) as r:
            assert r.url == base+path and r.status == 200
            return r.read().decode()
    return (site/path.strip('/')/('index.html' if path.endswith('/') else '')).read_text(encoding='utf8')


assert 'Sitemap: '+base+'/sitemap.xml' in read('/robots.txt')
urls = [e.text for e in ET.fromstring(read('/sitemap.xml')).findall('.//{*}loc')]
assert len(set(urls)) == len(urls)
deals = {url for url in urls if url.startswith(base+'/deals/')}
assert len(urls)==2+len(stores)+len(deals)
assert all(url.startswith(base+'/') for url in urls)
rows = list(csv.DictReader(io.StringIO(read('/offers.csv').lstrip('\ufeff'))))
assert len(rows) == len(deals) == len({(r['provider'], r['title'].casefold(), r['currency']) for r in rows})


assert {r['category'] for r in rows}==set(cfg['categories'])
assert all(list(cfg['groups'].values()).count(g)>=5 for g in cfg['categories'])
assert all(e.find('{*}lastmod') is not None for e in ET.fromstring(read('/sitemap.xml')))


for row in rows:
    capacity = re.search(r' (\d+)GB
    html = read(url[len(base):])
    assert re.findall('<link rel="canonical" href="(.*?)"',html)==[url]
    assert 'Affiliate disclosure:' in html and 'We receive no referral commission' not in html
    if url == base+'/':
        for group in cfg['categories']:
            panel = html.split('<section id="'+group+'"')[1].split('</section>')[0]
            assert 'class="feature"><a class="plan"' in panel
            for name in stores:
                slug = re.sub('[^a-z0-9]+','-',name.lower()).strip('-')
                assert ('/stores/'+slug+'/' in panel)==(cfg['groups'][name]==group)
            assert len(re.findall('href="/deals/',panel))==sum(r['category']==group for r in rows)
    graph = json.loads(re.search('application/ld\\+json">(.*?)</script>',html).group(1))['@graph']
    if url in deals:
        offer = graph[0]['offers']
        assert offer['@type']=='Offer' and float(offer['price'])>0 and offer['priceCurrency']==cfg['currency']
        assert offer['url'].startswith('https://') and offer['price'] in html
    if url in (base+'/',base+'/compare/'):
        assert {i['url'] for i in graph[0]['itemListElement']}==deals
        assert {base+p for p in re.findall('href="(/deals/[^"]+)"',html)}==deals
if online:
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(check, urls))
else:
    for url in urls:
        check(url)
print('Verified',len(urls),'URLs and',len(deals),'deal pages')
,row['title'])
    if capacity:
        assert row['feature'].endswith(' '+capacity[1]+' GB RAM')


def check(url):
    html = read(url[len(base):])
    assert re.findall('<link rel="canonical" href="(.*?)"',html)==[url]
    assert 'Affiliate disclosure:' in html and 'We receive no referral commission' not in html
    if url == base+'/':
        for group in cfg['categories']:
            panel = html.split('<section id="'+group+'"')[1].split('</section>')[0]
            assert 'class="feature"><a class="plan"' in panel
            for name in stores:
                slug = re.sub('[^a-z0-9]+','-',name.lower()).strip('-')
                assert ('/stores/'+slug+'/' in panel)==(cfg['groups'][name]==group)
            assert len(re.findall('href="/deals/',panel))==sum(r['category']==group for r in rows)
    graph = json.loads(re.search('application/ld\\+json">(.*?)</script>',html).group(1))['@graph']
    if url in deals:
        offer = graph[0]['offers']
        assert offer['@type']=='Offer' and float(offer['price'])>0 and offer['priceCurrency']==cfg['currency']
        assert offer['url'].startswith('https://') and offer['price'] in html
    if url in (base+'/',base+'/compare/'):
        assert {i['url'] for i in graph[0]['itemListElement']}==deals
        assert {base+p for p in re.findall('href="(/deals/[^"]+)"',html)}==deals
if online:
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(check, urls))
else:
    for url in urls:
        check(url)
print('Verified',len(urls),'URLs and',len(deals),'deal pages')

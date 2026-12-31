# ::ILANG
# [TYPE:verification][LANG:zh]
# ::RULE{核对每页 canonical 和结构化数据 清点真实优惠}
import re
import json
import sys
from xml.etree import ElementTree as ET
from urllib.request import urlopen
from config import ROOT, settings, JOB

cfg, stores = settings()
assert "cron: '"+cfg['cron']+"'" in JOB.read_text(encoding='utf8')
base = cfg['base_url']
site = ROOT/'site'
online = '--online' in sys.argv


def read(path):
    if online:
        assert base.startswith('https://')
        with urlopen(base+path,timeout=18) as r:
            assert r.url == base+path and r.status == 200
            return r.read().decode()
    return (site/path.strip('/')/('index.html' if path.endswith('/') else '')).read_text(encoding='utf8')


assert 'Sitemap: '+base+'/sitemap.xml' in read('/robots.txt')
urls = [e.text for e in ET.fromstring(read('/sitemap.xml')).findall('.//{*}loc')]
assert len(set(urls)) == len(urls)
deals = {url for url in urls if url.startswith(base+'/deals/')}
assert len(urls)==2+len(stores)+len(deals)
for url in urls:
    assert url.startswith(base+'/')
    html = read(url[len(base):])
    assert re.findall('<link rel="canonical" href="(.*?)"',html)==[url]
    graph = json.loads(re.search('application/ld\\+json">(.*?)</script>',html).group(1))['@graph']
    if url in deals:
        offer = graph[0]['offers']
        assert offer['@type']=='Offer' and float(offer['price'])>0 and offer['priceCurrency']==cfg['currency']
        assert offer['url'].startswith('https://') and offer['price'] in html
    if url in (base+'/',base+'/compare/'):
        assert {i['url'] for i in graph[0]['itemListElement']}==deals
        assert {base+p for p in re.findall('href="(/deals/[^"]+)"',html)}==deals
print('Verified',len(urls),'URLs and',len(deals),'deal pages')

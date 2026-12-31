# ::ILANG
# [TYPE:config][LANG:zh]
# ::RULE{解析站点配置 同步定时器 禁止执行配置中的代码}
from pathlib import Path
from urllib.parse import urlsplit
import re

ROOT = Path(__file__).resolve().parent
RULES = ROOT / '.ilang/site.ilang'
JOB = ROOT / '.github/workflows/update.yml'


def settings(file=RULES):
    cfg, stores, section = {}, {}, ''
    cfg.update(categories={}, groups={}, programs={})
    for raw in file.read_text(encoding='utf8').splitlines():
        s = raw.strip()
        if s.startswith('::STATE{@SITE,'):
            cfg.update(dict(x.strip().split(':', 1) for x in s[15:-1].split(',')))
        elif s.startswith('::MODULE{'):
            section = s[9:].split('|')[0].split('}')[0]
        elif not s or s.startswith(('::', '[', '#')):
            continue
        elif section == 'CATEGORIES':
            key, label = s.split('=',1)
            if not re.fullmatch('[a-z]+',key) or not label:
                raise ValueError(s)
            cfg['categories'][key] = label
        elif section == 'PROVIDERS':
            name, home, url, affiliate, group, program = map(str.strip, s.split('|'))
            if (not name or name in stores or not re.fullmatch(r'https://[a-z0-9.-]+', home)
                    or not url.startswith(home + '/') or (affiliate and not affiliate.startswith('https://'))):
                raise ValueError(s)
            if group not in cfg['categories'] or not program.startswith('https://'):
                raise ValueError(s)
            cfg['groups'][name] = group
            cfg['programs'][name] = program
            stores[name] = (home, url, affiliate)
        elif section == 'FIELDS':
            cfg['fields'] = s.split()
        elif section in ('SITE', 'RENDER'):
            k, v = s.split('=', 1)
            cfg[k] = v
    if not stores or urlsplit(cfg['base_url']).netloc != cfg['domain']:
        raise ValueError('Check domain and providers')
    if not re.fullmatch(r'[0-9 */,-]+', cfg['cron']) or len(cfg['cron'].split()) != 5:
        raise ValueError('Invalid schedule')
    if not set('provider title price currency offer_url source_url fetched_at'.split()) <= set(cfg['fields']):
        raise ValueError('Missing required fields')
    return cfg, stores


if __name__ == '__main__':
    cron = settings()[0]['cron']
    JOB.write_text(re.sub(r"cron: '[^']+'", f"cron: '{cron}'", JOB.read_text()), encoding='utf8')

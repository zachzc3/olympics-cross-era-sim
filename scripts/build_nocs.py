"""NOC codes, names and flags from Wikipedia's "List of IOC country codes" (rendered once with action=parse).

python -I scripts/build_nocs.py raw/ioc_codes_parse.json raw/nocs.json [--flags]

--flags downloads each NOC's 40px flag thumbnail from Wikimedia Commons into flags/<CODE>.png (national flags are
public domain; a few historic ones are CC BY-SA, see README), one request at a time.
"""
import html
import json
import os
import re
import sys
import time
import urllib.request

UA = 'sports-history-data-builder/1.0 (personal research script; one request at a time)'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Teams the list does not give a row of its own (or gives under another code)
EXTRA = {
    'ZZX': ('Mixed team', None), 'ROC': ('ROC', 'Olympic_flag.svg'), 'OAR': ('Olympic Athletes from Russia', 'Olympic_flag.svg'),
    'AIN': ('Individual Neutral Athletes', 'Olympic_flag.svg'), 'IOA': ('Independent Olympic Athletes', 'Olympic_flag.svg'),
    'IOP': ('Independent Olympic Participants', 'Olympic_flag.svg'), 'EOR': ('Refugee Olympic Team', 'Olympic_flag.svg'),
    'EUN': ('Unified Team', 'Olympic_flag.svg'), 'MIX': ('Mixed team', None),
    'TWN': ('Republic of China (Taiwan)', None), 'ROT': ('Refugee Olympic Team', 'Olympic_flag.svg'),
}
RINGS = 'https://upload.wikimedia.org/wikipedia/commons/thumb/5/5c/Olympic_rings_without_rims.svg/40px-Olympic_rings_without_rims.svg.png'


def main(src, dst, flags=False):
    h = json.load(open(src, encoding='utf8'))['parse']['text']
    out = {}
    for r in h.split('<tr')[1:]:
        m = re.search(r'class="monospaced">([A-Z0-9]{3})<', r)
        if not m:
            continue
        code = m.group(1)
        tds = r.split('<td')
        cell = tds[2] if len(tds) > 2 else ''
        img = re.search(r'src="(//[^"]+?/)\d+px-([^"?]+)', cell)
        names = [html.unescape(re.sub(r'<[^>]+>', '', x)).strip() for x in re.findall(r'<a [^>]*>(.*?)</a>', cell)]
        names = [n for n in names if n]
        if code not in out:
            out[code] = dict(name=names[0] if names else code, flag=('https:' + img.group(1) + '40px-' + img.group(2)) if img else None)
    twn_flag = out.get('ROC', {}).get('flag')  # the list's ROC row is the Republic of China (1932-1976)
    for c, (nm, f) in EXTRA.items():
        if c not in out or c in ('EUN', 'ROC') or not out[c]['flag']:
            out[c] = dict(name=nm, flag=RINGS if f else None)
    out['TWN']['flag'] = twn_flag
    json.dump(out, open(dst, 'w', encoding='utf8'), ensure_ascii=False, indent=0)
    print(len(out), 'codes', file=sys.stderr)
    if flags:
        os.makedirs(os.path.join(ROOT, 'flags'), exist_ok=True)
        for c, d in out.items():
            p = os.path.join(ROOT, 'flags', c + '.png')
            if not d['flag'] or os.path.exists(p):
                continue
            for attempt in range(5):
                try:
                    data = urllib.request.urlopen(urllib.request.Request(d['flag'], headers={'User-Agent': UA}), timeout=60).read()
                    open(p, 'wb').write(data)
                    break
                except Exception as e:
                    print('retry', c, e, file=sys.stderr)
                    time.sleep(10 * (attempt + 1))
            time.sleep(1)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], '--flags' in sys.argv)

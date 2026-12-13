"""Fetch Sports Media Watch's Olympics viewership articles through the site's public WordPress API, one request at a time.

python -I scripts/fetch_smw.py search "<terms>"     # -> raw/smw/posts.jsonl (id, date, link, title, html)

Figures are published on the TV ratings tab credited and linked to each article (see README); raw/ is not committed.
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'raw', 'smw')
UA = 'sports-history-data-builder/1.0 (personal research script; one request at a time)'
API = 'https://www.sportsmediawatch.com/wp-json/wp/v2/'


def get(path, **q):
    url = API + path + '?' + urllib.parse.urlencode(q)
    for attempt in range(6):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60)
            return json.loads(r.read()), int(r.headers.get('X-WP-TotalPages', '1'))
        except urllib.error.HTTPError as e:
            if e.code == 400:
                return [], 0
            print('retry', e, file=sys.stderr)
        except Exception as e:
            print('retry', e, file=sys.stderr)
        time.sleep(5 * (attempt + 1))
    raise SystemExit('API kept failing')


def search(terms, pages=5):
    os.makedirs(OUT, exist_ok=True)
    op = os.path.join(OUT, 'posts.jsonl')
    have = set()
    if os.path.exists(op):
        have = {json.loads(l)['id'] for l in open(op, encoding='utf8')}
    with open(op, 'a', encoding='utf8') as f:
        for p in range(1, pages + 1):
            rows, total = get('posts', search=terms, per_page=50, page=p, _fields='id,date,link,title,content')
            for r in rows:
                if r['id'] in have:
                    continue
                have.add(r['id'])
                f.write(json.dumps(dict(id=r['id'], date=r['date'], link=r['link'], title=r['title']['rendered'],
                                        html=r['content']['rendered']), ensure_ascii=False) + '\n')
            if p >= total:
                break
            time.sleep(2)


if __name__ == '__main__':
    if sys.argv[1] == 'search':
        search(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 5)


def by_ids(ids):
    """Fetch named posts (ids or slugs) into raw/smw/posts.jsonl."""
    op = os.path.join(OUT, 'posts.jsonl')
    have = {json.loads(l)['id'] for l in open(op, encoding='utf8')} if os.path.exists(op) else set()
    with open(op, 'a', encoding='utf8') as f:
        for x in ids:
            rows, _ = (get('posts/' + x, _fields='id,date,link,title,content') if x.isdigit()
                       else get('posts', slug=x, _fields='id,date,link,title,content'))
            for r in rows if isinstance(rows, list) else [rows]:
                if r['id'] not in have:
                    have.add(r['id'])
                    f.write(json.dumps(dict(id=r['id'], date=r['date'], link=r['link'], title=r['title']['rendered'],
                                            html=r['content']['rendered']), ensure_ascii=False) + '\n')
            time.sleep(2)


if __name__ == '__main__' and sys.argv[1] == 'ids':
    by_ids(sys.argv[2:])

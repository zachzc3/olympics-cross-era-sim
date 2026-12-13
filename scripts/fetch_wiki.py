"""Fetch Wikipedia articles' wikitext, 25 titles per request, one request at a time.

python -I scripts/fetch_wiki.py seasons <seasons.json> <out_dir>     # every team-season article ("1985 Chicago Bears season")
python -I scripts/fetch_wiki.py titles <titles.txt> <out_dir>        # any list of titles, one per line

Writes <out_dir>/pages.jsonl: {"q": title asked, "title": resolved title (after redirects), "text": wikitext} and skips
titles already fetched. A missing article is written with "title": null.
"""
import gzip
import json
import os
import sys
import time
import urllib.parse
import urllib.request

UA = 'sports-history-data-builder/1.0 (personal research script; one request at a time)'


def api(ts):
    q = urllib.parse.urlencode(dict(action='query', prop='revisions', rvprop='content', rvslots='main', redirects=1,
                                    titles='|'.join(ts), format='json', formatversion=2, maxlag=5))
    for attempt in range(8):
        try:
            req = urllib.request.Request('https://en.wikipedia.org/w/api.php?' + q, headers={'User-Agent': UA, 'Accept-Encoding': 'gzip'})
            resp = urllib.request.urlopen(req, timeout=90)
            raw = resp.read()
            if resp.headers.get('Content-Encoding') == 'gzip':
                raw = gzip.decompress(raw)
            r = json.loads(raw)
            if 'error' in r and r['error'].get('code') == 'maxlag':
                time.sleep(10 * (attempt + 1))
                continue
            return r
        except Exception as e:  # network hiccup: back off and retry
            print('retry', e, file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    raise SystemExit('Wikipedia API kept failing')


def fetch(titles, out):
    os.makedirs(out, exist_ok=True)
    op = os.path.join(out, 'pages.jsonl')
    done = set()
    if os.path.exists(op):
        for line in open(op, encoding='utf8'):
            done.add(json.loads(line)['q'])
    todo = [t for t in dict.fromkeys(titles) if t not in done]
    print(f'{len(titles)} titles, {len(todo)} to fetch', file=sys.stderr)
    with open(op, 'a', encoding='utf8') as f:
        for i in range(0, len(todo), 25):
            batch = todo[i:i + 25]
            r = api(batch)['query']
            norm = {n['from']: n['to'] for n in r.get('normalized', [])}
            red = {n['from']: n['to'] for n in r.get('redirects', [])}
            pages = {p['title']: p for p in r.get('pages', [])}
            for t in batch:
                rt = norm.get(t, t)
                rt = red.get(rt, rt)
                p = pages.get(rt)
                text = p['revisions'][0]['slots']['main']['content'] if p and 'revisions' in p else None
                f.write(json.dumps(dict(q=t, title=rt if text else None, text=text), ensure_ascii=False) + '\n')
            f.flush()
            time.sleep(1)


if __name__ == '__main__':
    mode, src, out = sys.argv[1:4]
    if mode == 'coords':
        pass
    elif mode == 'seasons':
        rows = json.load(open(src, encoding='utf8'))
        fetch([f"{r['s']} {r['nm']} season" for r in rows], out)
    else:
        fetch([l.strip() for l in open(src, encoding='utf8') if l.strip()], out)


def fetch_coords(titles, outp):
    """Primary coordinates of each article: {title asked: [lat, lon] or null}."""
    have = json.load(open(outp, encoding='utf8')) if os.path.exists(outp) else {}
    todo = [t for t in dict.fromkeys(titles) if t not in have]
    for i in range(0, len(todo), 25):
        batch = todo[i:i + 25]
        q = urllib.parse.urlencode(dict(action='query', prop='coordinates', coprimary='primary', colimit='max', redirects=1,
                                        titles='|'.join(batch), format='json', formatversion=2, maxlag=5))
        req = urllib.request.Request('https://en.wikipedia.org/w/api.php?' + q, headers={'User-Agent': UA})
        r = None
        for attempt in range(6):
            try:
                r = json.loads(urllib.request.urlopen(req, timeout=60).read())['query']
                break
            except Exception as e:  # back off and retry
                print('retry', e, file=sys.stderr)
                time.sleep(10 * (attempt + 1))
        if r is None:
            continue
        norm = {n['from']: n['to'] for n in r.get('normalized', [])}
        red = {n['from']: n['to'] for n in r.get('redirects', [])}
        pages = {p['title']: p for p in r.get('pages', [])}
        for t in batch:
            rt = red.get(norm.get(t, t), norm.get(t, t))
            c = (pages.get(rt) or {}).get('coordinates')
            have[t] = [round(c[0]['lat'], 3), round(c[0]['lon'], 3)] if c else None
        json.dump(have, open(outp, 'w', encoding='utf8'), ensure_ascii=False)
        time.sleep(3)
    print(f"{sum(1 for v in have.values() if v)} of {len(have)} with coordinates", file=sys.stderr)


if __name__ == '__main__' and sys.argv[1] == 'coords':  # python -I scripts/fetch_wiki.py coords <titles.txt> <out.json>
    fetch_coords([l.strip() for l in open(sys.argv[2], encoding='utf8') if l.strip()], sys.argv[3])

"""Parse every Olympic event's medalists out of Wikipedia's "List of Olympic medalists in ..." articles
(and the per-event templates they transclude).

python -I scripts/parse_events.py raw/wiki/pages.jsonl raw/events.json

Each table row group is one event at one Games: a label cell (Games link and, usually, a {{DetailsLink|Sport at the
1988 Summer Olympics – Men's 50 metre freestyle}}) and medal cells, each with an IOC flag template carrying the
nation code and the Games ("{{flagIOCmedalist|[[Matt Biondi]]|USA|1988 Summer}}"). The first medal cell is gold,
the second silver and the rest bronze (two bronzes in combat sports). Writes a list of
{g: "1988S", sport, event, gold/silver/bronze: [{n: NOC, a: [athletes]}]}.
"""
import json
import re
import sys

FLAG = re.compile(r'\{\{\s*[Ff]lag ?IOC[^{}|]*\|([^{}]*)\}\}')
GAMES = re.compile(r'(\d{4}) (Summer|Winter)')
DETAIL = re.compile(r'\{\{\s*[Dd]etails ?[Ll]ink\s*\|\s*([^{}|]+)')
LINK = re.compile(r'\[\[([^\[\]|]+)(?:\|([^\[\]]+))?\]\]')

SKIP_PAGES = {'Lists of Olympic medalists', 'List of Olympic medalists in sailing by discipline'}


def clean(s):
    s = re.sub(r'<ref[^>]*/>|<ref.*?</ref>', '', s, flags=re.S)
    s = re.sub(r'\{\{[^{}]*\}\}', '', s)
    s = LINK.sub(lambda m: m.group(2) or m.group(1), s)
    s = re.sub(r"<[^>]+>|'''?|\[|\]", ' ', s)
    return re.sub(r'\s+', ' ', s).strip(' :–-')


def cells(row):
    out = []
    for line in row.split('\n'):
        line = line.strip()
        if not line or line[0] not in '|!' or line.startswith(('|}', '|+', '{|')):
            if out and line and line[0] not in '|!{':
                out[-1] += '\n' + line  # wrapped cell content (team rosters on several lines)
            continue
        for c in re.split(r'\|\||!!', line[1:]):
            # drop cell attributes ("rowspan=2|", 'style="..."|') but keep template pipes
            m = re.match(r'^\s*((?:rowspan|colspan|style|align|valign|class|bgcolor|width|scope)[^|\[{]*)\|(?!\|)(.*)$', c, re.S)
            out.append(m.group(2) if m else c)
    return out


def nations(cell):
    res = []
    for m in FLAG.finditer(cell):
        args = [a.strip() for a in m.group(1).split('|')]
        code = next((a for a in args if re.fullmatch(r'[A-Z]{3}|[A-Z]{2}\d|ZZX', a)), None)
        gm = next((GAMES.search(a) for a in args if GAMES.search(a)), None)
        name = None
        if 'medalist' in m.group(0).lower() or 'athlete' in m.group(0).lower():
            name = clean(args[0]) if args else None
        if code:
            res.append((code, gm and gm.group(1) + gm.group(2)[0], name))
    return res


def athletes(cell):
    names = []
    for code, g, nm in nations(cell):
        if nm:
            names.append(nm)
    rest = FLAG.sub('', cell)
    for m in LINK.finditer(rest):
        t = m.group(1)
        if re.search(r'Olympics|^File:|^Image:|national|team', t, re.I):
            continue
        names.append(clean(m.group(2) or t))
    # drop Wikipedia disambiguation ("Thomas Burke (sprinter)"); the medalist template splits "[[target|label]]"
    names = [re.sub(r'\s*\([^)]*\)$', '', n).strip() for n in names]
    return [n for n in dict.fromkeys(names) if n and len(n) < 60]


def parse_page(title, text):
    sport_page = re.sub(r'^(Template:)?(List of )?Olympic medalists in (the )?', '', title)
    sport_page = re.sub(r' at the (\d{4} )?(Summer|Winter) Olympics$', '', sport_page)
    sport_page = re.sub(r' \((men|women)\)$', '', sport_page)
    out = []
    header = ''
    pos = 0
    for m in re.finditer(r'^(=+)\s*(.*?)\s*\1\s*$|\{\|', text, re.M):
        pass
    # walk sections and tables in order
    tokens = [(m.start(), 'h', clean(m.group(2))) for m in re.finditer(r'^(=+)\s*(.*?)\s*\1\s*$', text, re.M)]
    for m in re.finditer(r'\{\|', text):
        depth, i = 0, m.start()
        while i < len(text) - 1:
            two = text[i:i + 2]
            if two == '{|':
                depth += 1; i += 2; continue
            if two == '|}':
                depth -= 1; i += 2
                if depth == 0:
                    break
                continue
            i += 1
        tokens.append((m.start(), 't', text[m.start():i]))
    tokens.sort(key=lambda t: t[0])
    seen_tables = []
    for start, kind, val in tokens:
        if kind == 'h':
            header = val
            continue
        if any(s <= start < e for s, e in seen_tables):
            continue  # nested table
        seen_tables.append((start, start + len(val)))
        if 'MedalistTable' not in val[:300] and not re.search(r'!\s*[^\n]*\bGold\b', val[:1500], re.I):
            continue  # not a medalists table (qualification, entries, results...)
        cur = None
        for row in re.split(r'\n\|-[^\n]*', val):
            cs = cells(row)
            first = next((i for i, c in enumerate(cs) if FLAG.search(c)), None)
            if first is None:
                continue
            medal = [c for c in cs if FLAG.search(c)]
            label = [c for c in cs[:first] if clean(c) or DETAIL.search(c)]
            if label or cur is None:
                d = next((DETAIL.search(c).group(1).strip() for c in label if DETAIL.search(c)), None)
                if not d:
                    lk = next((m.group(1) for c in label for m in LINK.finditer(c) if re.search(r'Olympics\s*[–-]', m.group(1))), None)
                    d = lk
                cur = dict(detail=d, header=header, label=clean(label[0]) if label else '', cells=[])
                out.append(cur)
            cur['cells'].extend(medal)
    return sport_page, out


SPORT_ALIAS = {'synchronized swimming': 'Artistic swimming', 'synchronised swimming': 'Artistic swimming',
               'short track speed skating': 'Short-track speed skating', 'equestrian events': 'Equestrian',
               'rugby union': 'Rugby', 'association football': 'Football', 'hockey': 'Field hockey'}


def norm_sport(s):
    s = re.sub(r'\s+', ' ', s).strip()
    s = SPORT_ALIAS.get(s.lower(), s)
    return s[:1].upper() + s[1:]


def collect(srcs, wanted):
    pages = {}
    for src in srcs:
        for line in open(src, encoding='utf8'):
            d = json.loads(line)
            if d['text'] and d['title'] not in pages and d['title'] not in SKIP_PAGES and wanted(d['title'], d['text']):
                pages[d['title']] = d['text']
    return pages


def build(pages):
    events = {}
    for title, text in pages.items():
        sport_page, groups = parse_page(title, text)
        for gp in groups:
            noted = [nations(c) for c in gp['cells']]
            gms = [n[1] for ns in noted for n in ns if n[1]]
            if not gms:
                continue
            g = max(set(gms), key=gms.count)
            if gp['detail'] and ' – ' in gp['detail'].replace(' - ', ' – '):
                left, ev = gp['detail'].replace(' - ', ' – ').split(' – ', 1)
                sport = re.sub(r' at the \d{4} (Summer|Winter) Olympics', '', left)
            else:
                sport = sport_page
                lab, hd = gp['label'], gp['header']
                if lab and not re.search(r'\d{4}', lab):
                    ev = lab
                    gm = re.search(r"\b(Men|Women|Mixed|Open)", hd or '')
                    if gm and not re.search(r"men|women|mixed|open", ev, re.I):
                        ev = gm.group(1) + ("'s " if gm.group(1) in ('Men', 'Women') else ' ') + ev
                else:
                    ev = hd or lab
            if 'men' in title.lower() and not re.search(r"men|women|mixed|open", ev, re.I):
                ev = ("Women's " if '(women)' in title or "women's" in title else "Men's ") + ev
            ev = re.sub(r'\s*\(details\)\s*', '', ev).strip()
            sport = norm_sport(sport)
            key = (g[:4] + g[4], sport.lower(), ev.lower())
            if key in events:
                continue
            medals = []
            for c, ns in zip(gp['cells'], noted):
                codes = list(dict.fromkeys(n[0] for n in ns))
                medals.append(dict(n=codes, a=athletes(c)))
            if len(medals) < 2:
                continue
            events[key] = dict(g=g, sport=sport, event=ev, gold=[medals[0]], silver=[medals[1]], bronze=medals[2:])
    return list(events.values())


def main(lists_src, games_src, dst):
    """Two sources: the all-time lists by sport, and the per-Games sport articles ("Alpine skiing at the 2018 Winter
    Olympics"). For each Games and sport, keep whichever source yields more events."""
    a = build(collect([lists_src], lambda t, x: t.startswith(('List of Olympic medalists', 'Template:Olympic medalists'))
                      or re.search(r' at the (Summer|Winter) Olympics$', t)))
    b = build(collect([games_src], lambda t, x: re.search(r' at the \d{4} (Summer|Winter) Olympics$', t)
                      and ('MedalistTable' in x or re.search(r'==\s*Medal summary', x))))
    by = {}
    for src, evs in (('lists', a), ('games', b)):
        for e in evs:
            by.setdefault((e['g'], e['sport']), {}).setdefault(src, []).append(e)
    out = []
    for k, v in by.items():
        out += max(v.values(), key=len)
    out.sort(key=lambda e: (e['g'], e['sport'], e['event']))
    json.dump(out, open(dst, 'w', encoding='utf8'), ensure_ascii=False)
    print(len(a), len(b), '->', len(out), 'events', file=sys.stderr)


if __name__ == '__main__':
    main(*sys.argv[1:4])

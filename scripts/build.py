"""Build the site's JSON from the fetched Wikipedia pages and the parsed events.

python -I scripts/build.py

Reads raw/wiki/pages.jsonl (Games articles and medal tables), raw/events.json (parse_events.py), raw/nocs.json
(build_nocs.py), raw/coords.json (fetch_wiki.py coords) and scripts/tv_primetime.tsv, and writes:
  games.json     every Games: host, dates, nations, athletes, events, medal table, field-strength factors
  nocs.json      every NOC: name, lineage, Games attended
  events.json    every event's medalists (compact)
  athletes.json  every medalist with their medals and an era-adjusted score
  tv.json        U.S. primetime audiences (Sports Media Watch)
The rating model is explained in the README ("Ratings").
"""
import collections
import json
import math
import os
import re
import statistics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'raw')

ALIAS = {'LIB': 'LBN', 'SIN': 'SGP', 'TRI': 'TTO', 'BHR': 'BRN', 'IRN': 'IRI', 'ROM': 'ROU', 'SAF': 'RSA',
         'RUI': 'RU1', 'MIX': 'ZZX'}
# Historical teams and the present-day NOC whose line they belong to (used only for the "combined" view and to
# estimate how strong an absent team would have been)
LINEAGE = {'RU1': 'RUS', 'URS': 'RUS', 'EUN': 'RUS', 'OAR': 'RUS', 'ROC': 'RUS', 'AIN': 'RUS',
           'GER': 'GER', 'EUA': 'GER', 'FRG': 'GER', 'GDR': 'GER', 'SAA': 'GER',
           'BOH': 'CZE', 'TCH': 'CZE', 'YUG': 'SRB', 'SCG': 'SRB', 'IOP': 'SRB', 'TWN': 'TPE',
           'ANZ': 'AUS', 'BWI': 'JAM', 'IOA': 'IOA', 'ZZX': 'ZZX', 'EOR': 'EOR'}
LINEAGE_NAME = {'RUS': 'Russia / Soviet line', 'GER': 'Germany (all German teams)', 'CZE': 'Czechia / Czechoslovakia / Bohemia',
                'SRB': 'Serbia / Yugoslavia', 'TPE': 'Chinese Taipei / Republic of China', 'AUS': 'Australia (with Australasia)',
                'JAM': 'Jamaica (with British West Indies)'}
NOT_NATIONS = {'ZZX', 'IOA', 'EOR', 'IOP', 'AIN'}  # mixed and neutral teams: shown, but not a "nation" in tables

BOYCOTTS = {
    '1920S': 'Germany, Austria, Hungary, Bulgaria and Turkey were not invited after the First World War; Soviet Russia did not take part.',
    '1924S': 'Germany was still not invited.',
    '1948S': 'Germany and Japan were not invited; the Soviet Union did not yet take part.',
    '1948W': 'Germany and Japan were not invited.',
    '1956S': 'The Netherlands, Spain and Switzerland stayed away over the Soviet invasion of Hungary; Egypt, Iraq and Lebanon over the Suez Crisis; the People\'s Republic of China over Taiwan\'s entry.',
    '1964S': 'South Africa was barred over apartheid (until 1992); Indonesia and North Korea withdrew.',
    '1976S': 'Twenty-nine countries, most of them African, boycotted over New Zealand\'s rugby tour of apartheid South Africa; Taiwan withdrew.',
    '1980S': 'About 65 countries led by the United States, West Germany, Japan, China and Canada boycotted over the Soviet invasion of Afghanistan; several others sent athletes under the Olympic flag.',
    '1984S': 'The Soviet Union and 13 allies (East Germany, Cuba, Bulgaria, Hungary, Poland and others) boycotted; Romania and Yugoslavia came.',
    '1988S': 'North Korea, Cuba, Ethiopia and Nicaragua stayed away.',
    '1992S': 'The first Games since 1972 without a boycott; the former Soviet republics competed as the Unified Team, Yugoslav athletes as Independent Olympic Participants.',
    '1992W': 'The former Soviet republics competed as the Unified Team.',
    '2018W': 'Russia was banned over state doping; clean Russian athletes competed as Olympic Athletes from Russia.',
    '2020S': 'Russian athletes competed as the ROC (Russian Olympic Committee) under a doping sanction.',
    '2022W': 'Russian athletes competed as the ROC. Several governments staged a diplomatic boycott (athletes took part).',
    '2024S': 'Russia and Belarus were barred after the invasion of Ukraine; a few of their athletes competed as Individual Neutral Athletes (AIN).',
    '2026W': 'Russia and Belarus were barred; a few of their athletes competed as Individual Neutral Athletes (AIN).',
}

# Main stadiums whose Wikipedia articles carry no coordinates (the stadiums' own published positions)
HOST_LL = {'2004S': [37.946, 23.753], '2024S': [48.924, 2.360]}
W = (3, 2, 1)  # medal points: gold 3, silver 2, bronze 1
WINDOW = 12    # years either side to look for an absent team's usual strength
# Successor states: not "absent" while the state they belonged to was there
PARENT = {**{c: 'RUS' for c in 'UKR BLR KAZ UZB GEO ARM AZE LTU LAT EST MDA KGZ TJK TKM'.split()},
          **{c: 'SRB' for c in 'CRO SLO BIH MKD MNE KOS'.split()}, 'SVK': 'CZE'}


def code(c, g):
    c = ALIAS.get(c, c)
    if c == 'ROC' and int(g[:4]) < 2000:
        return 'TWN'  # "ROC" before 2000 is the Republic of China (Taiwan)
    return c


def lin(c):
    return LINEAGE.get(c, c)


SPLIT = {'FRG', 'GDR'}  # separate teams 1968-88: each its own slot in the absence model


def slot(c):
    return c if c in SPLIT else lin(c)


def present(slots, S):
    return S in slots or (S in SPLIT and 'GER' in slots) or (S == 'GER' and bool(slots & SPLIT))


def strip(s):
    s = re.sub(r'<ref.*?</ref>|<ref[^>]*/>|\{\{efn.*?\}\}', '', s, flags=re.S)
    s = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]+)\]\]', r'\1', s)
    s = re.sub(r'\{\{[^{}]*\}\}|<[^>]+>|\'\'+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip(' ,')


def template(t, start):
    """The whole {{template ...}} beginning at `start`, matching nested braces."""
    i = t.find(start)
    if i < 0:
        return ''
    depth, j = 0, i
    while j < len(t) - 1:
        if t[j:j + 2] == '{{':
            depth += 1; j += 2; continue
        if t[j:j + 2] == '}}':
            depth -= 1; j += 2
            if depth == 0:
                return t[i:j]
            continue
        j += 1
    return t[i:]


def num0(v):
    m = re.match(r'\s*([\d,]+)', strip(v))
    return int(m.group(1).replace(',', '')) if m else None


def infobox(t, f):
    m = re.search(r'\n\s*\|\s*' + f + r'\s*=\s*(.*)', t)
    return m.group(1) if m else ''


def host_effect(by_season, adj, lin_share):
    """Median ratio of a host's adjusted share to its share at the two Games either side."""
    host_ratio = {'S': [], 'W': []}
    for s, gs in by_season.items():
        for idx, g in enumerate(gs):
            if not g['host']:
                continue
            L = slot(g['host'])
            others = [lin_share(h, L) * adj[h['id']] for h in gs[max(0, idx - 2):idx] + gs[idx + 1:idx + 3] if L in h['_lin']]
            if others and statistics.mean(others) > 0.004:
                host_ratio[s].append(lin_share(g, L) * adj[g['id']] / statistics.mean(others))
    return {s: statistics.median(v) for s, v in host_ratio.items()}


def main():
    P = {}
    for line in open(os.path.join(RAW, 'wiki', 'pages.jsonl'), encoding='utf8'):
        d = json.loads(line)
        P[d['q']] = d
    nocs_raw = json.load(open(os.path.join(RAW, 'nocs.json'), encoding='utf8'))
    coords = json.load(open(os.path.join(RAW, 'coords.json'), encoding='utf8')) if os.path.exists(os.path.join(RAW, 'coords.json')) else {}

    games = []
    for k in P:
        m = re.fullmatch(r'(\d{4}) (Summer|Winter) Olympics', k)
        if not m:
            continue
        y, s = int(m.group(1)), m.group(2)[0]
        gid = f'{y}{s}'
        t = P[k]['text']
        mt = P[k + ' medal table']['text']
        tb = template(mt, '{{Medals table')
        hm = re.search(r'host_([A-Z][A-Z0-9]{2})\s*=\s*[Yy]es', tb) or re.search(r'\|\s*host\s*=\s*([A-Z][A-Z0-9]{2})\b', tb)
        host = code(hm.group(1), gid) if hm else None
        med = collections.defaultdict(lambda: [0, 0, 0])
        for col, i in (('gold', 0), ('silver', 1), ('bronze', 2)):
            for c, n in re.findall(col + r'_(\w+)\s*=\s*(\d+)', tb):
                med[code(c, gid)][i] += int(n)
        # participating NOCs: flag templates in the "Participating National Olympic Committees" section
        i = t.find('== Participating')
        if i < 0:
            i = t.find('==Participating')
        sec = t[i:] if i >= 0 else t
        if i >= 0:
            j = re.search(r'\n==[^=]', sec[5:])
            sec = sec[:j.start() + 5] if j else sec
        flags = lambda x: {code(c, gid) for c in re.findall(r'\{\{\s*[Ff]lag ?IOC[^|{}]*\|\s*([A-Z][A-Z0-9]{2})\b', x)}
        part = flags(sec)
        if len(part) < 0.8 * (num0(infobox(t, 'nations')) or 0):
            part |= flags(t)  # no usable section: every flag in the article
        part |= set(med)
        hc = infobox(t, 'host_city')
        hc_links = re.findall(r'\[\[([^|\]]+)', hc)
        st = infobox(t, 'stadium')
        st_links = re.findall(r'\[\[([^|\]]+)', st)
        if y == 1956 and s == 'S':
            st_links = ['Melbourne Cricket Ground']
        if y == 1904:
            st_links = ['Francis Olympic Field']
        city = strip(re.split(r'<br', hc)[0])
        num = lambda f: num0(infobox(t, f))
        ev = strip(infobox(t, 'events'))
        sports = re.search(r'in (\d+) ', ev)
        ll = HOST_LL.get(gid) or next((coords.get(x) for x in st_links if coords.get(x)), None) or next((coords.get(x) for x in hc_links if coords.get(x)), None)
        cll = next((coords.get(x) for x in hc_links if coords.get(x)), None)
        games.append(dict(
            id=gid, y=y, s=s, city=city, host=host, open=strip(infobox(t, 'opening')), close=strip(infobox(t, 'closing')),
            nations=num('nations'), athletes=num('athletes'), events=num('events'),
            sports=int(sports.group(1)) if sports else None, stadium=strip(st), opened_by=strip(infobox(t, 'opened_by'))[:120],
            ll=ll, cll=cll, part=sorted(part), boy=BOYCOTTS.get(gid),
            med=sorted([[c] + v for c, v in med.items()], key=lambda r: (-r[1], -r[2], -r[3], r[0]))))
    games.sort(key=lambda g: (g['y'], g['s']))

    # ---- ratings -------------------------------------------------------------------------------------------
    for g in games:
        tot = sum(sum(W[i] * r[i + 1] for i in range(3)) for r in g['med']) or 1
        g['_sh'] = {r[0]: sum(W[i] * r[i + 1] for i in range(3)) / tot for r in g['med']}
        g['_tot'] = [sum(r[i + 1] for r in g['med']) for i in range(3)]
        g['_lin'] = {slot(c) for c in g['part']}
        g['_full'] = len(g['part']) >= 0.8 * (g['nations'] or 0)  # participant list is complete enough
    by_season = {s: [g for g in games if g['s'] == s] for s in 'SW'}

    def lin_share(g, L):
        return sum(v for c, v in g['_sh'].items() if slot(c) == L)

    adj = {g['id']: 1.0 for g in games}
    hf = {'S': 1.0, 'W': 1.0}
    for it in range(4):  # absent teams' expected share, using the other Games' adjusted shares
        new = {}
        for s, gs in by_season.items():
            for idx, g in enumerate(gs):
                exp = {}
                lins = {slot(c) for h in gs for c in h['_sh']} if g['_full'] else set()
                for L in lins:
                    if present(g['_lin'], L) or L in NOT_NATIONS or PARENT.get(L) in g['_lin']:
                        continue
                    if PARENT.get(L) and g['y'] < 1992 and L not in ('EST', 'LAT', 'LTU'):
                        continue  # not yet a state of its own
                    prev = next((h for h in reversed(gs[:idx]) if L in h['_lin'] and g['y'] - h['y'] <= WINDOW), None)
                    nxt = next((h for h in gs[idx + 1:] if L in h['_lin'] and h['y'] - g['y'] <= WINDOW), None)
                    vals = [lin_share(h, L) * adj[h['id']] / (hf[s] if h['host'] and slot(h['host']) == L else 1) for h in (prev, nxt) if h]
                    if vals and max(vals) > 0.002:
                        exp[L] = sum(vals) / len(vals)
                miss = min(sum(exp.values()), 0.6)
                new[g['id']] = 1 - miss
                g['_abs'] = sorted(exp.items(), key=lambda x: -x[1])
        adj = new
        hf = host_effect(by_season, adj, lin_share)
    host_factor = {s: round(v, 3) for s, v in hf.items()}
    for s, gs in by_season.items():
        recent = gs[-5:]
        href = statistics.median(1 / sum(v * v for v in h['_sh'].values()) for h in recent)
        ref = gs[-1]
        for g in gs:
            H = 1 / sum(v * v for v in g['_sh'].values())
            D = min(1.0, (H / href) ** 0.5)
            F = adj[g['id']]
            g['H'] = round(H, 2)
            g['D'] = round(D, 3)
            g['F'] = round(F, 3)
            g['abs'] = [[L, round(v, 4)] for L, v in g['_abs'][:8]]
            g['ref'] = ref['id']
        for g in gs:
            # each team's share of golds, silvers and bronzes, adjusted for missing teams (F) and depth (D)
            g['r'] = {}
            for r in g['med']:
                c = r[0]
                sh = [r[i + 1] / g['_tot'][i] if g['_tot'][i] else 0 for i in range(3)]
                g['r'][c] = [round(x * g['F'] * g['D'], 5) for x in sh]
    hrefs = {s: by_season[s][-1]['events'] for s in 'SW'}

    # ---- events and athletes ---------------------------------------------------------------------------------
    E = json.load(open(os.path.join(RAW, 'events.json'), encoding='utf8'))
    gidx = {g['id']: g for g in games}
    events = []
    ath = {}
    for e in E:
        g = gidx.get(e['g'])
        if not g:
            continue
        row = [e['g'], e['sport'], e['event']]
        meds = []
        for col, ci in (('gold', 0), ('silver', 1), ('bronze', 2)):
            for m in e[col]:
                ns = [code(c, e['g']) for c in m['n']]
                meds.append([ci, ns, m['a'][:30]])
                team = len(m['a']) > 1
                for a in m['a']:
                    if len(ns) != 1 and len(m['a']) > 1:
                        continue  # mixed-nation team rosters: can't tell who is from where
                    key = (a, lin(ns[0]) if ns else '')
                    A = ath.setdefault(key, dict(n=a, c=collections.Counter(), m=[0, 0, 0], g=set(), sp=collections.Counter(), x=0.0, ev=[]))
                    A['m'][ci] += 1
                    for c in ns:
                        A['c'][c] += 1
                    A['g'].add(e['g'])
                    A['sp'][e['sport']] += 1
                    A['x'] += W[ci] * g['F'] * g['D'] * (0.6 if team else 1.0)
                    A['ev'].append([e['g'], e['sport'], e['event'], ci])
        row.append(meds)
        events.append(row)
    athletes = []
    for (a, L), A in ath.items():
        tot = sum(A['m'])
        if tot < 2 and A['m'][0] < 1:
            continue  # single silver/bronze medalists are left out to keep the file small
        gs = sorted(A['g'])
        athletes.append(dict(n=a, c=[c for c, _ in A['c'].most_common()], m=A['m'], y=[int(gs[0][:4]), int(gs[-1][:4])],
                             s=''.join(sorted({x[4] for x in gs})), sp=[s for s, _ in A['sp'].most_common(2)],
                             x=round(A['x'], 2), ng=len(gs)))
    athletes.sort(key=lambda a: (-a['m'][0], -a['m'][1], -a['m'][2], a['n']))

    # ---- NOCs --------------------------------------------------------------------------------------------
    att = collections.defaultdict(list)
    for g in games:
        for c in g['part']:
            att[c].append(g['id'])
    nocs = {}
    for c in sorted(att):
        info = nocs_raw.get(c, {})
        nm = info.get('name') or c
        if c == 'ROC':
            nm = 'ROC (Russian Olympic Committee)'
        has_flag = os.path.exists(os.path.join(ROOT, 'flags', c + '.png'))
        nocs[c] = dict(n=nm, l=lin(c) if lin(c) != c else None, f=1 if has_flag else 0, g=att[c])
    lineages = {L: dict(n=LINEAGE_NAME.get(L, L), m=sorted({c for c in nocs if lin(c) == L})) for L in set(LINEAGE.values()) if L in LINEAGE_NAME}

    for g in games:
        for k in [k for k in g if k.startswith('_')]:
            del g[k]
    meta = dict(host_factor=host_factor, ref_events=hrefs, window=WINDOW, weights=W, lineages=lineages,
                not_nations=sorted(NOT_NATIONS))
    dump('games.json', dict(meta=meta, games=games))
    dump('nocs.json', nocs)
    dump('events.json', events)
    dump('athletes.json', athletes)
    tv = []
    for line in open(os.path.join(ROOT, 'scripts', 'tv_primetime.tsv'), encoding='utf8'):
        if line.startswith('#') or not line.strip():
            continue
        gid, net, rating, viewers, basis, src = line.rstrip('\n').split('\t')
        tv.append(dict(g=gid, net=net, r=float(rating) if rating else None, v=float(viewers) if viewers else None, b=basis, src=src))
    dump('tv.json', tv)
    print(len(games), 'Games;', len(nocs), 'NOCs;', len(events), 'events;', len(athletes), 'athletes; host factor', host_factor)


def dump(name, obj):
    json.dump(obj, open(os.path.join(ROOT, name), 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))


if __name__ == '__main__':
    main()

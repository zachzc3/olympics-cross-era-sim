"""Compare parsed events with each Games' infobox event count and official medal table (golds by nation)."""
import collections, json, re, sys
P = {json.loads(l)['q']: json.loads(l) for l in open(sys.argv[1], encoding='utf8')}
E = json.load(open(sys.argv[2], encoding='utf8'))
c = collections.Counter(e['g'] for e in E)
gold = collections.Counter((e['g'], n) for e in E for m in e['gold'] for n in m['n'])
tot = [0, 0, 0]
for k in sorted(P):
    m = re.fullmatch(r'(\d{4}) (Summer|Winter) Olympics', k)
    if not m: continue
    g = m.group(1) + m.group(2)[0]
    ib = re.search(r'\|\s*events\s*=\s*([\d,]+)', P[k]['text']); ib = ib.group(1) if ib else '?'
    G = {a: int(b) for a, b in re.findall(r'gold_(\w+)\s*=\s*(\d+)', P[k + ' medal table']['text'])}
    diff = sum(abs(G.get(n, 0) - gold.get((g, n), 0)) for n in set(G) | {n for (gg, n) in gold if gg == g})
    tot[0] += int(ib.replace(',', '')) if ib != '?' else 0; tot[1] += c[g]; tot[2] += diff
    print(g, ib, c[g], 'golds off by', diff)
print('total events', tot[0], 'parsed', tot[1], 'gold diffs', tot[2])

# Cross-Era Olympics Simulator

Every Summer Olympics since Athens 1896 and every Winter Olympics since Chamonix 1924 (55 Games through Milan Cortina 2026) on one site, with a Summer / Winter / All switch. Pick two nations at any two Games of the same season (say, the United States at Los Angeles 1984 against the Soviet Union at Moscow 1980) and play a modern Games 10,000 times, with each side's medal shares adjusted for boycotts, depth of field and home advantage. A companion to the [NFL](https://zachzc3.github.io/nfl-cross-era-sim/), NBA, MLB and college football simulators, with the same look.

Live: https://zachzc3.github.io/olympics-cross-era-sim/

The Paralympics are not included.

## Tabs

- **Head to head** (`#sim/1984S-USA/1980S-URS`, `/k` at the end keeps home advantage): scoreboard of golds, the chance each side tops the medal table (golds, then silvers, then bronzes) and wins more medals overall, a histogram of the 10,000 gold margins, a tale of the tape (actual medals, share, field and depth factors, host, modern-equivalent golds and medals, who was missing) and the strongest nation-Games of each season. An athletes mode (`#sim/a/Michael Phelps/Larisa Latynina`) compares two medalists by an era-adjusted score, medal by medal.
- **Games** (`#games/1980S`): host, dates, who opened them, nations, athletes, events, medals awarded, the field and depth factors, the boycotts and bans, the medal table and every event's champions by sport; a sortable list of every Games.
- **Nations** (`#nations/URS`): every NOC Games by Games (rank, medals, field and depth, modern-equivalent golds and medals) on a chart, its best sports, and the all-time medal table, with historical teams kept apart or combined (see below).
- **Sports & events** (`#sports/Athletics/Men's 100 metres`): each sport's or event's medals by nation, its most decorated athletes, and every medalist, Games by Games.
- **Athletes** (`#athletes/Michael Phelps`): every athlete with a gold or two or more medals (14,000), ranked by medals or by the era-adjusted score, filterable by sport and nation; each athlete's medals.
- **Era ratings** (`#strength`): field and depth factors for every Games, each nation's era-adjusted strength over time beside its raw share, and the Games where strong teams were missing.
- **Hosts map** (`#map`): every Games at its main stadium on a world map, hosts by country and cities that hosted more than once.
- **TV audiences** (`#tv`): the U.S. primetime audience of every Games Sports Media Watch reports (Winter ratings from 1960, viewers from 1992).

## Data

| Source | Used for | License |
| --- | --- | --- |
| Wikipedia, "1980 Summer Olympics medal table" and the 54 others | Every nation's golds, silvers and bronzes at every Games, and the host | CC BY-SA 4.0 |
| Wikipedia, each Games' article ("1980 Summer Olympics") | Host city, dates, opener, nations, athletes, events, sports, main stadium; the participating NOCs (the flags in its "Participating National Olympic Committees" section) | CC BY-SA 4.0 |
| Wikipedia, the "List of Olympic medalists in …" articles (and the per-event templates they include) and each Games' sport articles ("Alpine skiing at the 2018 Winter Olympics") | Every event's medalists, nation by nation and athlete by athlete | CC BY-SA 4.0 |
| Wikipedia, "List of IOC country codes" | NOC names, historical codes and flag images | CC BY-SA 4.0 |
| Wikipedia coordinates (stadium or host-city article) | Positions on the map | CC BY-SA 4.0 |
| Wikimedia Commons | Flags (`flags/`, 40-pixel thumbnails), shown small for identification. National flags are public domain; a few historical and team flags may carry CC BY-SA (see each file on Commons); neutral and refugee teams use the Olympic rings | Public domain / CC BY-SA |
| [Sports Media Watch](https://www.sportsmediawatch.com/) | U.S. primetime audiences of each Games: "Winter Olympics Numbers Game" (2010), "2012 London Olympics Highest Rated, Most-Viewed Since 2002", and its wrap-ups of Rio 2016, PyeongChang 2018, Tokyo 2020, Beijing 2022, Paris 2024 and Milan Cortina 2026 | © Sports Media Watch; not openly licensed. Published, at this project's choice, as individual figures, each credited and linked to its article in `scripts/tv_primetime.tsv` and on the site; the articles are not republished and `raw/smw` is not committed |
| [world-atlas](https://github.com/topojson/world-atlas) `countries-110m` | Map outlines (Natural Earth, public domain), loaded from jsDelivr | ISC |

The JSON files in this repository are derived from Wikipedia and are CC BY-SA 4.0. The site is not affiliated with the IOC; it uses no Olympic marks beyond the rings flag of the neutral teams.

**Coverage.** Nation totals come straight from the official medal tables, so they are complete. Event-level medalists are parsed from list articles in a dozen layouts; the parser finds 6,865 of the 7,066 events the infoboxes count (97%), and its golds match the medal tables to within about 3%. Gaps are mostly sailing before 2012, early tennis and some team events; a few athletes may be a medal short. Demonstration sports and art competitions are left out, as the IOC does.

## Historical nations

The IOC keeps every team under the code it competed as, and so does the site by default: the Russian Empire (1900–12), the Soviet Union (1952–88), the Unified Team (1992), Russia, Olympic Athletes from Russia (2018), ROC (2020–22) and Individual Neutral Athletes (2024–26) are separate; so are Germany (to 1936 and from 1992), the United Team of Germany (1956–64), West Germany and East Germany (1968–88) and Saar (1952); Bohemia, Czechoslovakia and Czechia (Slovakia is separate); Yugoslavia, Independent Olympic Participants (1992), Serbia and Montenegro and Serbia; Australasia (1908–12) and Australia; the Republic of China (Taiwan) of 1932–76 and Chinese Taipei.

The **Combined with successors** switch on the Nations tab adds each historical team to the present-day NOC that carries its line: the Russian and Soviet teams (Unified Team and AIN included, although the 1992 team had eleven other former Soviet republics and AIN in 2024–26 included Belarusians) to Russia; all German teams (Saar 1952 too) to Germany; Bohemia and Czechoslovakia to Czechia; Yugoslavia and Serbia and Montenegro to Serbia; Australasia to Australia; the British West Indies (1960) to Jamaica. The other successor states (Ukraine, Kazakhstan, Croatia, Slovakia and so on) keep only their own medals.

Code clean-up: Wikipedia's tables use "ROC" both for the Republic of China (before 2000, shown here as `TWN`) and for the Russian Olympic Committee (2020–22); a few old codes are mapped to the current ones (LIB→LBN, SIN→SGP, TRI→TTO, IRN→IRI, ROM→ROU, SAF→RSA, BHR→BRN).

## Ratings

A nation's strength at a Games is its **share** of the golds, silvers and bronzes awarded, which already allows for the number of events (43 in 1896, 329 in 2024). Three adjustments make shares comparable across eras:

1. **Field factor (boycotts and bans).** For each team that normally wins medals but was absent, the model takes its share at the nearest Games of the same season before and after (within 12 years; a host's share divided by the home-advantage factor), and the shares of everyone present are multiplied by one minus the total (capped at 0.6). Absence is judged from each Games' list of participating NOCs. East and West Germany count separately; successor states don't count as missing before they existed, nor while the union they belonged to took part. The estimate is iterated four times so that, for example, the U.S. share used for 1980 is itself deflated for 1984. Results: Los Angeles 1984 0.52 (the Soviet Union 16.5%, East Germany 14.1%, Bulgaria, Cuba, Hungary and others), Moscow 1980 0.72, London 1948 0.69 (Germany, Japan and the not-yet-competing Soviet Union), Antwerp 1920 0.87.
2. **Depth factor.** Depth is the effective number of medal-winning nations, 1 / Σ share². A share is multiplied by √(depth ÷ the median depth of the last five Games of the same season), capped at 1. St. Louis 1904, where almost every medal went to Americans, gets 0.25; Athens 1896 0.49; most Games since 1996 are 1.
3. **Home advantage.** A host wins on average 1.52 (Summer) and 1.56 (Winter) times its usual share, measured against its adjusted share at the two Games of the same season either side. With home advantage taken out (the default), a host's shares are divided by that.

The adjusted gold share times the events of the latest Games of the season (329 Summer, 116 Winter) is a nation's **modern-equivalent golds**; the same for all three medals gives modern-equivalent medals.

**The simulation** plays each side's adjusted shares over that many events: in each event, each side wins gold, silver and bronze with its share as the chance (a day-to-day form factor, ×e^N(0, 0.12) per side per Games, adds spread). A side tops the table on golds, then silvers, then bronzes; 10,000 runs. Summer and Winter sides are never mixed.

**The athlete score** is 3 / 2 / 1 points for each gold / silver / bronze (team-event medals 0.6 of that), each multiplied by its Games' field and depth factors. In athlete mode the odds are each score over the two combined. It rewards longevity and multi-event sports (swimming, gymnastics) as medal counts do.

**What it can't know**: that early Games were small and partly informal, that state doping inflated some teams (results here are as the IOC's tables stand on Wikipedia, with reallocations), how good the athletes who stayed home were in each sport, or that the programme changed. Every rating is relative to its own Games.

## Building

Python 3.11, standard library only. Downloads go to `raw/` (git-ignored); read them with `python -I`.

```
python -I scripts/fetch_wiki.py titles raw/titles1.txt raw/wiki    # Games articles, medal tables, list articles (25 titles a request)
python -I scripts/fetch_wiki.py titles raw/t3.txt raw/wiki         # the per-event templates the lists include
python -I scripts/fetch_wiki.py titles raw/t4.txt raw/wiki2        # every "<Sport> at the <year> <season> Olympics" article
python -I scripts/fetch_wiki.py coords raw/coord_titles.txt raw/coords.json
python -I scripts/build_nocs.py raw/ioc_codes_parse.json raw/nocs.json --flags   # from action=parse of "List of IOC country codes"
python -I scripts/fetch_smw.py ids <post ids or slugs>             # Sports Media Watch articles (WordPress API)
python -I scripts/parse_events.py raw/wiki/pages.jsonl raw/wiki2/pages.jsonl raw/events.json
python -I scripts/check_events.py raw/wiki/pages.jsonl raw/events.json   # events and golds against the medal tables
python -I scripts/build.py                                          # games.json, nocs.json, events.json, athletes.json, tv.json
```

Bump `DATA_V` in `index.html` whenever a JSON file changes. Serve locally with `python -m http.server`.

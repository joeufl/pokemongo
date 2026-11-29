#!/usr/bin/env python3
"""Build the "Today's Hundo CP" page.

Picks today's featured Pokemon from Leek Duck's event data (via the ScrapedDuck
mirror), looks up base stats and CP multipliers from the PvPoke game master, and
writes a static HTML page whose values live in fixed element ids so an iPhone
Shortcut can scrape them without running JavaScript.

Usage: python3 -I generate.py [--date YYYY-MM-DD] [--out page.html] [--json hundo.json]
"""
import argparse, datetime, html, json, math, re, sys, urllib.request

EVENTS = "https://raw.githubusercontent.com/bigfoott/ScrapedDuck/data/events.min.json"
RAIDS = "https://raw.githubusercontent.com/bigfoott/ScrapedDuck/data/raids.min.json"
GM = "https://raw.githubusercontent.com/pvpoke/pvpoke/master/src/data/gamemaster.min.json"
PK = "https://raw.githubusercontent.com/pvpoke/pvpoke/master/src/js/pokemon/Pokemon.js"
REGIONS = {"alolan": "alolan", "galarian": "galarian", "hisuian": "hisuian", "paldean": "paldean"}


def get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read().decode()


def species_id(name, stats):
    """Map a Leek Duck display name to a PvPoke speciesId (the catchable base form)."""
    n = name.lower().replace("é", "e").strip()
    n = re.sub(r"^(super mega|mega|primal|shadow|dynamax|gigantamax)\s+", "", n)
    n = re.sub(r"\s+(x|y)$", "", n)  # Mega Charizard X -> charizard
    form = None
    m = re.match(r"^(.*?)\s*\((.*?)\)$", n)
    if m:
        n, form = m.group(1), m.group(2).replace(" forme", "").replace(" form", "").strip()
    words = n.split()
    if words and words[0] in REGIONS:
        n, form = " ".join(words[1:]), REGIONS[words[0]]
    base = re.sub(r"[^a-z0-9]+", "_", n).strip("_")
    cands = []
    if form:
        cands.append(f"{base}_{re.sub(r'[^a-z0-9]+', '_', form).strip('_')}")
    cands.append(base)
    for c in cands:
        if c in stats:
            return c
    return None


def parse_event_names(name):
    n = re.sub(r"\s*(Super Mega Raid Day|Mega Raid Day|Raid Day|Raid Hour|Spotlight Hour|Community Day.*)$", "", name).strip()
    if not n:
        return []
    return [p.strip() for p in re.split(r",\s*(?:and\s+)?|\s+and\s+", n) if p.strip()]


def pick(today, events, raids, stats):
    """Return (event_label, event_type, [display names])."""
    def active(e):
        s = (e.get("start") or "")[:10]
        t = (e.get("end") or "")[:10]
        return s and s <= today <= (t or s)

    todays = [e for e in events if active(e)]
    for etype in ("community-day", "raid-day", "pokemon-spotlight-hour", "raid-hour"):
        for e in todays:
            if e["eventType"] != etype:
                continue
            x = e.get("extraData") or {}
            if etype == "community-day" and x.get("communityday", {}).get("spawns"):
                return e["name"], etype, [s["name"] for s in x["communityday"]["spawns"]]
            if etype == "pokemon-spotlight-hour" and x.get("spotlight", {}).get("list"):
                return e["name"], etype, [s["name"] for s in x["spotlight"]["list"]]
            names = [n for n in parse_event_names(e["name"]) if species_id(n, stats)]
            if names:
                return e["name"], etype, names
            if etype == "raid-hour":
                five = [r["name"] for r in raids if r["tier"] == "5-Star Raids"]
                if five:
                    return e["name"], etype, five
    five = [r["name"] for r in raids if r["tier"] == "5-Star Raids"]
    return "Current 5-star raid bosses", "raid-battles", five


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--out", default="page.html")
    ap.add_argument("--json", default="hundo.json", help="also write the data as JSON here")
    a = ap.parse_args()

    events, raids = json.loads(get(EVENTS)), json.loads(get(RAIDS))
    gm = json.loads(get(GM))
    stats = {p["speciesId"]: p for p in gm["pokemon"]}
    cpm = json.loads(re.search(r"cpms = (\[[^\]]+\])", get(PK)).group(1))
    L = lambda lvl: cpm[int((lvl - 1) * 2)]

    def cp(b, lvl):
        c = L(lvl)
        return max(10, math.floor((b["atk"] + 15) * math.sqrt(b["def"] + 15) * math.sqrt(b["hp"] + 15) * c * c / 10))

    label, etype, names = pick(a.date, events, raids, stats)
    rows = []
    for nm in names:
        sid = species_id(nm, stats)
        if not sid:
            print(f"warning: no stats for {nm!r}", file=sys.stderr)
            continue
        p = stats[sid]
        b = p["baseStats"]
        catch = re.sub(r"^(Super Mega|Mega|Primal)\s+", "", nm)
        catch = re.sub(r"\s+(X|Y)$", "", catch) if catch != nm else catch
        rows.append({"name": catch, "speciesId": sid, "atk": b["atk"], "def": b["def"], "sta": b["hp"],
                     "cp_l20": cp(b, 20), "cp_l25_boosted": cp(b, 25)})
    if not rows:
        sys.exit("no Pokemon resolved; page not written")

    data = {"date": a.date, "event": label, "eventType": etype, "pokemon": rows[0]["name"],
            "cp_l20": rows[0]["cp_l20"], "cp_l25_boosted": rows[0]["cp_l25_boosted"], "all": [{k: v for k, v in r.items() if k not in ("atk", "def", "sta")} for r in rows],
            "summary": "\n".join(f'{r["name"]}: {r["cp_l20"]} / {r["cp_l25_boosted"]}' for r in rows),
            "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    import os
    tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "template.html")).read()
    others = "".join(
        f'<tr><td>{html.escape(r["name"])}</td><td class="n">{r["cp_l20"]}</td><td class="n">{r["cp_l25_boosted"]}</td></tr>'
        for r in rows)
    p0 = rows[0]
    out = (tpl.replace("{{NAME}}", html.escape(p0["name"]))
              .replace("{{CP20}}", str(p0["cp_l20"]))
              .replace("{{CP25}}", str(p0["cp_l25_boosted"]))
              .replace("{{ATK}}", str(p0["atk"])).replace("{{DEF}}", str(p0["def"])).replace("{{STA}}", str(p0["sta"]))
              .replace("{{EVENT}}", html.escape(label))
              .replace("{{DATE}}", a.date)
              .replace("{{GENERATED}}", data["generated_utc"])
              .replace("{{PLAIN}}", f'{p0["name"]}|{p0["cp_l20"]}|{p0["cp_l25_boosted"]}')
              .replace("{{ROWS}}", others)
              .replace("{{ROWS_HIDDEN}}", "" if len(rows) > 1 else "hidden")
              .replace("{{JSON}}", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    open(a.out, "w").write(out)
    if a.json:
        with open(a.json, "w") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
    print(json.dumps({k: data[k] for k in ("date", "event", "pokemon", "cp_l20", "cp_l25_boosted")}))


if __name__ == "__main__":
    main()

"""Deterministic synthetic world for demos, tests and offline experiments.

Everything here is fictional: listeners, cities they are placed in, and their histories.
Some artist *names* are real public artists so manual onboarding overlaps with the demo
population; all listening records about them are invented. A ``truth`` record lists the
planted scenarios (twins, rare overlaps, same-moment pairs) so tests can check whether
the engine recovers them without the engine ever reading the truth.
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from resonance.features.normalize import slug

REFERENCE_NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)

COMMUNITIES: dict[str, dict] = {
    "japanese indie": {"genres": ["japanese indie", "city pop"], "artists": ["lamp", "ichiko aoba", "kirinji", "cornelius", "haruomi hosono", "tatsuro yamashita", "mariya takeuchi", "fishmans", "sakanaction", "yorushika"]},
    "shoegaze": {"genres": ["shoegaze", "dream pop"], "artists": ["my bloody valentine", "slowdive", "beach house", "cocteau twins", "duster", "ride", "mazzy star", "alvvays", "cigarettes after sex", "hatchie"]},
    "korean indie": {"genres": ["korean indie", "indie rock"], "artists": ["wave to earth", "hyukoh", "jannabi", "se so neon", "the black skirts", "car, the garden", "adoy", "silica gel", "so!yo", "parannoul"]},
    "bedroom pop": {"genres": ["bedroom pop", "indie pop"], "artists": ["clairo", "beabadoobee", "boy pablo", "rex orange county", "men i trust", "mac demarco", "still woozy", "dayglow", "cuco", "girl in red"]},
    "hip hop": {"genres": ["hip hop", "jazz rap"], "artists": ["kendrick lamar", "tyler, the creator", "mf doom", "j dilla", "little simz", "earl sweatshirt", "a tribe called quest", "jpegmafia", "mos def", "nujabes"]},
    "r&b": {"genres": ["r&b", "neo soul"], "artists": ["frank ocean", "sza", "solange", "daniel caesar", "erykah badu", "d'angelo", "steve lacy", "h.e.r.", "brent faiyaz", "cleo sol"]},
    "jazz": {"genres": ["jazz"], "artists": ["bill evans", "john coltrane", "miles davis", "alice coltrane", "kamasi washington", "laufey", "robert glasper", "chet baker", "nina simone", "yussef dayes"]},
    "ambient": {"genres": ["ambient", "modern classical"], "artists": ["brian eno", "max richter", "nils frahm", "ryuichi sakamoto", "hiroshi yoshimura", "arvo pärt", "erik satie", "ólafur arnalds", "julianna barwick", "harold budd"]},
    "latin": {"genres": ["latin", "latin pop"], "artists": ["bad bunny", "rosalía", "kali uchis", "mon laferte", "natalia lafourcade", "omar apollo", "j balvin", "buena vista social club", "caetano veloso", "bomba estéreo"]},
    "afrobeats": {"genres": ["afrobeats", "afropop"], "artists": ["burna boy", "wizkid", "tems", "rema", "ayra starr", "fela kuti", "asake", "tiwa savage", "omah lay", "ckay"]},
    "metal": {"genres": ["metal", "alternative metal"], "artists": ["deftones", "metallica", "black sabbath", "sleep token", "gojira", "mastodon", "tool", "ghost", "bring me the horizon", "opeth"]},
    "electronic": {"genres": ["electronic", "house"], "artists": ["fred again..", "four tet", "aphex twin", "jamie xx", "burial", "floating points", "caribou", "bicep", "peggy gou", "daft punk"]},
    "folk": {"genres": ["folk", "singer-songwriter"], "artists": ["phoebe bridgers", "sufjan stevens", "bon iver", "big thief", "nick drake", "adrianne lenker", "fleet foxes", "joni mitchell", "elliott smith", "iron & wine"]},
    "mandopop": {"genres": ["mandopop", "taiwanese indie"], "artists": ["jay chou", "faye wong", "eason chan", "deserts chang", "sodagreen", "hebe tien", "no party for cao dong", "sunset rollercoaster", "lala hsu", "wu bai"]},
}

# name, country, utc offset minutes (standard time; DST ignored in synthetic data), region, community boosts
CITIES: list[tuple[str, str, int, str, list[str]]] = [
    ("tokyo", "japan", 540, "east asia", ["japanese indie", "shoegaze", "ambient"]),
    ("osaka", "japan", 540, "east asia", ["japanese indie", "jazz"]),
    ("seoul", "south korea", 540, "east asia", ["korean indie", "r&b"]),
    ("busan", "south korea", 540, "east asia", ["korean indie"]),
    ("taipei", "taiwan", 480, "east asia", ["mandopop", "japanese indie"]),
    ("hong kong", "hong kong", 480, "east asia", ["mandopop", "electronic"]),
    ("shanghai", "china", 480, "east asia", ["mandopop", "electronic"]),
    ("singapore", "singapore", 480, "southeast asia", ["bedroom pop", "korean indie"]),
    ("manila", "philippines", 480, "southeast asia", ["bedroom pop", "r&b"]),
    ("jakarta", "indonesia", 420, "southeast asia", ["bedroom pop", "korean indie"]),
    ("bangkok", "thailand", 420, "southeast asia", ["bedroom pop", "electronic"]),
    ("mumbai", "india", 330, "south asia", ["electronic", "hip hop"]),
    ("dubai", "uae", 240, "middle east", ["electronic", "r&b"]),
    ("istanbul", "türkiye", 180, "europe", ["electronic", "metal"]),
    ("berlin", "germany", 60, "europe", ["electronic", "ambient"]),
    ("paris", "france", 60, "europe", ["electronic", "jazz"]),
    ("amsterdam", "netherlands", 60, "europe", ["electronic", "folk"]),
    ("stockholm", "sweden", 60, "europe", ["metal", "folk", "ambient"]),
    ("madrid", "spain", 60, "europe", ["latin", "electronic"]),
    ("lisbon", "portugal", 0, "europe", ["jazz", "latin"]),
    ("london", "united kingdom", 0, "europe", ["electronic", "hip hop", "shoegaze"]),
    ("dublin", "ireland", 0, "europe", ["folk", "shoegaze"]),
    ("lagos", "nigeria", 60, "africa", ["afrobeats", "r&b"]),
    ("accra", "ghana", 0, "africa", ["afrobeats"]),
    ("nairobi", "kenya", 180, "africa", ["afrobeats", "hip hop"]),
    ("johannesburg", "south africa", 120, "africa", ["electronic", "afrobeats"]),
    ("são paulo", "brazil", -180, "south america", ["latin", "electronic"]),
    ("buenos aires", "argentina", -180, "south america", ["latin", "folk"]),
    ("bogotá", "colombia", -300, "south america", ["latin"]),
    ("mexico city", "mexico", -360, "north america", ["latin", "bedroom pop"]),
    ("new york", "united states", -300, "north america", ["hip hop", "jazz", "r&b"]),
    ("toronto", "canada", -300, "north america", ["r&b", "hip hop"]),
    ("chicago", "united states", -360, "north america", ["jazz", "hip hop"]),
    ("austin", "united states", -360, "north america", ["folk", "metal"]),
    ("los angeles", "united states", -480, "north america", ["bedroom pop", "hip hop", "r&b"]),
    ("san francisco", "united states", -480, "north america", ["shoegaze", "korean indie", "folk"]),
    ("seattle", "united states", -480, "north america", ["folk", "shoegaze", "metal"]),
    ("vancouver", "canada", -480, "north america", ["folk", "bedroom pop"]),
    ("sydney", "australia", 600, "oceania", ["bedroom pop", "electronic"]),
    ("melbourne", "australia", 600, "oceania", ["shoegaze", "folk"]),
    ("auckland", "new zealand", 720, "oceania", ["folk", "bedroom pop"]),
]

UNIVERSITIES: dict[str, list[str]] = {
    "tokyo": ["university of tokyo", "waseda university"], "seoul": ["seoul national university", "yonsei university"],
    "taipei": ["national taiwan university"], "hong kong": ["university of hong kong"], "singapore": ["national university of singapore"],
    "london": ["university college london", "king's college london"], "berlin": ["tu berlin"], "paris": ["sorbonne université"],
    "lagos": ["university of lagos"], "mexico city": ["unam"], "são paulo": ["universidade de são paulo"],
    "new york": ["new york university"], "toronto": ["university of toronto"], "los angeles": ["ucla"],
    "san francisco": ["university of san francisco", "uc berkeley"], "melbourne": ["university of melbourne"],
}

ALIASES = (
    "mei yuki ren aoi haru sora rin kai nao emi jun min seo ji ha eun woo hana luca mia noa ari june leo ivy theo zoe "
    "nico lena milo ines omar sami yara amara kofi tayo ada zuri lin wei yan xin tao an linh minh dara nadia ravi "
    "anya maya kira tess finn cole remy jules elio sol lua cruz paz ana sofia mateo vale pia nina ella rosa "
    "kenji taro saki momo riku toma lumi aino elsa nils oskar iris clio dani ezra alix robin sasha kit wren"
).split()

ADJ = "slow paper glass velvet quiet pale soft hollow silver lunar faded neon tidal golden wild static amber violet salt cloud".split()
NOUN = "harbor moons garden tides lanterns static ferries orchards antennas rooms engines kites signals rivers postcards satellites summers windows hours birds".split()
TRACK_WORDS = "midnight drive window light august rain station letter blue hour coast sleep weather tape ocean bloom ghost field echo slow river paper heart lantern city dream".split()

LISTEN_TIMES = ["early morning", "afternoon", "evening", "after midnight", "throughout the day"]
LISTENER_TYPES = ["i repeat the same songs", "i constantly discover new artists", "i listen based on my mood", "i listen to complete albums", "a little bit of everything"]
LOOKING_FOR = ["someone with similar taste", "someone completely unexpected", "new friends", "concert buddies", "people at my university", "just curious"]
MOODS = ["calm", "euphoric", "nostalgic", "restless", "heartbroken", "focused", "sleepy"]
LANGS = {"japan": ["japanese", "english"], "south korea": ["korean", "english"], "taiwan": ["mandarin", "english"], "hong kong": ["cantonese", "english"], "china": ["mandarin"], "brazil": ["portuguese"], "mexico": ["spanish"], "argentina": ["spanish"], "colombia": ["spanish"], "spain": ["spanish", "english"], "france": ["french", "english"], "germany": ["german", "english"]}
NODE_COLORS = ["blue", "green", "yellow", "purple", "pink", "orange"]
HOUR_PROFILES = {
    "early morning": [5, 6, 7, 8, 9, 12, 13],
    "afternoon": [11, 12, 13, 14, 15, 16, 17],
    "evening": [18, 19, 20, 21, 22, 23],
    "after midnight": [0, 1, 2, 3, 4, 23, 22],
    "throughout the day": list(range(7, 24)),
}


@dataclass
class World:
    artists: list[dict] = field(default_factory=list)
    tracks: list[dict] = field(default_factory=list)
    users: list[dict] = field(default_factory=list)
    events: list[tuple[str, str, str, str, int]] = field(default_factory=list)  # user, track, artist, iso ts utc, tz offset
    sessions: list[dict] = field(default_factory=list)
    truth: dict = field(default_factory=dict)


def _month_add(year: int, month: int, delta: int) -> tuple[int, int]:
    idx = year * 12 + (month - 1) + delta
    return idx // 12, idx % 12 + 1


def _days_in(year: int, month: int) -> int:
    ny, nm = _month_add(year, month, 1)
    return (datetime(ny, nm, 1) - datetime(year, month, 1)).days


def _dirichlet(rng: random.Random, alphas: list[float]) -> list[float]:
    xs = [rng.gammavariate(a, 1.0) for a in alphas]
    s = sum(xs)
    return [x / s for x in xs]


def generate(n_users: int = 1000, n_artists: int = 500, tracks_per_artist: int = 4, seed: int = 20261201, n_twins: int = 24, n_cold: int = 60) -> World:
    rng = random.Random(seed)
    world = World()
    comm_names = list(COMMUNITIES)

    # ---- artists: real names first, then fictional long tail spread across communities
    by_comm: dict[str, list[str]] = {c: [] for c in comm_names}
    used: set[str] = set()
    for c, spec in COMMUNITIES.items():
        for name in spec["artists"]:
            aid = "a-" + slug(name)
            used.add(aid)
            genres = list(spec["genres"][:1]) + ([spec["genres"][1]] if len(spec["genres"]) > 1 and rng.random() < 0.6 else [])
            world.artists.append({"id": aid, "name": name, "genres": genres, "community": c, "fictional": False})
            by_comm[c].append(aid)
    i = 0
    while len(world.artists) < n_artists:
        c = comm_names[i % len(comm_names)]
        i += 1
        name = f"{rng.choice(ADJ)} {rng.choice(NOUN)}"
        if rng.random() < 0.25:
            name = f"{rng.choice(ALIASES)} & the {rng.choice(NOUN)}"
        aid = "a-" + slug(name)
        if aid in used:
            continue
        used.add(aid)
        spec = COMMUNITIES[c]
        genres = [rng.choice(spec["genres"])]
        if rng.random() < 0.15:
            other = COMMUNITIES[rng.choice(comm_names)]["genres"][0]
            if other not in genres:
                genres.append(other)
        world.artists.append({"id": aid, "name": name, "genres": genres, "community": c, "fictional": True})
        by_comm[c].append(aid)
    art_comm = {a["id"]: a["community"] for a in world.artists}
    # popularity: zipf within community (real names first => more popular)
    popularity = {}
    for c, ids in by_comm.items():
        for rank, aid in enumerate(ids):
            popularity[aid] = 1.0 / (rank + 1) ** 0.9

    # ---- tracks
    tracks_of: dict[str, list[str]] = {}
    for a in world.artists:
        ids = []
        for t in range(tracks_per_artist):
            title = f"{rng.choice(TRACK_WORDS)} {rng.choice(TRACK_WORDS)}"
            tid = f"t-{a['id'][2:]}-{t}"
            world.tracks.append({"id": tid, "title": title, "artist_id": a["id"]})
            ids.append(tid)
        tracks_of[a["id"]] = ids

    end_y, end_m = REFERENCE_NOW.year, REFERENCE_NOW.month - 1 or 12
    if REFERENCE_NOW.month == 1:
        end_y -= 1

    def make_taste(city: tuple) -> tuple[list[float], list[float]]:
        alphas = [0.15] * len(comm_names)
        for boost in city[4]:
            alphas[comm_names.index(boost)] += 1.2
        start = _dirichlet(rng, alphas)
        if rng.random() < 0.5:  # drift toward a new community over time
            shift = [0.0] * len(comm_names)
            shift[rng.randrange(len(comm_names))] = 1.0
            mix = rng.uniform(0.3, 0.7)
            end = [(1 - mix) * s + mix * d for s, d in zip(start, shift)]
        else:
            end = start[:]
        return start, end

    def sample_core(start: list[float], end: list[float], k: int) -> list[str]:
        avg = [(s + e) / 2 for s, e in zip(start, end)]
        weights = {aid: avg[comm_names.index(art_comm[aid])] * popularity[aid] for aid in art_comm}
        chosen: list[str] = []
        pool = dict(weights)
        for _ in range(min(k, len(pool))):
            total = sum(pool.values())
            r = rng.random() * total
            acc = 0.0
            for aid, w in pool.items():
                acc += w
                if acc >= r:
                    chosen.append(aid)
                    del pool[aid]
                    break
        return chosen

    def make_user(uid: str, alias: str, city: tuple, taste: tuple[list[float], list[float]], months: int, core: list[str] | None = None,
                  discovery: dict[str, int] | None = None, habit: str | None = None, rate: float | None = None, **extra) -> dict:
        start, end = taste
        core = core or sample_core(start, end, rng.randint(25, 70))
        if discovery is None:
            discovery = {}
            for aid in core:
                ci = comm_names.index(art_comm[aid])
                w = [(1 - t / max(1, months - 1)) * start[ci] + (t / max(1, months - 1)) * end[ci] + 1e-3 for t in range(months)]
                w[0] += sum(w) * 0.6  # many favourites predate the records
                discovery[aid] = rng.choices(range(months), weights=w)[0]
        habit = habit or rng.choice(LISTEN_TIMES)
        country = city[1]
        langs = LANGS.get(country, ["english"])
        uni = rng.choice(UNIVERSITIES[city[0]]) if city[0] in UNIVERSITIES and rng.random() < 0.45 else None
        user = {
            "id": uid, "alias": alias, "age": rng.randint(18, 33) if rng.random() < 0.85 else None,
            "city": city[0], "country": country, "region": city[3], "tz_offset_min": city[2],
            "university": uni, "color": rng.choice(NODE_COLORS), "listen_times": [habit],
            "listener_type": rng.choice(LISTENER_TYPES), "looking_for": rng.sample(LOOKING_FOR, rng.randint(1, 3)),
            "languages": langs, "accepts_postcards": rng.random() < 0.9, "discoverable": True, "adult": True,
            "consented": True, "simulated": True, "months": months, "taste_start": start, "taste_end": end,
            "core": core, "discovery": discovery, "habit": habit, "rate": rate or rng.uniform(6, 22),
        }
        user.update(extra)
        return user

    # ---- base population
    for n in range(n_users):
        city = rng.choice(CITIES)
        uid = f"u{n:04d}"
        world.users.append(make_user(uid, rng.choice(ALIASES), city, make_taste(city), rng.randint(6, 48)))

    # ---- planted twins: same taste, same core artists and discovery months, far-apart cities
    twins = []
    for t in range(n_twins):
        a = world.users[t * 7 + 3]
        a["months"] = max(a["months"], 18)
        a["discovery"] = {k: min(v, a["months"] - 1) for k, v in a["discovery"].items()}
        far = [c for c in CITIES if abs(c[2] - a["tz_offset_min"]) >= 420] or CITIES
        city = rng.choice(far)
        core = a["core"][:]
        disc = dict(a["discovery"])
        bid = f"tw{t:03d}"
        b = make_user(bid, rng.choice(ALIASES), city, (a["taste_start"], a["taste_end"]), a["months"], core=core, discovery=disc, habit=a["habit"], rate=a["rate"])
        world.users.append(b)
        twins.append([a["id"], bid])

    # ---- demo persona and their planted parallel life
    sf = next(c for c in CITIES if c[0] == "san francisco")
    tokyo = next(c for c in CITIES if c[0] == "tokyo")
    demo_taste = [0.0] * len(comm_names)
    for c, w in (("shoegaze", 0.38), ("korean indie", 0.3), ("japanese indie", 0.27), ("folk", 0.05)):
        demo_taste[comm_names.index(c)] = w
    demo_end = demo_taste[:]
    demo_end[comm_names.index("japanese indie")] += 0.12
    s = sum(demo_end)
    demo_end = [x / s for x in demo_end]
    demo_core = sample_core(demo_taste, demo_end, 48)
    for must in ("a-wave-to-earth", "a-lamp", "a-ichiko-aoba", "a-slowdive", "a-hyukoh"):
        if must not in demo_core:
            demo_core.insert(0, must)
    demo = make_user("demo-you", "you", sf, (demo_taste, demo_end), 40, core=demo_core, habit="after midnight", rate=18, demo=True)
    demo["discovery"]["a-wave-to-earth"] = 25  # month 25 of a 40-month window ending 2026-11 = 2025-09
    demo["age"] = 22
    demo["university"] = "university of san francisco"
    world.users.append(demo)
    mei = make_user("demo-mei", "mei", tokyo, (demo_taste, demo_end), 40, core=demo_core[:42] + sample_core(demo_taste, demo_end, 6),
                    discovery={**demo["discovery"]}, habit="after midnight", rate=17)
    mei["age"] = 22
    world.users.append(mei)
    twins.append(["demo-you", "demo-mei"])

    # ---- cold-start users: favourites only, no history
    cold = []
    for n in range(n_cold):
        city = rng.choice(CITIES)
        taste = make_taste(city)
        u = make_user(f"c{n:03d}", rng.choice(ALIASES), city, taste, 0, core=sample_core(*taste, rng.randint(5, 10)), discovery={})
        u["manual"] = True
        u["favourite_tracks"] = [rng.choice(tracks_of[a]) for a in u["core"][:5]]
        if rng.random() < 0.3:  # incomplete profile
            u["city"] = None
            u["looking_for"] = []
        world.users.append(u)
        cold.append(u["id"])

    # ---- rare overlap trio: three listeners sharing three tail artists nobody else is given
    tail = [a["id"] for a in world.artists if a["fictional"]][-3:]
    for u in world.users:
        u["core"] = [a for a in u["core"] if a not in tail]
    rare_group = [world.users[i % n_users]["id"] for i in (11, 401, 777)]
    for uid in rare_group:
        u = next(x for x in world.users if x["id"] == uid)
        u["months"] = max(u["months"], 12)
        for a in tail:
            u["core"].append(a)
            u["discovery"][a] = rng.randrange(1, u["months"])

    # ---- events
    for u in world.users:
        if u.get("manual") or u["months"] == 0:
            continue
        months = u["months"]
        sy, sm = _month_add(end_y, end_m, -(months - 1))
        hours = HOUR_PROFILES[u["habit"]]
        fav_track = {a: rng.randrange(len(tracks_of[a])) for a in u["core"]}
        affinity = {a: rng.paretovariate(1.6) for a in u["core"]}
        for t in range(months):
            y, m = _month_add(sy, sm, t)
            frac = t / max(1, months - 1)
            mix = [(1 - frac) * s + frac * e for s, e in zip(u["taste_start"], u["taste_end"])]
            avail = [a for a in u["core"] if u["discovery"].get(a, 0) <= t]
            if not avail:
                continue
            w = []
            for a in avail:
                boost = 2.5 if 0 <= t - u["discovery"].get(a, 0) <= 1 and t > 0 else 1.0
                w.append(affinity[a] * (mix[comm_names.index(art_comm[a])] + 0.02) * boost)
            # discoveries happen in-month: guarantee each new artist is heard that month
            new = [a for a in avail if u["discovery"].get(a, 0) == t and t > 0]
            n_events = max(len(new), int(rng.gauss(u["rate"], u["rate"] * 0.25)))
            picks = new + rng.choices(avail, weights=w, k=max(0, n_events - len(new)))
            for a in picks:
                trks = tracks_of[a]
                tid = trks[fav_track[a]] if rng.random() < 0.55 else rng.choice(trks)
                day = rng.randint(1, _days_in(y, m))
                local = datetime(y, m, day, rng.choice(hours), rng.randrange(60), rng.randrange(60), tzinfo=timezone.utc)
                utc = local - timedelta(minutes=u["tz_offset_min"])
                world.events.append((u["id"], tid, a, utc.isoformat(), u["tz_offset_min"]))

    # ---- same-moment pairs: copy a handful of plays with small offsets
    by_user: dict[str, list[tuple]] = {}
    for e in world.events:
        by_user.setdefault(e[0], []).append(e)
    same_moment = []
    for k in range(6):
        a_id, b_id = twins[k]
        src = rng.sample(by_user[a_id], min(14, len(by_user[a_id])))
        b_off = next(x for x in world.users if x["id"] == b_id)["tz_offset_min"]
        for e in src:
            ts = datetime.fromisoformat(e[3]) + timedelta(minutes=rng.uniform(-7, 7))
            world.events.append((b_id, e[1], e[2], ts.isoformat(), b_off))
        same_moment.append([a_id, b_id])
    demo_src = rng.sample(by_user["demo-you"], 8)
    for e in demo_src:
        ts = datetime.fromisoformat(e[3]) + timedelta(minutes=rng.uniform(-7, 7))
        world.events.append(("demo-mei", e[1], e[2], ts.isoformat(), tokyo[2]))
    same_moment.append(["demo-you", "demo-mei"])
    world.events.sort(key=lambda e: (e[0], e[3]))

    # ---- simulated live sessions (current track drawn from each listener's recent favourites)
    active = rng.sample([u for u in world.users if not u.get("manual") and u["id"] != "demo-you"], 160)
    track_by_id = {t["id"]: t for t in world.tracks}
    name_by_id = {a["id"]: a for a in world.artists}
    for n, u in enumerate(active):
        recent = [e for e in by_user.get(u["id"], [])][-40:]
        if not recent:
            continue
        e = rng.choice(recent)
        trk = track_by_id[e[1]]
        art = name_by_id[e[2]]
        world.sessions.append({
            "id": f"s{n:03d}", "user_id": u["id"], "track_id": trk["id"], "track_title": trk["title"], "artist_id": art["id"],
            "artist_name": art["name"], "genres": art["genres"], "mood": rng.choice(MOODS) if rng.random() < 0.7 else None,
            "region": u["country"] if u.get("country") else u["region"], "tz_offset_min": u["tz_offset_min"], "simulated": True,
        })
    # a few simulated listeners on the demo persona's most-played track, so "same song" has real company
    demo_top = max(set(e[1] for e in by_user["demo-you"]), key=lambda t: sum(1 for e in by_user["demo-you"] if e[1] == t))
    for n, u in enumerate(rng.sample(active, 3)):
        trk = track_by_id[demo_top]
        art = name_by_id[trk["artist_id"]]
        world.sessions.append({
            "id": f"s9{n:02d}", "user_id": u["id"], "track_id": trk["id"], "track_title": trk["title"], "artist_id": art["id"],
            "artist_name": art["name"], "genres": art["genres"], "mood": rng.choice(MOODS), "region": u["country"],
            "tz_offset_min": u["tz_offset_min"], "simulated": True,
        })

    world.truth = {"twins": twins, "same_moment": same_moment, "rare_group": rare_group, "rare_artists": tail, "cold_start": cold,
                   "communities": comm_names, "seed": seed, "reference_now": REFERENCE_NOW.isoformat()}
    return world


PUBLIC_USER_FIELDS = ("id", "alias", "age", "city", "country", "region", "tz_offset_min", "university", "color", "listen_times",
                      "listener_type", "looking_for", "languages", "accepts_postcards", "discoverable", "adult", "consented",
                      "simulated", "demo", "manual", "favourite_tracks", "core")


def save(world: World, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "artists.json").write_text(json.dumps(world.artists, ensure_ascii=False))
    (out / "tracks.json").write_text(json.dumps(world.tracks, ensure_ascii=False))
    users = []
    for u in world.users:
        row = {k: u.get(k) for k in PUBLIC_USER_FIELDS if k in u}
        if not u.get("manual"):
            row.pop("core", None)  # history users are represented by their events only
        users.append(row)
    (out / "users.json").write_text(json.dumps(users, ensure_ascii=False))
    (out / "sessions.json").write_text(json.dumps(world.sessions, ensure_ascii=False))
    (out / "truth.json").write_text(json.dumps(world.truth, ensure_ascii=False, indent=1))
    with gzip.open(out / "events.csv.gz", "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["user_id", "track_id", "artist_id", "ts_utc", "tz_offset_min"])
        w.writerows(world.events)


def load(out: Path) -> World:
    world = World()
    world.artists = json.loads((out / "artists.json").read_text())
    world.tracks = json.loads((out / "tracks.json").read_text())
    world.users = json.loads((out / "users.json").read_text())
    world.sessions = json.loads((out / "sessions.json").read_text())
    world.truth = json.loads((out / "truth.json").read_text())
    with gzip.open(out / "events.csv.gz", "rt", newline="") as f:
        r = csv.reader(f)
        next(r)
        world.events = [(a, b, c, d, int(e)) for a, b, c, d, e in r]
    return world


def ensure(out: Path, **kwargs) -> World:
    if (out / "events.csv.gz").exists():
        return load(out)
    world = generate(**kwargs)
    save(world, out)
    return load(out)


def to_engine(world: World, config=None):
    """Build a Resonance engine from a World (synthetic or loaded)."""
    from resonance.engine import Eligibility, Resonance
    from resonance.features.profile import Catalog, ExplicitPrefs, ListenEvent, build_profile_from_events, build_profile_from_favourites
    from resonance.config import ResonanceConfig

    config = config or ResonanceConfig.load()
    catalog = Catalog(
        artist_name={a["id"]: a["name"] for a in world.artists},
        artist_genres={a["id"]: a["genres"] for a in world.artists},
        track_title={t["id"]: t["title"] for t in world.tracks},
        track_artist={t["id"]: t["artist_id"] for t in world.tracks},
    )
    engine = Resonance(catalog=catalog, config=config)
    events_by: dict[str, list] = {}
    for uid, tid, aid, ts, off in world.events:
        events_by.setdefault(uid, []).append(ListenEvent(uid, tid, aid, datetime.fromisoformat(ts), int(off)))
    now = datetime.fromisoformat(world.truth.get("reference_now", REFERENCE_NOW.isoformat()))
    for u in world.users:
        prefs = ExplicitPrefs(frozenset(u.get("looking_for") or []), frozenset(u.get("languages") or []), frozenset(u.get("listen_times") or []), u.get("listener_type"))
        # the demo persona is the seat visitors sit in, never someone to be matched with
        elig = Eligibility(bool(u.get("discoverable", True)) and not u.get("demo"), bool(u.get("adult", True)), bool(u.get("consented", True)),
                           bool(u.get("accepts_postcards", True)), frozenset([u["university"]] if u.get("university") else []))
        if u.get("manual"):
            profile = build_profile_from_favourites(u["id"], u.get("core", []), u.get("favourite_tracks", []), catalog, prefs)
        else:
            profile = build_profile_from_events(u["id"], events_by.get(u["id"], []), catalog, now, config.half_life_days, prefs)
        engine.add_profile(profile, elig)
    engine.rebuild()
    return engine, events_by

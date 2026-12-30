"""Years of the world in a minute or two: the spawner, encounters and the beings' adaptation
played out with a stand-in Rooken (no AI, no tokens, nothing real touched), to check that the
world stays fresh: his known answers keep mostly working but never for good, he keeps finding
new ones, no being is solved or hopeless, and the safeguards hold year after year.

The stand-in isn't Rooken's mind (that is tested with the real model, sparingly); it tests the
world's rules against several ways of playing:
  habit     always does what last worked
  varied    mostly what has worked, sometimes something new
  cautious  shelters unless it knows an answer
  bold      drives things off, trying ideas as it goes

  python brain/simulate.py --years 10            (all four, a summary per year)
  python brain/simulate.py --years 3 --policy habit --detail
"""

import argparse
import collections
import datetime as dt
import json
import os
import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["KNIGHT_CREATURES"] = "on"
os.environ.setdefault("KNIGHT_ALL_BEINGS", "on")   # the whole world, as it will be (KNIGHT_ALL_BEINGS=off: wave 1 only)
import beings  # noqa: E402
import creatures  # noqa: E402
import encounters  # noqa: E402
import kin  # noqa: E402
import life  # noqa: E402
import neighbours  # noqa: E402
import weather  # noqa: E402

# Rooken's tokens a meeting: real ones ran ~5-6,000 (11-22 4.8k, 11-24 5.3k, 12-03 12.2k for two);
# DESIGN planned on 10,000, which made the encounter cap look far busier than it is
MEETING_COST = 6000

NEUTRAL_WORDS = ["stay calm", "keep my distance", "wait", "talk softly", "wave my arms", "throw a stone",
                 "stand in the doorway", "hold my dagger up"]
BANK = sorted({w for c in beings.CHARACTERS.values() for w in (c.get("weakness") or {}).get("words", [])}
              | {w for m in beings.MORE_WEAKNESSES.values() for ws in m.values() for x in ws for w in x["words"]}
              | {w for c in beings.CHARACTERS.values() for w in c.get("likes", [])} | set(NEUTRAL_WORDS))
WARY = {"hostile", "nuisance"}


def own_words(kind):
    """Words a thoughtful knight might reach for from what it sees and has noticed (its look
    and tell hint at some of its weaknesses), standing in for his reasoning."""
    pool = [w for _, x in encounters.weaknesses(kind) if not x.get("deep") for w in x.get("words", [])]
    return pool + beings.CHARACTERS[kind].get("likes", [])


def explore(kind, nature, rng):
    if nature in WARY:
        choice = rng.choice(["drive_off", "drive_off", "hide", "watch", "prepare", "offer"])
    else:
        choice = rng.choice(["watch", "offer", "speak", "approach", "watch", "leave"])
    words = own_words(kind) if rng.random() < .35 and own_words(kind) else BANK
    return choice, "I " + " and ".join(rng.sample(words, min(len(words), rng.choice([1, 2]))))


def decide(policy, kind, nature, mem, rng):
    worked = mem["worked"]
    if policy == "habit":
        return worked[-1] if worked else explore(kind, nature, rng)
    if policy == "varied":
        fresh = [w for w in worked if w not in mem["failed"][-2:]]
        return rng.choice(fresh) if fresh and rng.random() < .6 else explore(kind, nature, rng)
    if policy == "cautious":
        if worked:
            return worked[-1]
        return ("hide", "I bar the door and stay by the fire") if nature in WARY and rng.random() < .6 else explore(kind, nature, rng)
    if policy == "bold":
        if worked and rng.random() < .75:
            return worked[-1]
        c, how = explore(kind, nature, rng)
        return ("drive_off" if nature in WARY else c), how
    raise ValueError(policy)


def asleep_at(t):
    return 5 <= t.hour + t.minute / 60 < 12


def run(years, policy, seed=1, detail=False):
    rng = random.Random(seed)
    w = Path(tempfile.mkdtemp())
    t0 = dt.datetime(2026, 11, 21, 17, tzinfo=dt.timezone.utc)
    keep = life.load_keep(w)
    keep["repairs"] = {k: v["needed"] for k, v in life.REPAIRS.items()}
    keep["buildings"] = [{"key": k, "name": f"the {k}", "place": k, "plot": i, "done": 4, "needed": 4, "finished": "x"}
                         for i, k in enumerate(["forge", "woodshed", "glasshouse"])]
    keep["objects"] = [{"name": f"Thing {i}"} for i in range(5)]
    body, log, memory = {"injuries": []}, [], collections.defaultdict(lambda: {"worked": [], "failed": []})
    years_out = []
    year = collections.Counter()
    per_kind = collections.defaultdict(collections.Counter)
    damaged_at = {}
    exchanged_pairs = set()     # pairs whose arrival exchange has already been counted
    danger_times = []           # when a counting hostile visit happened, for the safeguards
    day_tokens = collections.defaultdict(lambda: {"enc": 0, "mind": 0})   # per-day token estimates
    max_notable_day = 0
    for d in range(int(365 * years)):
        for h in (0, 9):
            now = t0 + dt.timedelta(days=d, hours=h)
            sched = weather.update(w, now)
            creatures.update(w, sched, now, keep=keep)
            state, best = creatures.load(w), creatures.load_bestiary(w)
            today = creatures._keeper_day(now)
            notable_today = len({a["id"] for a in state["appearances"]
                                 if a.get("day") == today.isoformat() and not a.get("companion") and a["kind"] not in creatures.ROAD and not a.get("nb") and not a.get("kin")})
            max_notable_day = max(max_notable_day, notable_today)
            changed = False
            for a in sorted(state["appearances"],
                            key=lambda x: creatures._parse(x["start"]) or dt.datetime.min.replace(tzinfo=dt.timezone.utc)):
                start = creatures._parse(a["start"])
                if a.get("met") or a.get("slept") or a.get("cancelled") or start > now:
                    continue
                if not encounters.leads(a, {x["id"]: x for x in state["appearances"]}):   # met with the one that leads
                    a["met"], a["with_met"], changed = {"outcome": "with"}, True, True
                    continue
                if a.get("glance"):                          # only seen, never met: the Neighbours' Parent walking by, the Long Walk
                    a["met"], a["seen"], changed = {"outcome": "glimpsed"}, not asleep_at(start), True
                    year["nb_glances" if a.get("nb") else "far_seen"] += 1
                    continue
                changed = True
                kind = a["kind"]
                nature = creatures.nature_of(a)
                week = [e for e in log if start - e["time"] < dt.timedelta(days=7)]
                if asleep_at(start):
                    wakes = sum(1 for e in week if e.get("woke"))
                    if not encounters.is_loud(kind) or wakes >= encounters.NIGHT_WAKES_PER_WEEK:
                        a["slept"], a["seen"] = True, False
                        year["slept"] += 1
                        continue
                group = best["kinds"].setdefault(kind, {})
                entry = encounters.meeting_entry(a, group, state)
                encounters.heal(body, start)
                mem = memory[a["individual"]] if creatures.resident(a) else (
                    {"worked": [], "failed": []} if a.get("individual") else memory[kind])
                needs = {"rest": rng.uniform(30, 85), "warmth": rng.uniform(40, 85), "inspiration": 60, "spirit": 55}
                said, prepared, rec = [], False, {"time": start, "woke": asleep_at(start)}
                day_key = now.date().isoformat()             # his caps run by the day, as in the real code
                if day_tokens[day_key]["enc"] + MEETING_COST > 25000:   # his encounter cap: no more meetings today
                    a["met"], a["seen"] = {"outcome": "capped"}, True
                    year["capped"] += 1
                    changed = True
                    continue
                year["encounters"] += 1
                year["seconds"] += bool(a.get("second"))
                year["companions"] += bool(a.get("companion"))
                year[f"n_{nature}"] += 1
                day_tokens[day_key]["enc"] += MEETING_COST
                day_tokens[day_key]["mind"] += 600           # its mind arriving (up to 600 tokens)
                steps_done, met_steps = 0, []
                nb = a.get("nb")
                if nb:
                    year["nb_meetings"] += 1
                if a.get("kin"):
                    year["kin_meetings"] += 1
                    kin.prepare(a, state, keep, sched, start)
                for step in range(1, encounters.STEPS_MOST + 1):
                    choice, how = decide(policy, kind, nature, mem, rng)
                    if nb and nb.get("sack") and not nb.get("treated") and rng.random() < .5:
                        choice, how = "treat", rng.choice(["I give them some bread.", "I put an apple in the sack."]
                                                          + ([f"I put {keep['objects'][-1]['name']} in their sack."] if keep["objects"] else []))
                    known = (choice, how) in mem["worked"]
                    out = encounters.resolve(a, choice, how, {
                        "needs": needs, "body": body, "keep": keep, "entry": entry, "group": group, "prepared": prepared, "step": step,
                        "week": week + [rec], "now": start, "said": said,
                        "sky": (weather.at(sched, start) or {}).get("kind", ""),
                        **({"family": neighbours.family(state)} if nb else {})}, rng)
                    if nb:
                        for k_ in ("trick", "gift"):
                            year[f"nb_{k_}s"] += bool(out.get(k_))
                        year["nb_treats"] += choice == "treat"
                        year["nb_caught"] += bool(out["ends"] and nb.get("caught"))
                    encounters.apply(out, a, needs, body, keep, entry, how, start)
                    if entry is not group:
                        encounters.observation(group, how, out)
                    met_steps.append((choice, out["result"]))
                    said.append(out["text"])
                    prepared = prepared or choice == "prepare"
                    wary = nature in WARY and encounters.weaknesses(kind)
                    if known and wary:
                        year["reuse"] += 1
                        per_kind[kind]["reuse"] += 1
                        if out["result"] == "good":
                            year["reuse_ok"] += 1
                            per_kind[kind]["reuse_ok"] += 1
                        else:
                            year["stale"] += 1
                    if out["result"] == "good" and wary:
                        per_kind[kind]["good"] += 1
                        if (choice, how) not in mem["worked"]:
                            mem["worked"].append((choice, how))
                            mem["worked"] = mem["worked"][-4:]
                            if out.get("used"):
                                year["found"] += 1
                                year["found_deep"] += out["used"].startswith("deep")
                    elif out["result"] != "good" and known:
                        mem["failed"].append((choice, how))
                        if out["result"] == "bad":
                            mem["worked"].remove((choice, how)) if (choice, how) in mem["worked"] else None
                    if wary:
                        per_kind[kind]["meet"] += step == 1
                    for k in ("injury", "loss"):
                        if out[k]:
                            rec[k] = True
                            year[k] += 1
                    if out["damage"]:
                        rec["damage"] = True
                        year["damage"] += 1
                        damaged_at[out["damage"]] = start
                    year["bad"] += out["result"] == "bad"
                    if out["turned_back"]:
                        creatures.turn_back(state, kind, start)
                    creatures.note_arc(state, kind, out["regard"], start)
                    steps_done += 1
                    day_tokens[day_key]["mind"] += 400       # its mind answering his step (up to 400 tokens)
                    if out["ends"]:
                        break
                if creatures.resident(a):
                    year["residents"] += 1
                    year["returns"] += bool(entry.get("count"))
                encounters.remember_meeting(a, state, entry)
                creatures.remember(state, kind, met_steps)
                year["mind_est"] += 600 + 400 * steps_done
                log.append(rec)
                log[:] = log[-60:]
                a["met"], a["seen"] = {"outcome": out["result"]}, True
                if creatures.counts_as_danger(a):            # the safeguards, checked as they happen
                    prev = [t for t in danger_times if t <= start]
                    if prev and start - prev[-1] < dt.timedelta(days=creatures.HOSTILE_QUIET_DAYS):
                        year["danger_violations"] += 1
                    week_start = start - dt.timedelta(days=weather.keeper_time(start).weekday())
                    if sum(1 for t in prev if t >= week_start) >= creatures.HOSTILE_PER_WEEK:
                        year["danger_violations"] += 1
                    danger_times.append(start)
                    danger_times.sort()
                for key, when in list(damaged_at.items()):          # he mends what was harmed in a couple of days
                    if start - when > dt.timedelta(days=2):
                        while life.damaged(keep, key):
                            life.repair(keep, key)
                        del damaged_at[key]
                if d % 12 == 0:
                    keep["objects"].append({"name": f"Made thing {d}"})
            # pairs both met by now: one arrival exchange each (react + reply, 2 lines, 800 tokens)
            by_id = {x["id"]: x for x in state["appearances"]}
            for a in state["appearances"]:
                partner = by_id.get(a.get("with") or "")
                if not partner or a["id"] >= partner["id"]:
                    continue
                key = (a["id"], partner["id"])
                if key in exchanged_pairs:
                    continue
                both_met = a.get("met") and partner.get("met") and a["met"].get("outcome") != "glimpsed" \
                    and partner["met"].get("outcome") != "glimpsed"
                if both_met:
                    exchanged_pairs.add(key)
                    year["overlaps"] += 1
                    year["exchanges"] += 1
                    year["mind_est"] += 800
                    day_tokens[now.date().isoformat()]["mind"] += 800
            if changed:
                (w / "creatures.json").write_text(json.dumps(state), encoding="utf-8")
                (w / "bestiary.json").write_text(json.dumps(best), encoding="utf-8")
        if (d + 1) % 365 == 0:
            best = creatures.load_bestiary(w)
            solved = [k for k, c in per_kind.items() if c["reuse"] >= 4 and c["reuse_ok"] / c["reuse"] >= .95]
            hopeless = [k for k, c in per_kind.items() if c["meet"] >= 3 and c["good"] == 0]
            years_out.append({"year": len(years_out) + 1, **year, "solved": solved, "hopeless": hopeless,
                              "seeing": best["step"], "arc": creatures.load(w)["arcs"]["glassy"].get("stage"),
                              "tidekin": creatures.load(w)["arcs"].get("tidekin", {}).get("stage", 1),
                              "village": bool(creatures.load(w)["arcs"].get("tidekin", {}).get("place")),
                              "burrow": creatures.load(w)["arcs"].get("burrow", {}).get("stage", 1),
                              "hollow": bool(creatures.load(w)["arcs"].get("burrow", {}).get("place")),
                              "mother": creatures.load(w)["arcs"].get("burrow", {}).get("met", {}).get("burrow4", 0),
                              "kite": creatures.load(w)["arcs"].get("kite", {}).get("stage", 1),
                              "kite_met": dict(creatures.load(w)["arcs"].get("kite", {}).get("met", {})),
                              "max_notable_day": max_notable_day,
                              "max_enc_day": max(v["enc"] for v in day_tokens.values()),
                              "max_mind_day": max(v["mind"] for v in day_tokens.values())})
            if detail:
                print(len(years_out), dict(per_kind))
            for k, c in per_kind.items():
                ALL_KINDS[k].update(c)
            year, per_kind = collections.Counter(), collections.defaultdict(collections.Counter)
    return years_out


ALL_KINDS = collections.defaultdict(collections.Counter)   # every year together, per being


def kinds_report():
    print("\nper being, all years and stand-ins together: how often a known answer still worked")
    rows = sorted(ALL_KINDS.items(), key=lambda kv: -beings.LEARNS.get(kv[0], .15))
    for k, c in rows:
        if c["reuse"]:
            print(f"  {k:12s} learns {beings.LEARNS.get(k, .15):.2f}  known answers worked {c['reuse_ok'] / c['reuse']:.0%} "
                  f"of {c['reuse']}")


def report(policy, ys):
    print(f"\n== {policy}")
    print("year  meets  wary  known-works  stale  found(deep)  injuries/mo  damage/mo  losses/mo  solved  hopeless  seeing arc tidekin burrow kite")
    for y in ys:
        works = y["reuse_ok"] / y["reuse"] if y.get("reuse") else 0
        print(f"{y['year']:>4}  {y['encounters']:>5}  {y.get('n_hostile', 0) + y.get('n_nuisance', 0):>4}  "
              f"{works:>11.0%}  {y.get('stale', 0):>5}  {y.get('found', 0):>5}({y.get('found_deep', 0)})    "
              f"{y.get('injury', 0) / 12:>11.2f}  {y.get('damage', 0) / 12:>9.2f}  {y.get('loss', 0) / 12:>9.2f}  "
              f"{','.join(y['solved']) or '-':>6}  {','.join(y['hopeless']) or '-':>8}  {y['seeing']:>6} {y['arc']}   {y['tidekin']}{' +village' if y['village'] else ''}   {y['burrow']}{' +hollow' if y['hollow'] else ''}{' (mother met)' if y['mother'] else ''}   {y['kite']} {y['kite_met']}")
    tot = {k: sum(y.get(k, 0) for y in ys) for k in
           ("encounters", "seconds", "companions", "overlaps", "exchanges", "slept", "capped", "danger_violations")}
    print(f"  totals over {len(ys)}y: encounters {tot['encounters']}, second spawns met {tot['seconds']}, "
          f"companions {tot['companions']}, overlaps met {tot['overlaps']}, arrival exchanges {tot['exchanges']} "
          f"(2 lines each), slept through {tot['slept']}, capped by the encounter budget {tot['capped']}, "
          f"hostile-cap violations {tot['danger_violations']}")
    print(f"  local adults: {sum(y.get('residents', 0) for y in ys)} meetings, "
          f"{sum(y.get('returns', 0) for y in ys)} returns")
    nb_tot = {k: sum(y.get(k, 0) for y in ys) for k in ("nb_meetings", "nb_glances", "nb_treats", "nb_tricks", "nb_gifts", "nb_caught")}
    print(f"  the Neighbours over {len(ys)}y: met {nb_tot['nb_meetings']} (~{nb_tot['nb_meetings'] / len(ys):.0f}/y), only seen "
          f"{nb_tot['nb_glances']}, treats given {nb_tot['nb_treats']}, tricks {nb_tot['nb_tricks']}, gifts and things left "
          f"{nb_tot['nb_gifts']}, caught in their lie {nb_tot['nb_caught']}")
    print(f"  caps: max notable beings in a day {max(y.get('max_notable_day', 0) for y in ys)} (limit 2), "
          f"max encounter tokens in a day {max(y.get('max_enc_day', 0) for y in ys)} (limit 25,000), "
          f"max mind tokens in a day {max(y.get('max_mind_day', 0) for y in ys)} (limit 60,000)")


# --- outside the walls (outdoors.py): a stand-in's trips, played against the real weather and beings ---
FELL_BELOW_DAYS = 2.5        # the stand-in fells when the pile is under this many days of fire...
FISH_EVENINGS = .35          # ...and fishes on about a third of evenings


def run_outdoors(years, seed=1):
    """Felling and fishing for some years: does the fire run short, how often is he hurt out there,
    what does he catch, which beings find him out there (and do the injury caps hold)."""
    import outdoors
    os.environ["KNIGHT_OUTSIDE"] = "on"
    rng = random.Random(seed)
    w = Path(tempfile.mkdtemp())
    t0 = dt.datetime(2026, 11, 21, 5, tzinfo=dt.timezone.utc)           # midnight, keeper's clock
    keep = life.load_keep(w)
    keep["repairs"] = {k: v["needed"] for k, v in life.REPAIRS.items()}
    keep["buildings"] = [{"key": k, "name": f"the {k}", "place": k, "plot": i, "done": 4, "needed": 4, "finished": "x"}
                         for i, k in enumerate(["forge", "woodshed", "glasshouse", "bathhouse"])]
    outdoors.wood(keep, t0)
    body, log, ys = {"injuries": []}, [], []
    book = outdoors.load_book(w)
    year, out_kinds = collections.Counter(), collections.Counter()
    worst_body = 0
    for d in range(int(365 * years)):
        day = t0 + dt.timedelta(days=d)
        for h in (0, 12):
            sched = weather.update(w, day + dt.timedelta(hours=h))
            creatures.update(w, sched, day + dt.timedelta(hours=h), keep=keep)
        state, step = creatures.load(w), creatures.load_bestiary(w)["step"]
        for hour in range(24):                                          # how warm the fire was, hour by hour
            year["fire_hours"] += 1
            year["fire_low"] += outdoors.fire_factor(keep, day + dt.timedelta(hours=hour)) < 1.0
            year["fire_empty"] += outdoors.logs_at(keep, day + dt.timedelta(hours=hour)) < 1
        trips = []
        t_fell = day + dt.timedelta(hours=rng.uniform(8, 15.9))
        if outdoors.days_of_fire(keep, t_fell) < FELL_BELOW_DAYS:
            ok, _ = outdoors.can_go("fell", keep, t_fell, sched)
            if ok:
                trips.append(("fell", t_fell))
            else:
                year["fell_blocked"] += 1
        t_fish = day + dt.timedelta(hours=rng.uniform(16.5, 22.9))      # any time in the evening window
        if rng.random() < FISH_EVENINGS:
            ok, _ = outdoors.can_go("fish", keep, t_fish, sched)
            if ok:
                trips.append(("fish", t_fish))
            else:
                year["fish_blocked"] += 1
        for trip, t in trips:
            encounters.heal(body, t)
            needs = {"rest": rng.uniform(25, 85), "warmth": 60, "inspiration": 60, "spirit": 55}
            if trip == "fell":
                outdoors.fell(keep, rng, t)
                outdoors.grow(keep, t)
                year["fells"] += 1
            else:
                fish = outdoors.catch(t, weather.at(sched, t), rng)
                outdoors.note_catch(book, fish, t)
                year["fish_evenings"] += 1
                year["fish"] += len(fish)
                year["blank"] += not fish
            hurt = outdoors.risk(trip, needs, weather.at(sched, t), outdoors.wet_before(sched, t), rng)
            if hurt and len(body["injuries"]) < encounters.INJURIES_MOST and encounters.severity(body) < encounters.SEVERITY_MOST:
                body["injuries"].append({"what": hurt, "severity": 1, "heals": (t + dt.timedelta(days=rng.uniform(2, 3))).isoformat()})
                year[f"hurt_{trip}"] += 1
            elif hurt:
                year["hurt_capped"] += 1
            place, end = outdoors.PLACES[trip], t + dt.timedelta(minutes=outdoors.STRETCH[trip][0]["minutes"])
            came = outdoors.come_out(state, place, t, end, sched, step, rng, keep)   # (setting out: one may come to him out there)
            year["found" if came and came.get("found") else "drawn"] += bool(came)
            came = came or neighbours.come_out(state, place, t, end, sched, step, rng, keep)   # (or some of the Neighbours)
            year["nb_out"] += bool(came and came.get("nb"))
            for a in state["appearances"]:                              # who arrives while he is out there
                start = creatures._parse(a["start"])
                if not (t <= start < end) or a.get("cancelled") or a.get("sim_out") or a["kind"] not in creatures.KINDS:
                    continue
                where = neighbours.where(a, place, True) if a.get("nb") else outdoors.where_met(a["kind"], place, True)
                year[f"arrive_{where}"] += 1
                if where not in outdoors.OUT:
                    continue
                a["sim_out"] = True
                nature = creatures.nature_of(a)
                out_kinds[f"{a['kind']}@{place}"] += 1
                year["met_out"] += 1
                year[f"met_out_{nature}"] += 1
                choice = rng.choice(["drive_off", "hide", "leave"] if nature in WARY else ["watch", "offer", "speak", "approach"])
                week = [e for e in log if start - e["time"] < dt.timedelta(days=7)]
                for step_ in range(1, encounters.STEPS_MOST + 1 if a.get("nb") else 2):   # (the Neighbours: the moment
                    if a.get("nb", {}).get("turned"):                                    #  before a turn, then the turned one)
                        choice = rng.choice(["drive_off", "hide", "drive_off"])
                    elif a.get("nb") and rng.random() < .25:
                        choice = "speak"                                                 # (now and then he catches the lie)
                    out = encounters.resolve(a, choice, "I " + rng.choice(NEUTRAL_WORDS + (["say you don't live down the mountain"]
                                                                                          if choice == "speak" and a.get("nb") else [])), {
                        "needs": needs, "body": body, "keep": keep, "entry": {}, "prepared": False, "step": step_, "week": week,
                        "now": start, "said": [], "sky": (weather.at(sched, start) or {}).get("kind", ""), "where": place,
                        **({"family": neighbours.family(state)} if a.get("nb") else {})}, rng)
                    if out["injury"] and a.get("nb"):
                        body["injuries"].append(out["injury"])
                        year["hurt_by_neighbour"] += 1
                        out["injury"] = None                                             # (counted here, once)
                    if out["ends"]:
                        break
                if a.get("nb"):
                    year["nb_met_out"] += 1
                    year["nb_turned"] += bool(a["nb"].get("turned"))
                    year["nb_turn_planned"] += bool(a["nb"].get("turn"))
                    year["nb_averted"] += bool(a["nb"].get("averted") or (a["nb"].get("turn") and a["nb"].get("caught")
                                                                           and not a["nb"].get("turned")))
                if out["injury"]:
                    body["injuries"].append(out["injury"])
                    year["hurt_by_being_out"] += 1
                    year[f"hurt_out_sev{out['injury']['severity']}"] += 1
                year[f"out_{out['result']}"] += 1
                if out.get("dropped"):
                    year[f"dropped_{place}"] += 1
                if out["damage"] or out["loss"]:
                    year["keep_harmed_from_out"] += 1           # must stay 0: far from the walls
                log.append({"time": start, "damage": out["damage"], "loss": out["loss"]})
            worst_body = max(worst_body, len(body["injuries"]), encounters.severity(body))
        if (d + 1) % 365 == 0:
            year["stumps_now"] = sum(1 for f in keep["wood"]["felled"] if outdoors.stage(f, day) == "stump")
            year["felled_record"] = len(keep["wood"]["felled"])
            ys.append(year)
            year = collections.Counter()
        (w / "creatures.json").write_text(json.dumps(state), encoding="utf-8")   # (who already met him out there)
    print(f"\n=== outdoors, {years:g} years (stand-in fells under {FELL_BELOW_DAYS} days of fire, fishes {FISH_EVENINGS:.0%} of evenings) ===")
    for i, y in enumerate(ys, 1):
        print(f"year {i}: fells {y['fells']} (blocked {y['fell_blocked']}), fire below best {y['fire_low'] / y['fire_hours']:.1%} "
              f"of hours, empty {y['fire_empty'] / y['fire_hours']:.1%}; fishing {y['fish_evenings']} evenings "
              f"(blocked {y['fish_blocked']}), {y['fish']} fish, blank {y['blank']}; hurt felling {y['hurt_fell']}, "
              f"fishing {y['hurt_fish']}, by beings out there {y['hurt_by_being_out']} (capped {y['hurt_capped']}); "
              f"met out there {y['met_out']} (hostile {y['met_out_hostile']}, nuisance {y['met_out_nuisance']}), "
              f"drawn out {y['drawn']}, found out there {y['found']}, went good/neutral/bad {y['out_good']}/{y['out_neutral']}/{y['out_bad']}, "
              f"hurt sev1/sev2 {y['hurt_out_sev1']}/{y['hurt_out_sev2']}, left logs {y['dropped_forest']} / catch {y['dropped_lake']}; "
              f"arrived at the keep while out {y['arrive_keep']}, sky {y['arrive_anywhere']}; keep harmed from out "
              f"{y['keep_harmed_from_out']}; stumps {y['stumps_now']}, record {y['felled_record']}")
        print(f"        Neighbours out there: came {y['nb_out']}, met {y['nb_met_out']}, a turn planned {y['nb_turn_planned']}, "
              f"turned {y['nb_turned']}, stopped before it {y['nb_averted']}, hurt him {y['hurt_by_neighbour']}")
    print("worst body at once (injuries or severity):", worst_body, f"(caps {encounters.INJURIES_MOST} / {encounters.SEVERITY_MOST})")
    print("catch book:", {k: (v["count"], v["best"]) for k, v in sorted(book["kinds"].items(), key=lambda kv: -kv[1]["count"])})
    print("met out there, by kind:", dict(out_kinds.most_common()))
    return ys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=float, default=10)
    ap.add_argument("--policy", choices=["habit", "varied", "cautious", "bold", "all"], default="all")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--detail", action="store_true")
    ap.add_argument("--outdoors", action="store_true", help="felling and fishing instead of the beings")
    args = ap.parse_args()
    if args.outdoors:
        run_outdoors(args.years, args.seed)
        return
    for policy in (["habit", "varied", "cautious", "bold"] if args.policy == "all" else [args.policy]):
        report(policy, run(args.years, policy, args.seed, args.detail))
    kinds_report()


if __name__ == "__main__":
    main()

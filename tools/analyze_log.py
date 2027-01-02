#!/usr/bin/env python3
"""Summarise a OneKey session log (the player's SavedVariables file).

    python3 tools/analyze_log.py path/to/SavedVariables/OneKeyDruid.lua [--since EPOCH] [--last N]
    python3 tools/analyze_log.py FILE [FILE ...] --field 0.35.2   # is there enough play behind a version?
    python3 tools/analyze_log.py FILE --finisher                  # Rip against the Bite (the cat's two plans)

Log line format, "t|code|fields...", t = seconds since the session started:
  S   session start: epoch, level, xp, xpMax, rested, zone, ..., addon version (last, from 0.35.2)
  C+  fight start: target ("player" for another player), level, classification, form, finisher plan (A Rip, B the Bite; a small letter = forced, not its turn; cat, from 0.37.0; e = a bear without Rejuvenation before the form, mob 2+ levels under, n = the spells-only macro for a weak mob, from 0.46.6; x = the bleed loop against an elite or boss, from 0.48.0; o = the chain from Prowl (Pounce), q = the same for a weak mob, w = a weak mob's chain; p = the PvP chain, s = the
      PvP chain against a class that stealths (druid) or the stealth chain (other classes):
      every class from 0.47.0, the form field empty but for the druid)
  C-  fight end: seconds, xp, hits taken, most attackers at once
  M   damage meter after a fight: done, taken, healed, max health
  X   xp gained: amount, kind (kill/quest/...), mob, mob level
  F   the fight key's macro at a fight start, when it changed (not the druid, from 0.63.1)
  A   own cast: spell        P   key press: action, count
  B   time buckets: fight, rest, move, idle, ...   (cumulative seconds)
  T   target: name, level   Q quest hint shown   Z zone   L level up
  D+/D- death / alive      V+/V- vendor or trainer window
  W   a warning shown on screen, or "afk alarm" (from 0.39.0)
  K   a player of hidden class (from 0.56.0): "pvp", is-a-player, class (secret/none), power token
  Y   damage by spell after a fight, from the game's meter: name=amount ... (from 0.39.0)
  A   a finisher (Rip, Ferocious Bite) carries the combo points it was spent on (from 0.39.0)

The summary's `opening` line: cat fights, those with a Faerie Fire, the median
seconds from the fight line to the first melee cast, and the attack casts with
no logged key press within 3 s (a press batch is logged just after its casts).
"""
import argparse, collections, re, statistics, sys


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")


def sessions(path):
    txt = open(path, encoding="utf-8").read()
    i = txt.find('["lines"]')
    if i < 0:
        return
    # only the log table: other tables of the file (probes, the HUD's place)
    # hold strings too
    end = re.search(r"\n\s*\},", txt[i:])
    block = txt[i:i + end.start()] if end else txt[i:]
    lines = [l.split("|") for l in re.findall(r'^\s*"([^"\n]*)",$', block, re.M)]
    lines = [l for l in lines if len(l) >= 2]
    starts = [k for k, l in enumerate(lines) if l[1] == "S"] + [len(lines)]
    for a, b in zip(starts, starts[1:]):
        yield lines[a:b]


def stamp(s):
    """(class, addon version) of a session line; the version is written from
    0.35.2 on, as the last field."""
    ver = s[-1] if VERSION_RE.match(s[-1]) else "?"
    cls = next((f for f in s[8:] if f.isalpha() and f.isupper()), "DRUID")
    return cls, ver


def dead_fights(e):
    """Fights in which the fight key was pressed five times or more and no
    spell of the player went off: the sign of a macro that does nothing.
    A bear from the start of a short fight is counted apart (the second
    number): Maul waits for rage, and a mob two levels under dies to the
    white hits first (8.12.2026: 11 such fights of 118, none a macro fault).
    The opening cast is often logged just before the fight line (the press
    starts the fight): one within 1.5 s counts for a fight of 10 s or less,
    Judgement's cooldown (2.1.2027: a paladin's 10 "dead" fights were these)."""
    dead, starved, presses, casts, inside, bear = 0, 0, 0, 0, False, False
    last_cast, opened = -99.0, False
    for x in e:
        if x[1] == "A":
            last_cast = num(x[0])
        if x[1] == "C+":
            inside, presses, casts = True, 0, 0
            opened = num(x[0]) - last_cast <= 1.5
            bear = len(x) > 5 and x[5] == "bear"
        elif x[1] == "C-":
            if inside and presses >= 5 and casts == 0:
                if opened and num(x[2]) <= 10:
                    pass
                elif bear and num(x[2]) < 20:
                    starved += 1
                else:
                    dead += 1
            inside = False
        elif inside and x[1] == "P" and len(x) > 3 and x[2] == "fight":
            presses += int(num(x[3]))
        elif inside and x[1] == "A":
            casts += 1
    return dead, starved


def version_of(e):
    """The addon version on a session's start line, as a tuple (0.0.0 if none)."""
    for x in e:
        if x[1] == "S":
            v = x[-1] if len(x) > 9 else ""
            return tuple(int(n) for n in v.split(".")) if VERSION_RE.match(v) else (0, 0, 0)
    return (0, 0, 0)


def finisher_test(all_e, since=(0, 0, 0)):
    """Plan A against plan B: the fights of ordinary mobs with one attacker,
    a cat from the start, with the plan noted on the fight line (from
    0.37.0). Until 0.40.0 B was the Bite instead of Rip; from 0.41.0 it is
    the sequence with more combo points (since=(0, 41, 0) for that one).
    Damage per second from the game's meter, seconds per fight, side by
    side per mob level, and the combo points each plan's finishers got."""
    rows = []
    cps = {"A": [], "B": []}
    for e in all_e:
        if version_of(e) < since:
            continue
        cur, fight_cps = None, []
        for x in e:
            if x[1] == "A" and cur and len(x) > 3 and x[3].isdigit():
                fight_cps.append(int(x[3]))
            if x[1] == "C+":
                fight_cps = []
                cur = x if (len(x) > 6 and x[6] in ("A", "B") and x[4] == "normal" and x[5] == "cat") else None
                end = None
            elif x[1] == "C-" and cur:
                end = x
            elif x[1] == "M" and cur and end:
                secs = num(end[2])
                if secs >= 4 and num(end[5]) <= 1 and num(x[2]) > 0:
                    rows.append((cur[6], cur[3], num(x[2]) / secs, secs))
                    # the points of the finishers of the fights compared, only
                    cps[cur[6]].extend(fight_cps)
                cur = None
    out = {}
    for plan in ("A", "B"):
        r = [w for w in rows if w[0] == plan]
        out[plan] = {"fights": len(r),
                     "dps": round(statistics.median(w[2] for w in r), 1) if r else None,
                     "seconds": round(statistics.median(w[3] for w in r), 1) if r else None}
    # per mob level: only levels both plans met at least three times
    wins = {"A": 0, "B": 0}
    for lvl in sorted({w[1] for w in rows}):
        a = [w[2] for w in rows if w[1] == lvl and w[0] == "A"]
        b = [w[2] for w in rows if w[1] == lvl and w[0] == "B"]
        if len(a) >= 3 and len(b) >= 3:
            ma, mb = statistics.median(a), statistics.median(b)
            if ma != mb:
                wins["A" if ma > mb else "B"] += 1
    out["levels_won"] = wins
    for plan in ("A", "B"):
        c = cps[plan]
        out[plan]["finisher_cp"] = round(sum(c) / len(c), 1) if c else None
    n = min(out["A"]["fights"], out["B"]["fights"])
    if n < 20:
        out["verdict"] = "not enough fights yet (%d of 20 on the smaller side)" % n
    else:
        a, b = out["A"]["dps"], out["B"]["dps"]
        lead = "A" if a >= b else "B"
        pct = abs(a - b) / max(min(a, b), 1) * 100
        agrees = wins[lead] > wins["B" if lead == "A" else "A"]
        out["verdict"] = ("%s (%s) is ahead by %.0f %%" % (lead, "Rip" if lead == "A" else "the Bite", pct)
                          if pct >= 5 and agrees else "no clear difference (%.0f %%)" % pct)
    return out


def spell_damage(e):
    """Damage by spell over the session, from the meter's lines after each
    fight (Y), with each spell's share of the whole."""
    tot = collections.Counter()
    for x in e:
        if x[1] == "Y":
            for f in x[2:]:
                name, _, amount = f.rpartition("=")
                if name:
                    tot[name] += num(amount)
    whole = sum(tot.values())
    if not whole:
        return None
    return {k: "%d (%.0f %%)" % (v, 100 * v / whole) for k, v in tot.most_common(8)}


def finisher_cp(e):
    """How many combo points each finisher was spent on: {spell: {cp: casts}}."""
    out = collections.defaultdict(collections.Counter)
    for x in e:
        if x[1] == "A" and len(x) > 3 and x[3].isdigit():
            out[x[2]][int(x[3])] += 1
    return {k: dict(sorted(v.items())) for k, v in out.items()} or None


def opening(e):
    """The cat's pulls, from fights with the form "cat" (C+ line): how many
    carried a Faerie Fire (cast up to 2 s before the fight line, or in it),
    the seconds from the fight line to the first damaging cast, and the
    attack casts with no key press logged within 3 s of them either way (the
    game logs a press batch after its casts: a cast the player made with his
    own buttons, or a log that lost a press).
    None when the session has no cat fight."""
    spells = ("Faerie Fire", "Rake", "Claw", "Rip", "Shred", "Ravage", "Ferocious Bite", "Maul")
    melee = spells[1:]
    fights = ff = unkeyed = casts = 0
    firsts = []
    presses = [num(x[0]) for x in e if x[1] == "P"]
    last_ff, t0, first, got_ff = -99.0, None, None, False
    for x in e:
        t = num(x[0])
        if x[1] == "A" and x[2] in spells:
            if x[2] == "Faerie Fire":
                last_ff = t
                if t0 is not None and not got_ff:
                    ff, got_ff = ff + 1, True
            if t0 is not None:
                casts += 1
                if not any(abs(t - q) <= 3.0 for q in presses):
                    unkeyed += 1
                if first is None and x[2] in melee:
                    first = t - t0
        if x[1] == "C+":
            t0, first = (t, None) if len(x) > 5 and x[5] == "cat" else (None, None)
            if t0 is not None:
                fights += 1
                got_ff = t - last_ff <= 2.0
                ff += got_ff
        elif x[1] == "C-":
            if t0 is not None and first is not None:
                firsts.append(first)
            t0 = None
    if not fights:
        return None
    return {"cat_fights": fights, "faerie_fire_fights": ff,
            "first_melee_cast_s": round(statistics.median(firsts), 1) if firsts else None,
            "unkeyed_casts": "%d of %d" % (unkeyed, casts)}


# The spells that stop a player (stuns, the slow, the roots, the interrupt):
# how often each landed in a PvP fight is how well a chain locks.
PVP_CONTROL = ("Cheap Shot", "Kidney Shot", "Gouge", "Kick", "Blind", "Pounce", "Bash", "Feral Charge",
               "Entangling Roots", "Hibernate", "Frost Nova", "Polymorph", "Counterspell", "Cone of Cold",
               "Hammer of Justice", "Hamstring", "Intimidating Shout", "Pummel", "Shield Bash",
               "Concussive Shot", "Wing Clip", "Scatter Shot", "Psychic Scream", "Mind Flay", "Fear",
               "Death Coil", "Earth Shock", "Frost Shock", "Earthbind Totem", "Silence")


def pvp(e):
    """The fights against another player (from 0.47.0 every class notes the
    chain on its fight line: p = the PvP chain, s = from stealth; the druid
    from 0.46.0). The target is logged as "player". Fights, wins (a kill or
    the fight over with no death), deaths, the median seconds, and how many
    times each stun, slow or interrupt went off in them. From 0.51.0 the
    line ends with the other player's class: fights per class. None without one.

    From 0.55.0 (REQ-117): `cc_taken`, the control the player suffered in
    them ("LC|kind|seconds": count and seconds per kind), and the time with no
    cast of its own: `longest_gap_s` and `idle_share` (the part of the fight
    time spent in gaps of over 3 s, which is a stun, a chase or a lost
    target; with `cc_taken` empty it is the last two)."""
    fights = wins = deaths = 0
    against = collections.Counter()
    secs, control, chains = [], collections.Counter(), collections.Counter()
    cc, cc_secs = collections.Counter(), collections.Counter()
    gaps, total, idle, longest = [], 0.0, 0.0, 0.0
    inside, died, start, last = False, False, 0.0, 0.0

    def close(at):
        nonlocal total, idle, longest, last
        g = at - last
        if g > longest:
            longest = g
        if g > 3:
            idle += g
        total += at - start

    for x in e:
        if x[1] == "C+":
            inside = len(x) > 2 and x[2] == "player"
            died, start = False, num(x[0])
            last = start
            if inside:
                fights += 1
                chains[x[6] if len(x) > 6 and x[6] else "-"] += 1
                if len(x) > 7 and x[7] not in ("", "?"):
                    against[x[7]] += 1
        elif not inside:
            continue
        elif x[1] == "A" and x[2] in PVP_CONTROL:
            control[x[2]] += 1
        if inside and x[1] == "A":
            g = num(x[0]) - last
            if g > longest:
                longest = g
            if g > 3:
                idle += g
            last = num(x[0])
        elif inside and x[1] == "LC" and len(x) > 2:
            cc[x[2]] += 1
            cc_secs[x[2]] += num(x[3]) if len(x) > 3 else 0.0
        elif inside and x[1] == "D+":
            died = True
            deaths += 1
        elif inside and x[1] == "C-":
            close(num(x[0]))
            secs.append(num(x[2]))
            wins += not died
            inside = False
    if not fights:
        return None
    out = {"fights": fights, "won_or_left": wins, "deaths": deaths, "chains": dict(chains),
           "median_s": round(statistics.median(secs), 1) if secs else None,
           "control": dict(control.most_common(8)), "against": dict(against)}
    if cc or longest:
        out["cc_taken"] = {k: (cc[k], round(cc_secs[k], 1)) for k in cc}
        out["longest_gap_s"] = round(longest, 1)
        out["idle_share"] = round(idle / total, 2) if total else 0.0
    return out


# Spells a chain casts once per target and that never repeat by design (a
# DoT, a debuff, the
# druid's Moonfire before the form). Three or more of one in a row in a fight
# is a /castsequence that does not move on: in the log of 10.12.2026 the
# druid cast Moonfire five to seven times after learning rank 3 and never
# took bear form (the client kept the old rank for the sequence's text).
ONCE = {"Moonfire", "Rejuvenation", "Faerie Fire", "Faerie Fire (Feral)", "Rake", "Rip", "Serpent Sting",
        "Corruption", "Curse of Agony", "Shadow Word: Pain", "Immolate"}


def stuck_fights(e):
    """{spell: fights} where a once-a-target spell went off three times or
    more in a row, with a press of F between each two (casts from other
    keys, or one cast logged twice, do not count)."""
    out, inside, last, run, hit, pressed = collections.Counter(), False, None, 0, set(), False
    for x in e:
        if x[1] == "C+":
            inside, last, run, hit, pressed = True, None, 0, set(), False
        elif inside and x[1] == "P" and len(x) > 2 and x[2] == "fight":
            pressed = True
        elif inside and x[1] == "A" and len(x) > 2:
            run = run + 1 if (x[2] == last and pressed) else 1
            last, pressed = x[2], False
            if run >= 3 and last in ONCE:
                hit.add(last)
        elif inside and x[1] == "C-":
            inside = False
            for sp in hit:
                out[sp] += 1
    return dict(out)


def summary(e):
    s = e[0]
    t = max(num(x[0]) for x in e) or 1
    xp = sum(num(x[2]) for x in e if x[1] == "X")
    kill = sum(num(x[2]) for x in e if x[1] == "X" and len(x) > 3 and x[3] == "kill")
    fights = [x for x in e if x[1] == "C-"]
    deaths = [x for x in e if x[1] == "D+"]
    buckets = [x for x in e if x[1] == "B"]
    cls, ver = stamp(s)
    out = {
        "class": cls, "version": ver, "dead_key_fights": dead_fights(e)[0], "bear_no_rage_fights": dead_fights(e)[1],
        "stuck_sequence_fights": stuck_fights(e),
        "seconds": t,
        "start": int(num(s[2])), "level": s[3], "minutes": round(t / 60, 1),
        "xp_per_hour": round(xp / t * 3600), "kill_xp_per_hour": round(kill / t * 3600),
        "fights": len(fights), "deaths": len(deaths),
        "time_fight_rest_move_idle": buckets[-1][2:6] if buckets else None,
        "attackers": dict(collections.Counter(int(num(x[5])) for x in fights if len(x) > 5)),
        "avg_fight_s": round(statistics.mean(num(x[2]) for x in fights), 1) if fights else None,
        "level_ups": [x[2] for x in e if x[1] == "L"],
        "zones": [x[2] for x in e if x[1] == "Z"],
        "presses": dict(collections.Counter(x[2] for x in e if x[1] == "P").most_common(12)),
        "casts": dict(collections.Counter(x[2] for x in e if x[1] == "A").most_common(16)),
        "target_levels": dict(collections.Counter(x[3] for x in e if x[1] == "T" and len(x) > 3).most_common(6)),
        "quest_hints": collections.Counter("|".join(x[2:])[:70] for x in e if x[1] == "Q").most_common(5),
        "warnings": collections.Counter("|".join(x[2:])[:60] for x in e if x[1] == "W").most_common(8),
        "spell_damage": spell_damage(e),
        "finisher_cp": finisher_cp(e),
        "opening": opening(e),
        "pvp": pvp(e),
        # the spells the client lit up (0.49.0, "O|name"): which procs it shows
        "glows": dict(collections.Counter(x[2] for x in e if x[1] == "O" and len(x) > 2)) or None,
        "death_context": [],
    }
    for k, x in enumerate(e):
        if x[1] == "D+":
            ctx = [ "|".join(y)[:90] for y in e[max(0, k - 25):k + 1] if y[1] not in ("B",) ]
            out["death_context"].append(ctx)
    return out


# What a version must have behind it in real play before it is published as
# a release instead of a beta (docs/RELEASE.md, "From beta to release").
FIELD = {"minutes": 90, "fights": 60, "class_fights": 20, "dead_share": 0.02, "deaths_per_hour": 1.0}


def field(all_s, version):
    """Totals of the sessions stamped with this version, and what is missing."""
    mine, seen = [], set()
    for s in all_s:  # a file and its .bak hold the same sessions: once each
        key = (s["class"], s["start"], s["level"])
        if s["version"] == version and key not in seen:
            seen.add(key)
            mine.append(s)
    minutes = sum(s["seconds"] for s in mine) / 60
    fights = sum(s["fights"] for s in mine)
    deaths = sum(s["deaths"] for s in mine)
    dead = sum(s["dead_key_fights"] for s in mine)
    stuck = sum(sum(s.get("stuck_sequence_fights", {}).values()) for s in mine)
    per_class = collections.Counter()
    for s in mine:
        per_class[s["class"]] += s["fights"]
    enough = [c for c, n in per_class.items() if n >= FIELD["class_fights"]]
    missing = []
    if minutes < FIELD["minutes"]:
        missing.append("%.0f of %d minutes" % (minutes, FIELD["minutes"]))
    if fights < FIELD["fights"]:
        missing.append("%d of %d fights" % (fights, FIELD["fights"]))
    if "DRUID" not in enough:
        missing.append("druid: %d of %d fights" % (per_class["DRUID"], FIELD["class_fights"]))
    if not [c for c in enough if c != "DRUID"]:
        missing.append("another class: %d fights each needed" % FIELD["class_fights"])
    if fights and dead / fights > FIELD["dead_share"]:
        missing.append("%d fights with the key pressed and no cast" % dead)
    if fights and stuck / fights > FIELD["dead_share"]:
        missing.append("%d fights with a sequence stuck on one spell" % stuck)
    if minutes and deaths / (minutes / 60) > FIELD["deaths_per_hour"]:
        missing.append("%d deaths in %.0f minutes" % (deaths, minutes))
    return {"version": version, "sessions": len(mine), "minutes": round(minutes),
            "fights": fights, "deaths": deaths, "dead_key_fights": dead, "stuck_sequence_fights": stuck,
            "fights_by_class": dict(per_class), "missing": missing}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="+")
    ap.add_argument("--since", type=int, default=0, help="only sessions that started at or after this epoch")
    ap.add_argument("--last", type=int, default=3, help="the last N sessions (default 3)")
    ap.add_argument("--field", metavar="VERSION",
                    help="totals of the sessions that ran this addon version, over all the files given")
    ap.add_argument("--finisher", action="store_true",
                    help="plan A against plan B (from 0.41.0: more combo points), from the fights that note their plan")
    ap.add_argument("--old-finisher", action="store_true", help="with --finisher: every version (until 0.40.0 B was the Bite)")
    a = ap.parse_args()
    if a.finisher:
        r = finisher_test([e for p in a.path for e in sessions(p)], since=(0, 0, 0) if a.old_finisher else (0, 41, 0))
        for k, v in r.items():
            print("  %-12s %s" % (k, v))
        return
    if a.field:
        r = field([summary(e) for p in a.path for e in sessions(p)], a.field)
        for k, v in r.items():
            print("  %-18s %s" % (k, v))
        print("ENOUGH FOR A RELEASE" if not r["missing"] else "STAYS A BETA")
        sys.exit(0 if not r["missing"] else 1)
    shown = 0
    for path in a.path:
        all_s = [summary(e) for e in sessions(path)]
        chosen = [s for s in all_s if s["start"] >= a.since][-a.last:]
        if len(a.path) > 1 and chosen:
            print("##### %s" % path)
        shown += len(chosen)
        show(chosen)
    if not shown:
        sys.exit("no session log in these files")


def show(chosen):
    for s in chosen:
        print("== session from %d, %s %s, level %s, %.1f min" % (s["start"], s["class"].lower(), s["version"], s["level"], s["minutes"]))
        for k, v in s.items():
            if k in ("start", "level", "minutes", "death_context", "class", "version", "seconds"):
                continue
            print("  %-26s %s" % (k, v))
        for ctx in s["death_context"]:
            print("  death, the 25 lines before it:")
            for l in ctx:
                print("    " + l)


if __name__ == "__main__":
    main()

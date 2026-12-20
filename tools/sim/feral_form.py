#!/usr/bin/env python3
"""Cat or bear against a melee player (a warrior), levels 30-35, for OneKey.

The question (owner, 20.12.2026, after a level 32 warrior killed the level 33
cat in 11.3 s): against a physical melee player is the cat chain still the
right plan, or is it better to open in the cat and shift into the bear, or to
be the bear from the start? The guides for WoW: Forever say bear against
melee, cat against casters; this puts numbers on it.

    python3 tools/sim/feral_form.py [--runs 2000] [--hp 1500,1800] [--wdps 110,133,160]

Plans (all start with the enemy not yet fighting back for --free seconds, the
stealth opener):
  cat       the PvP chain of Logic.lua (Rake, Claw x3, Rip, Rake, Claw x3, Bite)
  bear      Bear Form at once: Faerie Fire, then Maul and auto attacks
  openN     the cat chain for N seconds (the bleeds go on), then the bear
  openN+bash  the same, and Bash (4 s stun, once) when the bear has 10 rage

Numbers: the cat's own numbers are feral_pvp.py's. The enemy's damage is the
one number from a log: 1466 taken in 11.3 s on 1309 health, 7 hits, from a
level 32 warrior against a level 33 cat on 20.12.2026 [L] (about 130 a
second). Everything about the bear, the warrior's health and armour, rage and
Bash is a guess [U]: run it over a range (--bear-dps, --hp, --wdps, --armor-bear)
and read the ranking, not the absolute times. A win is the enemy dead before
we are; there are no heals, trinkets or stuns from the enemy in the model
(a stun on a cat is worse than on a bear, see the 20.12. analysis).
"""
import argparse, math, os, random, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feral  # noqa: E402
import feral_pvp as fp  # noqa: E402

CHAIN = [fp.R] + [fp.C] * 3 + [fp.I] + [fp.R] + [fp.C] * 3 + [fp.B]

DEF = dict(
    my_hp=1309.0,          # max health of the cat in the log [L]
    stam_bear=1.20,        # Forever: Stamina +20 % in the bear form [F, rankedboost]
    wdps=133.0,            # the warrior's damage a second on the cat [L]
    wvar=0.20,             # run to run spread of it [U]
    armor_cat=600.0, armor_bear=1500.0,   # armour in each form [U] (Thick Hide, 3 a level, x2.2 bear)
    level=33,
    free=2.0,              # seconds before the enemy answers the opener [U]
    bear_dps=32.0,         # auto attacks of the bear a second after armour [U]
    maul=120.0,            # Maul's extra damage, 10 rage [U]
    rage_c=120.6,          # rage conversion constant at level 33 (Classic formula)
    bash_s=4.0,            # Forever Bash, rank 1 [U]
    shift_s=1.0,           # the global cooldown of the shift
    enrage=0.0,            # rage from Enrage at the shift (0: not used)
    dodge=0.065,           # the warrior's dodge of our bear hits [U]
)


def mit(a, level):
    return a / (a + 85.0 * level + 400.0)


def one_run(plan, W, p, q, rng):
    """Returns (we_won, seconds, damage done). Time steps of 0.1 s after the cat part."""
    def live(f, now, dots=None):
        d = f.dots if dots is None else dots
        return f.dmg + f.dot_dmg + sum(x[1] * min(x[2], int((now - x[0]) / x[3] + 1e-9)) for x in d.values())
    dt = 0.1
    spread = math.exp(rng.gauss(0, q["wvar"]))
    # the enemy's damage a second against each form
    mc, mb = mit(q["armor_cat"], q["level"]), mit(q["armor_bear"], q["level"])
    w_cat = q["wdps"] * spread
    w_bear = w_cat * (1 - mb) / (1 - mc)
    hp_cat, hp_bear = q["my_hp"], q["my_hp"] * q["stam_bear"]
    # health is kept as a share, so a shift keeps what was lost
    lost = 0.0          # share of health lost, 0..1
    t = 0.0
    kind, _, arg = plan.partition(":")

    if kind == "cat" or kind == "open":
        f = fp.Duel(p, rng, False, hp=W)
        pol = feral.Sequence(CHAIN)
        stop = 1e9 if kind == "cat" else float(arg.split("+")[0])
        bash = kind == "open" and arg.endswith("+bash")
        while t < stop:
            f.advance(t)
            if not f.alive():
                return True, t, live(f, t)
            # the enemy's blows on the cat (after the free seconds)
            if t >= q["free"]:
                lost += w_cat * feral.PARAMS["press_s"] / hp_cat
                if lost >= 1.0:
                    return False, t, live(f, t)
            pol.press(f)
            t += p["press_s"]
        if kind == "cat":
            return False, t, live(f, t)
        # the shift: one global cooldown of nothing, then the bear
        done_dmg = f.dmg + f.dot_dmg
        dots = dict(f.dots)
        t_shift = t
        # time spent shifting: the enemy hits, the bleeds tick
        t_end_shift = t + q["shift_s"]
        rage = q["enrage"]
        bear_swing = 0.0
        stunned_until = -1.0
        bashed = False
        while t < 600:
            # damage so far: cat part, bleeds that have ticked, the bear's blows
            def bleeds(now):
                s = f.dot_dmg
                for st, per, n, iv in dots.values():
                    s += per * min(n, int((now - st) / iv + 1e-9))
                return s
            live_now = f.dmg + bleeds(t)
            if live_now >= W:
                return True, t, live_now
            # the enemy
            if t >= q["free"] and t >= stunned_until:
                taken = (w_cat if t < t_end_shift else w_bear) * dt
                hp_now = hp_cat if t < t_end_shift else hp_bear
                lost += taken / hp_now
                if t >= t_end_shift:
                    rage = min(100.0, rage + 2.5 * taken / q["rage_c"] + 0.0)
                if lost >= 1.0:
                    return False, t, live_now
            if t >= t_end_shift:
                # Bash when the bear has the rage, once
                if bash and not bashed and rage >= 10 and t >= q["free"]:
                    rage -= 10
                    bashed = True
                    stunned_until = t + q["bash_s"]
                # the bear's auto attacks, and Maul on the swings with rage
                bear_swing += dt
                if bear_swing >= 2.5:
                    bear_swing -= 2.5
                    if rng.random() > q["dodge"]:
                        hit = q["bear_dps"] * 2.5
                        if rage >= 10:
                            rage -= 10
                            hit += q["maul"]
                        f.dmg += hit
            t += dt
        return False, t, live_now

    # bear from the start: Faerie Fire, Maul, auto attacks; no bleeds
    dmg, rage, swing = 0.0, q["enrage"], 0.0
    t = q["shift_s"]
    while t < 600:
        if t >= q["free"]:
            taken = w_bear * dt
            lost += taken / hp_bear
            rage = min(100.0, rage + 2.5 * taken / q["rage_c"])
            if lost >= 1.0:
                return False, t, dmg
        swing += dt
        if swing >= 2.5:
            swing -= 2.5
            if rng.random() > q["dodge"]:
                hit = q["bear_dps"] * 2.5
                if rage >= 10:
                    rage -= 10
                    hit += q["maul"]
                dmg += hit
        if dmg >= W:
            return True, t, dmg
        t += dt
    return False, t, dmg


def run(plan, W, p, q, runs, seed):
    wins, times, dm = 0, [], []
    for k in range(runs):
        rng = random.Random(seed * 100003 + k)
        won, tm, d = one_run(plan, W, p, q, rng)
        wins += won
        times.append(tm)
        dm.append(min(1.0, d / W))
    return 100.0 * wins / runs, statistics.mean(times), 100.0 * statistics.mean(dm)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--hp", default="900,1200,1500", help="the enemy's health")
    ap.add_argument("--wdps", default="110,133,160", help="the enemy's damage a second on a cat")
    ap.add_argument("--armor", type=float, default=0.38, help="the enemy's armour share against our blows (plate 0.38)")
    ap.add_argument("--free", type=float, default=DEF["free"])
    for k in ("bear_dps", "maul", "armor_bear", "armor_cat", "stam_bear", "enrage", "bash_s"):
        ap.add_argument("--" + k.replace("_", "-"), type=float, default=DEF[k])
    ap.add_argument("--plans", default="cat,open:2,open:4,open:6,open:8,open:4+bash,bear")
    a = ap.parse_args(argv)
    q = dict(DEF)
    for k in ("bear_dps", "maul", "armor_bear", "armor_cat", "stam_bear", "enrage", "bash_s", "free"):
        q[k] = getattr(a, k)
    p = dict(fp.P, armor=a.armor, immune=0)
    plans = a.plans.split(",")
    for W in (int(x) for x in a.hp.split(",")):
        for wd in (float(x) for x in a.wdps.split(",")):
            q["wdps"] = wd
            print(f"\n== warrior {W} health, hits for {wd:g}/s on the cat, we have {q['my_hp']:g} (bear x{q['stam_bear']:g})")
            for pl in plans:
                win, tm, dm = run(pl, W, p, q, a.runs, a.seed)
                print(f"  {win:5.1f} % won  {tm:5.1f}s  {dm:5.1f} % of his health done   {pl}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Low-level cat (levels 20-23: Claw and Rip, no Rake, no Bite) for OneKey.

The 0.49.1 log (Morgan, level 22, 90 fights) showed Rip going out on 2-3
combo points and doing 2-4 % of the damage. This asks whether F's sequence
should keep Rip against ordinary mobs before Rake (level 24 in Forever) and
how many Claws should come before it.

    python3 tools/sim/feral_low.py [--runs 2000] [--hp 550,750,1000]

Uses Fight and Sequence from feral.py with level 22 numbers: Classic 1.12
rank 1 values [C], Forever changes where a guide gave one [F], guesses [U].
The ranking matters, not the absolute numbers.
"""
import argparse, os, random, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feral  # noqa: E402

LOW = dict(feral.PARAMS)
LOW.update({
    "ap": 170,              # cat at 22: 2 x Str + level bonus [U]
    "crit": 0.09,           # [U]
    "crit_mult": 2.0,       # no Predatory Strikes yet [C]
    "hit_miss": 0.05, "dodge": 0.05, "parry_front": 0.05, "white_miss": 0.05,  # same-level mob [C]
    "glance": 0.0,          # no glancing blows on a same-level mob [C]
    "claw_cost": 40,        # Ferocity taken early by the Forever guides [F]
    "rip_cost": 30,
    "claw_pct": 1.0, "claw_flat": 27,      # Claw rank 1 [C]
    "savage_fury": 1.0, "rend_tear": 0.0, "blood_frenzy": 0.0,  # talents not yet [U]
    "rip_per_cp": 24, "rip_ap_per_cp": 0.048,  # Rip rank 1: 42/66/90/114/138 [C]
    "ooc_chance": 0.06,
    "ff_bonus": 0.03,       # low rank Faerie Fire (Feral) [U]
    "weapon_base": 14,      # cat paw damage at 22 [U]
})


class LowFight(feral.Fight):
    def weapon(self):
        return self.p["weapon_base"] + self.p["ap"] / 14.0


SEQS = {
    "F now: FF, Claw x3, Rip, Claw x3, Rip": ["Faerie Fire", "Claw", "Claw", "Claw", "Rip", "Claw", "Claw", "Claw", "Rip"],
    "FF, Claw x4, Rip": ["Faerie Fire", "Claw", "Claw", "Claw", "Claw", "Rip"],
    "FF, Claw x5, Rip": ["Faerie Fire", "Claw", "Claw", "Claw", "Claw", "Claw", "Rip"],
    "FF, Claw x2, Rip, Claw x5": ["Faerie Fire", "Claw", "Claw", "Rip", "Claw", "Claw", "Claw", "Claw", "Claw"],
    "FF, Claw x3, Rip, Claw x5": ["Faerie Fire", "Claw", "Claw", "Claw", "Rip", "Claw", "Claw", "Claw", "Claw", "Claw"],
    "FF, Claw x4, Rip, Claw x4, Rip": ["Faerie Fire"] + ["Claw"] * 4 + ["Rip"] + ["Claw"] * 4 + ["Rip"],
    "FF, Claw x5, Rip, Claw x5, Rip": ["Faerie Fire"] + ["Claw"] * 5 + ["Rip"] + ["Claw"] * 5 + ["Rip"],
    "FF, Claw x4, Rip, Claw x5": ["Faerie Fire"] + ["Claw"] * 4 + ["Rip"] + ["Claw"] * 5,
    "Claw only": ["Claw"],
}


def ttk(steps, p, hp, runs, seed):
    times, rips = [], []
    for k in range(runs):
        rng = random.Random(seed * 100003 + k)
        f = LowFight(p, rng, False, hp=hp)
        pol = feral.Sequence(steps)
        t = 0.0
        while t < 120:
            f.advance(t)
            if not f.alive(): break
            pol.press(f)
            t += p["press_s"]
        times.append(f.t)
        rips.append(f.casts.get("Rip", 0))
    return statistics.mean(times), statistics.stdev(times) / len(times) ** 0.5, statistics.mean(rips)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--hp", default="550,750,1000,1400")
    ap.add_argument("--set", action="append", default=[])
    a = ap.parse_args(argv)
    p = dict(LOW)
    for kv in a.set:
        k, v = kv.split("=", 1)
        p[k] = float(v)
    for hp in (int(x) for x in a.hp.split(",")):
        print(f"\n== level 22 mob, {hp} HP, from the front (time to kill, lower is better)")
        rows = [(name,) + ttk(st, p, hp, a.runs, a.seed) for name, st in SEQS.items()]
        rows.sort(key=lambda r: r[1])
        best = rows[0][1]
        for name, tm, se, rips in rows:
            print(f"  {tm:6.2f}s ±{se:4.2f}  {100 * best / tm:5.1f}%  Rips {rips:3.1f}  {name}")


if __name__ == "__main__":
    main()

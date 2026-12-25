#!/usr/bin/env python3
"""The cat's chain against another player, levels 24-35 (no Pounce), for OneKey.

Asks two things of Logic.lua's PvP sequence (Rake, three Claws, Rip, four
Claws, Ferocious Bite): is Rip still the right first finisher in a duel, and
how many Claws should come before it. A player breaks contact, so each run
can have gaps in which the cat cannot hit (the duel in the log of 13.12.2026
had one after 4 s); bleeds run on through them.

    python3 tools/sim/feral_pvp.py [--runs 2000] [--hp 800,1100,1500] [--gap 0,4]

Numbers: level 26-27 averages from the owner's own log of 17.12.2026 [L]
(Claw 70 a cast, Rake 146 with its bleed, Bite 141 on about three points),
guesses [U]. The ranking matters, not the absolute numbers.

The numbers were taken from same-level mobs, so from hits through about 25 %
armour; --armor gives the target's own share (cloth about 0.12, leather 0.20,
mail 0.30, plate and bears 0.38 at this level [U]). Bleeds ignore armour.
--immune plays a target that cannot bleed (skeletons, elementals: Rip did
nothing in 33 casts in the owner's logs of 0.50.0).
"""
import argparse, os, random, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feral  # noqa: E402

P = dict(feral.PARAMS)
P.update({
    "ap": 230, "crit": 0.10, "crit_mult": 2.0,               # [U]
    "hit_miss": 0.05, "dodge": 0.07, "parry_front": 0.05, "white_miss": 0.05, "glance": 0.0,  # a player [U]
    "claw_pct": 1.0, "claw_flat": 34, "weapon_base": 17,     # about 70 a Claw [L]
    "savage_fury": 1.0, "rend_tear": 0.0, "blood_frenzy": 0.0,  # talents not yet [U]
    "rake_init": 35, "rake_dot": 120,                        # about 146 a cast [L]
    "rip_per_cp": 30, "rip_ap_per_cp": 0.048,                # 24 a point at rank 1 [C], +25 % [F]
    "fb_per_cp": 36, "fb_ap_per_cp": 0.03, "fb_per_energy": 1.0,  # about 141 on 3.3 points [L]
    "ff_bonus": 0.03,                                        # [U]
    "armor": 0.25, "immune": 0,
})


class Duel(feral.Fight):
    def weapon(self):
        return self.p["weapon_base"] + self.p["ap"] / 14.0

    def phys_mult(self):
        return super().phys_mult() * (1 - self.p["armor"]) / 0.75

    def _settle(self, name, now):
        if self.p["immune"]:
            self.dots.pop(name, None)
        else:
            super()._settle(name, now)

    def alive(self):
        return self.dmg < self.hp if self.p["immune"] else super().alive()


R, C, I, B, FF, PO = "Rake", "Claw", "Rip", "Ferocious Bite", "Faerie Fire", "Pounce"
SEQS = {
    "PvP F now: Rake, Claw x3, Rip, Claw x4, Bite": [R] + [C] * 3 + [I] + [C] * 4 + [B],
    "Rake, Claw x2, Rip, Claw x4, Bite": [R] + [C] * 2 + [I] + [C] * 4 + [B],
    "Rake, Claw x4, Rip, Claw x4, Bite": [R] + [C] * 4 + [I] + [C] * 4 + [B],
    "Rake, Claw x3, Bite, Rake, Claw x3, Bite": [R] + [C] * 3 + [B] + [R] + [C] * 3 + [B],
    "Rake, Claw x4, Bite": [R] + [C] * 4 + [B],
    "Rake, Claw x3, Rip, Rake, Claw x3, Bite": [R] + [C] * 3 + [I] + [R] + [C] * 3 + [B],
    "Claw x4, Rip, Claw x4, Bite": [C] * 4 + [I] + [C] * 4 + [B],
    "FF, Claw x4, Bite": [FF] + [C] * 4 + [B],
    "FF, Claw x3, Bite": [FF] + [C] * 3 + [B],
    "F now against a mob: FF, Rake, Claw x3, Rip, Claw x3, Bite": [FF, R] + [C] * 3 + [I] + [C] * 3 + [B],
}

# From level 36 the fight can start with Pounce from Prowl (--pounce): the same
# chain after it, with fewer or more Claws before Rip.
POUNCE = {
    "Pounce + now: Rake, Claw x3, Rip, Rake, Claw x3, Bite": [PO, R] + [C] * 3 + [I, R] + [C] * 3 + [B],
    "Pounce, Rake, Claw x2, Rip, Rake, Claw x3, Bite": [PO, R] + [C] * 2 + [I, R] + [C] * 3 + [B],
    "Pounce, Rake, Claw, Rip, Rake, Claw x3, Bite": [PO, R, C, I, R] + [C] * 3 + [B],
    "Pounce, Rake, Claw x2, Bite, Rake, Claw x3, Bite": [PO, R] + [C] * 2 + [B, R] + [C] * 3 + [B],
    "Pounce + cloth now: Rake, Claw x3, Bite": [PO, R] + [C] * 3 + [B, R] + [C] * 3 + [B],
    "Rake, Claw x3, Rip, Rake, Claw x3, Bite (no Pounce)": [R] + [C] * 3 + [I, R] + [C] * 3 + [B],
}


def ttk(steps, p, hp, gap, runs, seed):
    """Mean seconds to kill; from 4 s on, `gap` seconds of every 12 out of reach."""
    out = []
    for k in range(runs):
        f = Duel(p, random.Random(seed * 100003 + k), False, hp=hp)
        pol, t = feral.Sequence(steps), 0.0
        while t < 120:
            away = gap > 0 and t >= 4 and (t - 4) % 12 < gap
            if away:
                f.next_swing = max(f.next_swing, t + p["press_s"])
            f.advance(t)
            if not f.alive():
                break
            if not away:
                pol.press(f)
            t += p["press_s"]
        out.append(f.t)
    return statistics.mean(out), statistics.stdev(out) / len(out) ** 0.5


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--hp", default="800,1100,1500")
    ap.add_argument("--gap", default="0,4")
    ap.add_argument("--armor", type=float, default=P["armor"])
    ap.add_argument("--immune", action="store_true")
    ap.add_argument("--pounce", action="store_true", help="compare the chains that start with Pounce")
    ap.add_argument("--set", action="append", default=[], metavar="NAME=VALUE")
    a = ap.parse_args(argv)
    p = dict(P, armor=a.armor, immune=int(a.immune))
    for kv in a.set:
        k, v = kv.split("=", 1)
        p[k] = float(v)
    for hp in (int(x) for x in a.hp.split(",")):
        for gap in (float(x) for x in a.gap.split(",")):
            rows = sorted((ttk(st, p, hp, gap, a.runs, a.seed) + (n,) for n, st in (POUNCE if a.pounce else SEQS).items()), key=lambda r: r[0])
            print(f"\n== a player with {hp} health, out of reach {gap:g} s of every 12")
            for tm, se, name in rows:
                print(f"  {tm:6.2f}s ±{se:4.2f}  {100 * rows[0][0] / tm:5.1f}%  {name}")


if __name__ == "__main__":
    main()

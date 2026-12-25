-- OneKeyDruid/Classes.lua: the other classes, for the general engine in
-- OneKey.lua. Each class: its spells (id, English name), the buffs the key
-- keeps up out of combat, and the lines of its macros. A line only goes in
-- when its spells are learned, so one list serves every level.
--
-- Line kinds in a list:
--   { "cast", "spell", "[conditions] " }          /cast
--   { "once", "spell", "[conditions] " }          once per target
--   { "seq",  { "spell", ... }, "[conditions] ", reset }
--   { "raw",  "text", needs = { "spell", ... } }  as it is
--   { "opener", "spell", "[conditions] ", count = n, slow = "spell", near = "spell" }
--       up to n times per target, as many as fit before the slow spell
--       lands (by the distance: "near" is a spell with a short range)
-- need / without = "spell": the line only when the spell is (not) learned;
-- below / from = level: only under, or from, that character level.
-- The key's own buttons: fight (F), heal (Shift+F), cc (Alt+F),
-- behind (Ctrl+F), sos (G), free (Shift+G), hide (Ctrl+G).

-- pvp: F's list when the target is another player (owner, 9.12.2026: the
-- chains at their best in PvP). Chosen before the fight, or at its start
-- when a player attacks first (OneKey.lua). pvpPull replaces pull for it;
-- pvpNeed: the spell the chain must hold to be used (its slow or stun).
-- Its once-a-target lines and chains reset with the fight too
-- (target/combat): the same player comes back (a vanish, a second duel).
-- Sources: Mobalytics' Forever rogue PvP guide, Warcraft Tavern's Forever
-- class changes, the classic-era duel play the Forever guides keep
-- (read 9.12.2026).
local _, ns = ...
local C = {}
ns.CLASSES = C

local H = "[harm,nodead] "
-- sos (the emergency key): the client stops a macro at the first spell or
-- item that fails, and one on cooldown fails, so each list has one spell
-- and the potion last. The potion does not use the global cooldown: it goes
-- in on the same press, and when it is on cooldown nothing after it is lost.

-- /stopcasting before an instant interrupt, stun, fear or escape (0.52.0):
-- the client refuses a spell while another is being cast, and with F held
-- down a caster is nearly always casting, so Counterspell on the key did
-- nothing until the Frostbolt was done. The Forever PvP guides' macros for
-- Counterspell and Blink start with it. Never before a spell with a cast time
-- (Polymorph, Fear): the next press would stop that one. A press while the
-- spell is on its cooldown stops the cast for nothing: a macro cannot know.
C.MAGE = {
	melee = false, wand = true, conjure = { water = "water", food = "food" },
	spells = {
		frostbolt = { 116, "Frostbolt" }, fireball = { 133, "Fireball" }, fireblast = { 2136, "Fire Blast" },
		nova = { 122, "Frost Nova" }, missiles = { 5143, "Arcane Missiles" }, cone = { 120, "Cone of Cold" },
		ae = { 1449, "Arcane Explosion" }, ai = { 1459, "Arcane Intellect" }, frostarmor = { 168, "Frost Armor" },
		icearmor = { 7302, "Ice Armor" }, magearmor = { 6117, "Mage Armor" }, poly = { 118, "Polymorph" },
		blink = { 1953, "Blink" }, manashield = { 1463, "Mana Shield" }, barrier = { 11426, "Ice Barrier" },
		cs = { 2139, "Counterspell" }, evo = { 12051, "Evocation" }, shoot = { 5019, "Shoot" },
		water = { 5504, "Conjure Water" }, food = { 587, "Conjure Food" }, gem = { 759, "Conjure Mana Agate" },
		dampen = { 604, "Dampen Magic" }, icelance = { 30455, "Ice Lance" },
		scorch = { 2948, "Scorch" }, pyroblast = { 11366, "Pyroblast" },
	},
	-- Frost, as the WoW Forever guides play it (Icy Veins, Wowhead, Method,
	-- Warcraft Tavern; read 22.11.2026). At level 60 the priority is: Ice
	-- Barrier up (its Frigid Power buff adds damage), Cone of Cold at five
	-- stacks of Winter's Chill, Ice Lance on a frozen target or with Fingers
	-- of Frost, Frostbolt for everything else.
	--
	-- Ice or Frost Armor before Mage Armor: alone in the world the armour
	-- and the chill on whatever hits you are worth more than the mana.
	buffs = { { "ai" }, { "icearmor", "frostarmor", "magearmor" } },
	-- F, out of combat with an enemy picked: Ice Barrier first when it is
	-- not up and not on cooldown (OneKey.lua, decide). The guides cast it
	-- just before the pull.
	shield = "barrier",
	-- The client stops a macro at the first spell that fails (on cooldown,
	-- out of range), so F holds only spells without a cooldown.
	-- The opener (from play, 23.11.): from far off there is time for two
	-- Fireballs before the mob arrives, from nearer for one; then the
	-- Frostbolt that slows it, and every press after that is Frostbolt.
	-- Fireball reaches 35 yd and hits harder than a low Frostbolt. How many
	-- fit is worked out before each pull from how far the target is and
	-- how long the two spells take to cast now (OneKey.lua, openerFor):
	-- the slow must land while the mob is still some yards away. With the
	-- 3 s Fireball of the higher levels that is one from range and none up
	-- close. /okd opener 0-3 fixes the number; /okd opener auto goes back
	-- to the distance. The macro is chosen out of combat and stays for the
	-- fight: a mob that joins later gets the same opener.
	-- Before Frostbolt is learned, Fireball is the filler.
	pull = {},
	fight = {
		{ "opener", "fireball", H, need = "frostbolt", count = 2, slow = "frostbolt", near = "fireblast" },
		{ "cast", "fireball", H, without = "frostbolt" },
		-- Fire (0.48.0): Pyroblast is a fire talent, so a mage who knows it
		-- plays fire, and Frostbolt gets none of those talents. The level 60
		-- simulator (tools/sim/mage.py) put Frostbolt alone at 54 % of the
		-- best fire priority and Scorch with four Fireballs at 93 %: the
		-- Scorch keeps Improved Scorch up and the loop needs no cooldown.
		-- Pyroblast itself (a 6 s cast without Heating Up, which the macro
		-- cannot see) stays off F. One Frostbolt a target first: the slow
		-- the opener's count is worked out for (a boss is not slowed; one
		-- cast a fight costs little).
		{ "once", "frostbolt", H, need = "pyroblast" },
		{ "seq", { "scorch", "fireball", "fireball", "fireball", "fireball" }, H, "target", need = "pyroblast" },
		{ "cast", "frostbolt", H, without = "pyroblast" },
	},
	-- Shift+F, on a frozen mob (after G's Frost Nova, or when the game
	-- lights up Ice Lance): Frostbolt with Ice Lance right behind it, so
	-- both land while it is frozen (Shatter). Left alone for 6 s it starts
	-- over at Frostbolt.
	-- Against a player: Frostbolt from the first cast, no Fireball opener.
	-- A player does not walk straight in like a mob; the slow is what the
	-- duel turns on (kite, Frost Nova on G, Shatter on Shift+F).
	pvp = {
		{ "cast", "fireball", H, without = "frostbolt" },
		{ "cast", "frostbolt", H },
	},
	heal = { { "seq", { "frostbolt", "icelance" }, H, "6/combat" } },
	-- Ctrl+F: instant damage while you move: Fire Blast, then Cone of Cold.
	-- With five stacks of Winter's Chill the HUD asks for the Cone.
	behind = { { "seq", { "fireblast", "cone" }, H, "combat" } },
	alert = { freeze = "nova", freezeKey = "sos", lance = "icelance", bolt = "frostbolt",
		cd = { nova = 25, icelance = 8, cone = 10, barrier = 30, blink = 15, cs = 30 },
		-- Winter's Chill (talent, level 35): Frostbolt and Ice Lance casts
		-- build it, Cone of Cold spends it at five
		chill = { level = 35, build = { "frostbolt", "icelance" }, spend = "cone", stacks = 5 },
		-- Frigid Power lasts a minute from the Ice Barrier cast
		shield = { spell = "barrier", every = 57 },
		-- the procs the game lights up (0.49.0): Ice Lance with Fingers of
		-- Frost (Shift+F holds it), Pyroblast (on your bar, not on a key)
		procs = { { spell = "icelance", key = "heal" }, { spell = "pyroblast" } } },
	cc = { { "cast", "poly", H } },
	-- G, the way out when a mob is on you: Frost Nova, then Blink away,
	-- then Mana Shield, one press each, and the potion with the first.
	-- One sequence that ends (null): after the three it stays out of the
	-- way, so the potion line is still reached, and 25 s after the last
	-- press it starts over, when Frost Nova is ready again. Only the time
	-- resets it: the end of a fight must not (Frost Nova's cooldown runs
	-- on into the next fight, and a sequence back on a spell that is not
	-- ready holds the key and the potion behind it). Frost Nova and Blink
	-- are on no other key, for the same reason.
	sos = { { "raw", "/stopcasting [combat]", needs = { "nova" } }, { "seq", { "nova", "blink", "manashield" }, "", "25", stop = true }, { "potion" } },
	-- Shift+G: Counterspell
	free = { { "raw", "/stopcasting [harm,nodead]", needs = { "cs" } }, { "cast", "cs", H } },
	-- the target casts: the HUD names the key
	interrupt = { { spell = "cs", key = "free" } },
	-- Ctrl+G: Ice Barrier again in a long fight (the HUD says when)
	hide = { { "cast", "barrier", "" } }, hideIsSpell = true,
}

-- The classes below follow the WoW Forever levelling guides (Warcraft
-- Tavern, Method; read 23.11.2026). What a guide casts "on cooldown" or
-- "when available" cannot be on F with other spells (a failed cast stops
-- the macro), so it sits inside one sequence, which waits, or on a helper
-- key that the HUD names when the spell is ready (hints).

C.WARRIOR = {
	melee = true,
	spells = {
		shout = { 6673, "Battle Shout" }, charge = { 100, "Charge" }, hs = { 78, "Heroic Strike" },
		rend = { 772, "Rend" }, op = { 7384, "Overpower" }, execute = { 5308, "Execute" },
		tc = { 6343, "Thunder Clap" }, demo = { 1160, "Demoralizing Shout" }, ham = { 1715, "Hamstring" },
		bloodrage = { 2687, "Bloodrage" }, retal = { 20230, "Retaliation" }, fear = { 5246, "Intimidating Shout" },
		shoot = { 3018, "Shoot" }, throw = { 2764, "Throw" },
		ms = { 12294, "Mortal Strike" }, bt = { 23881, "Bloodthirst" },
		pummel = { 6552, "Pummel" }, shieldbash = { 72, "Shield Bash" },
	},
	buffs = { { "shout" } },
	pull = { { "cast", "charge", "[nocombat,harm,nodead] " } },
	-- Overpower (only after a dodge) and Execute (only under 20 % health)
	-- cannot be used most of the time, and a spell that cannot be used stops
	-- the macro: first on F they kept Rend and Heroic Strike from ever being
	-- reached. They have keys of their own, and the HUD names the key when
	-- the client says the spell can be used.
	-- The guides: Charge, Rend, Overpower whenever it is up, Mortal Strike
	-- or Bloodthirst on cooldown, Heroic Strike with rage left over. With a
	-- strike talent F is Rend once and the strike: Heroic Strike on every
	-- press took the rage the strike needs (it stays on your action bar for
	-- a full rage bar). Without one, Heroic Strike as before.
	fight = {
		{ "once", "rend", H },
		{ "cast", "hs", H, bang = true, without = "strike" },
		{ "cast", "bt", H, without = "ms" },
		{ "cast", "ms", H },
	},
	-- Against a player: Hamstring once a target first (the slow decides a
	-- duel: he cannot kite you), Rend once (it keeps a rogue or a druid from
	-- stealthing again), then as F against a mob. Charge pulls as before.
	pvp = {
		{ "seq", { "ham" }, H, "target/combat", stop = true },
		{ "seq", { "rend" }, H, "target/combat", stop = true },
		{ "cast", "hs", H, bang = true, without = "strike" },
		{ "cast", "bt", H, without = "ms" },
		{ "cast", "ms", H },
	},
	pvpNeed = "ham",
	-- "strike" is known when Mortal Strike or Bloodthirst is (OneKey.lua)
	either = { strike = { "ms", "bt" } },
	-- Shift+F: Execute, for the mob's last fifth of health
	heal = { { "cast", "execute", H } },
	cc = { { "cast", "ham", H } },
	-- Ctrl+F: Overpower right after the mob dodges
	behind = { { "cast", "op", H } },
	hints = { { spell = "op", key = "behind", react = true }, { spell = "execute", key = "heal", react = true } },
	cd = { op = 5, pummel = 10, shieldbash = 12 },
	sos = { { "cast", "demo", "" }, { "potion" } },
	-- Shift+G: Bloodrage, rage at the start of a fight
	free = { { "cast", "bloodrage", "" } },
	-- Ctrl+G in a fight: the interrupt (0.49.0; owner, 12.12.2026: PvP
	-- interrupts first). Pummel in Berserker Stance, else Shield Bash with
	-- a shield on (Battle or Defensive Stance). Its own key: on Alt+F a
	-- Shield Bash on cooldown would stop the macro before Hamstring. Out of
	-- combat the key stays Shadowmeld for a night elf (hideMeld).
	hide = {
		{ "cast", "pummel", "[combat,stance:3,harm,nodead] " },
		{ "cast", "shieldbash", "[combat,nostance:3,equipped:Shields,harm,nodead] " },
	},
	hideIsSpell = true, hideMeld = true,
	-- usable: the hint only when the client says the spell can be used
	-- (the stance, the shield, the rage)
	interrupt = { { spell = "pummel", key = "hide", usable = true }, { spell = "shieldbash", key = "hide", usable = true } },
}

C.ROGUE = {
	-- no /startattack line: Cheap Shot and Sinister Strike start the swing
	-- themselves, and the stun chain needs the room in the macro
	melee = true, attack = false,
	spells = {
		ss = { 1752, "Sinister Strike" }, evis = { 2098, "Eviscerate" }, snd = { 5171, "Slice and Dice" },
		stealth = { 1784, "Stealth" }, cs = { 1833, "Cheap Shot" }, ambush = { 8676, "Ambush" },
		gouge = { 1776, "Gouge" }, kick = { 1766, "Kick" }, evasion = { 5277, "Evasion" },
		sprint = { 2983, "Sprint" }, vanish = { 1856, "Vanish" }, throw = { 2764, "Throw" },
		kidney = { 408, "Kidney Shot" }, riposte = { 14251, "Riposte" }, backstab = { 53, "Backstab" },
	},
	-- Backstab (and Ambush) want a dagger in the main hand: with none, they
	-- count as not learned (looked at out of combat, after a weapon swap)
	daggerOnly = { "backstab", "ambush" },
	buffs = {},
	-- The guides (combat): Cheap Shot from stealth, Sinister Strike to
	-- build, Slice and Dice as soon as possible, Eviscerate at 3-5 points.
	-- So Slice and Dice is the first finisher, after two Sinister Strikes:
	-- a strike that misses still moves the sequence on, and a finisher with
	-- no combo point would hold the key, so one strike before it is too
	-- few. Then three strikes and Eviscerate, Gouge (it breaks on damage,
	-- so the energy comes back while it holds; its point and two strikes
	-- give the second Eviscerate three), in one /castsequence: Gouge has a
	-- cooldown, and in a line of its own a cooldown would stop the macro;
	-- in the sequence the press waits for it. A spell without energy is
	-- skipped and the sequence waits.
	-- Until 0.46.6 a rogue with Kidney Shot (level 30) had a stun chain
	-- here too (two strikes, Kidney Shot on two points, a strike, Gouge,
	-- two strikes, Eviscerate): about 400 energy before the one
	-- Eviscerate, which an open fight rarely reached. The stun lock is for
	-- the pull from stealth (stealthFight below; owner, 8.12.2026); in the
	-- open the chain of levels 10-29 stays, with no Kidney Shot in it.
	-- Short conditions: the chain must fit 255 characters with Cheap Shot.
	-- In stealth Cheap Shot goes first and its global cooldown holds the
	-- sequence back, so the sequence needs no [nostealth].
	pull = { { "cast", "cs", "[stealth] " } },
	fight = {
		-- 0.46.6: three Sinister Strikes before the first Eviscerate, not two
		-- (the Forever guides spend three to five points; with Slice and
		-- Dice taking the first two, the old chain's first Eviscerate had
		-- two). The same number of steps: Gouge's point and two strikes
		-- give the second one three as well.
		{ "seq", { "ss", "ss", "snd", "ss", "ss", "ss", "evis", "gouge", "ss", "ss", "evis" },
			"", "target", need = "snd" },
		-- before Slice and Dice (level 10) the old order: four points, Gouge,
		-- three more strikes
		{ "seq", { "ss", "ss", "ss", "ss", "evis", "gouge", "ss", "ss", "ss", "evis" },
			"", "target", without = "snd" },
	},
	-- The stun lock (owner, 29.11.), for a pull from stealth. In the open
	-- fight's chain Kidney Shot came four strikes after Cheap Shot, long
	-- after its four seconds were over (and from 0.46.7 it is not there). From stealth the addon knows Cheap Shot opens
	-- (it puts this macro on the key out of combat, while you are in
	-- stealth, and keeps it when the fight starts only if F was pressed
	-- then). The order is the "base" opener of the Forever rogue guides
	-- (Mobalytics, PvP, Oct 2026): Cheap Shot (2 points), Sinister Strike
	-- (3), Gouge as Cheap Shot's stun ends (4; it needs the energy of about
	-- four seconds, so it comes about then, and the energy comes back while
	-- the mob stands), Kidney Shot on four points while Gouge holds (it does
	-- no damage, so Gouge is not broken first), then the strikes, Slice and
	-- Dice and Eviscerate. On Forever Cheap Shot and Kidney Shot do not
	-- share diminishing returns. Gouge and the stuns: the big text sends
	-- you behind the mob for Backstab (Ctrl+F, with a dagger). Before
	-- Kidney Shot (Cheap Shot at 26): Gouge after the strike.
	-- reset=combat, not target: an add in the same fight takes the chain
	-- on from where it is, instead of waiting on Kidney Shot's cooldown at
	-- its start.
	-- Against a player in the open (from stealth the stun lock above stays
	-- on the key: the guides' opener is the same). No Slice and Dice (a
	-- duel is short: the points go to damage and the stun). With Kidney
	-- Shot: three strikes, Kidney Shot on three points (the guides: as many
	-- as you can, 3+ at levels 30-40), three strikes and Eviscerate while
	-- he stands, Gouge (as often as it is off diminishing returns), two
	-- strikes, Eviscerate. Before Kidney Shot the same without it. On
	-- Forever Kidney Shot has its own diminishing returns, apart from
	-- Cheap Shot. No Cheap Shot line: out of stealth it is never usable.
	pvpPull = {},
	pvp = {
		{ "seq", { "ss", "ss", "ss", "kidney", "ss", "ss", "ss", "evis", "gouge", "ss", "ss", "evis" },
			"", "target/combat", need = "kidney" },
		{ "seq", { "ss", "ss", "ss", "evis", "gouge", "ss", "ss", "ss", "evis" }, "", "target/combat", without = "kidney" },
	},
	finishers = { "evis", "kidney", "snd" },
	stealthFight = {
		{ "cast", "cs", "[stealth] " },
		{ "seq", { "ss", "gouge", "kidney", "ss", "ss", "snd", "ss", "ss", "ss", "evis" }, "", "combat", need = "kidney" },
		{ "seq", { "ss", "gouge", "ss", "snd", "ss", "ss", "ss", "evis" }, "", "combat", without = "kidney" },
	},
	stealthNeed = "cs",
	heal = { { "cast", "kick", H } },
	cc = { { "cast", "gouge", H } },
	-- Ctrl+F: Ambush from stealth; in a fight Riposte, after a parry (the
	-- HUD says when). The two conditions never hold together, and a false
	-- condition is passed over.
	-- With a dagger: Backstab out of stealth (from behind; the HUD says
	-- when: after Gouge, Cheap Shot or Kidney Shot, owner 29.11.). Riposte
	-- only without one: a failed Backstab (not behind) would stop the macro
	-- before it, and Riposte is the sword build's talent.
	behind = { { "cast", "ambush", "[stealth,harm,nodead] " }, { "cast", "backstab", "[nostealth,harm,nodead] " },
		{ "cast", "riposte", "[nostealth,harm,nodead] ", without = "backstab" } },
	-- the mob stands still and cannot turn: go behind it, Ctrl+F
	behindAfter = { after = { "gouge", "cs", "kidney" }, spell = "backstab", key = "behind", secs = 4 },
	hints = { { spell = "riposte", key = "behind", react = true } },
	-- Two strikes that both miss leave Slice and Dice without a combo
	-- point, and the sequence waits on it. Gouge (Alt+F) gives a point.
	stuck = { spell = "gouge", key = "cc" },
	cd = { riposte = 6, gouge = 10, kick = 10 },
	-- the target casts: Kick, and with Kick on cooldown Gouge stops it too
	interrupt = { { spell = "kick", key = "heal" }, { spell = "gouge", key = "cc" } },
	sos = { { "cast", "evasion", "" }, { "potion" } },
	free = { { "cast", "sprint", "" } },
	hide = { { "cast", "stealth", "[nocombat,nostealth]" } },
}

C.HUNTER = {
	melee = false, pet = true,
	spells = {
		mark = { 1130, "Hunter's Mark" }, serpent = { 1978, "Serpent Sting" }, arcane = { 3044, "Arcane Shot" },
		auto = { 75, "Auto Shot" }, raptor = { 2973, "Raptor Strike" }, mongoose = { 1495, "Mongoose Bite" },
		hawk = { 13165, "Aspect of the Hawk" }, monkey = { 13163, "Aspect of the Monkey" },
		mend = { 136, "Mend Pet" }, conc = { 5116, "Concussive Shot" }, fd = { 5384, "Feign Death" },
		wing = { 2974, "Wing Clip" }, disengage = { 781, "Disengage" }, aimed = { 19434, "Aimed Shot" },
		-- new in Forever (a talent, level 25); known by its name
		summon = { 0, "Summon Hawk" },
		-- talent (marksmanship): disorients and stops a cast
		scatter = { 19503, "Scatter Shot" },
	},
	buffs = { { "hawk", "monkey" } },
	pull = {},
	-- The guides: the pet in, Serpent Sting, Auto Shot, Arcane Shot and
	-- Aimed Shot on cooldown; from level 25 two hawks up at all times
	-- (Summon Hawk lasts 18 s and shares a 6 s cooldown with Arcane Shot,
	-- so Arcane Shot is every third cast). The shots with a cooldown are
	-- one sequence, the last line: a press waits for the one that is next,
	-- and nothing comes after it. Hawk at 0 s, Aimed Shot, hawk at 6 s,
	-- Arcane Shot at 12 s, and round again at 18 s as the first hawk goes.
	-- The pull (the owner, 25.12.2026): Hunter's Mark, Serpent Sting,
	-- Concussive Shot, once per target, then the damage shots. Auto Shot
	-- is above it, so a step that fails never keeps it from starting. The
	-- two sequences have no condition (room; /targetenemy is above).
	-- With Concussive Shot still on its cooldown as the pull starts, F
	-- holds the chain without it (fightCooling): the sequence would wait
	-- on that step and hold the damage shots back.
	fight = {
		{ "raw", "/petattack [harm,nodead]" },
		{ "cast", "auto", H, bang = true },
		{ "seq", { "mark", "serpent", "conc" }, "", "target", once = true, stop = true },
		{ "seq", { "summon", "aimed", "summon", "arcane" }, "", "target", need = "summon" },
		{ "seq", { "aimed", "arcane" }, "", "target", without = "summon" },
	},
	fightCooling = "conc",
	-- Against a player: Concussive Shot and Serpent Sting once a target (the
	-- slow before the sting: he must not close in), no Hunter's Mark (a
	-- global cooldown a duel cannot spare), then as F against a mob.
	pvp = {
		{ "raw", "/petattack [harm,nodead]" },
		{ "seq", { "conc", "serpent" }, H, "target/combat", stop = true },
		{ "cast", "auto", H, bang = true },
		-- Arcane Shot first (instant, while he closes in), then Aimed Shot;
		-- the hawks stay on your own bar (the chain with them leaves no
		-- room for Auto Shot)
		{ "seq", { "arcane", "aimed" }, H, "target/combat" },
	},
	-- both or nothing: a long locale (German) drops the Auto Shot line
	pvpNeed = { "conc", "auto" },
	heal = { { "cast", "mend", "[@pet,exists,nodead]" } },
	cc = { { "cast", "conc", H }, { "cast", "wing", H } },
	-- The melee key. Shots fail inside their minimum range and a failed
	-- cast stops the macro, and a macro cannot tell the range, so F (ranged)
	-- cannot also hold the melee attacks: when the mob is on you, the HUD
	-- says Ctrl+F. Wing Clip once (it slows the mob, so you can step back
	-- and shoot), Mongoose Bite after a dodge (skipped otherwise), Raptor
	-- Strike last (on its cooldown it fails, and nothing is after it).
	behind = { { "once", "wing", H }, { "cast", "mongoose", H }, { "cast", "raptor", H } },
	meleeHint = { spell = "raptor" },
	sos = { { "raw", "/stopcasting [combat]", needs = { "fd" } }, { "cast", "fd", "" }, { "potion" } },
	free = { { "cast", "disengage", H } },
	-- Ctrl+G in a fight: Scatter Shot, the interrupt (0.49.0)
	hide = { { "raw", "/stopcasting [combat]", needs = { "scatter" } }, { "cast", "scatter", "[combat,harm,nodead] " } },
	hideIsSpell = true, hideMeld = true,
	interrupt = { { spell = "scatter", key = "hide" } },
	cd = { scatter = 30, conc = 12 },
}

C.PRIEST = {
	melee = false, wand = true, heals = true,
	spells = {
		smite = { 585, "Smite" }, swp = { 589, "Shadow Word: Pain" }, mb = { 8092, "Mind Blast" },
		pws = { 17, "Power Word: Shield" }, renew = { 139, "Renew" }, lheal = { 2050, "Lesser Heal" },
		heal = { 2054, "Heal" }, flash = { 2061, "Flash Heal" }, fort = { 1243, "Power Word: Fortitude" },
		inner = { 588, "Inner Fire" }, scream = { 8122, "Psychic Scream" }, shoot = { 5019, "Shoot" },
		form = { 15473, "Shadowform" }, flay = { 15407, "Mind Flay" },
		-- talent (shadow, level 30 in classic): silences and stops a cast
		silence = { 15487, "Silence" },
	},
	buffs = { { "fort" }, { "inner" } },
	-- The guides (shadow): Power Word: Shield and Mind Blast before the
	-- pull, Shadow Word: Pain, then the wand; Mind Blast again when it is
	-- ready. (From Shadowform the guides fill with Mind Flay. The wand stays
	-- on F all the same: with the mana gone a Mind Flay line would leave the
	-- key with nothing it can cast. Mind Flay is on your own action bar.)
	-- Out of combat, with an enemy picked, F gives the shield and then
	-- casts Mind Blast (OneKey.lua, decide); in the fight Mind Blast is on
	-- Ctrl+F, and the HUD says when it is ready: it has a cooldown, and the
	-- client stops a macro at the first spell that fails.
	-- The shield from level 10 (the guides wand without it before), and
	-- not while Weakened Soul forbids it.
	shield = "pws", shieldFrom = 10, shieldBlock = 6788, opener = "mb", -- 6788: Weakened Soul
	-- Before Mind Blast (level 10) Smite opens, from range.
	pull = { { "cast", "smite", "[nocombat,harm,nodead] ", without = "mb" } },
	-- Shadow Word: Pain once per target, then the wand, which costs no
	-- mana. Mind Flay and Smite are the filler only with no wand on: as the
	-- last line the wand was never reached (a spell with no mana stops the
	-- macro; it is not skipped), so the mana ran dry. "wand" is known with
	-- a wand on.
	fight = {
		-- [nochanneling]: a press during Mind Flay must not cut it short
		{ "once", "swp", "[harm,nodead,nochanneling] " },
		{ "cast", "flay", "[harm,nodead,nochanneling] ", without = "wand" },
		{ "cast", "smite", "[harm,nodead,nochanneling] ", without = "wand" },
		{ "cast", "shoot", "[harm,nodead,nochanneling] ", bang = true, need = "wand" },
	},
	wandFiller = true,
	-- Against a player: the wand is too weak; Shadow Word: Pain once, then
	-- Mind Flay (it slows) or Smite. Mind Blast stays on Ctrl+F (the HUD
	-- says when), Psychic Scream on Alt+F, the shield before the pull.
	pvp = {
		{ "seq", { "swp" }, "[harm,nodead,nochanneling] ", "target/combat", stop = true },
		{ "cast", "flay", "[harm,nodead,nochanneling] " },
		{ "cast", "smite", "[harm,nodead,nochanneling] ", without = "flay" },
	},
	heal = { { "cast", "flash", "[@player]" }, { "cast", "heal", "[@player]" }, { "cast", "lheal", "[@player]" } },
	cc = { { "raw", "/stopcasting [combat]", needs = { "scream" } }, { "cast", "scream", "" } },
	behind = { { "cast", "mb", H } },
	hints = { { spell = "mb", key = "behind" } },
	cd = { mb = 8, pws = 4, silence = 45 },
	sos = { { "cast", "pws", "[@player]" }, { "potion" } },
	-- Ctrl+G in a fight: Silence, the interrupt (0.49.0)
	hide = { { "raw", "/stopcasting [combat]", needs = { "silence" } }, { "cast", "silence", "[combat,harm,nodead] " } },
	hideIsSpell = true, hideMeld = true,
	interrupt = { { spell = "silence", key = "hide" } },
}

local HC = "[harm,nodead,nochanneling] "
C.WARLOCK = {
	melee = false, wand = true, pet = true,
	spells = {
		sb = { 686, "Shadow Bolt" }, immolate = { 348, "Immolate" }, corruption = { 172, "Corruption" },
		-- Forever calls it Bane of Agony; the name comes from the id
		agony = { 980, "Curse of Agony" }, siphon = { 18265, "Siphon Life" },
		drain = { 689, "Drain Life" }, tap = { 1454, "Life Tap" },
		skin = { 687, "Demon Skin" }, armor = { 706, "Demon Armor" }, fear = { 5782, "Fear" },
		coil = { 6789, "Death Coil" }, shoot = { 5019, "Shoot" }, health = { 755, "Health Funnel" },
	},
	buffs = { { "armor", "skin" } },
	pull = {},
	-- Levelling the affliction way: the pet in, each damage over time once
	-- per target, then the wand, which costs no mana, until the mob dies.
	-- Shadow Bolt is the filler only with no wand on. "wand" is known when
	-- a wand is equipped (OneKey.lua).
	-- [nochanneling]: a press during Drain Life does not cut it short.
	fight = {
		{ "raw", "/petattack [harm,nodead]" },
		-- the guides pull with Bane of Agony (it starts slow), then Corruption
		{ "seq", { "agony", "corruption", "siphon" }, HC, "target", once = true, stop = true },
		{ "cast", "sb", HC, without = "wand" },
		{ "cast", "shoot", HC, bang = true, need = "wand" },
	},
	wandFiller = true,
	-- Against a player: Corruption and the curse once a target, then
	-- Shadow Bolt, not the wand. Fear on Alt+F; G fears too.
	pvp = {
		{ "raw", "/petattack [harm,nodead]" },
		{ "seq", { "corruption", "agony", "siphon" }, HC, "target/combat", stop = true },
		{ "cast", "sb", HC },
	},
	heal = { { "cast", "drain", H } },
	cc = { { "cast", "fear", H } },
	-- Ctrl: burst for a mob that must die fast: Immolate once, Shadow Bolt
	behind = { { "once", "immolate", H }, { "cast", "sb", H } },
	sos = { { "cast", "fear", H }, { "potion" } },
	free = { { "cast", "tap", "" } },
	-- Ctrl+G in a fight: Death Coil (level 42), instant: the horror stops
	-- a cast and heals you (0.49.0)
	hide = { { "raw", "/stopcasting [combat]", needs = { "coil" } }, { "cast", "coil", "[combat,harm,nodead] " } },
	hideIsSpell = true, hideMeld = true,
	interrupt = { { spell = "coil", key = "hide" } },
	cd = { coil = 120 },
}

C.PALADIN = {
	melee = true, heals = true,
	spells = {
		might = { 19740, "Blessing of Might" }, devotion = { 465, "Devotion Aura" }, seal = { 21084, "Seal of Righteousness" },
		judge = { 20271, "Judgement" }, hl = { 635, "Holy Light" }, fol = { 19750, "Flash of Light" },
		hoj = { 853, "Hammer of Justice" }, dp = { 498, "Divine Protection" }, ds = { 642, "Divine Shield" },
		loh = { 633, "Lay on Hands" }, purify = { 1152, "Purify" }, sotc = { 21082, "Seal of the Crusader" },
		retaura = { 7294, "Retribution Aura" }, soc = { 20375, "Seal of Command" },
		-- new in Forever (level 6); known by its name
		strike = { 0, "Holy Strike" },
	},
	-- The guides: a blessing, Retribution Aura (level 16) and a seal up;
	-- Seal of Command once it is learned, Seal of Righteousness before.
	-- In Forever Judgement no longer uses the seal up, so the seal is kept
	-- up like a buff, out of combat. It lasts 30 s (theforeverera.com), so
	-- before the pull F casts it again when less than 20 s are left: a
	-- seal from the last fight would run out early in this one, and in the
	-- fight it comes back only at the end of the sequence (owner, 6.12.2026:
	-- F did not always put Righteousness up). A press that did not take
	-- tries again after 20 s, not five minutes.
	-- From level 6 to Seal of Command (Icy Veins, Mobalytics, Forever
	-- leveling): Seal of the Crusader before the pull, Judgement on it (the
	-- Judgement of the Crusader debuff: more Holy damage taken, 40 s in
	-- Forever), then Seal of Righteousness for the fight. Holy Strike, the
	-- seal's hits and the next Judgements are Holy damage. It was never
	-- cast before 0.46.5 (owner, 7.12.2026). /okd crusader off skips it
	-- (a seal less a fight, for the mana).
	-- onTarget: Seal of the Crusader only with an enemy targeted, not
	-- between fights (it is gone after every fight by design); the other
	-- seals are kept up as before
	buffs = { { "retaura", "devotion" }, { "might" }, { "soc", "sotc", "seal", refresh = 20, onTarget = "sotc" } },
	optional = { crusader = "sotc" },
	pull = {},
	fight = {
		-- Judgement and Holy Strike, each when it is ready: in one sequence
		-- a press waits for the one that is next. The seal again after two
		-- rounds, for a long fight. A new target starts at Judgement.
		-- once: before Judgement is learned (levels 1-3) the seal alone is
		-- cast once a target, not on every press (log of 6.12.2026)
		{ "seq", { "judge", "strike", "judge", "strike", "soc" }, H, "target", need = "soc", once = true },
		-- Crusader on: Judgement (of the Crusader) and Righteousness once a
		-- fight, their own line (a new target does not cast the seal again);
		-- then Holy Strike and Judgement, Righteousness again before the
		-- second Judgement (about every 25 s of its 30 s, and for an add
		-- that lives two Holy Strikes, so a pull of several mobs does not
		-- run out of it: Judgement with no seal would hold the chain)
		{ "seq", { "judge", "seal" }, H, "combat", stop = true, need = "sotc", without = "soc" },
		{ "seq", { "strike", "judge", "strike", "seal", "judge" }, H, "target", need = "sotc", without = "soc" },
		{ "seq", { "judge", "strike", "judge", "strike", "seal" }, H, "target", without = { "soc", "sotc" }, once = true },
	},
	-- The same with no seal on before the fight (or less than 20 s of it):
	-- the seal first. Judgement unleashes a seal, so without one it would
	-- fail and hold the sequence, Holy Strike and the seal behind it, for
	-- the whole fight. Chosen out of combat, and when attacked first by the
	-- last look before the fight.
	-- The seal is its own line, once a fight: with the next mob of a pull
	-- (a new target restarts the chain) it is still on (log of 6.12.2026:
	-- the seal again on every add). The chain keeps it in a long fight.
	-- With Crusader on, attacked first: Righteousness first (no room for
	-- the Crusader and Judgement in the same 255 characters).
	fightBare = {
		{ "seq", { "soc" }, H, "combat", stop = true, need = "soc" },
		{ "seq", { "seal" }, H, "combat", stop = true, without = "soc" },
		{ "seq", { "judge", "strike", "judge", "strike", "soc" }, H, "target", need = "soc", once = true },
		{ "seq", { "strike", "judge", "strike", "seal", "judge" }, H, "target", need = "sotc", without = "soc" },
		{ "seq", { "judge", "strike", "judge", "strike", "seal" }, H, "target", without = { "soc", "sotc" }, once = true },
	},
	-- the same for the fight macro with the Crusader on: a long locale
	-- (German) leaves no room for the once-a-fight line, and the chain
	-- would reach Righteousness only at its fourth step; then one chain
	-- with Righteousness at its second (again for every add)
	fightLine = { "reset=combat ", need = "sotc" },
	fightShort = {
		{ "seq", { "judge", "seal", "strike", "judge", "strike" }, H, "target", need = "sotc", without = "soc" },
	},
	-- the seal line must be there (see rebuild); if a long locale leaves no
	-- room, the chain with the seal first in it (0.46.3)
	bareLine = "reset=combat ",
	fightBareShort = {
		{ "seq", { "soc", "judge", "strike", "judge", "strike" }, H, "target", need = "soc" },
		{ "seq", { "seal", "judge", "strike", "judge", "strike" }, H, "target", without = "soc" },
	},
	-- Against a player: no Seal of the Crusader (the guides: no gain in a
	-- duel; OneKey.lua puts Righteousness on instead before the pull), the
	-- seal once a fight (attacked first with none on, Judgement would hold
	-- the chain), then Judgement and Holy Strike. Hammer of Justice on Alt+F
	-- (the HUD names it when he casts).
	pvp = {
		{ "seq", { "soc" }, H, "combat", stop = true, need = "soc" },
		{ "seq", { "seal" }, H, "combat", stop = true, without = "soc" },
		{ "seq", { "judge", "strike", "judge", "strike", "soc" }, H, "target/combat", need = "soc", once = true },
		-- once: before Judgement (levels 1-3) the chain is the seal alone,
		-- once a target, not on every press
		{ "seq", { "judge", "strike", "judge", "strike", "seal" }, H, "target/combat", without = "soc", once = true },
	},
	-- the seal line must be there; a long locale with no room for it gets
	-- one chain with the seal first (a global cooldown more, never stuck)
	pvpLine = "reset=combat ",
	pvpShort = {
		{ "seq", { "soc", "judge", "strike", "judge", "strike" }, H, "target/combat", need = "soc" },
		{ "seq", { "seal", "judge", "strike", "judge", "strike" }, H, "target/combat", without = "soc" },
	},
	heal = { { "cast", "fol", "[@player]" }, { "cast", "hl", "[@player]" } },
	cc = { { "raw", "/stopcasting [harm,nodead]", needs = { "hoj" } }, { "cast", "hoj", H } },
	-- the target casts: the stun stops it
	interrupt = { { spell = "hoj", key = "cc" } },
	-- against a player Hammer of Justice whenever it is ready (0.53.0; the
	-- owner: stun locks first). The HUD names Alt+F; the player presses.
	stun = { { spell = "hoj", key = "cc" } },
	cd = { hoj = 60 },
	behind = { { "cast", "purify", "[@player]" } },
	sos = { { "raw", "/stopcasting [combat]", needs = { "ds" } }, { "cast", "ds", "" }, { "potion" } },
}

C.SHAMAN = {
	melee = true, heals = true,
	spells = {
		lb = { 403, "Lightning Bolt" }, es = { 8042, "Earth Shock" }, fs = { 8050, "Flame Shock" },
		ls = { 324, "Lightning Shield" }, hw = { 331, "Healing Wave" }, lhw = { 8004, "Lesser Healing Wave" },
		earthbind = { 2484, "Earthbind Totem" }, stoneclaw = { 5730, "Stoneclaw Totem" },
		rb = { 8017, "Rockbiter Weapon" }, stormstrike = { 17364, "Stormstrike" }, ghost = { 2645, "Ghost Wolf" },
		wf = { 8232, "Windfury Weapon" },
		frost = { 8056, "Frost Shock" },
	},
	buffs = { { "ls" } },
	-- The guides: Rockbiter Weapon to level 30, Windfury Weapon from 30.
	-- F puts it on out of combat when the main hand has no imbue.
	imbue = { "wf", "rb" },
	pull = { { "cast", "lb", "[nocombat,harm,nodead] " } },
	-- The guides (enhancement): Lightning Bolt pulls, Flame Shock is kept
	-- up, Stormstrike on cooldown, Earth Shock fills. The shocks share a
	-- 6 s cooldown and Flame Shock burns for 12 s, so one sequence does it:
	-- Flame Shock at 0 s, Stormstrike, Earth Shock at 6 s, Flame Shock
	-- again at 12 s. A press waits for the spell that is next (the shock's
	-- cooldown, or the mob coming into reach for Stormstrike).
	fight = {
		{ "seq", { "fs", "stormstrike", "es" }, H, "target" },
	},
	-- Against a player (0.49.0): the same round with Frost Shock in Earth
	-- Shock's place (the slow; a duel turns on it), and a new start each
	-- fight. Earth Shock is kept for his cast on Ctrl+G.
	pvp = {
		{ "seq", { "fs", "stormstrike", "frost" }, H, "target/combat" },
	},
	pvpNeed = "frost",
	heal = { { "cast", "lhw", "[@player]" }, { "cast", "hw", "[@player]" } },
	cc = { { "cast", "earthbind", "" } },
	-- Ctrl+F: Stormstrike alone
	behind = { { "cast", "stormstrike", H } },
	sos = { { "cast", "hw", "[@player]" }, { "potion" } },
	free = { { "cast", "ghost", "[nocombat]" } },
	-- Ctrl+G in a fight: Earth Shock, the interrupt (0.49.0). The shocks
	-- share one cooldown, so a Flame or Frost Shock starts Earth Shock's.
	hide = { { "raw", "/stopcasting [combat]", needs = { "es" } }, { "cast", "es", "[combat,harm,nodead] " } },
	hideIsSpell = true, hideMeld = true,
	interrupt = { { spell = "es", key = "hide" } },
	cd = { es = 6 },
	shared = { fs = { "es", "frost" }, frost = { "es", "fs" }, es = { "fs", "frost" } },
}

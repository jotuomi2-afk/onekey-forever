-- OneKeyDruid/Logic.lua: the decisions, with no game API in them, so they
-- can be tested outside the game.
--
--   Logic.Decide(s)        what one key press should do out of combat
--   Logic.BuildMacros(...) the macros the secure buttons run
--   Logic.Danger(...)      the warning about the target
--   Logic.Supplies(...)    what is missing for the next pulls
--
-- Out of combat the addon may read buffs and bags and swap a button's macro,
-- so Decide picks freely. In combat the client forbids any change to a
-- button, so the combat macros are fixed text that branches only on what
-- macro conditionals can see: form, stealth, target, modifier keys.
--
-- WoW: Forever keeps health and mana secret from addons, in and out of
-- combat. Decide then gets hp = nil and mana = nil and leaves healing,
-- eating and drinking to the Shift and Alt keys.

local ADDON, ns = ...
local Logic = {}
ns.Logic = Logic

Logic.MACRO_LIMIT = 255

Logic.DEFAULTS = {
	mode = "auto",   -- auto | cat | bear | caster
	heal = 60,       -- heal or eat below this health %
	drink = 35,      -- drink below this mana %
	buffs = true,    -- keep Mark of the Wild / Thorns / Omen of Clarity up
	pull = true,     -- open from range (Wrath, then Moonfire) before shifting
	roar = false,    -- bear: Demoralizing Roar once per target
	enrage = true,   -- kept for old settings; Enrage is no longer on F (its cooldown would stop the macro)
	prowl = true,    -- cat: Prowl before the pull, then Ravage/Shred from behind, Pounce or Claw
	manasafe = true, -- keep mana for the form: skip optional caster spells when it may not cover them
	hpregen = 0.005,  -- health regained per second out of combat, as a share of the maximum (0.5 %)
	manaregen = 2.5, -- mana per second assumed out of combat (low on purpose)
	prehot = true,   -- Rejuvenation on yourself as the mob comes, before the form
	escape = false,  -- Shift: Entangling Roots first, then the heals
	graspfirst = true, -- the emergency key: Nature's Grasp first, then the bear, when Grasp is ready as the fight starts
	frenzy = true,   -- emergency key in the bear: Enrage and Frenzied Regeneration when ready as the fight starts
	shiftstun = true, -- in a fight Shift is the bear, then Bash (stun and interrupt) and Alt the heal; off: the other way round
	panic = 35,      -- in combat, warn below this health %
	shiftpower = false, -- cat: Shifting Power (mana to energy) when out of energy
	hud = true,
	lang = "en",     -- language of the texts on screen: en | fi (/okd lang fi)
	dps = true,      -- the small damage-per-second window at the left edge
	scale = 1.3,     -- size of the texts on screen
	sos = "G",       -- the emergency key; false for none
	nuke = true,     -- mobs known to have little health are fought in caster form
	autoheal = 8,    -- hits taken in a fight that earn one heal afterwards; 0 for none
	sound = true,    -- a warning sound when a second enemy joins the fight
	light = true,    -- the ready light: green when it is safe to pull
	log = true,      -- keep the session log (fights, experience, casts, time)
}

-- The fighting style for the spells known: cat from Cat Form on, bear from
-- Bear Form on, caster before that.
function Logic.Mode(cfg, known)
	local m = cfg.mode
	if m == "cat" and known.cat then return "cat" end
	if m == "bear" and (known.bear or known.direbear) then return "bear" end
	if m == "caster" then return "caster" end
	if known.cat then return "cat" end
	if known.bear or known.direbear then return "bear" end
	return "caster"
end

-- Which heal to cast on yourself out of combat. hp in percent.
local function pickHeal(s)
	local k, b = s.known, s.buffs
	if s.hp < 40 then
		if k.regrowth and not b.regrowth then return "regrowth" end
		return "ht"
	end
	if k.rejuv and not b.rejuv then return "rejuv" end
	if k.regrowth and not b.regrowth and s.hp < 50 then return "regrowth" end
	return "ht"
end

-- What the key does now, out of combat. Returns action, argument:
--   "none"   nothing (reason in arg)
--   "wait"   eating or drinking, keep sitting
--   "heal"   arg: spell key          "cure"  arg: spell key
--   "eat"    "drink"                 "buff"  arg: spell key, and a
--            party unit when the buff is for someone else
--   "attack" arg: "target" (find one) or "fight"
function Logic.Decide(s)
	local cfg, k, b = s.cfg, s.known, s.buffs
	if s.dead then return "none", "dead" end
	if s.taxi or s.mounted then return "none", "mounted" end
	-- In Prowl the press is for the pull, never a buff, a cure or a heal
	-- that leaves the form and the stealth with it (the owner, 19.12.2026:
	-- "in stealth behind the enemy it suddenly comes out into caster form to
	-- heal"; the log of 0.53.0: Prowl, F, Thorns, the cat gone, 19 times).
	-- Shift+F heals when you mean to.
	if s.stealth then return "attack", s.target == "hostile" and "fight" or "target" end

	-- hp and mana are nil where the client keeps them secret (WoW: Forever).
	-- Then the key cannot choose to heal, eat or drink: Shift and Alt do
	-- that, and the text on screen says when. Buffs and cures still work.
	local hp, mana = s.hp, s.mana
	local blind = not hp or not mana
	local live = s.target == "hostile"
	local feral = s.mode ~= "caster"
	local needHP = not blind and hp < cfg.heal
	local needMana = not blind and mana < cfg.drink
	local canHeal = k.ht and true or false
	local m = mana or 100

	-- Already sitting: add the other consumable if it is needed too, then
	-- stay put. A live target picked while resting means "fight anyway",
	-- unless health or mana is still below its threshold.
	local resting
	if blind then
		resting = s.eating or s.drinking
	else
		resting = (s.eating and hp < 95) or (s.drinking and mana < 95)
	end
	if resting and (not live or needHP or needMana) then
		if not blind then
			if s.eating and not s.drinking and s.hasWater and mana < 80 then return "drink" end
			if s.drinking and not s.eating and s.hasFood and hp < 80 then return "eat" end
		end
		return "wait"
	end

	if needHP then
		-- Feral forms fight on rage and energy, so mana is free for healing.
		-- A caster needs its mana to kill, so it eats when it can.
		local floor = feral and 25 or 45
		if canHeal and mana >= floor then return "heal", pickHeal(s) end
		if s.hasFood then return "eat" end
		if canHeal and mana >= 15 then return "heal", pickHeal(s) end
	end

	if needMana and s.hasWater and not live then return "drink" end

	if m >= 15 then
		if s.poison then
			if k.abolish and not b.abolish then return "cure", "abolish" end
			if k.curePoison and not k.abolish then return "cure", "curePoison" end
		end
		if s.curse and k.removeCurse then return "cure", "removeCurse" end
	end

	-- Health cannot be read, but the hits of the last fight were counted:
	-- after a rough one the key heals before the next pull.
	if blind and canHeal and (cfg.autoheal or 0) > 0 then
		if s.deficit and s.maxhp and s.maxhp > 0 then
			-- From the game's damage meter: health missing now (an estimate),
			-- and what the next fight usually costs. Heal first when you would
			-- end that fight under 40%; without a target, when under the heal
			-- threshold.
			local missing = s.deficit / s.maxhp
			local after = (s.deficit + (live and (s.expect or s.maxhp * 0.25) or 0)) / s.maxhp
			-- Only with real health missing (15 %): a tough mob's usual cost
			-- alone (over 60 % of your health) made the key heal at full
			-- health before every pull, ahead of Thorns and Mark of the Wild
			-- (reported 20.11.). A heal cannot fill more than the gap anyway.
			if (live and after > 0.6 and missing >= 0.15) or (not live and missing > (100 - cfg.heal) / 100) then
				-- a big gap takes the big heal
				if missing > 0.3 or not k.regrowth then return "heal", "ht" end
				return "heal", "regrowth"
			end
		elseif (s.owed or 0) > 0 then
			return "heal", k.regrowth and "regrowth" or "ht"
		end
	end

	-- Buffs before the pull, also with an enemy already targeted (F picks
	-- one itself, so "no target" hardly ever happens). Mark of the Wild and
	-- Omen of Clarity last long enough to be worth leaving a form for;
	-- Thorns too when no enemy is picked yet, else only in caster form.
	-- In cat or bear form with an enemy picked, the key does not leave the
	-- form to renew a Mark that still has time on it: "F turns me back
	-- into caster form now and then" (reported 22.11.); renewing waits for
	-- caster form or no target. A Mark that is gone is put back.
	if cfg.buffs and m >= 30 then
		local inForm = s.form ~= "none" and live
		if k.motw and not b.motw and (not inForm or not b.motwAny) then return "buff", "motw" end
		-- Omen of Clarity is passive in WoW: Forever: nothing to cast
		if k.thorns and not b.thorns and not inForm then return "buff", "thorns" end
		-- the party: Mark of the Wild on a member in range who lacks it
		-- (s.partyMotw is that unit, "party1".."party4")
		if k.motw and s.partyMotw and not inForm then return "buff", "motw", s.partyMotw end
	end

	return "attack", live and "fight" or "target"
end

-- How risky the target is, from what may be read before the pull.
--   diff: target level minus yours; nil for a skull (level unknown)
--   class: "elite", "rareelite", "worldboss", "rare", "normal", ...
--   trivial: grey to you (no experience); tapped: someone else's kill
-- Returns text, severity ("red" | "yellow" | "grey"), or nil for an
-- ordinary target.
function Logic.Danger(diff, class, trivial, tapped)
	local parts, sev = {}, nil
	local function add(text, s)
		parts[#parts + 1] = text
		if s == "red" or (s == "yellow" and sev ~= "red") or not sev then sev = s end
	end
	if class == "worldboss" then add("BOSS", "red")
	elseif class == "elite" or class == "rareelite" then add("ELITE", "red") end
	if not diff then add("level ??", "red")
	elseif diff >= 3 then add(("+%d levels"):format(diff), "red")
	elseif diff >= 1 then add(("+%d level%s"):format(diff, diff > 1 and "s" or ""), "yellow") end
	if tapped then add("tapped: no XP", "grey")
	elseif trivial then add("grey: no XP", "grey") end
	if #parts == 0 then return nil end
	return table.concat(parts, " · "), sev
end

-- What a kill of this kind has been worth so far.
--   m: { n, xp, time } summed over the fights seen (or nil)
--   best: the best experience per second among the levels seen (or nil)
-- Returns text, or nil with too little to go on.
function Logic.Worth(m, best)
	if not m or m.n < 1 or m.time <= 0 then return nil end
	local xp, secs = m.xp / m.n, m.time / m.n
	local text = ("~%d XP in %d s"):format(math.floor(xp + 0.5), math.floor(secs + 0.5))
	if best and best > 0 and (xp / secs) < best * 0.6 then text = text .. ", low" end
	return text
end

-- /okd report: what the fights so far say. mobs: the "#level" entries of
-- the learned table; b: seconds per activity. Returns a list of lines.
function Logic.Report(mobs, b, roarFights, fights)
	local out = {}
	local total = b.fight + b.rest + b.move + b.idle + b.dead + b.town + b.afk
	local levels = {}
	for key, m in pairs(mobs or {}) do
		if key:sub(1, 1) == "#" and m.n > 0 and m.time > 0 then
			levels[#levels + 1] = { lvl = tonumber(key:sub(2)) or 0, n = m.n, xp = m.xp / m.n, secs = m.time / m.n, rate = m.xp / m.time }
		end
	end
	table.sort(levels, function(a, c) return a.lvl < c.lvl end)
	local best
	if #levels > 0 then out[#out + 1] = "mob level: kills, XP each, seconds each, XP per second" end
	for _, l in ipairs(levels) do
		out[#out + 1] = ("  level %d: %d kills, %d XP, %d s, %.1f XP/s"):format(l.lvl, l.n, math.floor(l.xp + 0.5), math.floor(l.secs + 0.5), l.rate)
		if l.n >= 2 and (not best or l.rate > best.rate) then best = l end
	end
	if best then out[#out + 1] = ("advice: level %d mobs pay best so far (%.1f XP/s)."):format(best.lvl, best.rate) end
	if total > 300 then
		if b.rest < total * 0.02 and b.idle > total * 0.3 then
			out[#out + 1] = "advice: you stand a lot and never eat or drink. Alt + key rests faster than waiting."
		end
	end
	if fights and fights >= 4 and roarFights and roarFights > fights / 2 then
		out[#out + 1] = ("advice: Demoralizing Roar in %d of %d fights. Against one mob it delays Maul; skip it."):format(roarFights, fights)
	end
	return out
end

-- How much a heal restores, read from its tooltip text: "84 to 98" gives
-- the middle, plus half of "another 98 over"; else the first number.
-- Returns nil when the text has no number.
function Logic.HealAmount(desc)
	if type(desc) ~= "string" then return nil end
	desc = desc:gsub("(%d),(%d)", "%1%2")
	local a, b = desc:match("(%d+) to (%d+)")
	local amount
	if a then
		amount = (tonumber(a) + tonumber(b)) / 2
		local more = desc:match("another (%d+)")
		if more then amount = amount + tonumber(more) / 2 end
	else
		local n = desc:match("(%d+)")
		amount = n and tonumber(n) or nil
	end
	return amount
end

-- What to fetch in town. worst: the lowest durability of the gear in
-- percent, or nil.
function Logic.Supplies(hasFood, hasWater, worst, hasPotion, freeSlots)
	local t = {}
	if not hasFood then t[#t + 1] = "no food" end
	if not hasWater then t[#t + 1] = "no water" end
	if hasPotion == false then t[#t + 1] = "no healing potion" end
	if worst and worst < 20 then t[#t + 1] = "repair" end
	if freeSlots and freeSlots <= 2 then t[#t + 1] = "bags full" end
	if #t > 0 then return table.concat(t, " · ") end
end

---------------------------------------------------------------------------
-- Macros
---------------------------------------------------------------------------

-- Join lines; while the text is over the limit, drop the line with the
-- highest priority number (the least needed). lines: { {text, prio}, ... }
-- lines: { text, priority [, shorter text, its priority] }. Over the limit,
-- the cheapest step goes first: drop the line with the highest priority
-- number, or swap a line for its shorter form when that ranks higher (a
-- tie swaps, since a shorter line keeps more of the macro). Once it fits,
-- dropped lines that would still fit come back (the greedy drop can take
-- out more than needed). Text is never cut inside a line: with only
-- priority 1 lines left, the last one goes.
local function fit(lines)
	local limit = Logic.MACRO_LIMIT
	for i = 1, #lines do lines[i].at = i end
	local dropped = {}
	local function join(t)
		local parts = {}
		for i = 1, #t do parts[i] = t[i][1] end
		return table.concat(parts, "\n")
	end
	while #join(lines) > limit do
		local worst, at, swap = 1, nil, false
		for i = 1, #lines do
			local l = lines[i]
			if l[2] > worst then worst, at, swap = l[2], i, false end
			if l[3] and l[4] >= worst and l[4] > 1 then worst, at, swap = l[4], i, true end
		end
		if not at then
			if #lines <= 1 then return lines[1] and lines[1][1]:sub(1, limit) or "" end
			at = #lines
		end
		if swap then
			local l = lines[at]
			lines[at] = { l[3], l[2], at = l.at }
		else
			dropped[#dropped + 1] = table.remove(lines, at)
		end
	end
	-- give back what fits, the most important first
	table.sort(dropped, function(a, b) return a[2] < b[2] or a[2] == b[2] and a.at < b.at end)
	for _, d in ipairs(dropped) do
		local trial = {}
		local placed = false
		for i = 1, #lines do
			if not placed and lines[i].at > d.at then trial[#trial + 1] = d placed = true end
			trial[#trial + 1] = lines[i]
		end
		if not placed then trial[#trial + 1] = d end
		if #join(trial) <= limit then lines = trial end
	end
	return join(lines)
end

-- A spell name as a macro wants it: one that ends in a bracket needs "()"
-- after it, or the bracket is read as a rank.
local function M(name)
	if name:sub(-1) == ")" then return name .. "()" end
	return name
end

Logic.Fit = fit

local function seq(prefix, reset, list)
	if #list == 1 then return ("/cast %s%s"):format(prefix, M(list[1])) end
	local names = {}
	for i = 1, #list do names[i] = M(list[i]) end
	return ("/castsequence %sreset=%s %s"):format(prefix, reset, table.concat(names, ", "))
end

-- A /castsequence remembers, by its text, the spell (the rank) each name
-- stood for when the sequence first ran, and moves on when that spell goes
-- off. WoW: Forever keeps every rank as a spell of its own, and a name casts
-- the highest. After the trainer the sequence cast the new rank, never saw
-- the old one go off and stayed on its first step until a /reload: at level
-- 16 F cast Moonfire five to seven times in a row and never took bear form
-- (log of 10.12.2026, after Moonfire rank 3).
-- So a sequence whose spells changed rank gets text the client has not seen
-- yet: the same line with some of the spaces after its commas left out (the
-- client trims the names, and the line only gets shorter). memo keeps, per
-- line, which spacing stood for which ranks, so the ranks of today keep
-- their spacing and an old spacing is never used for new ranks.
-- idOf(name): the id of the highest rank learned, or nil. Pure.
local function seqNames(line)
	local out = {}
	local body = line:gsub("^/castsequence%s*", "")
	for clause in body:gmatch("[^;]+") do
		clause = clause:gsub("%b[]", ""):gsub("reset=%S+", "")
		for name in clause:gmatch("[^,]+") do
			name = name:match("^%s*!?(.-)%s*$")
			-- a name that ends in ")" is written with "()" after it (M):
			-- "Faerie Fire (Feral)()"; the spellbook knows it without
			name = name:gsub("%(%)$", "")
			if name ~= "" and name ~= "null" then out[#out + 1] = name end
		end
	end
	return out
end

-- the separators of a line spaced by variant v, a number in base 3 over
-- its first five ", ": 0 keeps ", ", 1 makes ",", 2 makes ",  " (one
-- character longer, used only while the macro stays within 255)
local function spaced(line, v)
	local i = 0
	return (line:gsub(", ", function()
		i = i + 1
		if i > 5 then return ", " end
		local d = math.floor(v / 3 ^ (i - 1)) % 3
		return (d == 1 and ",") or (d == 2 and ",  ") or ", "
	end))
end

-- the variants of a line with k separators, those that add no character
-- first; variant 0 (the text as built) first of all
local order = {}
local function variants(k)
	k = math.min(k, 5)
	if order[k] then return order[k] end
	local t = {}
	for v = 0, 3 ^ k - 1 do
		local twos, x = 0, v
		for _ = 1, k do
			if x % 3 == 2 then twos = twos + 1 end
			x = math.floor(x / 3)
		end
		t[#t + 1] = { v, twos }
	end
	table.sort(t, function(p, q) if p[2] ~= q[2] then return p[2] < q[2] end return p[1] < q[1] end)
	order[k] = t
	return t
end

-- Returns the text, and true when a line had no spacing left that the
-- client has not seen with other ranks (then only a /reload helps).
function Logic.Respace(text, idOf, memo)
	if type(text) ~= "string" or not text:find("/castsequence", 1, true) then return text end
	local lines = {}
	for line in (text .. "\n"):gmatch("([^\n]*)\n") do lines[#lines + 1] = line end
	local total, stuck = #text, false
	for i, line in ipairs(lines) do
		if line:sub(1, 13) == "/castsequence" and line:find(", ", 1, true) then
			local sig = {}
			for _, n in ipairs(seqNames(line)) do sig[#sig + 1] = tostring(idOf(n) or "-") end
			sig = table.concat(sig, ",")
			local seen = memo[line]
			local v
			if not seen then
				memo[line] = { [0] = sig }
				v = 0
			else
				local _, k = line:gsub(", ", "")
				local list = variants(k)
				for _, c in ipairs(list) do
					if seen[c[1]] == sig then v = c[1] break end
				end
				if not v then
					for _, c in ipairs(list) do
						if seen[c[1]] == nil and total + c[2] <= 255 then v, seen[c[1]] = c[1], sig break end
					end
				end
				if not v then v, stuck = 0, true end
			end
			local new = spaced(line, v)
			total = total + #new - #line
			lines[i] = new
		end
	end
	return table.concat(lines, "\n"), stuck
end

-- known: spell key -> true; N: spell key -> name on this client;
-- forms: { B = index, C = index, T = index } of the stance bar;
-- mode: Logic.Mode's answer.
-- items: { food = id, water = id } from the bags, or nil.
-- Returns { fight, heal, cc, behind }: the key's macro and the macros of
-- the Shift, Alt and Ctrl keys.
function Logic.BuildMacros(known, N, forms, mode, cfg, items)
	local B, C, T = forms.B, forms.C, forms.T
	items = items or {}
	local bearName = known.direbear and N.direbear or N.bear
	local TARGET = "/targetenemy [noharm][dead]"

	-- Mana is secret, so the addon proves a lower bound from the spells the
	-- game says can be cast (items.mana.lb), then kept as an estimate that
	-- errs low (items.mana.est). room(extra): the estimate covers `extra` and
	-- still the form. Without any mana information there is no limit.
	local function room(extra)
		local m = items.mana
		if not m then return true end
		-- no readable costs: nothing to go by, no limit
		if not m.cost.form or not m.est then return true end
		-- Only proven low mana limits: while every spell can still be cast
		-- (no upper bound), the estimate is too blind to hold anything back.
		if not m.ub then return true end
		return m.est >= m.cost.form + (extra or 0)
	end
	local mc = items.mana and items.mana.cost or {}

	-- Cast once per target: the second step is no spell, so the sequence
	-- waits there until the target changes.
	local function once(prefix, name)
		return ("/castsequence %sreset=target %s, null"):format(prefix, M(name))
	end

	-- One macro for the whole fight, because the key's button cannot change
	-- in combat: every line names the form it is for, and the client skips
	-- the lines that do not fit. Priorities (higher goes first when the text
	-- is over 255 characters) keep what matters.
	local L = { { TARGET, 1 } }
	local bitePrefix, biteLine, bossLine, dryLine
	local F = (mode == "cat" and C) or (mode == "bear" and B) or nil
	local formName = F and (mode == "cat" and N.cat or bearName)
	if F then
		local inForm = ("[form:%d] "):format(F)
		-- a cat's Claw starts the swing by itself, so for the cat this line is
		-- the first to go when space runs out; Maul (queued on the next
		-- swing) needs it, so the bear keeps it
		L[#L + 1] = { mode == "cat" and "/startattack [nostealth]" or "/startattack", mode == "cat" and 4 or 1 }
		-- Caster form. Out of combat: Wrath from range. Once the mob is
		-- coming: Rejuvenation on yourself, Moonfire, then the form.
		local hotOk = cfg.prehot and known.rejuv and room((mc.wrath or 0) + (mc.rejuv or 0) + (known.moonfire and mc.moonfire or 0))
		local moonOk = known.moonfire and room((mc.wrath or 0) + (mc.moonfire or 0))
		-- A cat that went bear in the fight (the emergency key, or Shift +
		-- it): F hits there too, Swipe (Maul before Swipe is learned). It
		-- shares the Wrath line to save characters; the forms shut each
		-- other out, so a Swipe with no rage stops nothing that could run.
		local tookMoon = false
		local bearHit = (mode == "cat" and B and known.bear and (known.swipe or known.maul))
			and ("[form:%d] %s"):format(B, known.swipe and N.swipe or ("!" .. N.maul)) or nil
		if cfg.pull and known.wrath and room(mc.wrath or 0) then
			L[#L + 1] = { "/cast [noform,nocombat,harm] " .. N.wrath .. (bearHit and ("; " .. bearHit) or ""), 2 }
			-- The bear's hit takes the place of Moonfire on the way back into
			-- the form: ten characters, and the cat is there a second sooner.
			if bearHit then moonOk, tookMoon = false, true end
			bearHit = nil
			-- In combat and out of form: Rejuvenation and Moonfire once per
			-- target, then the form. The form is in the list twice, so
			-- that after healing in a fight the next presses go straight
			-- back into it.
			local back = (", " .. formName):rep(2)
			local hot = hotOk
			if hot and items.selfcast then
				-- with the game's auto self cast on, a heal cast with an enemy
				-- targeted lands on you, so one sequence does it all
				-- when space runs out the form goes in once instead of twice,
				-- which keeps the Wrath pull in the macro
				-- (with the bear's hit on F: "reset=5", five characters shorter;
				-- as a cat this line is not in use, so it starts over anyway)
				local head = ("/castsequence [noform,combat] reset=%s %s%s"):format(tookMoon and "5" or "target", N.rejuv,
					moonOk and (", " .. N.moonfire) or "")
				L[#L + 1] = { head .. back, 1, head .. ", " .. formName, 3 }
			else
				if hot then
					L[#L + 1] = { ("/castsequence [noform,combat,@player] reset=target %s, null"):format(N.rejuv), 5 }
				end
				if moonOk then
					local head = ("/castsequence [noform,combat] reset=target %s"):format(N.moonfire)
					L[#L + 1] = { head .. back, 1, head .. ", " .. formName, 3 }
				else
					L[#L + 1] = { "/cast [noform,combat] " .. formName, 1 }
				end
			end
		else
			L[#L + 1] = { "/cast [noform,harm,nodead] " .. formName, 1 }
		end
		if bearHit then L[#L + 1] = { "/cast " .. bearHit, 2 } end
		if mode == "bear" then
			-- The client stops a macro at the first spell that fails: one on
			-- cooldown (Enrage) or out of range (Feral Charge next to the
			-- mob) would keep Maul from ever being queued, so neither is on
			-- F. A spell that cannot be used (no rage, not learned, a false
			-- [condition]) is skipped and does not stop the macro.
			-- Faerie Fire once per target first (after Maul it never came: Maul
			-- without rage stops the macro), Demoralizing Roar (off by default:
			-- it costs the first Maul), Maul.
			if known.ff then L[#L + 1] = { once(inForm, N.ff), 2 } end
			if cfg.roar and known.roar then L[#L + 1] = { once(inForm, N.roar), 4 } end
			if known.maul then L[#L + 1] = { "/cast " .. inForm .. "!" .. N.maul, 1 } end
		elseif known.claw then
			-- Cat: a line whose [condition] is false, or whose spell cannot
			-- be used (no energy), is skipped. A spell on cooldown or out
			-- of range is tried, fails and stops the macro, so Feral Charge
			-- (too close in melee) is not on F. Pounce from stealth, then the
			-- builder-finisher sequence, then Shifting Power.
			local nos = ("[form:%d,nostealth] "):format(F)
			if known.pounce then L[#L + 1] = { ("/cast [form:%d,stealth] %s"):format(F, M(N.pounce)), 6 } end
			-- Faerie Fire opens the sequence, and the sequence runs two rounds
			-- of builders and a finisher before it starts over, so Faerie Fire
			-- comes once a fight (it lasts 40 s) instead of every round. In
			-- 0.29.2 it was a line after the sequence, on the idea that a spell
			-- without energy is skipped: it is not, the client stops on "not
			-- enough energy", and Faerie Fire was never cast (reported 20.11.).
			-- Short of space: one round.
			local round = {}
			for _ = 1, (known.rake or known.fb or known.rip) and 3 or 1 do round[#round + 1] = N.claw end
			-- Finishers: Rip first (the bleed runs while the next combo points
			-- build), then Ferocious Bite to end the fight; with one of them
			-- known, that one both times.
			local fin1 = (known.rip and N.rip) or (known.fb and N.fb) or nil
			local fin2 = (known.fb and N.fb) or fin1
			local fin = fin1
			if fin then round[#round + 1] = fin end
			-- per round the Claws before its finisher: { 2, 3 } is Rake and two
			-- Claws (3 combo points) for Rip, then three Claws for the Bite.
			-- The log of 22.11. showed the Bite with only two Claws behind it.
			local function build(claws, first)
				local t = {}
				if known.ff then t[#t + 1] = N.ff end
				if known.rake then t[#t + 1] = N.rake end
				for r, n in ipairs(claws) do
					for _ = 1, n do t[#t + 1] = N.claw end
					if fin then t[#t + 1] = (r == 1) and (first or fin1) or fin2 end
				end
				return t
			end
			local c = #round - (fin and 1 or 0)
			local long = seq(inForm, "target", build(fin and { c, c } or { c }))
			-- short of space: a Claw fewer before Rip (Rake gives its combo
			-- point), and a Claw fewer before the Bite only if that is too long
			local short = seq(inForm, "target", build(fin and { math.max(1, c - 1), c } or { math.max(1, c - 1) }))
			if #short > 120 then short = seq(inForm, "target", build(fin and { math.max(1, c - 1), math.max(1, c - 1) } or { 1 })) end
			L[#L + 1] = { long, 1, short, 3 }
			-- The other plan, for the comparison in the log (owner, 29.11.,
			-- from the logs of 0.39.0): more combo points. Rip went out on
			-- 2.5 points on average (70 casts), the Bite on 3: a Claw that
			-- misses or is dodged still moves the sequence on. So one Claw
			-- more before each finisher, and no Faerie Fire to make the room
			-- (it is a GCD with no damage of its own; the pull from range
			-- goes with it). Core takes turns between the two on ordinary
			-- mobs and notes which one ran; the analyser compares the damage
			-- per second and the points each finisher got. Every other line
			-- of F is the same in both.
			if known.rip and known.fb and known.rake then
				bitePrefix = "/castsequence " .. inForm
				local t = { N.rake }
				for _ = 1, 3 do t[#t + 1] = N.claw end
				t[#t + 1] = N.rip
				for _ = 1, 4 do t[#t + 1] = N.claw end
				t[#t + 1] = N.fb
				biteLine = seq(inForm, "target", t)
			end
			-- Against an elite or a boss (0.48.0, the level 60 simulator in
			-- tools/sim/feral.py): a short loop that keeps both bleeds up,
			-- Faerie Fire, Rake, three Claws, Rip, and no Bite. In front of a
			-- boss it did 93 % of the best priority against 89 % for the
			-- long sequence above; an elite died 2 % sooner. Core picks it
			-- before the pull by the target's classification.
			if known.rip and known.rake then
				bitePrefix = "/castsequence " .. inForm
				local t = {}
				if known.ff then t[#t + 1] = N.ff end
				t[#t + 1] = N.rake
				for _ = 1, 3 do t[#t + 1] = N.claw end
				t[#t + 1] = N.rip
				-- and a Claw after it: a press with the sequence on Rip and no
				-- combo points (spent by Ctrl+F's Rip) builds one instead of
				-- doing nothing (review of 0.48.0)
				bossLine = seq(inForm, "target", t) .. ("\n/cast %s%s"):format(inForm, N.claw)
			end
			-- Against a mob that cannot bleed (0.52.0): Rip did nothing in
			-- 33 casts on skeletons and elementals in the logs of 0.50.0, and
			-- Rake only its first hit. Faerie Fire, four Claws, the Bite: in
			-- the simulator (feral_pvp.py --immune) such a mob dies 11-25 %
			-- sooner, the more the less health it has. Core learns which mobs they are from the damage
			-- meter, and picks this before the pull.
			if known.rip and known.rake and known.fb then
				local t = {}
				if known.ff then t[#t + 1] = N.ff end
				for _ = 1, 4 do t[#t + 1] = N.claw end
				t[#t + 1] = N.fb
				dryLine = seq(inForm, "target", t)
			end
			if cfg.shiftpower and known.shiftpower then L[#L + 1] = { "/cast " .. nos .. M(N.shiftpower), 8 } end
		end
	else
		L[#L + 1] = { "/startattack [harm]", 1 }
		-- Before the form is learned: Wrath opens from range; once the mob
		-- has aggroed (we are in combat) Rejuvenation goes on yourself, then
		-- Moonfire, and Wrath carries on (owner, 6.12.2026).
		local nukes = {}
		-- Rejuvenation only while the mana estimate covers it and a Wrath
		-- after it: the client stops a macro at the first cast that fails,
		-- so one with no mana for it would keep every damage spell from
		-- being cast. Only proven low mana (an upper bound) holds it back,
		-- as in room().
		local m = items.mana
		local manaOk = true
		if m and m.est and m.ub then manaOk = m.est >= (mc.rejuv or 0) + (mc.wrath or 0) end
		local wantHot = cfg.prehot and known.rejuv and manaOk
		local open = cfg.pull and known.wrath and (known.moonfire or wantHot)
		-- in the sequence itself Rejuvenation needs the combat condition,
		-- which only the opener line makes safe
		local hot = wantHot and (open or not items.selfcast)
		if open then L[#L + 1] = { "/cast [noform,nocombat,harm] " .. N.wrath, 2 } end
		if hot then
			if items.selfcast then
				-- with the game's auto self cast on, a heal cast with an
				-- enemy targeted lands on you, so one sequence does it all
				nukes[#nukes + 1] = N.rejuv
			else
				L[#L + 1] = { ("/castsequence [noform,combat,@player] reset=target/combat %s, null"):format(N.rejuv), 3 }
			end
		end
		if known.moonfire then nukes[#nukes + 1] = N.moonfire end
		if known.wrath then
			for _ = 1, known.moonfire and 3 or 1 do nukes[#nukes + 1] = N.wrath end
		end
		if #nukes > 0 then
			L[#L + 1] = { seq(open and "[noform,combat] " or "[noform] ", "target/combat", nukes), 1 }
		end
	end
	local fight = fit(L)
	-- the fight macro with its builder-finisher sequence swapped for another
	local function swapSeq(other)
		if not other then return nil end
		local t, n = {}, 0
		for line in fight:gmatch("[^\n]+") do
			if line:sub(1, #bitePrefix) == bitePrefix then line, n = other, n + 1 end
			t[#t + 1] = line
		end
		local text = table.concat(t, "\n")
		if n == 1 and #text <= Logic.MACRO_LIMIT then return text end
	end
	local fightBite = swapSeq(biteLine)

	-- A mob well under your level dies before Rip has done its work (the
	-- log of 25.12.2026: about 110 damage a Rip against 310 a Bite, fights
	-- of 10 s): the same sequence ending in the Bite where Rip stood. Core
	-- picks it before the pull by the target's level.
	local function weaken(text)
		if not (text and known.rip and known.fb) then return nil end
		local t, n = {}, 0
		for line in text:gmatch("[^\n]+") do
			local at = line:sub(1, 13) == "/castsequence" and line:find(", " .. M(N.rip), 1, true)
			if at then line, n = line:sub(1, at - 1) .. ", " .. M(N.fb), n + 1 end
			t[#t + 1] = line
		end
		local made = table.concat(t, "\n")
		if n == 1 and #made <= Logic.MACRO_LIMIT then return made end
	end

	local out = { fight = fight, fightBite = fightBite, fightBoss = swapSeq(bossLine), fightDry = swapSeq(dryLine),
		fightWeak = mode == "cat" and weaken(fight) or nil }

	-- A bear against a mob well under its level: the same macro without
	-- Rejuvenation before the form. In the log of 8.12. (level 10-11, mobs
	-- of 7 and 8, one attacker) the fights that began in caster form took
	-- 12.1 s against 7.7 s as a bear from the start, with three hits taken
	-- either way: the heal costs a global cooldown and mana and heals
	-- next to nothing. Core picks this text before the pull, by the
	-- target's level; Moonfire stays, its damage runs under the Mauls.
	if F and mode == "bear" and (known.bear or known.direbear) and cfg.prehot and not cfg.easyBuild then
		local c2 = {}
		for k, v in pairs(cfg) do c2[k] = v end
		c2.prehot, c2.easyBuild = false, true
		local easy = Logic.BuildMacros(known, N, forms, mode, c2, items).fight
		if easy ~= fight then out.fightEasy = easy end
	end

	-- Another player as the target (owner, 6.12.2026): Pounce out of stealth
	-- (it stuns and starts a bleed; in the two plans above it is the first
	-- line to go when space runs out), no Faerie Fire, no caster pull, then
	-- Rake, Claws, Rip, Claws and the Bite. Core puts this on the key when
	-- the target is a player before the fight starts.
	-- From 0.47.0 also before Pounce (level 36; owner, 9.12.2026: the PvP
	-- chains at their best): the same chain with more combo points, a new
	-- start each fight, Faerie Fire first against a class that stealths.
	-- The main druid (level 33) had no PvP chain at all before.
	-- A cat before Rake and Ferocious Bite (levels 20-23; 0.50.0): it had no
	-- chain against a player at all and fought one with the mob macro,
	-- Wrath from caster form first. Three Claws, Rip, four Claws, Rip.
	local pvpBase = biteLine
	if not pvpBase and mode == "cat" and F and known.claw and known.rip then
		local t = {}
		for _ = 1, 3 do t[#t + 1] = N.claw end
		t[#t + 1] = N.rip
		for _ = 1, 4 do t[#t + 1] = N.claw end
		t[#t + 1] = known.fb and N.fb or N.rip
		pvpBase = seq(("[form:%d] "):format(F), "target", t)
	elseif pvpBase and F then
		-- With Rake, Rip and the Bite (0.51.0): Rake again after Rip and
		-- three Claws, in place of four Claws. Rake lasts 9 s and the second
		-- one comes about as the first runs out. The simulator
		-- (tools/sim/feral_pvp.py, numbers from the owner's log of
		-- 17.12.2026) killed a player 1-8 % sooner with it at the healths
		-- tried, in reach all the time or not. The Bite in Rip's place did
		-- better still on a target with little health (by about a tenth at
		-- 800), but on guessed Rip and Bite numbers; Rip stays by choice:
		-- it goes on while he runs and keeps him from stealthing.
		pvpBase = seq(("[form:%d] "):format(F), "target",
			{ N.rake, N.claw, N.claw, N.claw, N.rip, N.rake, N.claw, N.claw, N.claw, N.fb })
	end
	if mode == "cat" and F and pvpBase then
		-- reset=target/combat: against a player the same target can start a
		-- new fight (a vanish, a duel again) and the sequence starts over
		local pvpLine = pvpBase:gsub("reset=target ", "reset=target/combat ", 1)
		-- [nostealth] (owner left it to us, 6.12.2026): with too little
		-- energy for Pounce (50; Rake 40) the sequence would Rake or Faerie
		-- Fire out of our own stealth. Now a press in stealth is Pounce only;
		-- Pounce breaks stealth and the next press starts the sequence.
		-- Before Pounce the press in stealth opens with the chain (Rake or
		-- Faerie Fire from the front; Ravage from behind stays on Ctrl+F).
		local formCond = ("[form:%d]"):format(F)
		local at = known.pounce and pvpLine:find(formCond, 1, true)
		if at then
			pvpLine = pvpLine:sub(1, at - 1) .. ("[form:%d,nostealth]"):format(F) .. pvpLine:sub(at + #formCond)
		end
		-- A cat that went bear in the duel (0.51.0; Alt+F for Bash): F hits
		-- there too, with Maul. Without it the key was dead as a bear. In
		-- one line with Pounce, which saves the room; left out where the
		-- names are too long.
		local stealthPounce = known.pounce and ("[form:%d,stealth] %s"):format(F, M(N.pounce))
		local bearMaul = B and known.maul and ("[form:%d] !%s"):format(B, N.maul)
		local function whole(t, noRip)
			return (not known.pounce or t:find(N.pounce, 1, true)) and (not known.fb or t:find(N.fb, 1, true)) and (noRip or t:find(N.rip, 1, true)) and t:find("/castsequence", 1, true)
				and (not known.pounce or t:find(",nostealth]", 1, true))
				and #t <= Logic.MACRO_LIMIT
		end
		-- a fresh list each time: fit() takes lines out of the one it gets
		local function chain(line, noRip)
			local function with(maul)
				local v = { { TARGET, 1 }, { "/cast [noform,harm,nodead] " .. formName, 2 } }
				local c = {}
				if maul then c[1] = bearMaul end
				if stealthPounce then c[#c + 1] = stealthPounce end
				if #c > 0 then v[#v + 1] = { "/cast " .. table.concat(c, "; "), 1 } end
				v[#v + 1] = { line, 1 }
				local t = fit(v)
				-- Maul must not push the way into the cat out
				if whole(t, noRip) and (not maul or t:find("[noform,harm,nodead]", 1, true)) then return t end
			end
			return (bearMaul and with(true)) or with(false)
		end
		out.pvp = chain(pvpLine)
		-- Against cloth (mage, priest, warlock; 0.52.0): Rake, three Claws,
		-- the Bite, over and over. Ferocious Bite is held back by armour and
		-- Rip is not, so on cloth the Bite wins (in the simulator 7-14 %
		-- sooner at 800-1100 health, 2-4 % at 1500). On mail and plate the
		-- two are closer and Rip leads at high health: it stays by choice. A rogue or a druid keeps the chain
		-- with Faerie Fire and Rip, which hold them out of stealth.
		if out.pvp and known.rake and known.fb then
			local cloth = seq(known.pounce and ("[form:%d,nostealth] "):format(F) or ("[form:%d] "):format(F), "target/combat",
				{ N.rake, N.claw, N.claw, N.claw, N.fb })
			out.pvpCloth = chain(cloth, true)
		end
		-- Against a class that stealths (rogue, druid; owner, 6.12.2026):
		-- Faerie Fire first in the sequence, as the rogue's opener does
		-- with its bleeds: it shows the target if it vanishes and it does
		-- not break our own stealth, because Pounce comes before it.
		if out.pvp and known.ff then
			local withFF = pvpLine:gsub("reset=target/combat ", function(m) return m .. M(N.ff) .. ", " end, 1)
			local t2 = chain(withFF)
			if t2 and t2:find(N.ff, 1, true) then out.pvpStealth = t2 end
		end
	end

	-- The bear against another player (0.49.0; owner, 12.12.2026: "PvP
	-- stun locks and interrupts first"). The log of 11.12. had a bear
	-- fight a level 21 player for 86 s on the mob macro: Rejuvenation,
	-- Moonfire and Wrath in caster form before the bear, and never a Bash.
	-- A player does not walk into a pull, so no caster opener: the bear at
	-- once, Faerie Fire once (a rogue or druid cannot stealth again under
	-- it), Maul. Bash is NOT on F (owner, 12.12. afternoon: "do not use
	-- Bash in the macro by yourself, recommend when to use it"): it stays
	-- on Alt+F, and the HUD names it when the target casts (CASTING!) or,
	-- against a melee player, when it is ready (STUN!). The log says "p".
	if mode == "bear" and B and (known.bear or known.direbear) and known.maul then
		local inBear = ("[form:%d] "):format(B)
		local v = {
			{ TARGET, 1 },
			{ "/startattack [harm,nodead]", 1 },
			{ "/cast [noform,harm,nodead] " .. bearName, 1 },
		}
		if known.ff then v[#v + 1] = { ("/castsequence %sreset=target/combat %s, null"):format(inBear, M(N.ff)), 3 } end
		if cfg.roar and known.roar then v[#v + 1] = { ("/castsequence %sreset=target/combat %s, null"):format(inBear, M(N.roar)), 4 } end
		v[#v + 1] = { "/cast " .. inBear .. "!" .. N.maul, 1 }
		local t = fit(v)
		if t:find(N.maul, 1, true) and t:find(bearName, 1, true) and #t <= Logic.MACRO_LIMIT then out.pvp = t end
	end

	-- A pull from Prowl (0.61.0; owner, 25.12.2026: "take the opening
	-- Pounce into account in the cat's chain"). On the mob macro Pounce is
	-- the first line to be dropped for room, so from level 36 F in Prowl
	-- cast Faerie Fire. Core puts this on the key while you prowl: Pounce
	-- alone in stealth, then the chain without Faerie Fire. No caster lines,
	-- you are a cat already.
	if F and mode == "cat" and known.pounce and known.claw then
		local t = {}
		if known.rake then t[#t + 1] = N.rake end
		t[#t + 1], t[#t + 2] = N.claw, N.claw
		if known.rip then t[#t + 1] = N.rip end
		for _ = 1, 3 do t[#t + 1] = N.claw end
		if known.fb then t[#t + 1] = N.fb end
		local first = ("[form:%d,stealth] %s"):format(F, M(N.pounce))
		if B and (known.swipe or known.maul) then
			first = ("[form:%d] %s; "):format(B, known.swipe and N.swipe or ("!" .. N.maul)) .. first
		end
		local text = fit({ { TARGET, 1 }, { "/cast [noform,harm,nodead] " .. formName, 2 },
			{ "/cast " .. first, 1 }, { seq(("[form:%d,nostealth] "):format(F), "target", t), 1 } })
		if text:find(N.pounce, 1, true) and text:find("/castsequence", 1, true) and #text <= Logic.MACRO_LIMIT then
			out.fightProwl = text
			out.fightProwlWeak = weaken(text)
		end
	end

	-- For a mob with little health: stay in caster form and cast. It dies
	-- before it does much, and no time goes into shifting. The lines for the
	-- form keep the key working if you shift anyway.
	if F and known.wrath and room(5 * (mc.wrath or 0) + (known.moonfire and mc.moonfire or 0)) then
		local n = { { TARGET, 1 } }
		local spells = { N.wrath, N.wrath }
		if known.moonfire then spells[#spells + 1] = N.moonfire end
		spells[#spells + 1] = N.wrath
		-- if the spells did not kill it, into the form: the mob is close by now
		if formName then for _ = 1, 3 do spells[#spells + 1] = formName end end
		n[#n + 1] = { seq("[noform,harm,nodead] ", "target", spells), 1 }
		n[#n + 1] = { ("/startattack [form:%d]"):format(F), 2 }
		if mode == "bear" and known.maul then n[#n + 1] = { ("/cast [form:%d] !%s"):format(F, N.maul), 2 } end
		if mode == "cat" and known.claw then n[#n + 1] = { ("/cast [form:%d] %s"):format(F, N.claw), 2 } end
		out.nuke = fit(n)
	end

	-- Ctrl: leave the form. As a cat that knows Shred, the cat stays and it
	-- is the "I am behind the target" key: Ravage from stealth, else Shred.
	-- From 0.48.0 (the level 60 simulator, tools/sim/feral.py): with Rake
	-- and Rip known, the key behind a boss is a loop, Rake, three Shreds,
	-- Rip. Shred alone builds combo points it never spends: 75 % of the
	-- best priority against 93 % for the loop. Faerie Fire stays on F,
	-- which opens the fight with it: both keys starting on it, the second
	-- would wait out its cooldown (review of 0.48.0). F and this key share
	-- the combo points, so a finisher on F can leave this one on Rip with
	-- none. A finisher without combo points cannot be used, and the client
	-- passes over such a line, so a plain Shred after the sequence builds
	-- one and the next press is Rip (to be seen in play). reset=8 also
	-- starts it over at Rake after 8 s without a press of the key. Out of
	-- stealth only; in Prowl the press is Ravage (Shred before Ravage).
	if C and known.shred and known.rake and known.rip then
		local t = { N.rake }
		for _ = 1, 3 do t[#t + 1] = N.shred end
		t[#t + 1] = N.rip
		out.behind = fit({ { ("/cancelform [form,noform:%d]"):format(C), 1 }, { TARGET, 2 },
			{ "/startattack [harm,nostealth]", 3 },
			-- the sequence first: in Prowl its condition is false and the
			-- client goes on to the opener; out of it the opener's is false
			{ seq(("[form:%d,nostealth] "):format(C), "8/target", t), 1 },
			{ ("/cast [form:%d,nostealth] %s"):format(C, N.shred), 1 },
			{ ("/cast [form:%d,stealth] %s"):format(C, known.ravage and N.ravage or N.shred), 1 } })
		out.behindIsShred = true
		-- against a player (0.56.0): the opener or Shred only, F has the Rake
		out.behindPvp = fit({ { ("/cancelform [form,noform:%d]"):format(C), 1 }, { TARGET, 2 },
			{ known.ravage and ("/cast [form:%d,stealth] %s; [form:%d] %s"):format(C, N.ravage, C, N.shred)
				or ("/cast [form:%d] %s"):format(C, N.shred), 1 },
			-- not out of Prowl: a failed Ravage must not cost the opener
			{ "/startattack [harm,nostealth]", 1 } })
	elseif C and known.shred then
		local c = known.ravage and ("/cast [form:%d,stealth] %s; [form:%d] %s"):format(C, N.ravage, C, N.shred)
			or ("/cast [form:%d] %s"):format(C, N.shred)
		out.behind = fit({ { ("/cancelform [form,noform:%d]"):format(C), 1 }, { TARGET, 2 }, { c, 1 },
			{ "/startattack [harm]", 1 } })
		out.behindIsShred = true
	else
		out.behind = "/cancelform"
	end

	-- Shift: heal yourself, from any form. Out of combat the big heal comes
	-- first. In combat the instant one does, so that a single press already
	-- helps, and the cast heals follow on the next presses.
	if known.ht then
		local quick = {}
		if known.rejuv then quick[#quick + 1] = N.rejuv end
		if known.regrowth then quick[#quick + 1] = N.regrowth end
		quick[#quick + 1] = N.ht
		if #quick > 1 then quick[#quick + 1] = N.ht end
		local calm = { N.ht }
		if known.rejuv then calm[2] = N.rejuv end
		local e = {}
		-- In Prowl with an enemy targeted the key does nothing: a heal would
		-- leave the form and the stealth (0.54.0, the log of 0.53.0: Shift+F
		-- in Prowl behind the mob, the fight began in caster form). F or
		-- Ctrl+F opens; without a target, or out of Prowl, it heals.
		if C then e[#e + 1] = { ("/stopmacro [form:%d,stealth,harm,nodead]"):format(C), 1 } end
		-- In a fight Shift is the stun and interrupt key (0.58.0; the owner,
		-- 23.12.2026: "an interrupt key, say Shift+F, that tries to stun or
		-- otherwise stop the enemy's action"): the first press makes the
		-- bear, the next is Bash, as on Alt (which no log showed pressed
		-- once). The player presses; nothing is cast from Lua. The two keys
		-- change places in a fight: the heal that was here is on Alt, so a
		-- bear can still stun and then heal (the emergency key does not heal
		-- a bear). Out of combat both are as before. Not with /okd escape
		-- on: its roots in a fight belong to the old Shift (review of 0.58.0).
		if B and known.bash and cfg.shiftstun ~= false and not cfg.escape then
			e[#e + 1] = { ("/cast [combat,noform:%d] %s; [combat,harm,nodead] %s"):format(B, bearName, N.bash), 1 }
			e[#e + 1] = { "/stopmacro [combat]", 1 }
			e[#e + 1] = { "/cancelform [form]", 1 }
			e[#e + 1] = { seq("[nocombat,@player] ", "6", calm), 1 }
			out.healStuns = true
		else
			e[#e + 1] = { "/cancelform [form]", 1 }
			-- Optional: root the mob first (outdoors), to step away from it.
			if cfg.escape and known.roots then e[#e + 1] = { once("[harm,nodead,outdoors] ", N.roots), 2 } end
			e[#e + 1] = { seq("[combat,@player] ", "10", quick), 1 }
			e[#e + 1] = { seq("[nocombat,@player] ", "6", calm), 1 }
		end
		out.heal = fit(e)
	end

	-- Alt: stop the mob. With no live enemy and out of combat: eat and drink.
	-- Out of combat the form is always left: rooting and eating both need
	-- the caster form. In a fight, with Bash known, it is the interrupt key
	-- (owner, 26.11.: "the key changes the shape when needed and casts the
	-- skill"): the first press makes the bear, the next one is Bash, which
	-- stuns and so stops a cast. One action a press: the player presses,
	-- nothing is cast from Lua. Entangling Roots in a fight is on Shift
	-- (cfg.escape) and Nature's Grasp on the emergency key.
	-- From 0.58.0 that interrupt is on Shift and the fight's heal is here
	-- (out.healStuns, above); this is the layout with /okd shiftstun off.
	local REST = "[nocombat,noharm][nocombat,dead]"
	local c = {}
	local bash = B and known.bash
	local rest = items.food or items.water
	if known.roots then
		if bash then
			c[#c + 1] = { "/cancelform [nocombat]", 1 }
			-- Roots hold any mob. Hibernate works only on beasts and
			-- dragonkin; on anything else it fails and would stop the macro
			-- before the roots, so it is not here.
			c[#c + 1] = { "/cast [nocombat,harm,nodead] " .. N.roots, 1 }
		else
			c[#c + 1] = { "/cancelform", 1 }
			c[#c + 1] = { "/cast [harm,nodead] " .. N.roots, 1 }
		end
	elseif rest then
		c[#c + 1] = { "/cancelform [nocombat]", 1 }
	end
	if items.food then c[#c + 1] = { ("/use %s item:%d"):format(REST, items.food), 2 } end
	if items.water then c[#c + 1] = { ("/use %s item:%d"):format(REST, items.water), 2 } end
	-- Bash last: on cooldown it fails, and a failed cast stops the macro
	if bash and out.healStuns then
		-- Shift has the stun (0.58.0): the fight's heal is here, the instant
		-- one first. The form is left in a fight too.
		local quick = {}
		if known.rejuv then quick[#quick + 1] = N.rejuv end
		if known.regrowth then quick[#quick + 1] = N.regrowth end
		quick[#quick + 1] = N.ht
		if #quick > 1 then quick[#quick + 1] = N.ht end
		for i = 1, #c do
			if c[i][1] == "/cancelform [nocombat]" then c[i][1] = "/cancelform" end
		end
		if #c == 0 or c[1][1] ~= "/cancelform" then table.insert(c, 1, { "/cancelform", 1 }) end
		c[#c + 1] = { seq("[combat,@player] ", "10", quick), 1 }
	elseif bash then
		c[#c + 1] = { ("/cast [combat,noform:%d] %s; [combat,harm,nodead] %s"):format(B, bearName, N.bash), 1 }
	end
	if #c > 0 then
		out.cc = fit(c)
		-- names too long for the heal to fit: never a key that only drops
		-- the form in a fight (review of 0.58.0)
		if out.healStuns and not out.cc:find("[combat,@player]", 1, true) then
			out.cc = out.cc:gsub("^/cancelform\n", "/cancelform [nocombat]\n", 1)
		end
	end

	-- The emergency key, to be pressed again and again. (From 0.59.0 the
	-- version below is the one for a fight that starts with Nature's Grasp
	-- still cooling; with Grasp ready Core picks out.sosFirst, further down.)
	-- The client stops a
	-- macro at the first spell or item that fails, and a potion, Bash or
	-- Nature's Grasp on cooldown fails, so none of them may come before the
	-- heal: they did, and every press after the first did nothing (a death
	-- in the log of 19.11.). Now: out of the form, Rejuvenation on yourself,
	-- back into a form to run or tank (travel, cat or bear); the potion
	-- comes last. It does not use the global cooldown, so it goes in on the
	-- same press as the heal, and when it is on cooldown nothing is lost
	-- after it. Bash stays on Alt+F.
	local sos, graspLine, manaFirst, backToBear = {}, nil, false, nil
	-- Leaving the form costs mana to get back into it: only when the mana
	-- is proven to cover Rejuvenation and the form; otherwise the bear stays
	-- (and the potion) and the heal key does the healing.
	--
	-- The key is set as the fight starts and cannot change in it, so the
	-- budget counts what the pull will spend first (Wrath twice, the
	-- Rejuvenation and Moonfire before the form, the form, Faerie Fire)
	-- and then Rejuvenation, Nature's Grasp and the bear. In the log of
	-- 21.11. the pull had spent the mana: G left cat form, healed, cast
	-- Nature's Grasp, and the bear failed for mana; eight seconds in caster
	-- form with two mobs on, and a death.
	local function afford(total)
		local m = items.mana
		if not m or not m.cost.form then return true end -- no readable costs
		-- the estimate only when low mana is proven; else the most there can be
		local have = (m.ub and m.est) or m.max
		if not have then return true end
		return have >= total
	end
	local bearCost = mc.bear or mc.form or 0
	local opener = 0
	if F then
		opener = (mode == "cat" and (mc.cat or mc.form) or bearCost) + (known.ff and mc.ff or 0)
		if cfg.pull and known.wrath then
			opener = opener + 2 * (mc.wrath or 0) + (cfg.prehot and known.rejuv and mc.rejuv or 0)
				+ (known.moonfire and mc.moonfire or 0)
		end
	end
	local leave = room(mc.rejuv or 0) and (known.rejuv or known.ht)
		and afford(opener + (mc.rejuv or 0) + bearCost)
	local graspOk = afford(opener + (mc.rejuv or 0) + (mc.grasp or 0) + bearCost)
	-- One pass, not a loop: Rejuvenation on yourself (and the potion), then
	-- the BEAR, then Nature's Grasp in it (once a fight, only when it is
	-- ready as the fight starts: Core picks out.sosGrasp then; the order
	-- until 0.49.3 was Grasp before the bear) (more health and armour when they are on
	-- you; a cat or travel form only without one), then nothing more but the
	-- potion until 20 s without a press or the end of the fight. A loop
	-- came back to Nature's Grasp on its cooldown, and a failed cast stops
	-- the macro. Only a cat leaves its form here: from the bear,
	-- Rejuvenation leaves it by itself, and a later press must not drop
	-- the bear again. The potion is last: it goes in with the heal on the
	-- first press (it does not use the global cooldown).
	if leave then sos[#sos + 1] = { ("/cancelform [form:%d]"):format(C or 3), 1 } end
	local steps = {}
	if known.rejuv then
		steps[1] = N.rejuv
	else
		if known.regrowth then steps[#steps + 1] = N.regrowth end
		if known.ht then steps[#steps + 1] = N.ht end
	end
	if #steps > 0 then
		-- The bear is a line of its own after the potion (0.50.0), not a
		-- step: the sequence rests on null while /cancelform above still
		-- drops the cat on every press, so G, G, Alt+G (the cat), G left a
		-- caster and a dead key (review of 0.50.0). Now that press is the
		-- bear again. On the first press it fails on the heal's global
		-- cooldown, behind everything that had to go off.
		local stand = (not B) and ((known.cat and N.cat) or (known.travel and N.travel)) or nil
		if stand then steps[#steps + 1] = stand end
		steps[#steps + 1] = "null"
	end
	-- A bear stays a bear: leaving the form near death drops its armour,
	-- and the heal comes too slowly (the death in the log of 21.11. evening:
	-- seven gnolls on a bear, G cast Rejuvenation and Nature's Grasp out of
	-- form, dead two seconds later). In bear form G is the potion only.
	local stay = B and ("[@player,noform:%d]"):format(B) or "[@player]"
	if leave and #steps > 0 then
		local plainSeq = ("/castsequence %s reset=20/combat %s"):format(stay, table.concat(steps, ", "))
		-- Without a bear to stand in (not seen in play: both are trained at
		-- level 10) Nature's Grasp stays in the sequence, after the heal.
		if known.grasp and graspOk and not B then
			local g = {}
			for i, v in ipairs(steps) do
				g[#g + 1] = v
				if i == 1 then g[#g + 1] = N.grasp end
			end
			graspLine = ("/castsequence %s reset=20/combat %s"):format(stay, table.concat(g, ", "))
		end
		sos[#sos + 1] = { plainSeq, 1, nil, nil, grasp = graspLine }
		if B then backToBear = ("/cast [noform] %s"):format(bearName) end
	elseif B then
		-- no mana to leave: stay a bear, a cat goes straight into the bear
		-- (one shift, more armour and health), or back into it from caster.
		-- Short of mana, a mana potion comes first, once (it does not use the
		-- global cooldown, so the bear follows on the same press): without
		-- mana the bear fails, and a failed cast stops the macro.
		local cat = C and ("[form:%d]"):format(C) or ""
		if items.manaPotion then
			-- once a fight: on later presses the potion is on its cooldown,
			-- and a failed use would stop the bear behind it
			sos[#sos + 1] = { ("/castsequence [combat] reset=combat item:%d, null"):format(items.manaPotion), 1 }
			manaFirst = true
		end
		sos[#sos + 1] = { ("/cast %s[noform] %s"):format(cat, bearName), 1 }
	end
	-- the healing potion last; potions share a cooldown, so not after a
	-- mana potion (Core leaves out a potion still cooling as a fight starts)
	if items.potion and not manaFirst then sos[#sos + 1] = { ("/use [combat] item:%d"):format(items.potion), 1 } end
	local plain, with = {}, {}
	local bearAt = backToBear and #sos + 1
	-- Nature's Grasp is cast IN the bear, as the key's last line, on every
	-- path (0.50.0). Forever's Nature's Grasp is "castable while
	-- shapeshifted" (its tooltip) and roots the next one to hit, every time
	-- (35 % in Classic). The owner, 13.12.: "Nature's Grasp does not go off
	-- from G", and 15.12.: "G as a feral still does not root". Until 0.49.3
	-- it sat in the caster sequence (Rejuvenation, Nature's Grasp, the bear)
	-- and was held to a budget of the whole caster pull, both heals, Grasp
	-- and the bear against the most mana there can be: 825 for a level 22
	-- cat with 600 to 700 mana, so G never had it. The budget guarded the
	-- bear behind Grasp (the death of 21.11.: caster form, no mana for the
	-- bear). With the bear first that cannot happen: Grasp is the last
	-- line, and a last line that fails stops nothing. So only mana proven
	-- short of the bear and Grasp holds it back.
	-- It is a sequence that rests on null: once a fight, and no error on
	-- every later press. With it the healing potion is once a fight as well
	-- (a potion on its cooldown fails and stops the macro before Grasp;
	-- review of 0.49.3).
	-- (0.55.3: no mana gate. The log of 20.12. had G go to the bear twice
	-- and the second time die without Grasp: the mana estimate said "short"
	-- and the line was left out of the macro. The line is the last one, so
	-- a Grasp the mana cannot pay for fails without stopping anything.)
	local bearGrasp = known.grasp and B
		and ("/castsequence [combat,form:%d] reset=combat %s, null"):format(B, N.grasp)
	for i = 1, #sos do
		plain[i] = { sos[i][1], sos[i][2] }
		local l = sos[i].grasp or sos[i][1]
		-- with the bear behind it the potion is once a fight in the plain
		-- key too: on its cooldown it would stop the key before the bear
		if backToBear and items.potion and l == ("/use [combat] item:%d"):format(items.potion) then
			plain[i][1] = ("/castsequence [combat] reset=combat item:%d, null"):format(items.potion)
		end
		if bearGrasp and items.potion and l == ("/use [combat] item:%d"):format(items.potion) then
			l = ("/castsequence [combat] reset=combat item:%d, null"):format(items.potion)
		end
		with[i] = { l, sos[i][2] }
	end
	if bearAt then
		plain[bearAt] = { backToBear, 1 }
		with[bearAt] = { backToBear, 1 }
	end
	if bearGrasp then with[#with + 1] = { bearGrasp, 2 } end
	out.sos = fit(plain)
	-- Nature's Grasp FIRST (0.59.0; the owner, 23.12.2026: "Nature's Grasp
	-- still does not work reliably"). As the key's last line a cat reached it
	-- on the third step, three seconds in: Rejuvenation, the bear, Grasp. The
	-- log of that morning, Arathi Basin: three fights with G pressed, dead in
	-- each before the third step. Asked, the owner chose: Grasp on the first
	-- press, in the form you are in (Forever casts it shapeshifted), then
	-- straight into the bear; no Rejuvenation on this key (the fight's heal
	-- is on Alt with the key, 0.58.0, and the potion is here). A first line
	-- that fails stops the key, so Core picks this version only when Grasp is
	-- ready as the fight starts; the sequence rests on null after its one
	-- cast. The potion is before the bear: it does not use the global
	-- cooldown, the bear after Grasp does and fails last on that press.
	-- Not with mana proven short of Grasp and the bear together (Grasp
	-- would take the bear's mana: the old key gives the bear first, and its
	-- mana potion), and not for a caster, who was not asked (review of
	-- 0.59.0). Grasp cast from your own bar in the fight, before this key,
	-- leaves this first line failing for that fight: Shift with the key is
	-- the bear then, and /okd graspfirst off keeps Grasp last.
	if bearGrasp and not manaFirst and mode ~= "caster" and afford((mc.grasp or 0) + bearCost) then
		local f = { { ("/castsequence [combat] reset=combat %s, null"):format(N.grasp), 1 } }
		if items.potion then f[#f + 1] = { ("/castsequence [combat] reset=combat item:%d, null"):format(items.potion), 2 } end
		f[#f + 1] = { ("/cast [noform:%d] %s"):format(B, bearName), 1 }
		local t = fit(f)
		if t:find(N.grasp, 1, true) and t:find(bearName, 1, true) then out.sosFirst = t end
	end
	if graspLine or bearGrasp then
		-- only if Nature's Grasp is still in it (long spell names can push
		-- it out): else Core would keep it off the run key as well
		local t = fit(with)
		if t:find(N.grasp, 1, true) then out.sosGrasp = t end
	end

	-- Shift + emergency key: break free. Entering a form removes roots and
	-- slows. WoW: Forever has no powershifting (shifting into the form you
	-- are in), so the key swaps: cat to bear, bear to cat, caster form into
	-- the fighting form. Ctrl + emergency key brings you back to caster
	-- form (with Feral Charge on it, the heal key does).
	if F then
		-- in the fighting form the other one, anywhere else (caster, water,
		-- travel) the fighting form: "/cast [form:3] Bear Form; Cat Form"
		if C and B and known.cat then
			-- In a fight it is one way, into the bear: pressed 69 times in one
			-- fight on 24.11. the swap went bear, cat, bear. Out of a fight it
			-- swaps as before. Back to the cat in a fight: Alt + emergency key.
			local inFight = (formName == N.cat) and C or B
			local other = (formName == N.cat) and bearName or N.cat
			-- As a bear in a fight the key hits: Swipe (Maul before Swipe is
			-- learned). F is built for the cat and only swings there.
			local hit = (known.swipe and N.swipe) or (known.maul and ("!" .. N.maul)) or nil
			out.free = "/startattack [combat]\n" .. ("/cast [combat,noform:%d] %s; %s[nocombat,form:%d] %s; [nocombat] %s"):format(
				B, bearName, hit and ("[combat] " .. hit .. "; ") or "", inFight, other, formName)
			-- and Maul with the rage Swipe leaves: it goes with the next
			-- swing and takes no global cooldown. Last, so no rage stops nothing.
			if known.swipe and known.maul then
				out.free = out.free .. ("\n/cast [combat,form:%d] !%s"):format(B, N.maul)
			end
		else
			out.free = "/cast " .. formName
		end
	end

	-- Ctrl + emergency key: hide before going away. Shadowmeld (night elf)
	-- holds while you stand still; Prowl as a cat otherwise.
	-- In a fight, with Feral Charge learned (a talent, from level 20), the
	-- key charges in the form you are in (0.51.0), as Ctrl + emergency key
	-- is the interrupt of the other classes. The bear's (5 rage, 8-25 yd,
	-- 15 s) stops a cast and roots for 4 s; the cat's (free, 8-25 yd, 30 s)
	-- leaps behind the target. From any other form, and for a cat without
	-- its own, the bear comes first. Bash stays on Alt+F: in one macro the
	-- one out of its range would stop the other. Without the talent the
	-- key leaves the form in a fight, as before.
	local charge = B and (known.bear or known.direbear) and known.chargeBear
	local leap = charge and C and known.charge and N.charge ~= N.chargeBear
	local function hideKey(fights, short)
		if known.shadowmeld then
			return (fights and "/cancelform [form,nocombat]" or "/cancelform [form]") .. "\n/cast [nocombat] " .. N.shadowmeld
		elseif known.prowl and C then
			local calm = fights and "nocombat," or ""
			-- a second press leaves Prowl, as on the bar's key (0.55.1): the
			-- cancel is last, so the press that prowls does not undo it
			local t = ("/cast [%snoform:%d] %s\n/cast [%sform:%d,nostealth] %s"):format(calm, C, N.cat, calm, C, N.prowl)
			if short then return t end
			return t .. ("\n/cancelaura [%sform:%d,stealth] %s"):format(calm, C, N.prowl)
		end
	end
	out.hide = hideKey(false)
	if charge then
		local function line(both)
			return ("/cast [combat,form:%d,harm,nodead] %s; "):format(B, M(N.chargeBear))
			.. (both and ("[combat,form:%d,harm,nodead] %s; [combat,noform:%d/%d] %s"):format(C, M(N.charge), B, C, bearName)
				or ("[combat,noform:%d] %s"):format(B, bearName))
		end
		local calm = hideKey(true)
		calm = calm and (calm .. "\n") or ""
		local t = calm .. line(leap)
		-- long names: the way out of Prowl goes before the cat's leap does
		if leap and #t > Logic.MACRO_LIMIT then
			local bare = hideKey(true, true)
			t = (bare and (bare .. "\n") or "") .. line(true)
		end
		-- very long names: the bear's alone
		if leap and #t > Logic.MACRO_LIMIT then leap, t = false, calm .. line(false) end
		if #t <= Logic.MACRO_LIMIT then out.hide, out.hideCharge, out.hideLeap = t, true, leap and true or false end
	end

	-- Alt + emergency key: run. The emergency key stands and heals (the
	-- bear); against three mobs or an elite that was a death in the logs of
	-- 23.11. This one leaves: the cat, then Dash on the next press. Each
	-- line fits only one state ([noform] / [form]), so nothing fails before
	-- its turn; Dash is last, where a cooldown stops nothing. Core puts
	-- out.run on the key only when Dash is ready as the fight starts;
	-- otherwise out.runSlow: Travel Form outdoors, the cat indoors.
	if C and known.cat then
		-- Nature's Grasp as the LAST line of both run keys (0.55.0; owner,
		-- 20.12.: "Nature's Grasp does not go off from G, and it matters
		-- when I run"). Before, it was on the run key only when Dash was
		-- on cooldown and G did not have it, so in practice never. It
		-- roots the next one to hit you, which is what a run needs. Last,
		-- so that a cooldown or short mana cannot stop the cat or Dash
		-- before it; a sequence that rests on null, so once a fight.
		-- The forms are skipped, not failed, once you are in one.
		local runGrasp = known.grasp and afford(opener + (mc.grasp or 0) + (mc.cat or mc.form or 0))
			and ("/castsequence [combat] reset=combat %s, null"):format(N.grasp)
		local function withGrasp(t)
			if runGrasp and #t + 1 + #runGrasp <= Logic.MACRO_LIMIT then return t .. "\n" .. runGrasp end
			return t
		end
		if T and known.travel then
			out.runSlow = ("/cast [outdoors,noform:%d] %s; [indoors,noform:%d] %s"):format(T, N.travel, C, N.cat)
		else
			out.runSlow = ("/cast [noform:%d] %s"):format(C, N.cat)
		end
		out.runSlow = withGrasp(out.runSlow)
		if known.dash then
			-- Dash once a fight too: a plain cast on its cooldown would
			-- fail and stop the macro before Nature's Grasp ([combat]: out
			-- of combat a press would use the sequence up for the next fight)
			out.run = withGrasp(("/cast [noform:%d] %s\n/castsequence [combat,form:%d] reset=combat %s, null"):format(C, N.cat, C, N.dash))
		end
	end

	-- Before the cat (levels 8-19) there was no way out at all: a bear on
	-- 10.12. (level 16, two mobs) pressed G seventeen times, G is the potion
	-- only in bear form and there was none, nothing went off, and he died.
	-- The owner expected Nature's Grasp and Entangling Roots on the way out.
	-- So Alt + emergency key leaves the form and roots the target; each press
	-- after that roots again (the mob breaks free, or another comes), and the
	-- player walks off. The form is not taken again: back in a form the
	-- roots would be out of reach.
	-- The bear is left only with a live enemy targeted (else nothing could
	-- follow and the bear would be lost for nothing), never the swimming or
	-- travel form, and only with the mana for the roots proven.
	if not out.runSlow and known.roots and B and afford(opener + (mc.roots or 0)) then
		-- (in a fight only: out of one the roots on a run key would pull)
		out.runSlow = ("/cancelform [form:%d,harm,nodead,combat]\n/cast [harm,nodead,combat] %s"):format(B, N.roots)
		out.runRoots = true
	end
	return out
end

-- The emergency key with the bear's own heal behind it (0.61.0; owner,
-- 25.12.2026). Frenzied Regeneration turns rage into health (Forever:
-- 1 % of health a point, 3 min), Enrage gives the rage. Core calls this as a
-- fight starts, only when Regeneration is ready; enrage: Enrage is ready
-- too. The heal comes before Enrage, so a cooling Enrage (cast from the bar
-- for Bash, say) can never stop it; both are at the end of the key, where a
-- failure stops nothing else. A potion line before them is made once a
-- fight. A text with no room for both gets the heal alone, or nothing.
function Logic.AddFrenzy(text, B, N, enrage)
	if not (text and text ~= "" and B and N.frenzy) then return text, false end
	local base = text:gsub("/use %[combat%] item:(%d+)", "/castsequence [combat] reset=combat item:%1, null")
	local heal = ("\n/cast [form:%d] %s"):format(B, N.frenzy)
	if enrage and N.enrage then
		local t = base .. heal .. ("\n/cast [form:%d] %s"):format(B, N.enrage)
		if #t <= Logic.MACRO_LIMIT then return t, true end
	end
	local t = base .. heal
	if #t <= Logic.MACRO_LIMIT then return t, true end
	return text, false
end

-- What "DO NOT PULL: too strong (...)" says. An elite holds the key from four
-- levels under you up: a bare "-2" read as a weak mob (the log of 28.12.), so
-- the word goes before the difference.
function Logic.HoldWhy(diff, class, lang)
	if diff >= 99 then return "??" end
	local boss = (class == "worldboss" and "boss") or ((class == "elite" or class == "rareelite") and "elite")
	if not boss then return ("%+d"):format(diff) end
	if lang == "fi" then boss = boss == "boss" and "pomo" or "eliitti" end
	return ("%s %+d"):format(boss, diff)
end

-- The macro for one of Decide's actions. spell: the name to cast; item: id.
-- A key the player typed for /okd bind or /okd sos, as the binding API
-- wants it, or nil and why not. Modifiers are refused: the addon adds
-- Shift, Alt and Ctrl itself.
function Logic.KeyName(text)
	local k = tostring(text or ""):gsub("^%s+", ""):gsub("%s+$", ""):upper()
	if k:find("SHIFT%-") or k:find("CTRL%-") or k:find("ALT%-") then
		return nil, "give the key without Shift, Ctrl or Alt: they are added for you"
	end
	if k:match("^[A-Z0-9]$") or k:match("^F[1-9]$") or k:match("^F1[0-2]$") or k:match("^NUMPAD[0-9]$")
		or k:match("^BUTTON[3-5]$") or k:match("^[;',%./%[%]\\%-=`]$") then
		return k
	end
	return nil, "not a key: use a letter, a digit, F1-F12, NUMPAD0-9 or BUTTON3-5"
end

function Logic.ActionMacro(action, spell, item, fight, unit)
	if action == "heal" or action == "cure" or action == "buff" then
		local who = (unit and unit:match("^party[1-4]$")) and unit or "player"
		return "/cancelform [form]\n/cast [@" .. who .. "] " .. spell
	elseif action == "eat" or action == "drink" then
		return "/use item:" .. item
	elseif action == "attack" then
		return fight
	elseif action == "find" then
		return "/targetenemy [noharm][dead]"
	end
	return ""
end

---------------------------------------------------------------------------
-- Where to level. Alliance zones by level in WoW: Forever (guides, Nov
-- 2026: questing beats grinding once mobs turn green; quest XP is not cut
-- for low mobs, kill XP is 4-20 % lower below your level). Druid trainer
-- spells by level are the Classic ones: check them at the trainer.
---------------------------------------------------------------------------
Logic.ZONES = {
	{ 1, 12, "Teldrassil" },
	{ 10, 18, "Darkshore", "Auberdine; boat to Stormwind Harbor" },
	{ 12, 18, "Westfall" }, { 12, 18, "Loch Modan" },
	{ 18, 21, "Redridge Mountains", "+ Deadmines 18-22" },
	{ 18, 25, "Ashenvale", "Astranaar; Blackfathom Deeps 23-26" },
	{ 21, 25, "Wetlands", "Menethil Harbor" },
	{ 24, 27, "Duskwood", "+ Stockade" },
	{ 27, 30, "Hillsbrad Foothills" }, { 27, 30, "Wetlands" },
	{ 30, 40, "Stranglethorn Vale" }, { 30, 38, "Arathi Highlands" },
	{ 30, 35, "Stonetalon Mountains" }, { 35, 45, "Desolace" },
}

Logic.TRAIN = {
	-- Forever moved Shred to 20 and Rake and Ferocious Bite to 24
	{ 20, "Cat Form, Claw, Prowl, Rip, Shred; talent Feral Charge" },
	{ 24, "Rake, Ferocious Bite" }, { 26, "Dash" },
	{ 28, "Cower, Maul rank" }, { 30, "Travel Form" },
	{ 32, "Ravage" }, { 36, "Pounce" },
}

-- level: yours; zone: GetRealZoneText(). Returns the advice line (or nil
-- when this zone still fits), the zones that fit, and the next spells.
function Logic.Route(level, zone)
	local fit, here = {}, nil
	for _, z in ipairs(Logic.ZONES) do
		if z[3] == zone then here = here or z end
	end
	-- zones that fit: start at most a level above you and do not end yet,
	-- the ones made for higher levels first
	for _, z in ipairs(Logic.ZONES) do
		if z[3] ~= zone and z[1] <= level + 1 and level < z[2] then fit[#fit + 1] = z end
	end
	table.sort(fit, function(a, b) return a[1] > b[1] end)
	local train
	for _, t in ipairs(Logic.TRAIN) do
		if t[1] > level then train = t break end
	end
	local advice
	if here and level >= here[2] and #fit > 0 then
		local names = {}
		for i = 1, math.min(2, #fit) do names[i] = fit[i][3] end
		advice = ("%s is low for you: go to %s"):format(zone, table.concat(names, " or "))
	end
	return advice, fit, train
end

-- Vendor water for your level (Classic levels).
function Logic.WaterFor(level)
	if level >= 45 then return "Moonberry Juice" end
	if level >= 35 then return "Sweet Nectar" end
	if level >= 25 then return "Melon Juice" end
	if level >= 15 then return "Ice Cold Milk" end
	if level >= 5 then return "Refreshing Spring Water" end
	return "Refreshing Spring Water"
end

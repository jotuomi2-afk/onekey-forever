-- OneKeyDruid/Auras.lua: are your buffs on, also where auras are hidden?
local _, ns = ...

local function secret(v)
	return v ~= nil and issecretvalue ~= nil and issecretvalue(v) and true or false
end

---------------------------------------------------------------------------
-- The player's own buffs, also where the client hides auras (a battleground
-- or an arena): there a read answers nothing, which looked like "no buff",
-- and the key cast Thorns and Mark of the Wild for ever (the owner,
-- 22.12.2026). What was last read, or cast by you, then answers instead.
-- Only reads and remembers: nothing is cast from here.
---------------------------------------------------------------------------
local AU = { seen = {}, other = {} }
ns.Auras = AU

-- how long each lasts (s), until a readable aura tells; another name: 120
local LASTS = {
	["Mark of the Wild"] = 1800, ["Thorns"] = 600,
	["Arcane Intellect"] = 1800, ["Frost Armor"] = 1800, ["Ice Armor"] = 1800, ["Mage Armor"] = 1800,
	["Ice Barrier"] = 60, ["Power Word: Fortitude"] = 1800, ["Inner Fire"] = 300, ["Power Word: Shield"] = 30,
	["Demon Skin"] = 1800, ["Demon Armor"] = 1800, ["Lightning Shield"] = 180, ["Battle Shout"] = 120,
	["Blessing of Might"] = 300, ["Retribution Aura"] = 86400, ["Devotion Aura"] = 86400,
	["Aspect of the Hawk"] = 86400, ["Aspect of the Monkey"] = 86400,
	["Seal of Righteousness"] = 30, ["Seal of Command"] = 30, ["Seal of the Crusader"] = 30,
}
local watched, lasts = {}, {} -- names asked about; durations read from auras

-- one of each on you at a time: casting one ends what is remembered of the
-- others (a swapped aura or armour must not stay "on")
local ONE_OF = {
	{ "Frost Armor", "Ice Armor", "Mage Armor" }, { "Demon Skin", "Demon Armor" },
	{ "Retribution Aura", "Devotion Aura" }, { "Aspect of the Hawk", "Aspect of the Monkey" },
	{ "Seal of Righteousness", "Seal of Command", "Seal of the Crusader" },
}
local function endOthers(name)
	for _, group in ipairs(ONE_OF) do
		for _, n in ipairs(group) do
			if n == name then
				for _, other in ipairs(group) do
					if other ~= name then AU.seen[other] = nil end
				end
			end
		end
	end
end

-- A buff the game refuses (a stronger one of another player's, which may
-- not be readable): when the key has been pressed on the same offer for
-- over two seconds and it is still offered, it is left alone for five
-- minutes. Only remembers; nothing is cast.
local offer = {}
AU.refused = {}
function AU.Offer(tag, press)
	local now = GetTime()
	if tag ~= offer.tag then offer.tag, offer.at, offer.first = tag, now, nil end
	if tag and press and press > offer.at then
		offer.first = offer.first or press
		if press - offer.first > 2 then AU.refused[tag], offer.tag = now + 300, nil end
	end
end
function AU.Refused(tag)
	return (AU.refused[tag] or 0) > GetTime()
end

function AU.Hidden()
	if ns.TargetCast.InBattleground() then return true end
	local ok, v = pcall(function() return C_Secrets.ShouldAurasBeSecret() end)
	return ok and not secret(v) and v == true
end

-- is the buff on you, and for how many seconds more (nil: no end known)
function AU.Read(name)
	if not name then return false end
	watched[name] = true
	local ok, there, left, total, endless = pcall(function()
		local a = C_UnitAuras.GetAuraDataBySpellName("player", name, "HELPFUL")
		if a == nil then return false end
		local x, d = a.expirationTime, a.duration
		-- a plain 0 is a buff with no end; a secret one is just not known
		local endless = not secret(x) and x == 0
		if secret(x) or type(x) ~= "number" or x <= 0 then x = nil end
		if secret(d) or type(d) ~= "number" or d <= 0 then d = nil end
		return true, x and (x - GetTime()), d, endless
	end)
	if ok and there then
		if left then AU.seen[name] = GetTime() + left
		elseif endless then AU.seen[name] = math.huge
		elseif not (AU.seen[name] and AU.seen[name] > GetTime()) then
			AU.seen[name] = GetTime() + (lasts[name] or LASTS[name] or 120)
		end
		lasts[name] = total or lasts[name]
		return true, left
	end
	if AU.Hidden() then
		local till = AU.seen[name]
		if till and till > GetTime() then return true, till < math.huge and (till - GetTime()) or nil end
		return false
	end
	if ok then AU.seen[name] = nil return false end
	local okF, a = pcall(function() return AuraUtil.FindAuraByName(name, "player", "HELPFUL") end)
	return okF and a ~= nil
end

local function ownName(id)
	local ok, n = pcall(function()
		if C_Spell and C_Spell.GetSpellName then return C_Spell.GetSpellName(id) end
		return (GetSpellInfo(id))
	end)
	if ok and not secret(n) then return n end
end

local own = CreateFrame("Frame")
local function onEvent(_, event, ...)
	if event == "PLAYER_DEAD" then
		AU.seen, AU.other, AU.refused = {}, {}, {}
		return
	end
	local unit, a2, a3, a4 = ...
	if unit ~= "player" then return end
	-- SENT: unit, target name, cast, spell id; SUCCEEDED: unit, cast, spell id
	local id = a3
	if event == "UNIT_SPELLCAST_SENT" then id = a4 end
	if secret(id) or not id then return end
	local name = ownName(id)
	if not name then return end
	-- one swapped in from the action bar ends the remembered one too
	if not watched[name] then
		if event == "UNIT_SPELLCAST_SUCCEEDED" then endOthers(name) end
		return
	end
	if event == "UNIT_SPELLCAST_SENT" then
		-- a buff sent to someone else is not yours (a hidden name counts
		-- as yours, so the key cannot loop on it)
		local me = UnitName("player")
		local other = not secret(a2) and type(a2) == "string" and a2 ~= ""
			and not secret(me) and a2:match("^[^%-]*") ~= me
		AU.other[name] = other or nil
	elseif AU.other[name] then
		AU.other[name] = nil
	else
		AU.seen[name] = GetTime() + (lasts[name] or LASTS[name] or 120)
		endOthers(name)
	end
end
own:SetScript("OnEvent", onEvent)
own:RegisterEvent("PLAYER_DEAD")
own:RegisterUnitEvent("UNIT_SPELLCAST_SENT", "player")
own:RegisterUnitEvent("UNIT_SPELLCAST_SUCCEEDED", "player")

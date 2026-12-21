-- OneKeyDruid/Casting.lua: is the target casting a spell right now?
-- From the client's own cast events for the unit "target" (they fire for
-- enemies too). It only answers a question for the HUD's text: which key
-- holds the interrupt. Nothing is cast, pressed or targeted from here.
local _, ns = ...

local TC = { till = 0, kind = nil, name = nil, n = 0 }
ns.TargetCast = TC

local function secret(v)
	return v ~= nil and issecretvalue ~= nil and issecretvalue(v) and true or false
end

-- A battleground or an arena: only players hide there (0.56.0).
function TC.InBattleground()
	local ok, yes = pcall(function()
		if not IsInInstance then return false end
		local _, kind = IsInInstance()
		if secret(kind) then return false end
		return kind == "pvp" or kind == "arena"
	end)
	return ok and yes == true
end

-- When the cast ends, if the client says so in plain numbers (ms); else a
-- guess: most mob casts are done in three seconds, a channel in five, a
-- player's longest (Pyroblast) in about seven. The stop events end it sooner.
local function ends(info, guess, channel)
	local now = GetTime()
	local okP, isP = pcall(UnitIsPlayer, "target")
	if okP then
		if secret(isP) then
			if TC.InBattleground() then guess = 7 end
		elseif isP then guess = 7 end
	end
	if info then
		-- "not interruptible" is the 8th value of a cast, the 7th of a channel
		local ok, _, _, _, _, endMs, _, v7, v8 = pcall(info, "target")
		local shielded = v8
		if channel then shielded = v7 end
		if ok then
			-- a cast the client marks as not interruptible is not worth a key
			if not secret(shielded) and shielded == true then return 0 end
			if not secret(endMs) and type(endMs) == "number" and endMs / 1000 > now then
				return math.min(endMs / 1000, now + 12)
			end
		end
	end
	return now + guess
end

-- The name of the cast, kept to be shown and for nothing else: on this
-- client it is a secret value for an enemy, which may be handed to a text on
-- the screen but not compared. n counts the casts.
local function noteName(info)
	local name
	if info then
		local ok, v = pcall(info, "target")
		if ok then name = v end
	end
	TC.name, TC.n = name, TC.n + 1
end

local function probe()
	-- a new target may be in the middle of a cast: only a plain answer counts
	TC.till, TC.kind = 0, nil
	for kind, info in pairs({ cast = UnitCastingInfo, channel = UnitChannelInfo }) do
		if info then
			local ok, name = pcall(info, "target")
			if ok and not secret(name) and name ~= nil then
				TC.till, TC.kind = ends(info, kind == "cast" and 3 or 5, kind == "channel"), kind
				if TC.till == 0 then TC.kind = nil else noteName(info) end
			end
		end
	end
end

function TC.Active(now)
	return (now or GetTime()) < TC.till
end

local f = CreateFrame("Frame")
f:SetScript("OnEvent", function(_, event, unit)
	if event == "PLAYER_TARGET_CHANGED" then
		probe()
	elseif unit ~= "target" then
		return
	elseif event == "UNIT_SPELLCAST_START" then
		TC.till, TC.kind = ends(UnitCastingInfo, 3), "cast"
		noteName(UnitCastingInfo)
	elseif event == "UNIT_SPELLCAST_CHANNEL_START" then
		TC.till, TC.kind = ends(UnitChannelInfo, 5, true), "channel"
		noteName(UnitChannelInfo)
	elseif event == "UNIT_SPELLCAST_SUCCEEDED" and TC.kind == "channel" then
		-- a channel reports "succeeded" as it begins: it goes on
		return
	else
		-- stopped, done, failed or interrupted
		TC.till, TC.kind = 0, nil
	end
end)
pcall(f.RegisterEvent, f, "PLAYER_TARGET_CHANGED")
for _, e in ipairs({ "UNIT_SPELLCAST_START", "UNIT_SPELLCAST_CHANNEL_START", "UNIT_SPELLCAST_STOP",
	"UNIT_SPELLCAST_CHANNEL_STOP", "UNIT_SPELLCAST_INTERRUPTED", "UNIT_SPELLCAST_FAILED",
	"UNIT_SPELLCAST_SUCCEEDED" }) do
	pcall(f.RegisterUnitEvent, f, e, "target")
end

-- Another player's cast, big on the screen (0.52.0; the owner, 17.12.2026:
-- "a recommendation to interrupt when the classes cast their important
-- spell"): the spell's own name and, under it, which casts of that class
-- are worth the interrupt. Which spell it is the addon cannot know (the name
-- is secret), so the player compares the two lines and decides.
-- By spell id, so the names come in the client's language.
TC.KEY = {
	MAGE = { { 118, "Polymorph" }, { 11366, "Pyroblast" } },
	PRIEST = { { 2061, "Flash Heal" }, { 2060, "Greater Heal" }, { 605, "Mind Control" } },
	WARLOCK = { { 5782, "Fear" }, { 689, "Drain Life" } },
	DRUID = { { 5185, "Healing Touch" }, { 8936, "Regrowth" }, { 339, "Entangling Roots" } },
	PALADIN = { { 635, "Holy Light" }, { 19750, "Flash of Light" } },
	SHAMAN = { { 331, "Healing Wave" }, { 8004, "Lesser Healing Wave" } },
	HUNTER = { { 19434, "Aimed Shot" } },
}
local WORDS = { en = { "CASTING:", "interrupt " }, fi = { "LOITSII:", "keskeytä " } }

TC.Y = 260
local box
local function build()
	box = CreateFrame("Frame", nil, UIParent)
	box:SetSize(900, 60)
	-- clear of RUN AWAY (y = 170, 60 px) and of the druid's big text (105)
	box:SetPoint("CENTER", UIParent, "CENTER", 0, TC.Y)
	box:SetFrameStrata("HIGH")
	local function text(size, y, r, g, b)
		local t = box:CreateFontString(nil, "OVERLAY")
		t:SetPoint("CENTER", box, "CENTER", 0, y)
		if not pcall(t.SetFont, t, STANDARD_TEXT_FONT, size, "THICKOUTLINE") then t:SetFontObject("GameFontNormalHuge") end
		t:SetTextColor(r, g, b)
		return t
	end
	box.head, box.spell, box.key = text(16, 32, 1, 0.8, 0.2), text(34, 8, 1, 0.35, 0.2), text(18, -18, 1, 0.9, 0.5)
end

local function keyLine(class, words)
	local t = {}
	for _, s in ipairs(TC.KEY[class] or {}) do
		local ok, n
		if C_Spell and C_Spell.GetSpellName then ok, n = pcall(C_Spell.GetSpellName, s[1]) end
		t[#t + 1] = (ok and type(n) == "string" and not secret(n)) and n or s[2]
	end
	return #t > 0 and (words[2] .. table.concat(t, ", ")) or ""
end

-- class: the casting player's (nil: no hostile player targeted, or off)
function TC.Show(class, now, lang, sound)
	if not class or not TC.Active(now) then
		if TC.shown then
			TC.shown, TC.line = nil, nil
			box:Hide()
		end
		return
	end
	if TC.shown == TC.n then return end
	if not box then build() TC.box = box end -- (TC.box: read by the tests)
	local words = WORDS[lang] or WORDS.en
	TC.shown, TC.line = TC.n, keyLine(class, words)
	box.head:SetText(words[1])
	-- straight to the text, never looked at; no name: the line above is enough
	if not pcall(box.spell.SetText, box.spell, TC.name) then box.spell:SetText("") end
	box.key:SetText(TC.line)
	box:Show()
	if sound and PlaySound then pcall(PlaySound, 8959) end
end

-- Diminishing returns (0.53.0; the owner, 18.12.2026: "PvP first: stun
-- locks, interrupts, think how it works best"). On one target the same kind
-- of control lasts half as long the second time within about 20 s, a quarter
-- the third and not at all the fourth (classic's 100/50/25/0; a Forever PvP
-- guide says immune at the third, which is not confirmed, so the addon takes
-- the later one; Sap and Gouge share another kind, Blind is apart).
-- The window is counted from the cast, not from the end of the effect, so
-- it errs a few seconds short. The addon
-- counts the player's own casts only, by the spell's name and the time: the
-- target's auras are secret, so a stun from someone else is not seen and a
-- resisted one is counted. A new target starts the count over. It only
-- changes which key a hint names.
local DR = { n = {}, at = {} }
TC.DR = DR
DR.WINDOW = 20
-- by the id of the first rank; every rank has the same name
DR.KIND = {
	[5211] = "stun", [9005] = "stun", [853] = "stun", [1833] = "stun", [408] = "stun", [20549] = "stun",
	[1776] = "incap", [6770] = "incap", [118] = "incap",
	[5782] = "fear", [5246] = "fear", [8122] = "fear",
	[122] = "root", [339] = "root",
}
local byName
local function kindOf(spell)
	-- built once the client knows the names (not yet at load time)
	if not byName then
		local t, any = {}, false
		local all = true
		for id, k in pairs(DR.KIND) do
			local ok, n = false, nil
			if C_Spell and C_Spell.GetSpellName then ok, n = pcall(C_Spell.GetSpellName, id) end
			if ok and type(n) == "string" and not secret(n) then t[n], any = k, true else all = false end
		end
		if not any then return nil end
		-- every name known: keep it; else ask again next time
		if all then byName = t end
		return t[spell]
	end
	return byName[spell]
end
DR.KindOf = kindOf

-- the player cast `spell` (a plain string) on the target at `now`
function DR.Note(spell, now)
	local k = type(spell) == "string" and kindOf(spell)
	if not k then return end
	if now - (DR.at[k] or -999) >= DR.WINDOW then DR.n[k] = 0 end
	DR.n[k], DR.at[k] = (DR.n[k] or 0) + 1, now
end

-- 0: full, 1: half, 2: a quarter, 3: immune; and the seconds until it is
-- full again
function DR.Level(kind, now)
	local at = DR.at[kind]
	if not at or now - at >= DR.WINDOW then return 0, 0 end
	return math.min(3, DR.n[kind] or 0), at + DR.WINDOW - now
end

function DR.Reset()
	DR.n, DR.at = {}, {}
end

local drFrame = CreateFrame("Frame")
drFrame:SetScript("OnEvent", function(_, event, unit, _, spellID)
	if event == "PLAYER_TARGET_CHANGED" then DR.Reset() return end
	if unit ~= "player" or secret(spellID) or type(spellID) ~= "number" then return end
	local ok, n = false, nil
	if C_Spell and C_Spell.GetSpellName then ok, n = pcall(C_Spell.GetSpellName, spellID) end
	if ok and type(n) == "string" and not secret(n) then DR.Note(n, GetTime()) end
end)
pcall(drFrame.RegisterEvent, drFrame, "PLAYER_TARGET_CHANGED")
pcall(drFrame.RegisterUnitEvent, drFrame, "UNIT_SPELLCAST_SUCCEEDED", "player")

-- Control suffered (0.55.0, REQ-117; the owner, 20.12.2026: "analyze, improve
-- the PvP chain"). One PvP fight in all the logs so far, and in it eight
-- seconds in which 27 presses of F cast nothing: stunned, out of reach or the
-- target gone, the log could not say. The client's loss-of-control list
-- names the kind (STUN, FEAR, ROOT, SILENCE ...) and, when it is a plain
-- number, how long; each one is written once, "LC|kind|seconds", so the next
-- analysis can tell a lock from a chase. Reading and writing only: nothing
-- here casts, presses or changes a key. A secret value is not written.
local watching
function TC.WatchControl(log)
	TC.controlLog = log
	if watching then return end
	watching = CreateFrame("Frame")
	local seen, n = {}, 0
	watching:SetScript("OnEvent", function(_, event)
		local L = C_LossOfControl
		if not (TC.controlLog and L and L.GetActiveLossOfControlDataCount and L.GetActiveLossOfControlData) then return end
		local ok, count = pcall(L.GetActiveLossOfControlDataCount)
		if not ok or secret(count) or type(count) ~= "number" then return end
		for i = 1, count do
			local ok2, d = pcall(L.GetActiveLossOfControlData, i)
			if ok2 and type(d) == "table" and not secret(d) and not secret(d.locType) and type(d.locType) == "string" then
				local dur = (not secret(d.duration) and type(d.duration) == "number") and d.duration or nil
				local at = (not secret(d.startTime) and type(d.startTime) == "number") and d.startTime or math.floor(GetTime() / 2) * 2
				-- the same effect is reported again as it updates
				local key = d.locType .. ":" .. ("%.1f"):format(at)
				-- with no plain start time an update cannot be told from the
				-- same effect: only its arrival is written then
				local again = event == "LOSS_OF_CONTROL_UPDATE" and (secret(d.startTime) or type(d.startTime) ~= "number")
				if not again and not seen[key] then
					n = n + 1
					if n > 60 then seen, n = {}, 1 end
					seen[key] = true
					TC.controlLog("LC", d.locType, dur and ("%.1f"):format(dur) or "?")
				end
			end
		end
	end)
	pcall(watching.RegisterEvent, watching, "LOSS_OF_CONTROL_ADDED")
	-- 21 battleground fights and not one LC line (21.12.2026): ask on the
	-- update event too (the same effect is written once)
	pcall(watching.RegisterEvent, watching, "LOSS_OF_CONTROL_UPDATE")
end

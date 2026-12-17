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

-- When the cast ends, if the client says so in plain numbers (ms); else a
-- guess: most mob casts are done in three seconds, a channel in five, a
-- player's longest (Pyroblast) in about seven. The stop events end it sooner.
local function ends(info, guess, channel)
	local now = GetTime()
	local okP, isP = pcall(UnitIsPlayer, "target")
	if okP and not secret(isP) and isP then guess = 7 end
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

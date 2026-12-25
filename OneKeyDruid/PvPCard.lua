-- The PvP card (0.60.0; the owner, 24.12.2026: "PvP chain, interrupts and
-- stuns, picture and text by the opponent's class, e.g. warrior: go bear").
-- Another player targeted: their class icon, what to be, and up to three
-- steps, each with the spell's icon and the key that holds it. Text and
-- pictures only: nothing here casts, presses, targets or changes a key.
-- Out of a fight it stays while the player is targeted; in a fight it goes
-- after a few seconds, so that the warnings have the screen. /okd card off.
-- The advice is the guides' and the classic kit's, not measured here.
local _, ns = ...

local Card = {}
ns.PvPCard = Card
Card.IN_FIGHT = 8 -- seconds
local ROWS = 4

local function secret(v)
	return v ~= nil and issecretvalue ~= nil and issecretvalue(v) and true or false
end

-- the client's plain "yes": a secret value is never tested
local function ask(fn, ...)
	if type(fn) ~= "function" then return nil end
	local ok, v = pcall(fn, ...)
	if not ok or secret(v) then return nil end
	return v
end

local CLASS_NAMES = {
	en = { WARRIOR = "WARRIOR", ROGUE = "ROGUE", MAGE = "MAGE", PRIEST = "PRIEST", WARLOCK = "WARLOCK",
		HUNTER = "HUNTER", DRUID = "DRUID", PALADIN = "PALADIN", SHAMAN = "SHAMAN" },
	fi = { WARRIOR = "SOTURI", ROGUE = "ROGUE", MAGE = "MAAGI", PRIEST = "PAPPI", WARLOCK = "WARLOCK",
		HUNTER = "METSÄSTÄJÄ", DRUID = "DRUIDI", PALADIN = "PALADIN", SHAMAN = "SHAMAANI" },
}

-- what each class does to you (every player class reads it)
local DANGER = {
	en = {
		WARRIOR = "Charges and stuns, hits hard up close",
		ROGUE = "Stuns from stealth; you cannot act or shift while stunned",
		MAGE = "Polymorph and Frost Nova, big casts",
		PRIEST = "Fear and heals",
		WARLOCK = "Fear; go for him, not the pet",
		HUNTER = "Cannot shoot up close: stay on him",
		DRUID = "Heals and roots; may open from stealth",
		PALADIN = "Stuns (Hammer of Justice) and heals; do not waste cooldowns into his bubble",
		SHAMAN = "Heals; his Earth Shock interrupts your casts",
	},
	fi = {
		WARRIOR = "Charge ja stunnit, lyö lujaa läheltä",
		ROGUE = "Stunnaa stealthistä; stunissa et voi tehdä mitään",
		MAGE = "Polymorph ja Frost Nova, isot loitsut",
		PRIEST = "Fear ja parannukset",
		WARLOCK = "Fear; lyö häntä, älä pettiä",
		HUNTER = "Ei ammu läheltä: pysy iholla",
		DRUID = "Paranee ja juurruttaa; voi avata stealthistä",
		PALADIN = "Stun (Hammer of Justice) ja heal; älä tuhlaa cooldowneja kuplaan",
		SHAMAN = "Paranee; Earth Shock katkaisee loitsusi",
	},
}

-- false: that key is not bound (/okd sos off, unbind)
local function bound(k, default)
	if k == false then return nil end
	return k or default
end

-- the druid: the form for the matchup (cat against casters, bear against
-- melee: the Forever feral PvP guides, Dec 2026)
local FORM = { WARRIOR = "bear", ROGUE = "bear", PALADIN = "bear", SHAMAN = "bear",
	MAGE = "cat", PRIEST = "cat", WARLOCK = "cat", HUNTER = "cat", DRUID = "cat" }

local TEXT = {
	en = {
		bear = "GO BEAR", cat = "STAY CAT", hidden = "(class hidden)",
		toBear = "Bear BEFORE he reaches you: Shift+%s from cat (twice from caster)",
		toBearOnly = "Bear BEFORE he reaches you: Shift+%s",
		toCat = "Cat: no Polymorph in a form. Rooted: Shift+%s (in a fight: bear)",
		catGo = "Cat: stay on him. Rooted: Shift+%s (in a fight: bear)",
		bash = "In a fight, interrupt: %s Bash (not a bear: twice)", bashMelee = "In a fight, stun his burst: %s Bash (not a bear: twice)",
		charge = "In a fight, far or casting: Ctrl+%s Feral Charge",
		ff = "Faerie Fire first: he cannot go back into stealth",
		pounce = "From Prowl: %s = Pounce (stun), behind him Ctrl+%s",
		frenzy = "Heavy damage as a bear: %s Frenzied Regeneration",
		grasp = "In a fight, trouble: %s Nature's Grasp (may need two presses), step away",
		cut = "In a fight, interrupt %s: %s %s", stun = "In a fight, stun: %s %s", casts = "Worth an interrupt: %s",
	},
	fi = {
		bear = "MENE KARHUKSI", cat = "PYSY KISSANA", hidden = "(luokka piilossa)",
		toBear = "Karhu ENNEN iholle tuloa: kissana Shift+%s (casterina kahdesti)",
		toBearOnly = "Karhu ENNEN iholle tuloa: Shift+%s",
		toCat = "Kissa: muodossa ei Polymorphia. Juurissa: Shift+%s (taistelussa karhu)",
		catGo = "Kissa: pysy iholla. Juurissa: Shift+%s (taistelussa karhu)",
		bash = "Taistelussa keskeytys: %s Bash (ei karhuna: kahdesti)", bashMelee = "Taistelussa stun burstiin: %s Bash (ei karhuna: kahdesti)",
		charge = "Taistelussa, kaukana tai loitsii: Ctrl+%s Feral Charge",
		ff = "Faerie Fire ensin: hän ei pääse takaisin stealthiin",
		pounce = "Hiivinnasta: %s = Pounce (tainnutus), takaa Ctrl+%s",
		frenzy = "Kova vahinko karhuna: %s Frenzied Regeneration",
		grasp = "Taistelussa hätä: %s Nature's Grasp (voi vaatia kaksi painallusta), astu pois",
		cut = "Taistelussa keskeytä %s: %s %s", stun = "Taistelussa stun: %s %s", casts = "Keskeyttämisen arvoiset: %s",
	},
}

local SPELL = { bear = 5487, direbear = 9634, cat = 768, bash = 5211, chargeBear = 16979, ff = 770, grasp = 16689, pounce = 9005, frenzy = 22842 }

local function nameOf(id, fallback)
	local n = C_Spell and ask(C_Spell.GetSpellName, id)
	return type(n) == "string" and n or fallback
end

local function learned(name)
	if not (name and C_Spell and C_Spell.GetSpellInfo) then return false end
	return ask(C_Spell.GetSpellInfo, name) ~= nil
end

local function textureOf(id)
	local t = id and C_Spell and ask(C_Spell.GetSpellTexture, id)
	return t or "Interface\\Icons\\INV_Misc_QuestionMark"
end

local function casts(class)
	local t = {}
	for _, s in ipairs(ns.TargetCast and ns.TargetCast.KEY[class] or {}) do
		t[#t + 1] = nameOf(s[1], s[2])
	end
	return t
end

local function druidRows(class, db, L)
	local rows = {}
	local function add(id, text) rows[#rows + 1] = { id = id, text = text } end
	local key, sos = bound(db.key, "F"), bound(db.sos, "G")
	local m = ns.DruidMacros and ns.DruidMacros() or {}
	local hasBear = learned(nameOf(SPELL.bear, "Bear Form")) or learned(nameOf(SPELL.direbear, "Dire Bear Form"))
	local hasCat = learned(nameOf(SPELL.cat, "Cat Form"))
	local form = FORM[class]
	if form == "bear" and not hasBear then form = "cat" end
	if form == "cat" and not hasCat then form = hasBear and "bear" or nil end
	if form == "bear" and sos then
		add(SPELL.bear, (hasCat and L.toBear or L.toBearOnly):format(sos))
	elseif form == "cat" and sos then
		add(SPELL.cat, (class == "MAGE" and L.toCat or L.catGo):format(sos))
	end
	if class == "ROGUE" and learned(nameOf(SPELL.ff, "Faerie Fire")) then add(SPELL.ff, L.ff) end
	if form == "cat" and key and learned(nameOf(SPELL.pounce, "Pounce")) then
		add(SPELL.pounce, L.pounce:format(key, key))
	end
	local bash = nameOf(SPELL.bash, "Bash")
	local onStun = (m.healStuns and m.heal or m.cc) or ""
	if key and hasBear and learned(bash) and onStun:find(bash, 1, true) then
		local k = (m.healStuns and "Shift+" or "Alt+") .. key
		add(SPELL.bash, ((form == "bear" and #casts(class) == 0) and L.bashMelee or L.bash):format(k))
	end
	if sos and m.hideCharge and #rows < ROWS then add(SPELL.chargeBear, L.charge:format(sos)) end
	local grasp = nameOf(SPELL.grasp, "Nature's Grasp")
	if #rows < ROWS and (form == "bear" or class == "HUNTER") and sos and learned(grasp) and (m.sosFirst or m.sosGrasp or ""):find(grasp, 1, true) then
		add(SPELL.grasp, L.grasp:format(sos))
	end
	if #rows < ROWS and form == "bear" and sos and db.frenzy ~= false and learned(nameOf(SPELL.frenzy, "Frenzied Regeneration")) then
		add(SPELL.frenzy, L.frenzy:format(sos))
	end
	return rows, form
end

-- the other classes: their interrupt and stun by Classes.lua, on the key
-- that holds it (the same mapping as the HUD's hints, OneKey.lua)
local KEYS = { heal = { "Shift+", "key" }, cc = { "Alt+", "key" }, behind = { "Ctrl+", "key" },
	free = { "Shift+", "sos" }, hide = { "Ctrl+", "sos" } }

local function classRows(myClass, class, db, L)
	local rows = {}
	local CL = ns.CLASSES and ns.CLASSES[myClass]
	local m = ns.OneKeyMacros or {}
	if not CL then return rows end
	local function held(list)
		for _, r in ipairs(list or {}) do
			local s = CL.spells and CL.spells[r.spell]
			local name = s and nameOf(s[1], s[2])
			local K = KEYS[r.key]
			local base = K and bound(db[K[2]], K[2] == "key" and "F" or "G")
			if name and base and learned(name) and (m[r.key] or ""):find(name, 1, true) then
				return s[1], name, K[1] .. base
			end
		end
	end
	local want = casts(class)
	local id, name, k = held(CL.interrupt)
	if id and #want > 0 then rows[#rows + 1] = { id = id, text = (L.cut:format(table.concat(want, ", "), k, myClass == "WARRIOR" and "" or name):gsub("%s+$", "")) } end
	local sid, sname, sk = held(CL.stun)
	if sid then rows[#rows + 1] = { id = sid, text = L.stun:format(sk, sname) } end
	if not id and #want > 0 then
		local first = ns.TargetCast.KEY[class][1][1]
		rows[#rows + 1] = { id = first, text = L.casts:format(table.concat(want, ", ")) }
	end
	return rows
end

-- The card for a player of class `class`, or nil. Pure: what it would show.
function Card.Make(myClass, class, db, hidden)
	local lang = TEXT[db.lang] and db.lang or "en"
	local L = TEXT[lang]
	if not DANGER[lang][class] then return nil end
	local rows, form
	if myClass == "DRUID" then rows, form = druidRows(class, db, L)
	else rows = classRows(myClass, class, db, L) end
	local title = CLASS_NAMES[lang][class]
	if hidden then title = title .. "? " .. L.hidden end
	return { class = class, title = title, head = form and L[form] or nil, form = form,
		danger = DANGER[lang][class], rows = rows }
end

-- The hostile player as the target: their class, and true when it was
-- told by the power they use (a battleground hides the class: rage is a
-- warrior or a bear, energy a rogue or a cat).
local function enemy()
	if ask(UnitCanAttack, "player", "target") ~= true then return nil end
	if ask(UnitIsDeadOrGhost, "target") == true then return nil end
	local bg = ns.TargetCast and ns.TargetCast.InBattleground()
	local ok, player = pcall(UnitIsPlayer, "target")
	if not ok then return nil end
	if secret(player) then
		if not bg then return nil end
	elseif not player then return nil end
	local okC, _, file = pcall(UnitClass, "target")
	if okC and not secret(file) and type(file) == "string" then return file, false end
	local okP, _, token = pcall(UnitPowerType, "target")
	if okP and not secret(token) then
		if token == "RAGE" then return "WARRIOR", true end
		if token == "ENERGY" then return "ROGUE", true end
	end
	return nil
end

local box
local function build()
	box = CreateFrame("Frame", nil, UIParent)
	box:SetSize(430, 84 + ROWS * 44)
	-- left of the middle: clear of the warnings and the cast's name
	box:SetPoint("CENTER", UIParent, "CENTER", -460, 40)
	box:SetFrameStrata("HIGH")
	box:SetClampedToScreen(true)
	local back = box:CreateTexture(nil, "BACKGROUND")
	back:SetAllPoints(box)
	back:SetColorTexture(0, 0, 0, 0.6)
	local function text(size, x, y, w)
		local t = box:CreateFontString(nil, "OVERLAY")
		if not pcall(t.SetFont, t, STANDARD_TEXT_FONT, size, "OUTLINE") then t:SetFontObject("GameFontNormal") end
		t:SetPoint("TOPLEFT", box, "TOPLEFT", x, y)
		t:SetWidth(w)
		t:SetJustifyH("LEFT")
		return t
	end
	local function icon(size, x, y)
		local i = box:CreateTexture(nil, "ARTWORK")
		i:SetSize(size, size)
		i:SetPoint("TOPLEFT", box, "TOPLEFT", x, y)
		return i
	end
	box.classIcon = icon(52, 8, -8)
	box.title = text(16, 68, -8, 355)
	box.head = text(24, 68, -27, 355)
	box.danger = text(12, 68, -54, 355)
	box.rows = {}
	for i = 1, ROWS do
		local y = -88 - (i - 1) * 42
		box.rows[i] = { icon = icon(36, 16, y), text = text(14, 60, y - 2, 362) }
	end
end

local function paint(card)
	if not box then build() Card.box = box end
	box.classIcon:SetTexture("Interface\\TargetingFrame\\UI-Classes-Circles")
	local c = CLASS_ICON_TCOORDS and CLASS_ICON_TCOORDS[card.class]
	if c then box.classIcon:SetTexCoord(c[1], c[2], c[3], c[4]) end
	box.title:SetText(card.title)
	box.head:SetText(card.head or "")
	if card.form == "bear" then box.head:SetTextColor(1, 0.55, 0.2) else box.head:SetTextColor(1, 0.9, 0.3) end
	box.danger:SetText(card.danger)
	for i = 1, ROWS do
		local r, w = card.rows[i], box.rows[i]
		if r then
			w.icon:SetTexture(textureOf(r.id))
			w.text:SetText(r.text)
			w.icon:Show()
			w.text:Show()
		else
			w.icon:Hide()
			w.text:Hide()
		end
	end
	box:Show()
end

local function hide()
	if Card.shown then
		Card.shown = nil
		if box then box:Hide() end
	end
end

local since, preview = nil, nil -- the fight's card: from when; /okd card <class>

function Card.Update(now)
	local db = OneKeyDruidDB
	if type(db) ~= "table" then return hide() end
	local fighting = InCombatLockdown() and true or false
	local class, hidden
	if preview and not fighting and now < preview.till then
		class = preview.class
	else
		preview = nil
		if db.card ~= false and db.hud ~= false then class, hidden = enemy() end
	end
	if not class then since = nil return hide() end
	if fighting then
		since = since or now
		if now - since >= Card.IN_FIGHT then return hide() end
	else
		since = nil
	end
	local _, myClass = UnitClass("player")
	local card = Card.Make(myClass, class, db, hidden)
	if not card then return hide() end
	local sig = { card.title, card.head or "", card.danger }
	for _, r in ipairs(card.rows) do sig[#sig + 1] = r.text end
	sig = table.concat(sig, "\n")
	if Card.shown ~= sig then
		paint(card)
		Card.shown = sig
	end
end

-- /okd card on|off|<class>: a class shows its card for 15 s, out of combat
function Card.Command(rest, say)
	local db = OneKeyDruidDB
	local word = (rest or ""):upper()
	if word == "ON" or word == "OFF" then
		db.card = word == "ON"
		say("the PvP card: " .. word:lower() .. ".")
	elseif DANGER.en[word] then
		if InCombatLockdown() then return say("the card preview works outside a fight.") end
		preview = { class = word, till = GetTime() + 15 }
		say("the PvP card against a " .. word:lower() .. ", for 15 s.")
	else
		say("/okd card on | off | warrior, rogue, mage, priest, warlock, hunter, druid, paladin, shaman")
	end
end

local f, wait = CreateFrame("Frame"), 0
f:SetScript("OnUpdate", function(_, dt)
	wait = wait + dt
	if wait < 0.25 then return end
	wait = 0
	pcall(Card.Update, GetTime())
end)
f:SetScript("OnEvent", function()
	since = nil -- a new target: its card gets its own seconds
	pcall(Card.Update, GetTime())
end)
pcall(f.RegisterEvent, f, "PLAYER_TARGET_CHANGED")

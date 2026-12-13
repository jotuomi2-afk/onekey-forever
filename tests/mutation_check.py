#!/usr/bin/env python3
"""Tests for the tests: plants known faults in a copy of the addon and checks
that the suite catches each one, with the right message. If a guard stops
catching its fault, this fails, so a weakened test cannot slip through.

    python3 tests/mutation_check.py

First the unchanged copy must pass the whole suite (a broken suite "catches"
everything). Then each mutant must make the named test fail, and the output
must contain the mutant's expected text, so a fault caught for the wrong
reason does not count.
"""
import os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (name, file, anchor, text inserted after the anchor, test to run, text the failure must contain)
MUTANTS = [
    ("warrior: Shield Bash in Berserker Stance too", "Classes.lua", "{ \"cast\", \"shieldbash\", \"[combat,",
     "stance:1/2/3,", "interrupt: warrior, priest", "the warrior's Ctrl+G is wrong"),
    ("druid: Bash back on the bear's F", "Logic.lua", "\t\tv[#v + 1] = { \"/cast \" .. inBear .. \"!\" .. N.maul, 1 }\n",
     "\t\tv[#v + 1] = { \"/cast Bash\", 1 }\n", "druid: the bear against a player", "Bash is on F"),
    ("druid: STUN! against any class", "Core.lua", "local MELEE_CLASS = { WARRIOR = true, ROGUE = true, PALADIN = true, HUNTER = true }\n",
     "MELEE_CLASS = setmetatable({}, { __index = function() return true end })\n", "druid: the bear against a player", "the STUN! hint is there"),
    ("druid: STUN! ignores Bash's minute", "Core.lua", "local function stunText(now, form, key, target)\n",
     "\tbashAt = -999\n", "druid: the bear against a player", "STUN! right after a Bash"),
    ("druid: STUN! against a mob", "Core.lua", "\t\tlocal p = UnitIsPlayer and UnitIsPlayer(\"target\")\n",
     "\t\tp = true\n", "druid: the bear against a player", "a mob gets the STUN! hint"),
    ("druid: CASTING! for a cat against a mob", "Core.lua", "\t\tlocal isP = UnitIsPlayer and UnitIsPlayer(\"target\")\n",
     "\t\tisP = true\n", "interrupt: the target casts, the druid", "a cat is told to Bash a mob's cast"),
    ("shaman: no shared shock cooldown", "Classes.lua", "\tshared = { fs = { \"es\", \"frost\" }, frost = { \"es\", \"fs\" }, es = { \"fs\", \"frost\" } },\n",
     "\tshared = {},\n", "shaman: against a player Frost Shock", "Earth Shock named while the shared cooldown runs"),
    ("warrior: the interrupt hint ignores usable", "OneKey.lua", "\t\tlocal ok = true\n",
     "\t\t\tr = { spell = r.spell, key = r.key }\n", "interrupt: warrior, priest", "named when it cannot be used"),
    ("mage: a glow is not kept", "OneKey.lua", "\t\tif (not glow[n] or now - glow[n] >= 15) and logEvent then logEvent(\"O\", n) end\n",
     "\t\tdo return end\n", "mage: a proc the client lights up", "Ice Lance lit, the HUD says"),
    ("mage: Shift+F's press not kept", "OneKey.lua", "\t\tif what == \"heal\" and down ~= false then healPress = GetTime() end\n",
     "\t\thealPress = -999\n", "mage: Ice Lance glows right after", "Shift+F's next step is Ice Lance"),
    ("druid: a secret UnitIsPlayer counts as a player", "Core.lua", "\t\tlocal isP = UnitIsPlayer and UnitIsPlayer(\"target\")\n",
     "\t\tif secret(isP) then return true end\n", "interrupt: the target casts, the druid", "UnitIsPlayer secret"),
    ("mage: an Ice Lance since the press is not counted", "OneKey.lua", "\t\t\t\tlocal fb = A.bolt and lastCast[A.bolt]\n",
     "\t\t\t\tlocal lastCast = setmetatable({ icelance = -999 }, { __index = lastCast })\n", "mage: Ice Lance glows right after", "after Shift+F's Ice Lance and F's Frostbolt"),
    ("scan: _G.C_ table in brackets indexed with a variable", "OneKey.lua", "local function update()\n",
     '\tlocal k = "x" local use = (_G.C_Spell)[k]\n', "security", "C_Spell indexed with a computed key"),
    ("druid: no Nature's Grasp in bear form on G", "Logic.lua", "\tif bearGrasp then with[#with + 1] = { bearGrasp, 5 } end\n",
     "\tif bearGrasp then with[#with] = nil end\n", "druid: G is", "G with Grasp is"),
    ("druid: the potion in G with Grasp every press", "Logic.lua", "\t\tlocal l = sos[i].grasp or sos[i][1]\n",
     "\t\tlocal items = {}\n", "druid: G is", "a /use before the bear"),
    ("mage: fire keeps Frostbolt", "Classes.lua", "\t\t{ \"cast\", \"frostbolt\", H, without = \"pyroblast\" },\n",
     "\t\t{ \"cast\", \"frostbolt\", H, need = \"pyroblast\" },\n", "mage: a fire mage", "the fire macro is"),
    ("druid: Faerie Fire back on Ctrl+F", "Logic.lua", "\tif C and known.shred and known.rake and known.rip then\n\t\tlocal t = { N.rake }\n",
     "\t\ttable.insert(t, 1, N.ff)\n", "druid: Ctrl+F behind the target", "Ctrl+F has no bleed loop"),
    ("druid: the elite loop gets a Bite", "Logic.lua", "\t\t\t\tt[#t + 1] = N.rake\n",
     "\t\t\t\tt[#t + 1] = N.fb\n", "druid: an elite, a rare or a boss", "the elite plan is not the fight macro"),
    ("druid: four Shreds in the behind loop", "Logic.lua", "\t\tfor _ = 1, 3 do t[#t + 1] = N.shred end\n",
     "\t\tt[#t + 1] = N.shred\n", "druid: Ctrl+F behind the target", "Ctrl+F has no bleed loop"),
    ("druid: an elite keeps the long sequence", "Core.lua", "\t\t\tif secret(lvl) or secret(class) then return false end\n",
     "\t\t\tif class == \"elite\" then return false end\n", "druid: an elite, a rare or a boss", "elite level 41"),
    ("druid: the HUD promises a run before the cat", "Core.lua", "\t\tlocal many = (macros.runRoots and \"cManyRoot\") or ((macros.run or macros.runSlow) and \"cManyRun\") or \"cMany\"\n",
     "\t\tmany = (macros.run or macros.runSlow) and \"cManyRun\" or \"cMany\"\n", "druid: Alt+G runs", "three enemies before the cat"),
    ("druid: Alt+G leaves the bear with nothing to root", "Logic.lua", "\t\tout.runSlow = (\"/cancelform [form:%d,harm,nodead,combat]\\n/cast [harm,nodead,combat] %s\"):format(B, N.roots)\n",
     "\t\tout.runSlow = out.runSlow:gsub(\",harm,nodead,combat%]\", \"]\", 1)\n", "druid: Alt+G runs", "Alt+G before the cat"),
    ("druid: Alt+G leaves the bear with the mana short", "Logic.lua", "\t-- travel form, and only with the mana for the roots proven.\n",
     "\tafford = function() return true end\n", "druid: Alt+G runs", "mana short and Alt+G still leaves the bear"),
    ("druid: Nature's Grasp on both emergency keys", "Core.lua", "\t\tlocal run = macros.runSlow or \"\"\n",
     "\t\tif macros.runGrasp and graspReady() then run = macros.runGrasp end\n", "druid: Alt+G runs", "Nature's Grasp is not on G alone"),
    ("druid: no way out before the cat", "Logic.lua", "\tif not out.runSlow and known.roots and B and afford(opener + (mc.roots or 0)) then\n",
     "\t\tif true then return out end\n", "druid: Alt+G runs", "Alt+G before the cat"),
    ("druid: Nature's Grasp on G on its cooldown", "Core.lua", "\t\tlocal run = macros.runSlow or \"\"\n",
     "\t\tgraspReady = function() return true end\n", "druid: G is", "G still has Grasp"),
    ("druid: a bear with two mobs is pointed to G", "Core.lua", "\t\t-- seventeen times without a potion, and died)\n",
     "\t\tlocal form = \"none\"\n", "druid: Alt+G runs", "not pointed to Alt+G"),
    ("ranks: a name written with () is looked up with it", "Logic.lua", "\t\t\tname = name:gsub(\"%(%)$\", \"\")\n",
     "\t\t\tname = name .. \"()\"\n", "a new rank starts every /castsequence afresh", "Faerie Fire (Feral) kept"),
    ("ranks: every other class's macros go onto the buttons as built", "OneKey.lua", "local function macroText(t) return (ns.Ranks and ns.Ranks.MacroText) and ns.Ranks.MacroText(t) or t end\n",
     "macroText = function(t) return t end\n", "a new rank starts every /castsequence afresh", "Rend sequence kept its text"),
    ("ranks: a new rank keeps the sequence text", "Ranks.lua", "function R.MacroText(text)\n",
     "\tif true then return text end\n", "a new rank starts every /castsequence afresh", "kept the sequence text"),
    ("ranks: an old spacing is used for new ranks", "Logic.lua", "\t\t\t\tlocal list = variants(k)\n",
     "\t\t\t\tseen[0] = sig\n", "a new rank starts every /castsequence afresh", "got a spacing the client has seen"),
    ("druid: the macros go onto the buttons as built", "Core.lua", "local function macroText(t) return (ns.Ranks and ns.Ranks.MacroText) and ns.Ranks.MacroText(t) or t end\n",
     "macroText = function(t) return t end\n", "a new rank starts every /castsequence afresh", "kept the sequence text"),
    ("rogue: Kidney Shot is back in the open fight", "Classes.lua", '\t\t{ "seq", { "ss", "ss", "snd", "ss", "ss", "ss", "evis", "gouge", "ss", "ss", "evis" },\n',
     '\t\t\t"", "target", need = "nothing" },\n\t\t{ "seq", { "ss", "ss", "snd", "ss", "ss", "kidney", "ss", "gouge", "ss", "ss", "evis" },\n', "rogue chains", "Kidney Shot is in the open fight"),
    ("rogue: the first Eviscerate comes after two strikes", "Classes.lua", '\t\t{ "seq", { "ss", "ss", "snd", "ss", "ss", "ss", "evis", "gouge", "ss", "ss", "evis" },\n',
     '\t\t\t"", "target", need = "nothing" },\n\t\t{ "seq", { "ss", "ss", "snd", "ss", "ss", "evis", "gouge", "ss", "ss", "ss", "evis" },\n', "rogue chains", "fewer than three combo points"),
    ("druid: the bear's macro for low mobs goes to every mob", "Core.lua", "\t\t\tif type(lvl) ~= \"number\" or type(mine) ~= \"number\" or player then return false end\n",
     '\t\t\tif true then return true end\n', "a bear skips Rejuvenation before the form", "Rejuvenation before the form is missing"),
    ("druid: the bear's macro for low mobs keeps Rejuvenation", "Logic.lua", "\t\tc2.prehot, c2.easyBuild = false, true\n",
     '\t\tc2.prehot = true\n', "a bear skips Rejuvenation before the form", "the macro for low mobs is wrong"),
    ("solo: a placeholder quest record is trusted", "QuestHelp.lua", "\t-- (seen 8.12.: \"Hand in: <UNUSED>\" 52 times in one session).\n",
     '\tc.title = "x"\n', "a placeholder record is not trusted", "does not use the game's title"),
    ("paladin: onTarget keeps every seal of the group off between fights", "OneKey.lua", "\t\t\t-- the Crusader)\n",
     '\t\t\tif known[k] and group.onTarget and not pull then break end\n', "Seal of the Crusader before the pull", "Seal of Command is not kept up between fights"),
    ("paladin: a long locale drops the once-a-fight seal line from the fight", "OneKey.lua", "\tlocal FL = CL.fightLine\n",
     '\tFL = nil\n', "Seal of the Crusader before the pull", "lost the once-a-fight seal line"),
    ("paladin: the Crusader seal takes the key between fights", "OneKey.lua", "\t\t\t-- the Crusader)\n",
     '\t\t\tpull = true\n', "Seal of the Crusader before the pull", "with no enemy targeted"),
    ("paladin: /okd crusader off does nothing", "OneKey.lua", "\tfor opt, k in pairs(CL.optional or {}) do\n",
     '\t\tif true then break end\n', "Seal of the Crusader before the pull", "crusader off: F is not the Righteousness chain"),
    ("paladin: a line's without list is read as its first spell only", "OneKey.lua", "\tif e.without then\n",
     '\t\tif type(e.without) == "table" then return line({ e[1], e[2], e[3], e[4], once = e.once, stop = e.stop, need = e.need, without = e.without[1] }) end\n',
     "Seal of the Crusader before the pull", "F is not Judgement (of the Crusader)"),
    ("druid: Rejuvenation is cast with proven low mana", "Logic.lua", "\t\tlocal wantHot = cfg.prehot and known.rejuv and manaOk\n",
     '\t\twantHot = cfg.prehot and known.rejuv\n', "a druid with no form opens with Wrath", "Rejuvenation with too little mana"),
    ("druid: the low-level druid gets no Rejuvenation on the pull", "Logic.lua", "\t\tlocal hot = wantHot and (open or not items.selfcast)\n",
     '\t\thot = nil\n', "a druid with no form opens with Wrath", "Rejuvenation is not in the low-level macro"),
    ("druid: the macro against stealth classes has no Faerie Fire", "Logic.lua", "\t\t\tv[last] = { withFF, 1 }\n",
     '\t\t\tv[last] = { biteLine, 1 }\n', "druid: the usual sequence and the one with more combo points take turns", "against stealth classes is wrong"),
    ("druid: a player as the target gets the ordinary plan", "Core.lua", "\tlocal okP, player = pcall(function()\n",
     '\t\tif true then return false end\n', "druid: the usual sequence and the one with more combo points take turns", "does not get the PvP plan"),
    ("paladin: attacked first with no seal, the usual chain (Judgement stalls)", "OneKey.lua", "\t\t\tlocal t = macros.fightBare and bareAt(GetTime()) and macros.fightBare or macros.fight\n",
     '\t\t\tt = macros.fight\n', "paladin: aura, blessing and seal", "does not put the seal on first"),
    ("paladin: a seal press that did not take waits five minutes", "OneKey.lua", "\t\tfails[tag] = (fails[tag] or 0) + 1\n",
     '\t\trest = nil\n', "paladin: aura, blessing and seal", "not tried again after 20 s"),
    ("paladin: the seal takes the key between fights", "OneKey.lua", "\tlocal b = missingBuff(now, tk == \"hostile\")\n",
     '\tb = missingBuff(now, true)\n', "paladin: aura, blessing and seal", "takes the key with no enemy targeted"),
    ("paladin: the seal is not read while mounted (stale at a daze)", "OneKey.lua", "\tlocal key = db.key or \"F\"\n",
     '\tif IsMounted and IsMounted() then return "", tr("mounted") end\n', "paladin: aura, blessing and seal", "knocked off the mount"),
    ("paladin: the seal alone is cast on every press (levels 1-3)", "OneKey.lua", "\t\tif #list == 1 and e.once then",
     ' return ("/cast %s%s"):format(e[3] or "", list[1]) end if false then', "paladin: aura, blessing and seal", "the seal is not cast once a target"),
    ("paladin: the seal-first chain puts the seal on again for every add", "OneKey.lua", "\t\tif e.stop and e[4] then\n",
     '\t\t\tif e[4] == "combat" then return ("/castsequence %sreset=target %s, null"):format(e[3] or "", table.concat(list, ", ")) end\n', "paladin: aura, blessing and seal", "once a fight"),
    ("paladin: a long locale drops the seal line (chain starts at Judgement)", "OneKey.lua", "\t\tlocal t = build(bare, head)\n",
     '\t\tlocal CL = { pull = CL.pull }\n', "paladin: aura, blessing and seal", "long locale"),
    ("paladin: a seal about to run out is not put on again", "OneKey.lua", "\t\t\t\tlocal short = left and left < group.refresh\n",
     '\t\t\t\tshort = false\n', "paladin: aura, blessing and seal", "10 s left is not put on again"),
    ("druid: the PvP sequence fires out of our own stealth", "Logic.lua", "\t\tlocal at = known.pounce and pvpLine:find(formCond, 1, true)\n",
     '\t\tat = nil\n', "druid: the usual sequence and the one with more combo points take turns", "no [nostealth]"),
    ("druid: the PvP macro has no Pounce", "Logic.lua", "\t\tlocal text = fit(v)\n",
     '\t\ttext = text:gsub("Pounce", "")\n', "druid: the usual sequence and the one with more combo points take turns", "the PvP macro is wrong"),
    ("druid: the low-level opener is lost (Moonfire first again)", "Logic.lua", "\t\tlocal open = cfg.pull and known.wrath and (known.moonfire or wantHot)\n",
     '\t\topen = false\n', "a druid with no form opens with Wrath", "no Wrath opener before the fight"),
    ("druid: a new druid gets no default key (F does nothing)", "Core.lua", "\t\tlocal fresh = false\n",
     '\t\tdb.unbound = true\n', "keys: a new druid (no key saved)", "F is not bound after login"),
    ("druid: /okd unbind is forgotten at the next login", "Core.lua", "db.key, db.unbound = nil, true\n",
     '\t\tdb.unbound = nil\n', "keys: a new druid (no key saved)", "bound F again"),
    ("mage: the mob's way is not read (away gets no second opener)", "OneKey.lua", "\tlocal way = mobWay(d, GetTime and GetTime() or 0)\n",
     '\tway = nil\n', "mage: the opener follows the mob's way", "moving away"),
    ("mage: a mob that stands or comes closer keeps two openers", "OneKey.lua", "\tlocal way = mobWay(d, GetTime and GetTime() or 0)\n",
     '\tif way == "same" or way == "closer" then way = nil end\n', "mage: the opener follows the mob's way", "not one Fireball"),
    ("mage: the player's own steps are read as the mob's way", "OneKey.lua", "local function mobWay(d, now)\n",
     '\tif GetUnitSpeed and GetUnitSpeed("player") > 0 then return "away" end\n', "mage: the opener follows the mob's way", "the player moving"),
    ("mage: the out-of-range hint is lost", "OneKey.lua", "local function alertText(now)\n",
     '\tif CL and CL.alert and CL.alert.bolt and locked() then return nil end\n', "mage: in a fight the HUD says when Frostbolt", "Frostbolt out of range in a fight: no hint"),
    ("secret health compared", "Core.lua", "local function update()\n",
     '\tif UnitHealth("player") < 100 then return end\n', "smoke: druid", "compare"),
    ("spell cast from Lua (automation)", "Core.lua", "local function update()\n",
     '\tif false then CastSpellByName("Wrath") end\n', "security", "uses CastSpellByName"),
    ("automation hidden behind _G", "OneKey.lua", "local function update()\n",
     '\tif false then _G.UseAction(1) end\n', "security", "uses UseAction"),
    ("API name built from strings", "Ranks.lua", "local function run(say)\n",
     '\tlocal f = _G["Cast" .. "SpellByName"]\n', "security", "computed key"),
    ("dynamic code", "QuestHelp.lua", "local _, ns = ...\n",
     'local _ls = loadstring\n', "security", "uses loadstring"),
    ("chat message sent (network)", "OneKey.lua", "local function update()\n",
     '\tif false then SendChatMessage("hi", "SAY") end\n', "security", "uses SendChatMessage"),
    ("script in XML", "Bindings.xml", "</Bindings>",
     None, "security", "inline script"),
    ("secure button changed in combat (taint)", "Core.lua", "local function combatHud()\n",
     '\tbutton:SetAttribute("macrotext", "")\n', "smoke: druid", "in combat"),
    ("macro over 255 characters", "Logic.lua", "\tlocal fight = fit(L)\n",
     '\tfight = fight .. ("\\n/say x"):rep(60)\n', "macro", "chars"),
    ("pull spell dropped from the macro", "Logic.lua", "\tlocal fight = fit(L)\n",
     '\tfight = fight:gsub("nocombat", "combat")\n', "macro", "out-of-combat pull"),
    ("a pre-fight offer that fails holds the key", "OneKey.lua", "local function mayTry(tag, now, rest)\n",
     '\tif true then return true end\n', "priest", "holds the key"),
    ("a reactive spell is named when it cannot be used", "OneKey.lua",
     "\t\t\t\tshow = ok and not secret(usable) and usable == true\n",
     '\t\t\t\tshow = true\n', "warrior", "a hint with nothing usable"),
    ("hammering the key holds a pre-fight offer", "OneKey.lua", "\tif t.skip then return false end\n",
     '\tif fightPress > t.offered then t.pressed = fightPress end\n', "try once", "hammering"),
    ("a secret usable answer read as yes", "OneKey.lua",
     "\t\t\t\tlocal ok, usable = pcall(C_Spell.IsSpellUsable, name)\n",
     '\t\t\t\tif secret(usable) then usable = true end\n', "hints fail closed", "a hint from a secret answer"),
    ("automation behind an alias table", "OneKey.lua", "local function update()\n",
     '\tlocal m = C_Macro if false then m.RunMacroText("/cast Wrath") end\n', "security", "RunMacroText as a field"),
    ("a button clicked from Lua", "QuestList.lua", "local function paint()\n",
     '\tif false then OneKeyMain:Click() end\n', "security", "Click as a field"),
    ("a timer that could act", "OneKey.lua", "local function update()\n",
     '\tif false then C_Timer.NewTimer(1, update) end\n', "security", "uses C_Timer.NewTimer"),
    ("secret health behind another name", "Core.lua", "local function update()\n",
     '\tlocal hp = UnitHealth\n', "security", "takes UnitHealth as a value"),
    ("All The Things licence notice removed", "QuestDataNew.lua", "local _, ns = ...\n",
     None, "security", "All The Things MIT notice"),
    ("Questie data in the Forever quest file", "QuestDataNew.lua", "local _, ns = ...\n",
     "-- merged from QuestieDB\n", "security", "another source"),
    ("_G under another name", "OneKey.lua", "local function update()\n",
     '\tlocal g = _G if false then g["Cast" .. "SpellByName"]("Wrath") end\n', "security", "_G used as a value"),
    ("an API name spelt with an escape", "OneKey.lua", "local function update()\n",
     '\tif false then _G["CastSpellByN\\97me"]("Wrath") end\n', "security", "string names CastSpellByName"),
    ("code in a data file", "QuestDataNew.lua", "ns.QDBX = {\n",
     '[1]="x", [2]=RunMacroText"/cast Wrath",\n', "security", "not a data record"),
    ("the list breaks on a hand-in elsewhere", "QuestHelp.lua", "\t\telse\n\t\t\tfar[#far + 1] = e\n",
     '\t\t\tfar[#far] = { e = e }\n', "solo: a finished quest", "QH.Plan raised"),
    ("the probe helper called with a built path", "Core.lua", "local function update()\n",
     '\tif false then call("Cast" .. "SpellByName", "Wrath") end\n', "security", "not a literal"),
    ("a fight's presses count as the try for a buff", "OneKey.lua",
     "\t\t\tfightPress, pressedOffer = GetTime(), (not locked()) and onKey or nil\n",
     '\t\t\tif locked() then pressedOffer = "buff:ai" end\n', "try once: a fight", "attacked first"),
    ("pfQuest licence notice removed", "QuestData.lua", None, None, "security", "MIT notice"),
    ("data from another quest database", "QuestData.lua", "local _, ns = ...\n",
     "-- merged from QuestieDB\n", "security", "another source"),
    ("data from another database, deep in the file", "QuestData.lua", "$END",
     "\n-- extra quests from wowhead\n", "security", "another source"),
    ("the session line loses the addon version", "OneKey.lua", "local function logStart()\n",
     '\tlocal VERSION = nil\n', "log: every class", "addon version"),
    ("release: the scan step switched off", "../.github/workflows/release.yml", "      - run: python3 -I security/scan.py\n",
     "        if: false\n", "release: a new version", "condition was added"),
    ("release: the beta upload called as a release", "../.github/workflows/release.yml", "      prerelease: true",
     " # was\n      prerelease: false", "release: a new version", "line is gone or changed"),
    ("promote: the checksum no longer stops it", "../.github/workflows/promote.yml", 'sha256sum -c "OneKeyForever-$v.zip.sha256"',
     " || true", "release: a new version", "line is gone or changed"),
    ("druid: Dash on Alt+G although it is on its cooldown", "Logic.lua",
     "\t\t\tout.run = (\"/cast [noform:%d] %s\\n/cast [form:%d] %s\"):format(C, N.cat, C, N.dash)\n",
     "\t\t\tout.runSlow = out.run\n", "druid: Alt+G runs", "without Dash at 30"),
    ("druid: Dash's own cast is not remembered", "Core.lua", "\t\t\t\tif name == N.dash then dashAt = GetTime() end\n",
     "\t\t\t\tdashAt = -300\n", "druid: Alt+G runs", "cast seconds ago"),
    ("druid: the elite hint reads the class unguarded", "Core.lua", "local function targetElite()\n",
     '\tif UnitClassification("target") == "elite" then return true end\n', "druid: Alt+G runs", "on a friendly target"),
    ("druid: in the water the HUD sends a fighting cat into Aquatic Form", "Core.lua",
     '\t\treturn UnitCanAttack and UnitCanAttack("player", "target"), UnitIsDead and UnitIsDead("target")\n\tend)\n',
     "\tfoe = false\n", "druid: in water F holds", "an enemy as the target"),
    ("druid: the finisher plans never take turns", "Core.lua",
     '\tif event == "PLAYER_REGEN_ENABLED" and db then db.biteTurn = not db.biteTurn end\n',
     "\tif db then db.biteTurn = false end\n", "druid: the usual sequence", "do not take turns"),
    ("druid: the big warnings are never shown", "Core.lua", "local function setAlert(text)\n",
     "\tdo return end\n", "druid: the warnings are shown big", "the big text says"),
    ("druid: a cat gone bear has no hit on F", "Logic.lua", "\t\tlocal tookMoon = false\n",
     "\t\tB = nil\n", "druid: the usual sequence", "a bear has no Swipe on F"),
    ("interrupt: the player's own cast counts as the target's", "Casting.lua", "f:SetScript(\"OnEvent\", function(_, event, unit)\n",
     "\tunit = \"target\"\n", "interrupt: the target casts, the mage", "own cast counts"),
    ("interrupt: a secret cast end is compared", "Casting.lua", "\t\tif ok then\n",
     "\t\t\tif endMs and endMs < 0 then return 0 end\n", "interrupt: the target casts, the mage", "compare"),
    ("interrupt: a key is named while its spell is on cooldown", "OneKey.lua", "\t\t\tlocal left, sure = cooldownLeft(r.spell, now)\n",
     "\t\t\tsure = true left = 0\n", "interrupt: the target casts, the mage", "on cooldown is named"),
    ("log: a finisher loses its combo points", "Core.lua", "\t\t\t\tif isFinisher(name) and lg.cp then\n",
     "\t\t\t\t\tlg.cp = nil\n", "log: warnings", "five combo points"),
    ("log: a warning keeps its colour codes", "Core.lua", "\twarnLog[plainWarn] = now\n",
     "\tplainWarn = text\n", "log: warnings", "colour codes"),
    ("log: damage by spell, weakest first", "Core.lua", "\ttable.sort(rows, function(a, b) return a[2] > b[2] end)\n",
     "\ttable.sort(rows, function(a, b) return a[2] < b[2] end)\n", "log: warnings", "damage by spell is"),
    # (the three below from the review of 0.39.0: guards never run on secret data)
    ("log: a secret meter number is compared", "Core.lua", "\t\tlocal id, amount = sp.spellID, sp.totalAmount\n",
     "\t\tif amount and amount < 0 then amount = 0 end\n", "log: warnings", "spells are secret"),
    ("log: secret combo points are compared", "Core.lua",
     "\t\tlocal ok, cp = pcall(GetComboPoints or function() return nil end, \"player\", \"target\")\n",
     "\t\tif cp and cp > 0 then lg.cp = cp end\n", "log: warnings", "compare"),
    ("log: the meter's source is used when secret", "Core.lua", "\tguid = guid or (UnitGUID and UnitGUID(\"player\"))\n",
     "\tif session and session.combatSources and session.combatSources[1] then guid = session.combatSources[1].sourceGUID end\n",
     "log: warnings", "secret source GUID"),
    # rogue stun lock (0.40.0)
    ("rogue: the stun lock gives way when the fight starts", "OneKey.lua",
     "\t\tif current.text and current.text == macros.fightStealth and GetTime() - fightPress <= 1.5 then chosen = true end\n",
     "\t\tchosen = false\n", "rogue in stealth", "left the key in the fight"),
    ("rogue: the stun lock stays when attacked first", "OneKey.lua",
     "\t\tif current.text and current.text == macros.fightStealth and GetTime() - fightPress <= 1.5 then chosen = true end\n",
     "\t\tif current.text and current.text == macros.fightStealth then chosen = true end\n", "rogue in stealth", "attacked first"),
    ("rogue: a finisher of a higher rank is not known", "OneKey.lua",
     "\tfor _, k in ipairs(CL and CL.finishers or {}) do if N[k] and N[k] == name then fin = true end end\n",
     "\tfin = fin and type(name) == \"string\" and #name < 10\n", "rogue in stealth", "rank 4"),
    ("engine: a power update rebuilds the macros", "OneKey.lua",
     "\t\tif arg1 == \"player\" and arg2 == \"COMBO_POINTS\" then noteCombo() end\n",
     "\t\tdirty = true\n", "rogue in stealth", "power update rebuilt"),
    ("rogue: stealth is not looked at", "OneKey.lua",
     "\t\tif macros.fightStealth and not secret(hidden) and hidden == true then\n",
     "\t\t\tif true then return macros.fight, tr(\"fight\", key) end\n", "rogue in stealth", "usual chain"),
    ("rogue: a finisher loses its combo points", "OneKey.lua",
     "\tif fin and lg.cp then\n",
     "\t\tlg.cp = nil\n", "rogue in stealth", "three combo points"),
    # 0.41.0: the rogue's go-behind text, Backstab with a dagger; the druid's plan B
    ("rogue: the go-behind text never shows", "OneKey.lua",
     "\tlocal B = CL and CL.behindAfter\n", "\tB = nil\n", "rogue: with a dagger", "behind"),
    ("rogue: an off-hand dagger counts", "OneKey.lua",
     "\t\t\tif ok2 and classID and not secret(classID) and not secret(subID) then\n", "\t\t\t\tdo return true end\n", "rogue: with a dagger", "without a main-hand dagger"),
    ("rogue: /okd behind off is ignored", "OneKey.lua",
     "\t\tdb.behind = rest == \"on\"\n", "\t\tdb.behind = true\n", "rogue: with a dagger", "behind off"),
    ("druid: plan B has the usual number of Claws", "Logic.lua",
     "\t\t\t\tfor _ = 1, 3 do t[#t + 1] = N.claw end\n", "\t\t\t\ttable.remove(t)\n", "druid: the usual sequence", "plan B is not"),
    # 0.42.0: combo points on the HUD
    ("hud: the rogue's combo points are never shown", "OneKey.lua",
     "\t\t\tlocal label = tr(\"cFight\", db.key or \"F\")\n", "\t\t\tdo hud.cpLabel = nil end\n\t\t\tGetComboPoints = nil\n", "hud: combo points", "rogue: no"),
    ("hud: the druid's combo points are never shown", "Core.lua",
     "\t\tif form == \"cat\" and type(text) == \"string\" and not text:find(\"|c\", 1, true) then\n", "\t\t\tdo return setHud(text) end\n", "hud: combo points", "druid: no"),
    # 0.43.0: plan A, with Faerie Fire, by default
    ("druid: the plans take turns without being asked", "Core.lua", "\tlocal mode = db and db.finisher or \"rip\"\n",
     "\tif not (db and db.finisher) then mode = \"test\" end\n", "druid: the usual sequence", "does not hold plan A"),
    # scanner doors (review findings of 0.40.0 and 0.41.0): the same automation behind another name
    ("scan: a slash command called from the game's table", "OneKey.lua", "local function update()\n",
     '\tif false then SlashCmdList.CAST("Wrath") end\n', "security", "slash command table SlashCmdList"),
    ("scan: the secure slash command table", "OneKey.lua", "local function update()\n",
     '\tif false then SecureCmdList.CAST("Wrath") end\n', "security", "slash command table SecureCmdList"),
    ("scan: the slash command table under another name", "OneKey.lua", "local function update()\n",
     '\tlocal s = SlashCmdList if false then s["CA" .. "ST"]("Wrath") end\n', "security", "calls a field by a computed name"),
    ("scan: the slash command hash table", "OneKey.lua", "local function update()\n",
     '\tif false then hash_SlashCmdList["/CAST"]("Wrath") end\n', "security", "slash command table hash_SlashCmdList"),
    ("scan: a permanent key binding", "OneKey.lua", "local function update()\n",
     '\tif false then SetBinding("F", "MOVEFORWARD") end\n', "security", "uses SetBinding"),
    ("scan: the player's bindings saved", "OneKey.lua", "local function update()\n",
     '\tif false then SaveBindings(2) end\n', "security", "uses SaveBindings"),
    ("scan: a slash command typed into the chat box", "OneKey.lua", "local function update()\n",
     '\tif false then DEFAULT_CHAT_FRAME.editBox:SetText("/cast Wrath") end\n', "security", "chat edit box editBox"),
    ("scan: a method called by a name put together", "OneKey.lua", "local function update()\n",
     '\tlocal b = buttons.fight if false then b["Cl" .. "ick"](b) end\n', "security", "strings put together name Click"),
    ("scan: a method name written backwards", "OneKey.lua", "local function update()\n",
     '\tlocal n = ("kcilC"):reverse()\n', "security", "names Click backwards"),
    ("scan: a C_ table indexed with a built key", "OneKey.lua", "local function update()\n",
     '\tlocal use = C_Container["Use" .. "ContainerItem"]\n', "security", "C_Container indexed with a computed key"),
    ("scan: a C_ table in brackets indexed with a format()", "OneKey.lua", "local function update()\n",
     '\tlocal use = (C_Spell)[string.format("%s%s", "Cast", "Spell")]\n', "security", "C_Spell indexed with a computed key"),
    ("scan: a C_ table behind an or, indexed with a variable", "OneKey.lua", "local function update()\n",
     '\tlocal k = "x" local use = (nil or C_Container)[k]\n', "security", "C_Container indexed with a computed key"),
    ("scan: an XML handler given by function name", "Bindings.xml", "</Bindings>",
     '\t<Frame><Scripts><OnUpdate function="X"/></Scripts></Frame>\n', "security", "XML handler given by function"),
    ("scan: an XML handler given by method name", "Bindings.xml", "</Bindings>",
     '\t<Frame><Scripts><OnLoad method="Click"/></Scripts></Frame>\n', "security", "XML handler given by method"),
    ("scan: /run in macro text", "OneKey.lua", "local function update()\n",
     '\tlocal m = "/cast Wrath\\n/run x()"\n', "security", "clicks a button: /run"),
    ("scan: /click in macro text", "OneKey.lua", "local function update()\n",
     '\tlocal m = "/click OneKeyFight"\n', "security", "clicks a button: /click"),
    ("scan: a secure attribute set from a timer", "OneKey.lua", "local function update()\n",
     '\tC_Timer.After(1, function() buttons.fight:SetAttribute("macrotext", "") end)\n', "security", "SetAttribute in a timer"),
    ("scan: an attribute driver", "OneKey.lua", "local function update()\n",
     '\tif false then RegisterAttributeDriver(buttons.fight, "macrotext", "[combat] a; b") end\n', "security", "uses RegisterAttributeDriver"),
    ("scan: a state driver", "OneKey.lua", "local function update()\n",
     '\tif false then RegisterStateDriver(buttons.fight, "x", "[combat] 1; 0") end\n', "security", "uses RegisterStateDriver"),
    ("scan: secret health kept in a local and compared later", "OneKey.lua", "local function update()\n",
     '\tlocal h = UnitHealth("player")\n\tif h < 50 then return end\n', "security", "on h, a value from UnitHealth"),
    ("scan: secret health out of pcall and compared", "OneKey.lua", "local function update()\n",
     '\tlocal okh, h = pcall(UnitHealth, "player")\n\tif okh and h < 50 then return end\n', "security", "on h, a value from UnitHealth"),
    ("scan: secret health compared in brackets", "OneKey.lua", "local function update()\n",
     '\tif (UnitHealth("player")) < 50 then return end\n', "security", "compares or computes on UnitHealth"),
    ("scan: secret health through math.max", "OneKey.lua", "local function update()\n",
     '\tlocal h = math.max(UnitHealth("player"), 1)\n', "security", "computes on UnitHealth with max"),
    ("scan: secret health tested against zero", "OneKey.lua", "local function update()\n",
     '\tlocal h = UnitHealth("player")\n\tif h == 0 then return end\n', "security", "on h, a value from UnitHealth"),
    ("pvp: a player attacking first gets the mob's chain", "OneKey.lua", "\t\t\tif macros.pvp and isPlayer then t = macros.pvp end\n",
     '\t\t\tt = macros.fight\n', "pvp: every class has its chain", "a player attacked first and F is not the PvP chain"),
    ("pvp: the rogue spends points on Slice and Dice in a duel", "Classes.lua",
     '\t\t{ "seq", { "ss", "ss", "ss", "evis", "gouge", "ss", "ss", "ss", "evis" }, "", "target/combat", without = "kidney" },\n',
     '\t\t{ "seq", { "snd" }, "", "target", need = "kidney" },\n', "pvp: every class has its chain", "'Slice and Dice' in the PvP chain"),
    ("pvp: the paladin judges the Crusader on a player", "OneKey.lua",
     "\t\t\tlocal pass = pull and group.onTarget == k and CL.pvp and playerTarget()\n",
     '\t\t\tpass = false\n', "pvp: every class has its chain", "not Seal of Righteousness"),
    ("druid: no PvP chain before Pounce", "Logic.lua", '\tif mode == "cat" and F and biteLine then\n',
     '\t\tif not known.pounce then return out end\n', "druid: the usual sequence and the one with more combo points take turns",
     "no PvP chain before Pounce"),
    ("pvp: a long locale leaves the paladin's chain with no seal", "OneKey.lua",
     "\t\tif CL.pvpLine and not t:find(CL.pvpLine, 1, true) and CL.pvpShort then\n",
     '\t\t\tif true then t = t end elseif false then\n', "paladin: Seal of the Crusader", "PvP chain can start at Judgement"),
    ("pvp: the PvP chain from the last look stays on for a mob", "OneKey.lua",
     "\t\tif macros.pvp and current.text == macros.pvp and not isPlayer then chosen = false end\n",
     '\t\tif macros.pvp and current.text == macros.pvp then chosen = true end\n', "pvp: every class has its chain",
     "is not the fight chain"),
    ("pvp: a chain without a must-have spell is used", "OneKey.lua",
     "\t\t\tif known[k] and N[k] and not t:find(N[k], 1, true) then whole = false end\n",
     '\t\t\twhole = true\n', "pvp: every class has its chain", "a PvP chain without Auto Shot or its slow"),
]


def run_suite(root, only=None):
    cmd = [sys.executable, "-I", os.path.join(root, "tests", "run_tests.py")]
    if only:
        cmd += ["-k", only]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def copy_repo():
    tmp = tempfile.mkdtemp()
    dst = os.path.join(tmp, "repo")
    shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(".git", "dist", "__pycache__"))
    return tmp, dst


def main():
    tmp, dst = copy_repo()
    code, out = run_suite(dst)
    shutil.rmtree(tmp, ignore_errors=True)
    if code != 0:
        print("BASELINE FAILED: the unchanged suite must pass before mutants mean anything")
        print(out[-2000:])
        sys.exit(2)
    print("baseline: the unchanged suite passes")
    failures = []
    for name, f, anchor, insert, only, expect in MUTANTS:
        tmp, dst = copy_repo()
        path = os.path.join(dst, "OneKeyDruid", f)
        src = open(path, encoding="utf-8").read()
        if f == "Bindings.xml":
            src = src.replace(anchor, (insert or '\t<Binding name="X">CastSpellByName("Wrath")</Binding>\n') + anchor, 1)
        elif insert is None and f == "QuestDataNew.lua":
            src = src.replace("All The Things", "someone").replace("MIT", "")
        elif anchor is None:
            src = src.replace("pfQuest", "someone").replace("MIT", "")
        elif anchor == "$END":
            src = src + insert
        else:
            if anchor not in src:
                print("STALE   %s: anchor not found in %s (update the mutant)" % (name, f))
                failures.append(name)
                shutil.rmtree(tmp, ignore_errors=True)
                continue
            src = src.replace(anchor, anchor + insert, 1)
        open(path, "w", encoding="utf-8").write(src)
        code, out = run_suite(dst, only)
        caught = code != 0 and expect in out
        why = "" if caught else ("  (suite passed)" if code == 0 else "  (failed without %r)" % expect)
        print(("CAUGHT  " if caught else "MISSED  ") + name + why)
        if not caught:
            failures.append(name)
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%d/%d faults caught" % (len(MUTANTS) - len(failures), len(MUTANTS)))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()

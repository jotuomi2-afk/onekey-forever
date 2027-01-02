# Test policy and strategy — OneKey Forever

The structure follows ISO/IEC/IEEE 29119-3 (organisational test policy, test
strategy, risk register, test plan, completion report), scaled down for a
one-person addon. Testing is risk based (29119-2): each risk below has an
owner test, and a risk without a test is a gap that blocks a release.

## 1. Test policy

* An addon that breaks in combat costs the player a character death, so the
  combat path is held to the strictest gates.
* The addon must stay inside Blizzard's rules for addons. One press does at
  most one action. Nothing runs on its own. There is no automation of play.
  The tests prove that the secure path is never changed in combat (taint).
* No user data leaves the machine. SavedVariables and logs are never
  uploaded, and no test fixture contains real player data.
* Only MIT-licensed third-party data (pfQuest, All The Things) is shipped.
* A failing gate stops the release; nothing is waived silently.

## 2. Test levels and types

| Level | What | Tool | When |
|---|---|---|---|
| L1 static | Security rules R1–R8: forbidden APIs, network and file access, globals, licence markers, workflow pinning | `security/scan.py` | every commit, CI |
| L2 unit | Macro builder at every level, form and setting; 255-character limit; toc and version agreement; quest-data integrity | `tests/run_tests.py` | every commit, CI |
| L3 integration | The whole addon loaded in a simulated client (`tests/wowstub.lua`): secret values raise on comparison or arithmetic; secure changes in combat are recorded and blocked, as in the client; events reach only frames that registered them; timers run; the damage meter returns secret values in combat | `tests/run_tests.py` | every commit, CI |
| L3 property / fuzz | Random reproducible sessions for nine classes: random targets, combat, forms, zones, deaths, events, and slash input, including junk; client variations (no scale curve, no damage meter) | `tests/fuzz_test.py` | 40 runs per class in CI, 500 before a release |
| L3 performance | `QuestHelp.Refresh` + `Hint` under 8 ms per call | `tests/run_tests.py` | every commit |
| Test-quality check | Mutation check: the unchanged suite must pass first, then 29 planted faults must each fail the named test with the expected message | `tests/mutation_check.py` | CI |
| Coverage | Approximate line coverage with a Lua line hook; gate 65 % | `OKD_COVERAGE=1 tests/run_tests.py --min-coverage 65` | CI |
| L4 acceptance | Playing in the real client: `/okd runtest`, session log, `tools/analyze_log.py` | manual | before a release |

The pyramid is deliberate. Most checks are fast unit and simulated-client
tests, and only the last level needs the game. The real client cannot be
driven by tests without breaking the no-automation policy.

## 3. Entry and exit criteria

Entry (a change may be tested): it compiles in Lua 5.1, and the toc lists every file.

Exit (a release may be built), the quality gates:

1. Every test in `run_tests.py` passes.
2. The fuzz run passes (500 runs per class before a release).
3. All mutants are caught.
4. The scan reports no findings.
5. Line coverage is at least 65 %.
6. Every requirement in section 5 has a passing test.
7. One session has been played in the real client with no Lua error.
8. The tag matches the toc version (checked by the release workflow).

## 4. Risk register

Likelihood (L) and impact (I) are rated 1–3; their product sets the depth of testing.

| ID | Risk | L | I | Mitigation and test |
|---|---|---|---|---|
| RK1 | A Lua error in combat stops the key | 2 | 3 | REQ-01, fuzz I1 |
| RK2 | Taint: a secure attribute or binding changes in combat and is blocked | 2 | 3 | REQ-02, fuzz I2 |
| RK3 | A macro over 255 characters is cut and loses a spell | 3 | 2 | REQ-03, fit() priorities |
| RK4 | Arithmetic on a secret value raises an error | 2 | 3 | REQ-04, the stub raises |
| RK5 | A fight never shifts into a form | 2 | 2 | REQ-05 |
| RK6 | The pull spell falls out of the macro (seen at level 32) | 2 | 2 | REQ-06 |
| RK7 | Quest data of an incompatible licence gets in | 1 | 3 | REQ-07, scan R6, mutant |
| RK8 | Quest hints for the wrong faction or class | 2 | 1 | REQ-08 |
| RK9 | Rank updating moves buttons in combat or with a full cursor | 1 | 2 | REQ-09 |
| RK10 | A leaked global clashes with another addon | 2 | 1 | REQ-10, fuzz I5 |
| RK11 | Quest refresh causes stutter | 1 | 2 | REQ-11 |
| RK12 | Junk slash input crashes the addon | 2 | 1 | REQ-12 |
| RK13 | Supply-chain attack through CI actions or Python packages | 1 | 3 | REQ-13, pinned SHAs, hashed requirements |
| RK14 | Automation creeps in (a button or timer acts without a press) | 1 | 3 | REQ-14, scan R1/R2 (tokenizer, `_G` lookups, XML scripts, slash command tables, edit box, bindings, drivers, built names, timer `SetAttribute`), 22 scan mutants |
| RK15 | The "find a target" press also pulls, past the elite/+3 guard | 2 | 2 | REQ-20 |
| RK16 | The AFK alarm stays silent | 2 | 2 | REQ-16 |
| RK17 | After a /reload in combat the keys do nothing | 1 | 3 | REQ-18 |
| RK18 | Quest hints offer the other faction's quests | 2 | 1 | REQ-08 (independent list of known Horde quests) |
| RK19 | A spell on cooldown or out of range early in a macro stops it, so the key does nothing | 3 | 2 | REQ-22 |
| RK20 | A buff, shield, imbue or opener that cannot be cast holds the fight key out of combat | 2 | 3 | REQ-44 (hammering, key-up and other keys tested), two mutants |
| RK21 | The quest guide sends a lone player to a group quest, a dungeon or mobs far over their level | 2 | 2 | REQ-51, REQ-52 |
| RK22 | Data from a second source (All The Things) breaks the licence rule or repeats pfQuest's quests | 1 | 3 | REQ-07, REQ-53, scan R6, two mutants |
| RK23 | The quest list taints the fight keys or acts for the player (a click that casts, targets or moves) | 1 | 3 | REQ-54, scan R1 (Click, aliased calls), mutants |
| RK24 | A hint reads a secret value in combat, or names a key from a value it could not read | 2 | 2 | REQ-45, REQ-55, mutant |
| RK25 | A version is published with no person pressing a button: a broken or unchecked build reaches players, or a beta is called a release with no play behind it | 2 | 3 | REQ-56, REQ-57, mutant (version stamp); every check runs in the release job before the release is made; a new version is only ever a pre-release |

## 5. Requirements and traceability

The test `traceability: every requirement has a test` reads this table and
fails when a test listed here does not exist in the suite. A requirement can
point to several tests; names are matched on their beginning.

| REQ | Requirement | Tests |
|---|---|---|
| REQ-01 | The addon loads and runs a session for every class without a Lua error | smoke:; fuzz |
| REQ-02 | Nothing secure changes during combat | smoke:; fuzz |
| REQ-03 | Every macro fits 255 characters | macro: druid macros fit |
| REQ-04 | Secret values are only displayed, never computed | smoke:; fuzz |
| REQ-05 | Every melee fight shifts into its form, and nuke mode ends in a form | macro: druid macros fit; macro: nuke mode |
| REQ-06 | Faerie Fire and the out-of-combat pull stay in the macro at every level | macro: druid macros fit |
| REQ-07 | Quest data comes only from pfQuest (MIT) and, for the quests Forever added, All The Things (MIT), each file with its notice and generator | questdata:; questdatanew:; security: |
| REQ-08 | Quest hints respect faction, race and class | questhelp: |
| REQ-09 | Rank upgrades happen only out of combat, once per spell | ranks: |
| REQ-10 | No globals beyond the documented ones | fuzz |
| REQ-11 | Quest refresh stays under its time budget | performance: |
| REQ-12 | Any slash input is handled without an error | fuzz |
| REQ-13 | CI actions are pinned to commits and Python packages to hashes | security: |
| REQ-14 | No automation: no API that acts without a key press | security: |
| REQ-15 | toc, Core.lua and OneKey.lua carry the same version | toc: |
| REQ-16 | The AFK alarm sounds when the player is attacked after being idle | alarm: |
| REQ-17 | /okd bind and /okd sos take only real keys, and never each other's key | keys: |
| REQ-18 | After a /reload in combat the keys work once the fight ends | reload in combat: |
| REQ-19 | Every class keeps its main spell in the fight macro | macro: every class |
| REQ-21 | The mage's opener: as many Fireballs (two at most) as fit before the slowing Frostbolt lands with the mob still away, worked out before each pull from which spells reach the target and from the cast times; none when attacked first; the chosen macro stays for the fight; /okd opener fixes the count; cooldown spells sit on the helper keys | macro: mage F is Frostbolt; mage: the opener by distance |
| REQ-22 | No macro (F, G, the druid keys) tries anything that can fail (cooldown, range, target type, position, a potion) before another spell: the client stops a macro at the first failed cast | macro: nothing that can fail |
| REQ-24 | The rogue chains its stuns inside one sequence: Cheap Shot from stealth and Gouge in the open fight; Kidney Shot only in the stealth chain (REQ-65; from 0.46.7 not in the open fight) | macro: rogue chains |
| REQ-26 | Rooted, the druid breaks free with Shift+G in any form (cat and bear swap: Forever has no powershift); from caster form the HUD offers Ctrl+G back | druid: rooted |
| REQ-27 | From the log of 20.11.: Faerie Fire once per round at most (not every sequence), Ctrl+F follows the pull guard, half health after a corpse run makes F heal or rest | druid: log of 20.11. |
| REQ-28 | No heal at full health before a pull: a heal needs at least 15 % health missing; buffs come first | logic: no heal at full health |
| REQ-29 | The druid's G: Rejuvenation with the potion first, then the bear (a line of its own from 0.50.0), then Nature's Grasp in the bear (only when ready at the fight's start; from 0.50.0, REQ-99); never a loop back onto a cooldown | druid: G is |
| REQ-30 | Prowl pressed outside cat form shifts to cat first: Prowl on the bars becomes the OKD Prowl macro, once per slot, out of combat | druid: Prowl on the bar |
| REQ-31 | Out of combat, in water F holds Aquatic Form, and on land again the fighting form | druid: in water |
| REQ-32 | Hunter: in melee the HUD points to Ctrl+F (Wing Clip, Mongoose Bite, Raptor Strike); the spoken error is off (restorable) | hunter: in melee |
| REQ-33 | Warlock: F puts Corruption, Bane of Agony and Siphon Life on once per target, then wands (Shadow Bolt only with no wand); no F line cuts Drain Life short | warlock: DoTs once |
| REQ-34 | Every class writes the session log (S, T, C+, P, A, C-, X, D, L, Z) that tools/analyze_log.py reads; other players are written as "player"; /okd log on/off/clear | log: every class |
| REQ-35 | The druid's G fits the mana the pull leaves: it leaves cat form to heal (and adds Nature's Grasp) only when the pull, the heal (and Grasp) and the bear all fit; otherwise a cat goes straight into the bear | druid: G fits the mana |
| REQ-36 | Short of mana the druid's G drinks a mana potion once a fight, then the bear; a potion still cooling as a fight starts is left out of G | druid: a potion still cooling |
| REQ-37 | Priest: F puts Shadow Word: Pain on once per target, then wands; Mind Flay and Smite only with no wand | priest: Shadow Word: Pain once |
| REQ-38 | Druid: before a pull, 4+ other living enemies in Wrath's range hold F (DO NOT PULL), 2-3 warn; /okd brave on lifts the hold. In bear form G does not leave the form (the potion, and Nature's Grasp in form from 0.49.3) | druid: a camp of enemies |
| REQ-39 | Druid cat F: Rip is the first finisher, Ferocious Bite the second once learned, with three Claws before the Bite; F stays within 255 characters | druid: cat finishers are Rip first |
| REQ-40 | Warrior: F holds no spell that is usable only now and then (Overpower, Execute); they have Ctrl+F and Shift+F | warrior: F is Rend once |
| REQ-41 | Druid F out of combat: in cat or bear form with a target it does not leave the form to renew a Mark with time left; a party member in range without Mark of the Wild gets it ([@partyN]) | logic: a cat with a target keeps its form |
| REQ-25 | The mage keeps the Frostbolt slow up: Fireball only opens. Shift+F is Frostbolt, Ice Lance for a frozen mob. G is the way out: Frost Nova, Blink, Mana Shield once through with the potion, reset by time alone (25 s, not by the end of a fight); Frost Nova and Blink are on no other key; the G hint waits for the sequence | macro: mage F is Frostbolt; mage: the opener by distance; try once: a fight |
| REQ-42 | Mage: out of combat with an enemy picked F casts Ice Barrier first when it is not up and not on cooldown; a press that does not bring the buff does not hold the key; Ice Armor comes before Mage Armor; Ctrl+G is Ice Barrier | mage: Ice Barrier before the pull |
| REQ-43 | Mage HUD: five Frostbolt or Ice Lance casts on a target ask for Cone of Cold (Winter's Chill, level 35; /okd cone off); a minute after Ice Barrier it asks for it again | hud: mage with five Frostbolts |
| REQ-44 | What F offers before a fight (buff, shield, imbue, opener) is tried once: two seconds after the first press of the fight key made while the offer was on it, it is over, however the key is hammered; a key-up, another key or a press while mounted is no try; a buff given up on stays away for five minutes; what the client says cannot be cast is not offered | mage: Ice Barrier before the pull; priest: before the pull; shaman: the weapon imbue; try once: hammering; try once: a press while mounted |
| REQ-45 | The HUD names a helper key when its spell can be used: reactive spells from the client's usable check (Overpower, Execute, Riposte), cooldown spells when ready (Mind Blast) | warrior: F is Rend once; rogue: Riposte; priest: before the pull |
| REQ-46 | Hunter: the shots with a cooldown are one sequence as the last line of F (with Summon Hawk: hawk, Aimed Shot, hawk, Arcane Shot); F keeps the pet, the once-per-target line and Auto Shot within 255 characters | hunter: the cooldown shots |
| REQ-47 | Paladin: aura, blessing and seal are kept up out of combat; F is Judgement and Holy Strike in one sequence, the seal again after two rounds | paladin: aura, blessing and seal |
| REQ-48 | Shaman: out of combat F puts the weapon imbue on (Windfury over Rockbiter); F is Lightning Bolt to pull, then Flame Shock, Stormstrike, Earth Shock in one sequence | shaman: the weapon imbue |
| REQ-49 | Priest: from level 10 F shields before the pull (not under Weakened Soul) and opens with Mind Blast; the wand stays the last line of F with Shadowform too | priest: before the pull; priest: Shadow Word: Pain once |
| REQ-50 | Rogue: Slice and Dice is the first finisher, after two Sinister Strikes; when both miss the sequence waits on a finisher with no combo point, and the HUD then names Gouge (Alt+F), which gives one; the chain with Cheap Shot fits 255 characters | macro: rogue chains; rogue: with no combo point |
| REQ-23 | The HUD tells a mage in melee to press the emergency key (Frost Nova, then Blink), then Shift+F for Frostbolt and Ice Lance | hud: mage hit in melee |
| REQ-20 | With no enemy targeted, the key only targets; the next update checks the target before attacking | macro: every class; smoke: |
| REQ-51 | The solo rating: a quest the game tags for a group, with an elite objective or in a dungeon needs a group; a target, an item's every source or a hand-in with no place outdoors is "unsure" (how dungeon quests look in the data) and left apart; mobs or a quest 3 levels over the player is too hard; 6 under gives little XP; ordinary quests carry no flag | solo: the rating; questdata: |
| REQ-52 | The zone plan: hand-ins first, then one walk from the last hand-in through what one player can take and do (nearest next, by worth), group, unsure and too-hard quests apart with the reason; a hand-in on another map is listed under Elsewhere and never breaks the list; the hint never names a group quest while a solo one is there; no quest of the other side is offered | solo: the plan; solo: a quest the game tags; solo: a finished quest |
| REQ-53 | Quests Forever added (All The Things: ids from 20000, with a level, one side only in the starting zones) are offered where they start, named by the server's title or plainly; a quest of the log no file knows uses the game's own point and count; no record repeats a pfQuest quest | solo: quests Forever added; questdatanew: |
| REQ-54 | The quest list is plain frames: a left click sets the game's waypoint and prints the task, a right click leaves the quest out; nothing secure is touched, in a fight too | solo: the list window; security: |
| REQ-55 | A hint from a secret answer names no key; cooldowns are read as the fight begins and then counted from the player's own casts, and with neither nothing is named, for the mage's hints too | hints fail closed:; hints: cooldowns read |
| REQ-56 | Publishing: a new version number on main becomes a pre-release only after the tests, the mutants, 500 fuzz runs per class, the coverage gate, the scan and the build, never below a published number and never without a changelog section; a pre-release becomes a release only through release/STABLE, with the tested zip checked against its SHA-256 and a passing section in release/FIELD.md; actions are pinned | release: a new version |
| REQ-57 | The play behind a version: every class stamps the addon version on the session line; the analyser counts only sessions with that stamp and holds a release back for too little play, one class alone, fights with the key pressed and no cast, or many deaths | release: the log analyser; log: every class |
| REQ-58 | Druid, Alt+G runs: cat form and then Dash when Dash is ready as the fight starts, else Travel Form outdoors or the cat; nothing that can fail stands before the form; a druid with no cat form has no run key; the HUD names Alt+G on an elite and with three or more enemies | druid: Alt+G runs |
| REQ-59 | Druid, in the water: F goes into Aquatic Form only with no living enemy as the target; with one, the macro and the HUD are what they are on land | druid: in water F holds |
| REQ-60 | Druid, the finisher test: on ordinary mobs the Rip plan and the Bite plan take turns fight by fight; the two macros differ in the cat sequence only; the pull and the fight hold the same sequence; an elite or a mob two levels above gets Rip; the fight line notes the plan; the analyser compares damage per second and calls no winner under 20 fights a side or 5 % | druid: the usual sequence and the one with more combo points take turns |
| REQ-61 | Warnings are shown big in the middle of the screen (in a fight: the red, orange and yellow lines; out of a fight: do not pull, and in Prowl where the opener is); gone when there is none; `/okd alert` sets the size or turns them off | druid: the warnings are shown big |
| REQ-62 | Druid, Shift+G: in a fight into the bear and never back, as a bear its hit; out of a fight the swap | druid: rooted, the HUD says |
| REQ-63 | Druid, a cat gone bear in the fight: F hits as a bear (Swipe, Maul before Swipe) at every level and setting, the Wrath pull stays, 255 characters hold | druid: the usual sequence and the one with more combo points take turns |
| REQ-64 | The log writes each warning shown once (W, plain text, not again within 20 s) and the AFK alarm; after a fight the meter's damage by spell (Y, strongest first, never in a fight, nothing when the client lacks the call); a druid finisher with the combo points it was spent on; `/okd probe` says whether the health and mana percentages are secret; the analyser sums damage by spell, combo points per finisher and warnings | log: warnings; log analyser: damage by spell |
| REQ-65 | A rogue in stealth, out of combat, with Cheap Shot known, gets the stun lock on F (Cheap Shot, a strike, Gouge, Kidney Shot on four points (0.41.0; 0.40.0 had Kidney Shot before Gouge); before Kidney Shot: Gouge after the strike); it stays on the key when the fight starts and gives way after it; under 255 characters; a rogue finisher is logged with its combo points | macro: rogue in stealth |
| REQ-66 | A rogue with a dagger in the main hand has Backstab on Ctrl+F out of stealth (Riposte only without a dagger); for 4 s after Gouge, Cheap Shot or Kidney Shot the big text says to get behind the mob and names Ctrl+F and Backstab | rogue: with a dagger |
| REQ-67 | The druid's plan B is Rake, three Claws, Rip, four Claws, the Bite (no Faerie Fire); plan A, with Faerie Fire, is the default (0.43.0) and the plans take turns on `/okd finisher test`; the analyser compares them from 0.41.0 with each plan's finisher combo points | druid: the usual sequence and the one with more combo points take turns |
| REQ-68 | In a fight the HUD shows the combo points on the target ("CP n/5") for the rogue and the druid in cat form; not out of combat, nothing when the count is secret or nought | hud: combo points |
| REQ-69 | The log analyser reads the cat's openings: fights with Faerie Fire, seconds to the first melee cast, casts with no key press within 3 s (`opening`, in every session summary) | log analyser: the cat's openings |
| REQ-70 | In a fight the mage's HUD says "OUT OF Frostbolt RANGE: step closer, F waits" while the target is hostile and the client says Frostbolt does not reach; nothing when it reaches or the client gives no answer, nothing out of a fight; text only, the macro is not changed (the client stops a macro at the first failed cast, and the key cannot change in combat) | mage: in a fight the HUD says when Frostbolt does not reach |
| REQ-71 | The mage's opener follows the mob's way before the pull, read from the distance classes over 1.2-3 s with the same target and the player standing: away gets two openers, standing or closer one, up close and unknown the distance's count; the player's own steps tell nothing | mage: the opener follows the mob's way |
| REQ-72 | A druid character with no saved key gets F bound at login (settings are per character; before 0.45.1 F did nothing on a new druid); `/okd unbind` is remembered and a later login does not bind it again | keys: a new druid (no key saved) |
| REQ-73 | A druid who has not learned a form opens with Wrath from range; Moonfire comes only in combat (once the mob has aggroed), then Wrath | macro: a druid with no form opens with Wrath |
| REQ-74 | A cat druid with Pounce who targets another player before the fight gets a PvP macro on F: Pounce from stealth, no Faerie Fire, Rake, Claws, Rip, the Bite, within 255 characters; before Pounce the plan B text; the log notes the fight with "p"; against a rogue or druid Faerie Fire comes first after Pounce ("s"); an ordinary mob gets the usual plan again | druid: the usual sequence and the one with more combo points take turns |
| REQ-75 | A druid with no form who knows Rejuvenation casts it on herself first once in combat (in the sequence with auto self cast, else its own @player line), and not with `/okd prehot off` | macro: a druid with no form opens with Wrath |
| REQ-76 | The druid's PvP sequence (after Pounce) carries `[nostealth]`, so with too little energy for Pounce no Rake or Faerie Fire breaks our own stealth; a press in stealth is Pounce only | druid: the usual sequence and the one with more combo points take turns |
| REQ-77 | A paladin's seal (30 s in Forever) is put on again before the pull, with an enemy targeted, when less than 20 s of it are left (not with more, not with no enemy targeted); a seal press that did not take is tried again after 20 s (twice, then after five minutes); with no seal or less than 20 s of it before the fight F's chain puts the seal on first, also when attacked first, after a ride too, and only once a fight (not again for every add); before Judgement is learned the seal alone is cast once a target | paladin: aura, blessing and seal are kept up out of combat |
| REQ-78 | A paladin with Seal of the Crusader and no Seal of Command puts the Crusader seal on before the pull (only with an enemy targeted, so with it no seal between fights; Seal of Command, and Righteousness with the Crusader off, are kept up between fights as before), and F is Judgement and Seal of Righteousness once a fight, then Holy Strike, Judgement, Holy Strike, Righteousness, Judgement; attacked first without the Crusader seal F puts Righteousness on once a fight, then the same chain (≤ 255 characters; a long locale that leaves no room for the once-a-fight line gets one chain with Righteousness second); /okd crusader off gives the Righteousness-only rotation and on brings the Crusader back; with Seal of Command no other seal | paladin: Seal of the Crusader before the pull |
| REQ-79 | A quest record with a placeholder title (any "<" in it: "<UNUSED>", "<NYI>", "<TXT>"; or "REUSE"), an id the old game never used and Forever may give to a new quest, is not trusted: in the log the quest shows under the game's own title, and such a record is never offered | solo: a placeholder record is not trusted |
| REQ-80 | A bear whose target is an ordinary mob two or more levels under it (not an elite, not a player) fights with the same macro without Rejuvenation before the form (Wrath pull, Moonfire, the form and Maul stay, ≤ 255 characters); against a mob one level under or higher, an elite or a player, and with /okd prehot off there is one macro as before; the pull and the fight hold the same text and the log notes these fights with an e | druid: a bear skips Rejuvenation before the form |
| REQ-81 | Rogue from Slice and Dice on, in the open fight at every level (from 0.46.7 with Kidney Shot known too): three Sinister Strikes before the first Eviscerate and Gouge with two strikes before the second, so each Eviscerate has three combo points (≤ 255 characters); before Slice and Dice the chain is as before (four strikes, Eviscerate, Gouge, three strikes, Eviscerate) | macro: rogue chains |
| REQ-82 | Every class with a PvP list (mage, warrior, rogue, hunter, priest, warlock, paladin) has its own F chain against another player (≤ 255 characters): the mage Frostbolt from the first cast (no Fireball opener), the warrior Hamstring and Rend once a target before the strike, the rogue in the open three Sinister Strikes, Kidney Shot, three strikes, Eviscerate, Gouge, two strikes, Eviscerate (no Slice and Dice, no Cheap Shot; before Kidney Shot without it), the hunter Concussive Shot and Serpent Sting once, Auto Shot, Arcane Shot and Aimed Shot (no Hunter's Mark, no hawks), the priest Shadow Word: Pain once and Mind Flay (no wand), the warlock Corruption and the curse once and Shadow Bolt (no wand), the paladin the seal once a fight and Judgement with Holy Strike (no Seal of the Crusader, and Righteousness, not the Crusader, before a pull on a player); every once-a-target line and chain starts over with the next fight too (reset by target and combat: the same player comes back); a long locale that leaves no room for the paladin's seal-once line gets one chain with the seal first, and a chain that lost a must-have line (the hunter's Auto Shot or Concussive Shot) is not used (F keeps the mob's chain); a PvP chain from the last look gives way to the mob's chain when the target is a mob as the fight starts; the rogue's stun lock opened with F from stealth stays against a player; it is on F out of combat with a player targeted (the HUD says "(PvP)"), in stealth the rogue's stun lock wins; when a player is the target as the fight starts the chain replaces a mob's chain, a mob gets the usual one; the log notes the fight with "p" | pvp: every class has its chain |
| REQ-83 | A cat druid with both finishers but no Pounce (levels 24-35) gets the PvP chain all the same: the plan with more combo points, reset by target and combat, no [nostealth] (the press in stealth opens with the chain), and against a rogue or druid Faerie Fire first (≤ 255 characters); the bear has none | druid: the usual sequence and the one with more combo points take turns |
| REQ-84 | The log analyser counts the PvP fights of a session (target "player"): fights, won or left, deaths, the chain letters, the median seconds and the stuns, slows and interrupts that went off; None with no PvP fight | log analyser: PvP fights |
| REQ-85 | Every macro text goes onto a secure button through Ranks.MacroText: a /castsequence line keeps its text while the highest learned ranks of its spells stay the same, and once one of them gets a new rank the line gets a spacing after its commas that it has not had for other ranks ("," or ", " first, then ",  " only while the macro stays within 255 characters; the same spells, the other lines untouched; the same line in two macros gets the same spacing; never a spacing used for other ranks: with none left the addon says once to /reload). For the druid and every other class (the warrior's Rend), out of combat and at the fight's start. A sequence the client started with an old rank never moved on (log of 10.12.2026: Moonfire five to seven times and no bear form after rank 3) | ranks: a new rank starts every /castsequence afresh |
| REQ-86 | The log analyser counts, per spell, the fights in which a spell cast once a target (Moonfire, Rejuvenation, Faerie Fire, Rake, Rip, a DoT; not spells that may rightly repeat) went off three times or more in a row with a press of F between each two (a /castsequence that does not move on); casts with no F press between and spells that repeat by design (Wrath, Maul, Claw) do not count; a version with such fights above the same share as the dead-key fights (2 %) is not ready for a release | log analyser: a sequence stuck on one spell |
| REQ-87 | The druid's run key (Alt + emergency key) before the cat leaves bear form only with a live enemy targeted and the roots' mana proven (never the swimming or travel form) and casts Entangling Roots on the target on every press; with Nature's Grasp ready as the fight starts and its mana proven, Nature's Grasp first, once a fight, in a [noform] step (skipped by a cat), also before the cat or Travel Form when Dash is not ready; Nature's Grasp on its cooldown as the fight starts is not on the key, and it is on one key a fight (from 0.49.3 the emergency key whenever it has Nature's Grasp, in bear form too; else the run key); with two enemies on a bear the HUD names the run key. Log of 10.12.2026: G pressed seventeen times in bear form, nothing went off, a death | druid: Alt+G runs |
| REQ-88 | With Shred, Rake and Rip known, the druid's behind key (Ctrl+F) is, out of stealth, one /castsequence for the cat, reset by a new target or 8 s without a press: Rake, three Shreds, Rip, with no Faerie Fire (F opens with it; on both keys the second would wait out its cooldown), and right after it a plain Shred (a Rip without combo points, spent by F, is passed over and the Shred builds one); the swing starts only out of stealth; in Prowl the press is Ravage (Shred before Ravage), on a line after the sequence, so neither can stop the other; before Rake it stays plain Shred; within 255 characters. The level 60 simulator put Shred alone at 75 % of the best priority behind a boss and the loop at 93 % | druid: Ctrl+F behind the target is the bleed loop |
| REQ-89 | A cat with Rake and Rip gets a second fight macro, the same text with the builder-finisher sequence swapped for Faerie Fire (Feral), Rake, three Claws, Rip, and a plain Claw after it; it is put on F before the fight when the target is an elite, a rare elite, a world boss or of level -1 (shown as ??), never for an ordinary or rare mob or another player, nor with /okd finisher bite, and the log notes it "x"; no such macro for the bear or before Rake | druid: an elite, a rare or a boss gets the cat's bleed loop on F |
| REQ-90 | tools/sim/feral.py models energy ticks, the global cooldown, combo points (Blood Frenzy), bleeds, Omen of Clarity and a /castsequence that stops on a step that cannot go off; behind a boss it ranks the bleed loop (Rake, three Shreds, Rip) above Shred alone and within 10 % of the best priority, and in front of a boss the short Claw loop above the long sequence | sim: the level 60 feral simulator |
| REQ-91 | A mage who knows Pyroblast (a fire talent) gets, after the Fireball opener, one Frostbolt a target (the slow the opener count expects) and then the filler /castsequence Scorch, Fireball, Fireball, Fireball, Fireball (reset by a new target) on F; Pyroblast is not on F; the PvP chain keeps Frostbolt; a mage without Pyroblast keeps Frostbolt; tools/sim/mage.py ranks the loop within 12 % of the best fire priority and Frostbolt alone under 70 % of it for a fire mage | mage: a fire mage (Pyroblast learned); sim: the level 60 mage simulator |
| REQ-92 | A bear (mode bear, Maul learned) gets a PvP macro: no caster opener (no Rejuvenation, Moonfire or Wrath), the bear at once, Faerie Fire once a fight (reset=target/combat), Maul, and no Bash (the owner presses it: 12.12.2026); Core puts it on F against every player class and the log notes "p"; the HUD says "STUN! Alt+F" when Bash is ready against a melee-class player (warrior, rogue, paladin, hunter), not against a caster (whose cast gets CASTING!) or a mob | druid: the bear against a player |
| REQ-93 | Warrior (Pummel in Berserker Stance, Shield Bash with a shield otherwise), priest (Silence), warlock (Death Coil), hunter (Scatter Shot) and shaman (Earth Shock) hold their interrupt on Ctrl+G with [combat,...], a night elf's Shadowmeld after it out of combat; the HUD names Ctrl+G when the target casts and the cooldown is over, for the warrior only when the client says the spell can be used | interrupt: warrior, priest, warlock, hunter and shaman |
| REQ-94 | The shaman's PvP chain is Flame Shock, Stormstrike, Frost Shock (reset=target/combat), with no Earth Shock; a cast of one shock starts the shared cooldown of the others for the interrupt hint | shaman: against a player Frost Shock |
| REQ-95 | A spell the client lights up (SPELL_ACTIVATION_OVERLAY_GLOW_SHOW, by id, a secret id ignored) is logged once per show ("O|name"); for the mage Ice Lance glowing names Shift+F (Frostbolt + Ice Lance) and Pyroblast glowing says to cast it, until GLOW_HIDE or 15 s; the analyser counts the glows | mage: a proc the client lights up |
| REQ-96 | The druid's CASTING! hint (Alt+F: Bash on the target's cast) shows in bear form against any target, in any other form only against a player: a cat is not told to leave the form for a mob's cast | interrupt: the target casts, the druid is told Shift+F |
| REQ-97 | The mage's glow hint for Ice Lance counts Shift+F's sequence (reset=6/combat Frostbolt, Ice Lance): after a Frostbolt from a press less than 6 s ago it says one press, otherwise x2; the security scan sees a C_ table in brackets indexed with a computed key | mage: Ice Lance glows right after Shift+F's Frostbolt |
| REQ-98 | The druid's G casts Nature's Grasp in bear form (Forever: "castable while shapeshifted"), as its last line after the potion, when Nature's Grasp is ready as the fight starts; never out of form when the mana is short; the run key then has the roots without Nature's Grasp. Owner, 13.12.2026: "Nature's Grasp does not go off from G" | druid: G is; druid: Alt+G runs |
| REQ-99 | The druid's G casts Nature's Grasp only in the bear, as its last line, once a fight (a sequence that rests): after Rejuvenation and the bear (a line of its own behind the potion, so G after Alt+G's cat is the bear again), after the straight shift into the bear when the mana is short, and for a bear. It is not held to the budget of the whole pull (with a level 22-24 cat's real costs and mana G never had it); only mana proven short of the bear and Grasp leaves it out. Owner, 15.12.2026: "G as a feral still does not root" | druid: G is; druid: G fits the mana |
| REQ-100 | For 8 s after Nature's Grasp is cast in a fight the druid's HUD says the next one to hit is rooted and to step back (not with 3+ enemies, where the run warning stays) | druid: G is |
| REQ-101 | A cat before Rake and Ferocious Bite (levels 20-23) has its own chain against another player: Cat Form, three Claws, Rip, four Claws, Rip, starting over each fight, Faerie Fire first against a rogue or druid, and no caster pull | druid: the usual sequence and the one with more combo points take turns |
| REQ-102 | The pull guard (three or more levels over you, a camp) does not hold F, or the druid's Ctrl+F, when the target is another player; a skull, a mob and a secret answer still hold it | pvp: the pull guard |
| REQ-103 | With Feral Charge learned the druid's Ctrl + emergency key in a fight casts the Feral Charge of the form she is in (the bear's, or the cat's when it is a spell of its own), and makes the bear from any other form, never only leaving the form (out of a fight Shadowmeld or Prowl as before, ≤ 255 characters); the HUD names it against another player when the bear's target casts or the target is out of reach, only when the client says it reaches and does not say it is unusable, not while rooted and not for 15 s (bear) or 30 s (cat) after a cast; STUN! and CASTING! do not name Bash out of its range | druid: Feral Charge on Ctrl+G |
| REQ-104 | For 10 s after the press of the druid's emergency key that took the form off in a fight, while no form is on and the bear can be cast, the big text says to press it again for the bear | druid: Feral Charge on Ctrl+G |
| REQ-105 | A fight against another player is logged with his class after the chain's letter, never with his name; a mob's line is unchanged; the analyser counts the fights per class | druid: Feral Charge on Ctrl+G |
| REQ-106 | The cat's PvP chain with Rake, Rip and the Bite is Rake, three Claws, Rip, Rake, three Claws, the Bite (tools/sim/feral_pvp.py); in bear form the same key is Maul where the 255 characters allow | druid: the usual sequence and the one with more combo points take turns |
| REQ-107 | A caster's key that holds an instant interrupt, stun, fear or escape (mage Counterspell and G, priest Silence and Psychic Scream, warlock Death Coil, hunter Scatter Shot, paladin Hammer of Justice, shaman Earth Shock) (paladin Divine Shield, hunter Feign Death too) starts with /stopcasting (only in combat, or with an enemy targeted); no key with a cast-time spell has it, and none has it alone | interrupt: a caster's instant |
| REQ-108 | A cat with Rake and the Bite fights a mage, priest or warlock with Rake, three Claws, the Bite ("c" on the log); every other class keeps its chain | druid: the cat's chain against cloth |
| REQ-109 | After three clean fights in a row in which a Rip at least 5 s before the kill did no damage on the meter, the cat fights that kind of mob with Faerie Fire, four Claws, the Bite ("d" on the log); any Rip damage clears it, and after ten such fights Rip is tried again; no player is ever stored | druid: the cat's chain against cloth |
| REQ-110 | In bear form CASTING! and STUN! name Bash only when the client does not say it is unusable; without the rage they say Enrage first (not for 60 s after an Enrage) | druid: the cat's chain against cloth |
| REQ-111 | In a fight, while a hostile player in the target casts, every class sees the cast's own name big on the screen (handed to the text unread: it is secret) and the casts of that class worth an interrupt; nothing for a mob, a secret answer, out of a fight or with /okd interrupt off | pvp: another player's cast is shown |
| REQ-112 | Against another player the druid's STUN! comes before the two-enemies text (a pet), also against a druid and a shaman, and from 8 s into the fight against a mage, a priest or a warlock; for 4 s after Bash the HUD says to get behind him or heal, for 3 s after the cat's Feral Charge or Pounce it names Ctrl+F and Shred | pvp: another player's cast is shown |
| REQ-113 | With the Feral Charge talent known in any of its forms both charges count as known, the cat's by the id of Forever (414924) | pvp: another player's cast is shown |
| REQ-114 | The addon counts the player's own stuns (and fears, incapacitates, roots) on the target: the second within 20 s is named "half (DR)", the third "a quarter (DR)", after the third none is named (the paladin is told how long); a new target or 20 s starts over; the general engine passes over an immune stun or Gouge in its interrupt hints, and a class with CL.stun (paladin: Hammer of Justice on Alt+F) is told STUN! against a player when it is ready and in range | pvp: diminishing returns |
| REQ-115 | In Prowl the druid's F never offers a buff, a cure or a heal (each leaves the form and the stealth): with an enemy targeted it is the pull, without one it picks a target; Shift+F does nothing in Prowl in cat form with a living enemy targeted | druid: in Prowl F never leaves |
| REQ-116 | Nature's Grasp is the last line of G whatever its cooldown (a fight that began within a minute of the last had none before), and the last line of both Alt+G keys as `/castsequence [combat] reset=combat Nature's Grasp, null`, after the cat and Dash (Dash itself once a fight, `/castsequence [form:3] reset=combat Dash, null`, so a cooldown cannot stop it); mana proven short of the cat and Grasp leaves it off the run key; before the cat (roots path) it stays on G only | druid: G is; druid: Alt+G runs |
| REQ-117 | Every control effect the client reports on the player is written once as `LC|kind|seconds` (`?` when the client gives no plain duration; nothing when the kind is secret), by the druid and by every other class; the log analyser's PvP summary adds `cc_taken` (count and seconds per kind), `longest_gap_s` and `idle_share` (the share of PvP fight time in gaps of over 3 s with no cast of his own) | log: control suffered; log analyser: PvP fights |
| REQ-118 | The "OKD Prowl" macro that stands on the player's own Prowl button leaves stealth on a second press: after the cast line (`[noform:C] Cat Form; [nostealth] Prowl`, whose guard keeps a press that has just prowled from cancelling) comes `/cancelaura [form:C,stealth] Prowl`; an older macro body is put right | druid: Prowl on the bar becomes cat form |
| REQ-119 | The C+ log line names the target's class only for an enemy player (`targetKind() == "hostile"`); a friendly player, such as a buff target, is written without a class | log: the class of the target is written only for an enemy player |
| REQ-120 | G's Nature's Grasp line (`/castsequence [combat,form:B] reset=combat Nature's Grasp, null`) is the last line whenever Grasp is known and there is a bear, whatever the mana estimate says | druid: G fits the mana left after the pull (death in the log of 21.11.) |
| REQ-121 | An enemy warrior or paladin picked out of the fight, with a form other than the bear and the bear known, shows the big text "BEAR BEFORE THE STUN - Shift+<G>"; no other class, no mob, no fight, not with /okd interrupt off | pvp: a warrior or paladin picked out of the fight: the big text says the bear comes before the stun (0.55.4) |
| REQ-122 | In a battleground or arena a target the client hides as a player, or no target, gets the PvP chain (never the mob chain or DO NOT PULL); a plain mob keeps the mob rules; outside, a hidden answer counts as no | pvp: in a battleground a hidden or missing target |
| REQ-123 | Against a player Ctrl+F (a cat with Shred, Rake and Rip) is the opener or Shred only, with no Rake sequence | pvp: in a battleground a hidden or missing target |
| REQ-124 | A fight with a player whose class is hidden logs what the client shows (secretness and power token, never a name) | pvp: in a battleground a hidden or missing target |
| REQ-126 | Where the client hides auras (battleground, arena, ShouldAurasBeSecret) a buff read earlier or cast by you counts as on until its time or death: the key never repeats it; a buff sent to someone else does not count; a buff the druid key keeps being pressed for without effect is left alone 5 min; an unknown end is not for ever; a swapped aura or armour is forgotten; a dispel cannot be seen | buffs: where a battleground hides auras |
| REQ-127 | Druid, a hostile player whose class the client hides: a plain power token tells it - ENERGY the chain that starts with Faerie Fire (letter s), RAGE STUN! from the start and the bear texts; MANA, a secret token or a known class change nothing; the fight line ends in ?RAGE / ?ENERGY | pvp: a hidden class is told by its power |
| REQ-128 | A secret answer about yourself (AFK, dead, mounted, flight, speed, group) is never tested: it counts as no and nothing stops; scan rule R8 finds a value tested before secret() and a state call tested directly | secrets: a secret answer about yourself is never tested |
| REQ-129 | Druid with Bash: Shift in a fight is the bear, then Bash, and nothing after it; Alt in a fight is the heal (form left, Rejuvenation first); out of combat both as before; the hints name Shift for the stun and Alt for the heal; /okd shiftstun off or no Bash: the old keys | druid: Shift in a fight is the stun and interrupt key |
| REQ-130 | Druid, the emergency key when Nature's Grasp is ready as the fight starts: Grasp as the first line in any form, the potion once, then the bear; no heal and no dropped form; Grasp cooling, or /okd graspfirst off: the old key with Grasp as its last line | druid: G with Nature's Grasp ready as the fight starts is Grasp first |
| REQ-125 | The other classes too: in a battleground a hidden player or no target keeps the PvP chain; outside a hidden answer counts as no | pvp: in a battleground the other classes too keep the PvP chain |
| REQ-131 | A hostile player as the target: a card with the class, the druid's form and the steps with their keys; gone after 8 s in a fight; none for a mob or a friend; /okd card off and a preview | pvp card: |
| REQ-132 | An elite five or more levels below does not hold the key; the hold names the level difference with its sign | an elite five or more levels below |
| REQ-133 | Druid cat with Pounce, in Prowl: F is Pounce alone, then the chain without Faerie Fire, kept through the fight's start; the screen names both openers | druid: in Prowl F is Pounce alone |
| REQ-134 | Druid bear heal: Frenzied Regeneration (Enrage after it when ready) at the end of the emergency key only when ready as the fight starts, never in front of a ready Grasp; the screen names it under heavy hits; /okd frenzy off | druid: the emergency key carries Frenzied Regeneration |
| REQ-136 | Hunter pull on F: Hunter's Mark, Serpent Sting, Concussive Shot once a target, then the damage shots; Auto Shot above it; the chain without Concussive while it cools | hunter: the pull is Mark, Sting, Concussive Shot |
| REQ-137 | Cat against an ordinary mob five or more levels under: the Bite stands where Rip did, from Prowl too; the fight line says which (q, o) | druid: against a mob five levels under |
| REQ-138 | The bear heal hint asks for two presses while Nature's Grasp is first and uncast; MANY HITS as a cat only with mana for the bear; an elite's hold says elite, not a bare negative level | druid: the heal hint asks for two presses |
| REQ-139 | The quest list: hand-ins in other zones as a round, zone by zone, most first; on this map one follows the other | solo: hand-ins in other zones |
| REQ-140 | The bear heal hint is heard once a fight, not with sound off | druid: the heal hint is heard once |
| REQ-141 | Ctrl + emergency key as Prowl (no Shadowmeld) leaves Prowl on a second press | druid: the heal hint is heard once |
| REQ-142 | A cat is told "Shift+F twice" for a cast or a stun only with mana for the bear | druid: Feral Charge on Ctrl+G |
| REQ-135 | Druid Bash hints: a mob's cast not to a cat (a player's is); many hits with Bash ready names stun then heal; none while Pounce holds | druid: many hits from a mob with Bash ready |
| REQ-143 | The addon is English only; an old language setting is dropped | lang: English only |
| REQ-146 | The fight macro is in the log at a fight start, once per change (not the druid) | log: the fight macro is written |
| REQ-147 | A short fight opened by a cast logged before it is no dead key | log analyser: the opening cast |

## 6. Threat model (STRIDE)

| Threat | Where | Control |
|---|---|---|
| Spoofing | Chat or addon messages pretending to be the addon | The addon reads no addon messages and no chat; scan R3 |
| Tampering | A changed release zip | Reproducible build and SHA-256 file; the release is a draft until it is checked |
| Tampering | Game strings (NPC, quest or zone names) inside macros or patterns | Names come from the spellbook, never from targets; patterns use plain find; fuzz with `%`, `|` and non-ASCII names |
| Repudiation | Not relevant: no server and no accounts | — |
| Information disclosure | The SavedVariables log | Kept local; no network API exists in the client; documented in SECURITY.md |
| Denial of service | A heavy refresh or an error loop in combat | Performance test; fuzz; every handler is protected |
| Elevation of privilege | Protected functions called from insecure code (taint), or automation | Secure button only; taint guard in the stub; scan R1/R2; no-automation policy |

## 7. Roles

* Test runner agent (`.claude/agents/test-runner.md`): runs L1–L3 and reports.
* Security reviewer agent: reviews against section 6 and SECURITY.md, independently of the author.
* Release manager agent: checks the exit criteria before a tag.
* Log analyst agent: reads L4 session logs.

## 8. Completion report

Each release adds a short entry to CHANGELOG.md with the test count, the fuzz
runs, the mutation score, coverage, and any known gaps.

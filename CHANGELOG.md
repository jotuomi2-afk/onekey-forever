# Changelog

## 0.63.1

- Log: classes other than the druid write the fight key's macro at a fight
  start when it has changed, so a fight with no cast can be explained.
  REQ-146.
- Log analyser: an opening cast logged just before the fight line no longer
  counts a short fight as a dead key. REQ-147.

## 0.63.0

The owner, 29.12.2026: all texts in English.

- The Finnish texts and /okd lang are gone; a character that had Finnish on
  moves to English. REQ-143.

## 0.62.1

- Druid cat against a player: "CASTING! / STUN! Shift+F twice" is shown only
  with mana for the bear, as MANY HITS already was. REQ-142.
- Finnish: "DO NOT PULL" says "eliitti" and "pomo".

## 0.62.0

The owner, 28.12.2026: the three ideas from the log analysis.

- Quest list (/okd solo), every class: completed quests in other zones are a
  "hand-in round", zone by zone with the most first, up to 20 rows. On the
  map you are on the hand-ins follow one another from where you stand. It
  does not work out the travel between zones. REQ-139.
- Druid bear: the Frenzied Regeneration hint is heard once a fight
  (/okd sound off stops it). REQ-140.
- Druid without Shadowmeld: Ctrl + emergency key leaves Prowl on a second
  press. A night elf's Ctrl + key is Shadowmeld, which drops the cat form
  and Prowl with it already. REQ-141.

## 0.61.1

Three warning texts that misled, found in the owner's logs of 28.12.2026
(0.61.0: 226 fights, no death, no Lua error).

- Druid bear, heavy damage: while Nature's Grasp is first on the emergency
  key and not cast yet, the hint says to press TWICE. One press went to
  Grasp and Frenzied Regeneration failed on the global cooldown.
- "DO NOT PULL: too strong" for an elite or a boss says so before
  the level difference ("elite -2"): a bare "-2" read as a weak mob.
  Every class.
- Druid cat, many hits: "Shift+F twice" is shown only with mana for the
  bear. REQ-138.

## 0.61.0

The owner, 25.12.2026: the opening Pounce in the cat's chain, Frenzied
Regeneration in the bear, and a word on screen on when to Bash.

- Druid cat from level 36, in Prowl: F is Pounce, then the chain without
  Faerie Fire (an elite, rare or boss keeps its bleed loop, without
  Pounce). Before, the mob macro had no room for the Pounce line and F
  in Prowl cast Faerie Fire. The big text names both openers: F Pounce,
  Ctrl+F from behind, and names Pounce only when the key has it. After Pounce on a mob too, "behind him: Ctrl+F" is
  shown. In the duel simulator (tools/sim/feral_pvp.py --pounce, guessed
  Pounce numbers) a chain from Pounce killed a player sooner than one
  without at every health tried. REQ-133.
- Druid bear from level 36: the emergency key ends with Frenzied
  Regeneration and then Enrage when they are ready as the fight starts
  (with Nature's Grasp cooling, its line is left off then; with Grasp ready
  but not first, the heal is not added, so that it never blocks Grasp).
  Under heavy hits the screen says to press it, below the warnings to run
  or break free. /okd frenzy off takes it off. Enrage lowers the bear's
  armour while it lasts. REQ-134.
- Against a mob five or more levels under you the cat's chain ends in
  Ferocious Bite where Rip stood, from Prowl too (the log of 25.12.2026:
  about 110 damage a Rip against 310 a Bite). The session log marks the
  fight "q" (from Prowl) or "w". REQ-137.
- Bash on screen: a mob's cast is still not named to a cat (tried for a
  day: shown 58 times, never used); many hits from a mob with Bash ready read "stuns, then Alt+F heals"; no
  "STUN!" while Pounce still holds the target. REQ-135.
- Hunter, F against a mob: the pull is Hunter's Mark, Serpent Sting,
  Concussive Shot, then the damage shots (the owner, 25.12.2026). Auto
  Shot is above the pull. With Concussive Shot still cooling F holds the
  pull without it. REQ-136.
- The PvP card names Pounce for the cat and Frenzied Regeneration for the
  bear when learned and there is room.

## 0.60.0

- A PvP card (the owner, 24.12.2026: "PvP chain, interrupts and stuns,
  picture and text by the opponent's class"). With a hostile player as the
  target a card left of the middle shows their class, what they do, for a
  druid whether to go bear or stay cat, and up to four steps with the
  spell's icon and the key that holds it. In a fight it goes after 8
  seconds. Text and pictures only; no key or macro changes. /okd card off
  hides it, /okd card warrior (or another class) previews it. The advice is
  the guides', not measured. REQ-131.
- An elite five or more levels below you no longer holds the key, and the
  "too strong" text shows the level difference with its sign ("-4", not
  "+-4"). REQ-132.

## 0.59.0

- Druid, the emergency key: Nature's Grasp first (the owner, 23.12.2026:
  "Nature's Grasp still does not work reliably"). It was the key's last
  line, which a cat reached on the third step, three seconds in:
  Rejuvenation, the bear, Grasp. In the log of that morning (Arathi Basin)
  G was pressed in three fights and each ended in death before the third
  step. Now, when Grasp is ready as the fight starts: the first press is
  Grasp in the form you are in (and the potion), the next is the bear. No
  Rejuvenation on this key then (the owner's choice); the fight's heal is
  on Alt with the key. With Grasp still cooling as the fight starts the key
  is as before, and /okd graspfirst off keeps it so always. Not in caster
  mode, and not with mana proven short of Grasp and the bear together.
  The screen says "GRASP IS UP: press G AGAIN for the bear" to a cat.
  If you cast Grasp from your own bar in a fight and press G after it, G
  does nothing for that fight (its first line fails): Shift with G is the
  bear then, or keep /okd graspfirst off. REQ-130.

## 0.58.0

- Druid: Shift with the key is the stun and interrupt key in a fight (the
  owner, 23.12.2026). The first press makes the bear, the next is Bash, which
  stuns and so stops a cast or a swing; in the bear one press. The two keys
  change places in a fight: the heal that was on Shift is on Alt there
  (Rejuvenation first, then the cast heals), so stun, then heal is Shift,
  then Alt. Out of combat both are as before: Shift heals, Alt roots, eats
  and drinks. The texts on screen name the new keys ("STUN! Shift+F: Bash",
  "Many hits taken: Alt+F to heal"). From the level Bash is learned;
  /okd shiftstun off brings the old keys back, and so does /okd escape on
  (its roots in a fight are on the old Shift). Feral Charge stays on Ctrl
  with the emergency key: in one macro with Bash the one out of range would
  stop the other. REQ-129.

## 0.57.1

- Battlegrounds, druid: the addon stopped with an error once a second out of
  combat (the owner, 23.12.2026, Arathi Basin: 1030 errors in 23 minutes in
  the client's log). The client keeps "are you AFK" secret there, and the
  time log tested the answer before asking whether it was secret; a test is
  an error too, not only a comparison. Every answer about yourself (dead,
  mounted, on a flight, AFK, speed, in a group) is now asked about first and
  a secret one counts as "no". The same order in some forty more places in
  the addon (form, level, zone, names, the map position), none of which had
  failed yet. REQ-128.
- The security scan has a new rule, R8: a value tested before secret() was
  asked, or the answer of a state call tested directly. The test client
  could not have shown this (its secret values pass a test).

## 0.57.0

- Battlegrounds, druid: the client hides the other player's class but shows
  the power he uses (the log of 22.12.2026, Arathi Basin). Energy (a rogue,
  or a druid as a cat): the chain that starts with Faerie Fire, so he cannot
  stealth again. Rage (a warrior, or a bear): the bear-before-the-stun text
  out of the fight and STUN! from the start of the fight, not after 8 s.
  Mana, or a hidden token: as before. The fight line of the log ends in
  "?RAGE" or "?ENERGY". REQ-127.

## 0.56.1

- Battlegrounds and arenas, every class: out of combat the key kept casting
  buffs that were already on (the druid: Thorns and Mark of the Wild, leaving
  the form each time). The client hides auras there and the addon read that as
  "no buff". A buff read before, or cast by you, now counts as on until its
  time runs out or you die. The key buffs party members only where their auras
  can be read; in a battleground use the "OKD Buff" macro with the mouse over
  them. REQ-126.
- A buff the game keeps refusing (another player's stronger one) is left
  alone for five minutes after two seconds of presses. A dispelled buff
  cannot be seen in a battleground: it is put back after its usual time, or
  after you die.

## 0.56.0

- Druid, battlegrounds (the log of 21.12.2026: Arathi Basin, 21 fights against
  players, 7 deaths): the client hides the other player's class there, and
  some targets are not even told to be players. In a battleground or arena
  such a target, or no target, now gets the PvP chain instead of the mob
  chain, F is never held with "DO NOT PULL", and the CASTING! and Feral Charge
  texts still show. A plain mob keeps the mob rules. STUN! comes after 8 s
  against a player of unknown class. REQ-122.
- The same for every other class: the PvP chain stays on a hidden player and
  with no target in a battleground. REQ-125.
- Druid: against a player Ctrl+F is Ravage or Shred only. Its Rake loop (made
  for bosses) and F's chain both started with Rake, so the log had Rake twice
  within two seconds after the opener. REQ-123.
- Log: for a hidden class, what the client does show of the player (secret or
  not, the power token; never a name). Loss of control is asked on the update
  event too: 21 fights had not one line of it. REQ-124.

## 0.55.4

- Druid, PvP: with an enemy WARRIOR or PALADIN picked out of the fight, as a cat
  or in caster form, the big text says "BEAR BEFORE THE STUN - Shift+G".
  Reason: a form cannot be taken while stunned, so the bear has to be there
  before the stun lands (the log of 20.12.2026: a level 32 warrior killed the
  level 33 cat in 11.3 s, 1466 damage on 1309 health, and STUN! came 0.6 s
  into the fight). In Prowl the text is the opener instead (the guides: stealth,
  stun and bleeds, then the bear): "OPEN from behind with Ctrl+F, then BEAR
  before the stun - Shift+G" (the guides: Ravage does not stun, Pounce does and
  comes at level 36; the opener key is left as it is). Text only: no macro or form changes (the chain choice
  needs a bear model in tools/sim first). Off with /okd interrupt off.
  REQ-121.

## 0.55.3

- Druid G: Nature's Grasp is the key's last line even when the mana estimate
  says it is short (owner, 20.12.2026: the bear came, Grasp did not; the log
  shows two G chains to the bear with no Grasp and a death in the second).
  Grasp is the last line, so one the mana cannot pay for fails without
  stopping anything. REQ-120.

## 0.55.2

- Druid log: the class of the target (the last field of the C+ line) is written
  only for an enemy player. The log of 20.12.2026 named ROGUE for a friendly
  rogue Morgan was buffing, which read as a PvP attack. A friendly player is
  no PvP. Faerie Fire first needs no new hint: the stealth-class chain and the
  mob chain both open with it already. REQ-119.
  Side effect: the PvP hints and chain choice no longer see a dead enemy
  player's class (they matter only against a living enemy).

## 0.55.1

- Druid, the Prowl button on your action bars (the "OKD Prowl" macro): a second
  press leaves Prowl (owner, 20.12.2026: leaving stealth was hard). First press
  cat form, second Prowl, third leaves stealth. The cast line stays first with
  its `[nostealth]` guard, so a press that has just prowled cannot cancel the
  Prowl the server has not yet confirmed. An older macro body is put right at
  the next login. REQ-118.

## 0.55.0

Druid escape and PvP logging.

- Druid, G: Nature's Grasp is always G's last line now. Until now it was left
  off G for a whole fight when the last one had been cast less than a minute
  before the fight began (the owner, 20.12.: "Nature's Grasp does not go off
  from G, and it matters when I run"). On its cooldown it fails after
  everything else has gone off and stops nothing.
- Druid, Alt+G (run): Nature's Grasp is the last line of both versions, after
  the cat and Dash, so the one who chases you is rooted as you leave. Dash is
  cast once a fight (a sequence), so a cooldown cannot stop the macro before
  Grasp. Before the cat (the roots path) Grasp stays on G only.
- Every class: control suffered is written to the log, `LC|kind|seconds`
  (STUN, FEAR, ROOT, SILENCE ...), once per effect; nothing is written when
  the client gives the kind as a secret value. The analyser's PvP summary
  now also tells the control taken, the longest stretch with no cast of your
  own and its share of the fight (in the only PvP log so far, a rogue fight:
  8 s of 27 presses with no cast, 69 % of the fight, and the log could not
  say whether it was a stun, a chase or a vanish).

## 0.54.0

- Druid, in Prowl: F no longer leaves the form for Thorns, a Mark of the
  Wild, a cure or a heal. That took the stealth with it (the owner: "in
  stealth behind the enemy it suddenly comes out into caster form to
  heal"; in the log of 0.53.0 Prowl, F, Thorns 19 times). In Prowl F pulls
  the enemy you target, or picks one; buffs wait for the end of the fight.
- Druid, Shift+F in Prowl in cat form with an enemy targeted does nothing:
  the heal would leave the form (once in the log the fight began in caster
  form that way). Without a target, or out of Prowl, it heals as before.

## 0.53.0

PvP stun locks: diminishing returns.

- Every class: the addon counts your own stuns on the target. On the same
  target a second stun within about 20 s lasts half as long, a third a
  quarter, a fourth does not land (classic's rule; a Forever guide says
  immune at the third, not confirmed). So the hint says "half (DR)" or "a
  quarter (DR)", names no stun when the next would not land, and the
  paladin is told "STUNS WILL NOT HOLD HIM (DR): n s". An interrupt hint
  passes over a stun or Gouge he is immune to (a short stun still breaks a
  cast). Fears, incapacitates (Gouge, Sap, Polymorph) and roots are
  counted apart. A new target starts over. Only your own casts are seen: a
  stun from someone else, or one he resisted, the addon cannot know.
- Paladin: against a player "STUN! Alt+F: Hammer of Justice" whenever it is
  ready and in range, as the druid's STUN! for Bash; you press it.

## 0.52.0

- Every class, PvP: while the player you target casts, the spell's own name
  is big on the screen ("CASTING: ...") with a sound, and under it the casts
  of his class worth an interrupt (a mage: Polymorph, Pyroblast; a priest:
  Flash Heal, Greater Heal, Mind Control; and so on). The client keeps the
  name secret from addons: it can be shown, not judged, so you compare the
  two lines. `/okd interrupt off` turns it off.
- Druid: the cat's Feral Charge was looked up by an old id and never found,
  so 0.51.0 neither put the leap on Ctrl+G as a cat nor said "OUT OF REACH".
- Druid HUD, PvP: STUN! (Bash on Alt+F) also against druids and shamans,
  from 8 s into the fight against mages, priests and warlocks,
  and no longer hidden by "2 enemies" when the second one is a pet. After
  Bash: "IF HE IS STUNNED: get behind him, or Shift+F heals"; after the
  leap or Pounce: "BEHIND HIM? Ctrl+F = Shred".
- Casters: the keys listed here, with an instant interrupt, stun, fear or
  escape, stop your own cast first (also when that spell is still on its
  cooldown: a macro cannot know). The client refuses a spell while another is being
  cast, and with F held down a caster is nearly always casting, so
  Counterspell did nothing until the Frostbolt was done. Mage (Shift+G
  Counterspell, G Frost Nova / Blink / Mana Shield), priest (Ctrl+G Silence,
  Alt+F Psychic Scream), warlock (Death Coil), hunter (Scatter
  Shot, Feign Death), paladin (Hammer of Justice, Divine Shield), shaman (Earth Shock).
- Druid, F as a cat against a mage, a priest or a warlock: Rake, three
  Claws, Ferocious Bite. Armour holds the Bite back and Rip not, so on cloth
  the Bite wins: in the simulator 7-14 % sooner at 800-1100 health, 2-4 %
  at 1500. Other classes as before.
- Druid, F as a cat against a mob that cannot bleed: Faerie Fire, four
  Claws, Ferocious Bite. In the logs of 0.50.0 Rip did nothing to skeletons
  and elementals in 33 casts. The addon learns such mobs from your own
  fights (three in a row with a Rip that did no damage) and tries Rip again
  every ten fights; in the simulator they die 11-25 % sooner.
- Druid HUD: Bash is named only with the rage for it; without it "NO RAGE:
  Enrage, then Alt+F: Bash".

## 0.51.0

PvP, from the owner's duel in the log of 13.12. and play on 0.50.0.

- Every class: F attacks another player three or more levels over you. The
  guard made for mobs ("DO NOT PULL: too strong") held it too, and in that
  duel eleven presses did nothing. Nor does a camp hold it when the target
  is a player. A skull (ten levels or more) still does.
- Druid with Feral Charge (a talent): Ctrl+G in a fight charges in the form
  you are in. The bear's stops a cast, roots for 4 s and closes the gap (5
  rage); the cat's leaps behind the target. From caster form the key makes
  the bear. Against another player the big text names it ("CASTING! Ctrl+G"
  as a bear, "OUT OF REACH: Ctrl+G" in both forms) when the client says it
  reaches. Ctrl+G then no longer leaves the form in a fight: Shift+F does,
  with a heal, and Alt+G is the cat. Without the talent nothing changes.
- Druid HUD: CASTING! and STUN! no longer name Bash when the client says
  the target is out of its reach.
- Druid HUD: "NO FORM: press G AGAIN for the bear". G takes the cat off for
  the heal and the bear is its next press; in the log of 17.12. G was
  pressed once, and the druid died in caster form fourteen seconds later.
- Druid, F against a player as a cat with Rake, Rip and Ferocious Bite: Rake
  goes on again after Rip (Rake, three Claws, Rip, Rake, three Claws, the
  Bite). In the simulator (tools/sim/feral_pvp.py) it kills 1-8 % sooner
  than the old chain at the healths tried, also when the target keeps
  running. Ferocious Bite in Rip's place was better still against little
  health, on guessed numbers; Rip stays for its bleed, which goes on while
  he runs and keeps him from stealthing.
- Druid, F against a player: a cat that went bear in the fight (for Bash or
  Feral Charge) has Maul on F, unless long spell names leave no room. The key did nothing there before.
- The log notes the class of a player you fight, never the name, and the
  analyser counts PvP fights per class.

## 0.50.0

- Druid, G as a feral: Nature's Grasp now really goes off (the owner,
  15.12.: "G as a feral still does not root"). Until now G cast it out of
  form, between Rejuvenation and the bear, and only when the whole caster
  pull, both heals, Nature's Grasp and the bear fitted the most mana you
  can have. For a level 22 cat that is about 825 mana against 600 to 700,
  so G never had it. WoW: Forever casts Nature's Grasp in a form and it
  always roots (35 % in Classic), so G now casts it in the bear, as its
  last line, once a fight: Rejuvenation, the bear, Nature's
  Grasp with mana to spare; the bear, Nature's Grasp without; at once for
  a bear. The bear now comes a global cooldown sooner. A last line that
  fails stops nothing, so only mana proven short of the bear and Nature's
  Grasp leaves it out. It can cost the mana for the cat on Alt+G afterwards.
- Druid, G: the bear is a line of its own behind the heal and the potion.
  After G, G, Alt+G (the cat) another G dropped the cat and did nothing
  more; now it is the bear again. The healing potion on G is once a fight.
- Druid HUD: for 8 s after Nature's Grasp goes up, "NATURE'S GRASP UP: the
  next one to hit you is rooted - then step back out of its reach". Roots
  hold the attacker next to you, where it goes on hitting. The warnings
  to run and STUN! come before it.
- Druid, F against another player as a cat of level 20 to 23 (before Rake
  and Ferocious Bite): a chain of its own, Cat Form, three Claws, Rip, four
  Claws, Rip, with Faerie Fire first against a rogue or a druid. Until now
  such a cat fought a player with the mob macro, Wrath from caster form
  first.

## 0.49.3

- Druid, G in bear form: Nature's Grasp now goes off from G (the owner:
  "it does not go off from G"). WoW: Forever's Nature's Grasp is
  castable while shapeshifted, so the bear casts it in form, after the
  potion, when it is ready as the fight starts and the mana covers it and
  the run key. With Nature's Grasp on G the healing potion is once a fight:
  a potion on its cooldown stopped every later press before the Grasp.
  Alt+G then roots without Nature's Grasp: it stays on one key a fight.
- Mage: the glow hint for Ice Lance now follows Shift+F's sequence
  (Frostbolt, then Ice Lance, reset 6 s after the last press). Right after
  a Frostbolt from Shift+F it says "Shift+F" once, not "x2"; a second
  press would have cast Frostbolt again.
- Security scan: a C_ table hidden in brackets and indexed with a built
  key, such as `(C_Spell)[string.format(...)]` or `(x or C_Spell)[k]`, is
  now found (two new faults in the mutation check).
- Tests: a secret answer from UnitIsPlayer gives the druid's cat no
  CASTING! hint and no error.
- tools/sim/feral_low.py: the level 20-23 cat (Claw and Rip only). F as it
  is does 96-98 % of the best sequence on 650-1300 HP mobs; no change.

## 0.49.2

- Druid, cat form against a mob: no "CASTING! Alt+F twice: bear, then
  Bash" any more. The log of 0.49.1 showed it in 44 cat fights against
  mobs and Alt+F pressed in none; leaving cat form for a mob's cast costs
  more damage than the cast. In bear form it shows against any target,
  in any other form (cat, caster, travel) only against a player.

## 0.49.1

- Druid, bear against another player: Bash is no longer on F (the
  owner's call: the macro does not spend it by itself). F is the bear,
  Faerie Fire once a fight and Maul against every class. The HUD says
  when Bash on Alt+F is worth it: "CASTING! Alt+F: Bash" when the target
  casts (as before), and "STUN! Alt+F: Bash (ready)" against a warrior,
  rogue, paladin or hunter player when Bash is ready. Not against a mob.

## 0.49.0

PvP stun locks and interrupts first, and the first proc hints for damage.

- Druid, bear against another player: a chain of its own. The log of
  11.12. had a bear fight a player for 86 s on the mob macro, opening in
  caster form with Rejuvenation, Moonfire and Wrath, and never a Bash. Now:
  the bear at once, Faerie Fire once a fight, Maul; against a melee class
  (warrior, rogue, paladin, hunter) Bash as the last line, so it stuns on
  every minute it is ready; against a caster (mage, priest, warlock,
  shaman, druid) Bash stays off F and is kept for his cast on Alt+F, which
  the CASTING! warning names. Chosen before the fight by the target's
  class; "p" or "q" in the log.
- Interrupts on Ctrl+G in a fight, with the CASTING! warning naming the
  key: warrior Pummel (Berserker Stance) or Shield Bash (a shield on;
  named only when the game says it can be used), priest Silence, warlock
  Death Coil, hunter Scatter Shot, shaman Earth Shock. Only in a fight:
  out of combat a night elf's Ctrl+G is still Shadowmeld, and the warning
  does not name Ctrl+G.
- Shaman against another player: Flame Shock, Stormstrike, Frost Shock
  (the slow); Earth Shock is kept for his cast. The shocks share one
  cooldown, and the hint counts it: for 6 s after a shock from F, Ctrl+G
  waits too (and so does F's next shock).
- Mage: when the game lights up Ice Lance (Fingers of Frost) the HUD says
  Shift+F twice (Frostbolt + Ice Lance); when it lights up Pyroblast, to
  cast it. The simulator put these at +5 % and +2 %. Every spell the game
  lights up, for any class, goes in the log once a show ("O"), so the
  logs can say which procs this client shows.

## 0.48.0

Rotations toward level 60, from a simulator (new: `tools/sim/feral.py`,
`tools/sim/mage.py`). They model energy and mana-free casting, the global
cooldown, combo points, bleeds, Omen of Clarity, Blood Frenzy, Improved
Scorch, Ignite, Heating Up and Fingers of Frost, and play the keys as the
client does: a held key, a /castsequence that waits on a step that cannot
go off. Against a 3 minute boss, compared with the best priority the
guides give (knowing every buff):

- Druid, Ctrl+F behind the target (cat with Rake and Rip): a loop of Rake,
  three Shreds, Rip. Shred alone built combo points it never spent: 75 %
  of the best; the loop 93 % (96 % with Faerie Fire in it, but F opens
  with Faerie Fire, and on both keys the second would wait out its
  cooldown). F and Ctrl+F share the combo points: a finisher on one key can
  leave the other on its finisher with none. Such a finisher cannot be
  used and the game passes over it, so a plain Shred follows the loop (on
  F's elite loop a Claw) and builds a point (to be confirmed in play). The
  loop also starts over at Rake after 8 s without a press. In Prowl the
  key is still Ravage (Shred before Ravage).
- Druid, F against an elite, a rare elite or a boss (chosen before the
  pull, "x" in the log; /okd finisher bite still holds the Bite): Faerie
  Fire, Rake, three Claws, Rip. In front of a
  boss 93 % against 89 % for the usual sequence; an elite dies about 2 %
  sooner. Ordinary mobs keep the usual sequence: the simulator found no
  faster kill for them.
- Mage, fire: with Pyroblast learned (a fire talent) the filler on F is
  Scorch and four Fireballs instead of Frostbolt. Frostbolt gets none of
  the fire talents: 54 % of the best fire priority; the loop 93 %. After
  the Fireball opener one Frostbolt a target still slows the mob (the
  opener's count is worked out for it); the PvP chain keeps Frostbolt.
- Mage, frost: unchanged. Frostbolt alone is 95 % of the best; the rest is
  Ice Lance on Fingers of Frost, which the macro cannot see.
- Level hint at 24 no longer names Tiger's Fury (Forever removed it).

Independent review: no High; two Medium (the shared Faerie Fire and
combo points between F and Ctrl+F; the fire mage's lost slow) fixed as
above, three Low fixed. Second round: the 8 s reset counts from the last
press, not the last step, so the builder after each loop was added; a fire
mage's once-Frostbolt (30 yd) holds the loop until the mob is in its range
(the HUD already says so), left as it is.

Tests 100/100 (REQ-88 to REQ-91), fuzz 4500/4500, mutants 139/139,
coverage 86.8 %, scanner 0 findings.

## 0.47.2

Druid's way out before the cat, from the log of 10.12.2026: a bear at
level 16 with two mobs on him pressed G seventeen times, and nothing went
off. G stays in bear form and only drinks a potion (leaving the form near
death was a death earlier), there was no potion, and Alt+G had nothing to
do before the cat. He died.

- Alt+G before the cat (levels 10-19): leaves bear form and casts
  Entangling Roots on the target; every further press roots again, and you
  walk off. The bear is left only with a live enemy targeted and the mana
  for the roots proven; the swimming and travel forms are never left.
  With Nature's Grasp ready as the fight starts (and the mana for it), the
  first press is Nature's Grasp (instant: the next one to hit you is held),
  then the roots. Nature's Grasp goes on one key a fight: the run key when
  the fight starts in bear form, G otherwise.
- Alt+G with the cat but no Dash ready: Nature's Grasp first in the same
  way, then the cat or Travel Form. With Dash ready it stays the cat and
  Dash.
- The HUD with two enemies on a bear names Alt+G ("2 enemies: Alt+F stops
  one, Alt+G if it gets bad"), not G; before the cat, with three enemies
  or an elite, it says what the key does ("Alt+G roots one, walk off").
- Alt+G works in a fight only: out of one the roots would pull.

## 0.47.1

Fix, from the log of 10.12.2026 (druid, level 16): after the trainer F
cast Moonfire five to seven times in a row and never went into bear form.

- WoW: Forever keeps every rank as a spell of its own. A /castsequence
  remembers, by its text, the rank each name stood for when it first ran,
  so after Moonfire rank 3 it cast the new rank, waited for the old one
  and stayed on Moonfire until a /reload. Every macro now goes onto its
  key through one function: when a spell in a sequence gets a new rank,
  the sequence gets text the client has not seen yet (some spaces after
  its commas left out; the line only gets shorter, the spells and their
  order stay; a spacing one character longer only while the macro stays
  within 255). This holds for every class's sequences. Should one session
  bring so many new ranks that a sequence has no new text left, the addon
  says once to type /reload.
- The log analyser counts the fights in which a once-a-target spell
  (Moonfire, Rejuvenation, a DoT, a seal) went off three times or more in
  a row on F: a stuck sequence. More than 2 % such fights keeps a version
  from a release.

## 0.47.0

The owner asked on 9.12.2026 for the chains at their best in PvP. Every
class now has a chain of its own for a fight against another player
(Mobalytics' Forever rogue PvP guide, Warcraft Tavern's Forever class
changes, the classic-era duel play the Forever guides keep).

- The key puts the PvP chain on F out of combat when a hostile player is
  the target (the HUD says "(PvP)"), and at the start of a fight when a
  player is the target then (attacked first, or a player turned up after
  the last look). A mob gets the usual chain.
- Mage: Frostbolt from the first cast, no Fireball opener.
- Warrior: Hamstring and Rend once a target, then the strike.
- Rogue, out of stealth: three Sinister Strikes, Kidney Shot on three
  points, three strikes, Eviscerate, Gouge, two strikes, Eviscerate; no
  Slice and Dice. Before Kidney Shot the same without it. From stealth the
  stun lock stays.
- Hunter: Concussive Shot and Serpent Sting once, Auto Shot, Arcane Shot
  and Aimed Shot; no Hunter's Mark, the hawks on your own bar.
- Priest: Shadow Word: Pain once, Mind Flay (Smite before it), no wand.
- Warlock: Corruption and the curse once, Shadow Bolt, no wand.
- Paladin: no Seal of the Crusader against a player (Righteousness before
  the pull instead), the seal once a fight, Judgement and Holy Strike.
- Druid, cat: the PvP chain from both finishers (level 24), not only from
  Pounce (36): more combo points, a new start each fight, Faerie Fire
  first against a rogue or a druid.
- The chains and the once-a-target lines start over with each fight too:
  the same player comes back (a vanish, a second duel).
- The log notes a PvP fight with "p" for every class; the analyser has a
  `pvp` line: fights, wins, deaths and the stuns and slows that landed.

- A long locale (German): the paladin's PvP chain puts the seal first
  when the once-a-fight seal line does not fit; a hunter chain that lost
  Auto Shot or Concussive Shot is not used.

Tests 93, mutants 122.

## 0.46.7

The owner's decision of 8.12.2026: the rogue's stun lock is for the pull
from stealth only.

- Rogue with Kidney Shot (level 30+), fight not begun from stealth: F is
  the chain of levels 10-29 (two Sinister Strikes, Slice and Dice, three
  strikes, Eviscerate, Gouge, two strikes, Eviscerate). The old chain put
  Kidney Shot on two points and Gouge before its one Eviscerate, about
  400 energy away, and an open fight rarely got there.
- Kidney Shot is on no OneKey key in a fight that did not begin from
  stealth with F (attacked first, or opened with Ctrl+F).
- From stealth nothing changes: Cheap Shot, a strike, Gouge, Kidney Shot,
  then strikes, Slice and Dice and Eviscerate.

Tests 91, mutants 115.

## 0.46.6

From the play logs of 7. and 8.12.2026 (paladin 46 min on 0.46.5, a level
10-11 druid 110 min) and a comparison of the rotations with the Forever
leveling guides (Icy Veins, Method, Warcraft Tavern, Mobalytics, Wowhead).

- Druid, bear: against an ordinary mob two or more levels under you the
  key skips Rejuvenation before the form (Wrath pull, Moonfire, Bear
  Form, Maul). In the log the fights begun in caster form took 12.1 s
  against 7.7 s as a bear from the start, with three hits taken either
  way. One level under you or higher, an elite or a player: the heal stays;
  `/okd prehot off` drops it everywhere, as before. The log notes these
  fights with an `e`.
- Quest guide: a quest whose data record is a placeholder ("<UNUSED>",
  "<NYI>", "<TXT>": ids the old game never used, which Forever gives to
  new quests) showed as "Hand in: <UNUSED>", 52 times in one session.
  Such a record is no longer trusted: the quest shows under the game's
  own title and point, and it is never offered. The same holds for
  records titled "REUSE" or with "<...>" anywhere in the title.
- Rogue, from Slice and Dice until Kidney Shot (levels 10-29): three
  Sinister Strikes before the first Eviscerate instead of two, and Gouge
  with two strikes before the second, so both have three combo points
  (the guides spend three to five). The macro is as long as before;
  below level 10 nothing changes.
- Log analyser: a bear's short fight with no Maul (no rage before the mob
  died) is counted apart from a dead key (`bear_no_rage_fights`).
- A druid's fight on the spells-only macro for weak mobs is noted with
  an `n` in the log.
- Paladin on 0.46.5, nothing changed: Seal of the Crusader went on in 36
  of 42 fights, Judgement 78 and Holy Strike 69 casts, no stalled chain,
  no deaths, and fewer Holy Lights than on 0.46.4 (15 in 46 min against
  32 in 39 min).

Tests 91, requirements REQ-79 to REQ-81, mutants 114.

## 0.46.5

From the owner's note of 7.12.2026: the paladin never cast Seal of the
Crusader. It was in the spell list but in no rotation.

- Paladin, from level 6 until Seal of Command (as the Forever leveling
  guides of Icy Veins and Mobalytics play it): before the pull F puts Seal
  of the Crusader on; the fight opens with Judgement on it (Judgement of
  the Crusader: the target takes more Holy damage, 40 s in Forever) and
  Seal of Righteousness, once a fight (not again for every add), then
  Holy Strike and Judgement, Righteousness again before the second
  Judgement of each target (about every 25 s).
- Attacked first without the Crusader seal: Righteousness once, then the
  same chain (the Crusader line does not fit in the 255 characters).
- Seal of the Crusader is offered only with an enemy targeted, so with
  it on no seal is put up between fights; Seal of Command (and
  Righteousness with the Crusader off) is kept up as before.
- In a long client language (German) the fight macro falls back to one
  chain with Righteousness second, if the once-a-fight line does not fit.
- `/okd crusader off` keeps the Righteousness-only rotation (a seal less
  each fight, for the mana); `/okd crusader on` brings it back.
- With Seal of Command learned, Command alone as before.

## 0.46.4

From the paladin's log of 6.12.2026 (0.46.3, 51 fights): the seal holds
through the fights, and attacked first the chain put it on first as it
should. Two wastes seen in the log:

- Paladin: the seal-first chain cast the seal again on every add of a
  pull (a new target starts the chain over). The seal is now its own line,
  once a fight; the chain keeps it up in a long fight as before.
- Paladin, levels 1-3 (before Judgement): F cast the seal again on every
  press of the fight. Now once a target.
- If a long client language leaves no room for the seal line, the chain
  with the seal first in it (as in 0.46.3) is used instead.

## 0.46.3

From the owner's note of 6.12.2026: F did not always put Seal of
Righteousness up when it was not on.

- Paladin: in Forever a seal lasts 30 s and Judgement no longer uses it
  up, so it runs out with time. Before, F put it on before the pull only
  when it was gone; a seal from the last fight ran out early in the next,
  and in the fight it came back only after Judgement, Holy Strike,
  Judgement, Holy Strike. Now F casts it again before the pull when less
  than 20 s of it are left and an enemy is targeted (Seal of Command the
  same). Between fights, with nothing targeted, the key stays free.
- Paladin: a seal press that did not take (a global cooldown, the
  stream's delay) is tried again after 20 s, twice, before the usual five
  minutes.
- Paladin: with no seal on when the fight starts (attacked first, knocked
  off the mount after a long ride, or the seal press passed over), F's chain is now the seal first, then
  Judgement, Holy Strike, Judgement, Holy Strike. Judgement unleashes a
  seal; without one it failed and held the whole chain, so the fight was
  white swings only.

## 0.46.2

The PvP open question of 0.46.0, left to us by the owner on 6.12.2026.

- Druid, PvP: the sequence after Pounce (Rake, Claws, Rip, the Bite, and
  Faerie Fire first against rogues and druids) now waits until you are out
  of stealth. Before, with too little energy for Pounce (50; Rake costs 40)
  a press in stealth could Rake or Faerie Fire and break your own stealth
  with no stun. Now a press in stealth is Pounce only; Pounce breaks
  stealth, and the next press starts the sequence.

## 0.46.1

From the owner's note of 6.12.2026: the druid that has no form yet never put
a heal on itself.

- Druid, before the forms: once the mob has aggroed (in combat) F casts
  Rejuvenation on yourself first (`/okd prehot off` leaves it out), then
  Moonfire and Wrath as before. With the game's auto self cast on it is the
  first step of the sequence, else its own `[@player]` line. Costs one global
  and some mana at the start of the fight. Only proven low mana (the estimate below Rejuvenation and a
  Wrath, as for the forms) leaves it out, because the client stops a macro
  at the first cast that fails. With the pull setting off and auto self cast
  on it is left out too (it would go before the mob has come).

## 0.46.0

From the owner's wish of 6.12.2026: the F presses should be tuned for PvP.

- Cat druid: when the target is another player before the fight starts, F
  uses a PvP macro (the macro is chosen before combat because it locks when
  combat starts): Pounce out of stealth (3 s stun and a bleed; in the usual
  plans it did not fit in 255 characters), no Faerie Fire, Rake, Claws, Rip,
  Claws, Ferocious Bite. Against a rogue or a druid (classes that stealth)
  Faerie Fire comes first in the sequence, after Pounce (noted "s" in the
  log), so a target that vanishes shows again. Before Pounce is learned, the plan with more combo
  points. The log notes these fights with a small "p". There is no stun
  lock to chain: Pounce is stealth-only and Bash is the bear's, so Bash stays
  on Alt+F, and the hint "CASTING! Alt+F" already comes when the target
  casts. Whether Pounce and Bash share diminishing returns on Forever is not
  known.

## 0.45.3

From the owner's wish of 6.12.2026: for the low-level druid (no form yet)
Moonfire is cast only after the mob has aggroed.

- Druid, before the forms: out of combat F casts Wrath from range; in combat
  the sequence starts with Moonfire, then Wrath three times. Without
  Moonfire learned, or with the pull setting off (`/okd pull`), nothing changes.
  "Aggroed" means the player is in combat.

## 0.45.1

A new druid character (made 5.12.2026) had a dead F: the settings are per
character and the druid, unlike the other classes, had no default key, so
nothing was bound and the log showed 73 fights without one press.

- Druid: a character with no saved key gets F at login and says so in chat;
  `/okd unbind` is remembered (`unbound`) so a deliberate choice stays. A druid that ran `/okd unbind` before
  0.45.1 gets F once more (the settings cannot tell it from the new druid
  that needs it); `/okd unbind` again keeps it off.

## 0.45.0

From the owner's wish of 5.12.2026: before the pull, look at which way the
mob goes; away gets the opener and a second Fireball, otherwise the opener
and then Frostbolt.

- Mage: the client gives no position of a hostile unit, so the way is read
  from the distance classes the opener already uses (Fire Blast reaches /
  Frostbolt reaches / only Fireball reaches / not yet): the class now against
  1.2 to 3 s ago, with the same target and the player standing still. Moving
  away (a farther class): two openers. Standing or coming closer: one, then
  Frostbolt. Up close (Fire Blast reaches), and while the way is not known
  yet (a new target, under 1.2 s, the player moving), the count is what the
  distance and cast times say, as in 0.44.0. `/okd opener N` still fixes the
  count. Still decided before the pull only: the macro locks when the fight
  begins.
- Tests 86, mutants 88.

## 0.44.0

From the owner's wish of 5.12.2026 (the mage's opener: after the Fireball,
a new one when Frostbolt does not reach yet).

- Mage: in a fight the HUD says "OUT OF Frostbolt RANGE: step closer, F
  waits" while the target is hostile and the client says Frostbolt does not
  reach. Text only. The exact wish (F casting another Fireball then) cannot
  be built: the key's macro cannot change in combat, the macro language has
  no range test, and the client stops a macro at the first failed cast, so
  Frostbolt first would block the Fireball behind it. The opener count
  before the pull is as before (`/okd opener 0-3`).
- Log analyser: `opening` line in every session summary (cat fights with
  Faerie Fire, seconds to the first melee cast, casts with no key press
  within 3 s). Tools only, no change for the player.
- Tests 85, mutants 85.

## 0.43.0

From the logs of 0.42.0 (72 minutes, 72 fights: druid 62, rogue 10, no
death) and the owner's report of 3.12. ("Faerie Fire does not fire").

- Druid: Faerie Fire opens every fight again. Since 0.41.0 two sequences
  took turns fight by fight, and the second one (a Claw more before each
  finisher) left Faerie Fire out: in the logs it was cast in 28 of 30
  fights on the first plan and missing on the second. The comparison is
  over: 29 fights against 19, 73 and 76 damage a second, three combo
  points a finisher on both. No difference worth losing Faerie Fire for.
  `/okd finisher test` takes turns again, `/okd finisher bite` holds the
  other plan.
- The security scan closes the doors the two reviews found (no change in
  the addon): see docs/ARCHITECTURE.md.

## 0.42.0

From the logs of 0.40.0 (126 minutes, 72 fights: rogue 34, warlock 33,
druid 5) and the owner's list of 29.11.

- In a fight the HUD shows the combo points on the target ("attack   CP
  3/5") for the rogue, and for the druid in cat form. The logs keep
  showing finishers spent on two or three points; now it can be seen as
  it happens. Text only: combo points can be read in a fight on Forever,
  and nothing changes what a key does.

## 0.41.0

The owner's choices of 29.11.

- Druid: the finisher comparison is on again, with a new plan B. The logs
  of 0.39.0 showed Rip going out on 2.5 combo points on average (70 casts)
  and the Bite on 3: a Claw that misses or is dodged still moves the
  sequence on. Plan B is Rake, three Claws, Rip, four Claws, the Bite (no
  Faerie Fire, to make the room). The two take turns fight by fight on
  ordinary mobs; `tools/analyze_log.py --finisher` compares the damage per
  second and the combo points each plan's finishers got (0.41.0 and later).
  `/okd finisher rip` holds the usual sequence, `/okd finisher bite` plan B
  (until 0.40.0 "bite" meant the Bite without Rip; a setting saved then now
  holds plan B, which has Rip in it).
- Rogue: the stun lock from stealth follows the Forever rogue guides' base
  opener: Cheap Shot, Sinister Strike, Gouge, then Kidney Shot on four
  combo points while Gouge holds (0.40.0 had Kidney Shot on three, before
  Gouge). On Forever Cheap Shot and Kidney Shot do not share diminishing
  returns, so the second stun lasts its full time.
- Rogue: with a dagger in the main hand Ctrl+F is Backstab out of stealth
  (Riposte only without a dagger). For four seconds after Gouge, Cheap Shot
  or Kidney Shot the big text says "GOUGE!  If it is stunned, get behind
  it: Ctrl+F Backstab" (the addon cannot see whether the stun landed).
  `/okd behind off` turns it off. Backstab and Ambush count only with a
  dagger in the main hand (the slot is read, so an off-hand dagger with a
  sword keeps Riposte on Ctrl+F).

## 0.40.0

The rogue's stun lock (asked for by the owner, 29.11.), and from the logs of
0.39.0 (124 minutes, 74 fights, no deaths).

- Rogue: in stealth, out of combat, F holds a chain of its own for the pull:
  Cheap Shot, one Sinister Strike, Kidney Shot near the end of Cheap Shot's
  stun, Gouge after it, then the strikes, Slice and Dice and Eviscerate:
  some five to seven seconds of stun and Gouge's four. In the usual chain
  Kidney Shot came four strikes after Cheap Shot, long after its four
  seconds were over. Before Kidney Shot (level 30) Gouge follows the strike;
  without Cheap Shot (level 26) nothing changes. The HUD says "stun lock".
  It stays on the key for the fight only if F opened it (attacked first,
  or opened with Ctrl+F: the usual chain), runs on across an add in the
  same fight, and gives way after it.
- The log keeps the combo points of the rogue's finishers too (Eviscerate,
  Kidney Shot, Slice and Dice, every rank), as it does the druid's.

## 0.39.0

From the logs of 26.11. (0.38.1: 161 minutes, 113 fights, made a release)
and a look at what WoW: Forever lets an addon read. The log now holds what
the next analyses need; nothing a key does has changed.

- The log writes every warning shown on screen ("W"), once per 20 seconds
  for the same text, and the AFK alarm when it starts. Before, the logs
  could not say whether a hint had come up (a death while away on 26.11.:
  was the alarm heard?).
- After each fight the game's damage meter is read spell by spell ("Y",
  the strongest six). Out of combat its numbers are plain, so Rip against
  the Bite, or Fireball against Frostbolt, is judged by the damage done.
- A druid finisher (Rip, Ferocious Bite) is logged with the combo points it
  was spent on. Combo points can be read in a fight on Forever.
- `/okd probe` also says whether the health and mana percentages are
  secret (guides disagree) and what the meter gives spell by spell.
- `tools/analyze_log.py`: damage by spell with each spell's share,
  combo points per finisher, the warnings shown; `--last` now covers every
  file given, not only the first.

## 0.38.1

- Druid: Alt+F is the interrupt key in a fight (owner's ask). In any form
  the first press makes the bear, the next one is Bash, which stuns and so
  stops the cast. Before, a cat's Alt+F in a fight left the form and cast
  Entangling Roots, which stops no cast. Out of a fight Alt+F still roots
  the mob or eats and drinks.
  - The warning when the target casts now names this one key for every
    form ("Alt+F twice: bear, then Bash"), in large letters.
  - The addon cannot press it for you: the client lets no addon cast or
    change form, and a macro cannot test whether the target is casting.
  - Bash costs rage: a fresh bear has none until it is hit (or has Furor).

## 0.38.0

From the logs of 26.11. (84 minutes and 40 fights on 0.37.1, one death in
Stormwind with no key pressed) and the owner's ask: interrupts and stuns.

- New: the HUD says when your target is casting and which key stops it.
  It reads the client's own cast events for the target; it shows text
  only, you press the key. `/okd interrupt off` turns it off.
  - Mage: Counterspell, Shift+G.
  - Rogue: Kick, Shift+F; with Kick on cooldown Gouge, Alt+F.
  - Paladin: Hammer of Justice, Alt+F.
  - Druid: Bash, Alt+F. As a bear in large letters; as a cat one line
    (Shift+G into the bear, then Alt+F), since the cat has no interrupt.
    Not for a minute after Bash was used.
  - A cast the client marks as not interruptible is not named. To be
    seen in play: whether the client sends these events for enemies.
- Druid: the Rip against Ferocious Bite comparison is over. 21 fights on
  Rip (70.9 DPS, 15.0 s a fight) and 27 on the Bite (69.6 DPS, 15.4 s):
  no clear difference. Rip is the plan now and the turns are off;
  `/okd finisher test` or `bite` still work.

## 0.37.1

- Druid, a cat that went bear in the fight (G, or Shift+G): F now hits
  there too, with Swipe (Maul before Swipe is learned). Until now F only
  swung as a bear.
  - To make room in F's 255 characters, Moonfire is no longer cast on the
    way back into the form in a fight (Rejuvenation, then the form).
- Druid, Shift+G as a bear: Swipe, and Maul with the rage that is left.

## 0.37.0

From the logs of 24.11. (142 minutes on 0.36.2, no death, no key that did
nothing) and the WoW: Forever feral guides.

- Warnings are much bigger. The red, orange and yellow lines (three
  enemies, an elite, two enemies, rooted, many hits taken, do not pull)
  now also stand in the middle of the screen in large letters, under the
  RUN AWAY text. The low health, heal and drink warnings and the other
  classes' hint line are larger too. `/okd alert 16-72` sets the size
  (34 to start with), `/okd alert 0` turns the big text off.
- Druid, a test of the finisher: half the Rips had under 8 of their 12
  seconds left when the mob died, and the Bite was reached 3 times in 52
  fights. On ordinary mobs F now takes turns, fight by fight, between the
  Rip plan (Faerie Fire, Rake, two Claws, Rip, three Claws, the Bite) and
  a Bite plan (Faerie Fire, Rake, three Claws, the Bite, and round
  again). The log notes which one ran, and the damage meter decides. An
  elite, or a mob two levels above you, always gets Rip.
  `/okd finisher rip`, `bite` or `test`.
- Druid, Shift+G in a fight goes one way, into the bear, and as a bear it
  hits: Swipe (Maul before Swipe is learned). Pressed many times in a row
  it used to swap bear, cat, bear. Out of a fight it swaps as before.
  Back to the cat in a fight: Ctrl+G. (F is built for the cat and only
  swings as a bear; there is no room in its 255 characters for more.)
- Druid, in Prowl with an enemy picked: the screen says in large letters
  where the opener is, "BEHIND the mob: Ctrl+F = Shred". F opened 16 of
  21 Prowl pulls with Faerie Fire. Shred stays off F: from the front it
  fails and stops the key (0.28.1).

## 0.36.2

(0.36.1 was never published: the release checks stopped it.)

- Druid, in the water: with a living enemy as the target F no longer goes
  into Aquatic Form; it is what it is on land, so a cat stays a cat and
  fights. With no target, a friend or a corpse as the target, F goes into
  Aquatic Form as before. In Aquatic Form with a living enemy F is the
  fighting form first. (In 0.36.0 and before, every press of F out of
  combat in the water went back to Aquatic Form.)

## 0.36.0

- Druid: Alt+G runs. G stands and heals (Rejuvenation, Nature's Grasp, the
  bear); in the logs of 23.11. that was three deaths against an elite or
  three and more mobs. Alt+G leaves instead:
  - with Dash ready as the fight starts: the first press is cat form, the
    next is Dash (a cat already: Dash at once);
  - with Dash on its cooldown or not learned: Travel Form outdoors (from
    level 30), cat form indoors or before 30.
  - The HUD names it when it matters: "3 ENEMIES: Alt+G runs (G to
    stand)" and, on an elite, "ELITE: Alt+G runs (G to stand)".
  - `/okd status` shows what is on Alt+G.

## 0.35.2

- The session log notes which addon version a session ran (the last field
  of the session line). Nothing else changes in the game.
- For the project: a new version is now published as a beta by itself once
  every check has passed, and becomes a release when enough play with that
  exact version is behind it (docs/RELEASE.md, "From beta to release").

## 0.35.1

- Mage, F: the opener now goes by how far the target is. Before each pull
  the addon works out how many Fireballs fit before the Frostbolt that
  slows the mob lands with it still some yards away: from what reaches the
  target (only Fireball: far; Frostbolt too: the middle; Fire Blast too:
  close) and from how long Fireball and Frostbolt take to cast right now.
  - With the short casts of the low levels: two Fireballs from far, one
    from the middle, none up close.
  - With the 3 s Fireball of the higher levels: one from range, none up
    close.
  - Attacked first: Frostbolt straight away.
  - The HUD says what is on the key: "F: attack (2x Fireball)".
  - `/okd opener 0-3` fixes the number; `/okd opener auto` goes back to
    the distance. The level-15 rule of 0.35.0 is gone.
  - The macro is chosen before the pull and stays for the fight (macros
    are locked in combat): a mob that joins later gets the same opener.
- Mage, G: the sequence (Frost Nova, Blink, Mana Shield) is reset by time
  only, 25 s after the last press. In 0.35.0 the end of a fight also reset
  it, back onto Frost Nova while its cooldown still ran: in the next fight
  G, and the potion behind it, could do nothing for up to 20 seconds. The
  "IN MELEE: G" hint now waits until G is back at Frost Nova.
- A buff that was on F when a mob attacked first is no longer given up on
  for five minutes because F was pressed in the fight.
- Rogue: the "NO COMBO POINT" hint needs a target, Gouge ready and usable,
  and seven seconds without a cast (it showed during ordinary waits for
  energy).
- Quest list: Ratchet's new quests are for both sides again (the Barrens
  were counted as a Horde zone). A quest with no known place says "place
  not known: a dungeon, or a summoned target".
- Known gaps of the solo rating: the data gives no sign that these are
  dungeon or elite quests until they are in your log, where the game's tag
  marks them: Knowledge in the Deeps, the Gnomeregan quests (Data Rescue,
  A Fine Mess, Gnogaine), Uldaman Reagent Run, Into The Temple of
  Atal'Hakkar, Mother's Milk, Kibler's Exotic Pets, WANTED: Murkdeep!,
  Wanted: Lieutenant Fangore, Jail Break!. And some class and summon
  quests are listed apart as "place not known" although one player can do
  them (Curing the Sick, Call of Water, Ulag the Cleaver).

## 0.35.0

The solo quest guide, and the fixes from the independent review of 0.34.0.
Tested in the simulated client only; nothing here has been played yet.

- `/okd solo`, or the small "Q" button at the left edge of the screen: a
  list of what to do in the zone you are in, for a player on their own.
  - Hand-ins first, then one walk through the quests you can take and work
    on here: always the best next stop from the last one.
  - Every row is rated. Green: fine alone. Blue: a quest Forever added
    (where it starts is known, its mobs are not). Under "Not on your own
    right now": quests with an elite target or in a dungeon, quests the
    game tags for a group, and quests that are, or whose mobs are, 3 or more
    levels over you, each with the reason.
  - Under each row, what to do: for a quest in your log the game's own
    count of what is left ("Gnoll Paw: 3/8"), otherwise the quest's task
    line. Mobs are named with their level ("kill Defias Trapper (11-12)").
  - Left click: the game's map pin and arrow go to the place, and the chat
    says what to do there. Right click: leave the quest out (`/okd skip
    clear` brings all back). The mouse wheel scrolls. `/okd solo print`
    writes the rows to the chat; `/okd solo button` hides the "Q" button.
  - The addon does not walk for you and puts no markers of its own on the
    world map: the pin and the arrow are the game's.
- The HUD's one-line hint no longer names a quest that needs a group while
  there is one you can do alone.
- Quest data: every Classic quest to level 60 (it stopped at about 45),
  with each mob's level and rank, elite and dungeon quests marked, and
  the task line (pfQuest, MIT). New: where about 1 000 quests that Forever added
  start, Zephras Isle and the other new zones among them (All The Things,
  MIT; no titles or texts, the game supplies the title). Quests of your log
  that neither file knows use the place the game's own map shows.
- `/okd skip` now works for every class, not only the druid.

Mage, from play on 23.11.:

- G did nothing below level 20 (its only spell was Mana Shield). G is now
  the way out when a mob is on you: Frost Nova, then Blink, then Mana
  Shield, one press each, with the healing potion on the first press. The
  HUD says "IN MELEE: G  Frost Nova, then Blink". 25 seconds after the
  last press G starts over at Frost Nova.
- Frost Nova and Blink are on G only, so that no other key can leave G
  waiting on a cooldown. Shift+F is now Frostbolt, then Ice Lance, for a
  frozen mob (after G, or when the game lights up Ice Lance). Shift+G is
  Counterspell.
- F opens with two Fireballs, not one, below level 15: there is time for
  both before the mob arrives. From level 15 it opens with Frostbolt, as
  the guides do. `/okd opener 0|1|2` sets the number of Fireballs for every
  level; `/okd opener auto` goes back to this.

Fixes from the second independent review (of the quest guide):

- The list no longer breaks when a finished quest is handed in on another
  map (it showed no rows at all); such hand-ins are under "Elsewhere".
- Dungeon quests were rated fine alone: pfQuest has no position for most
  dungeon mobs. A quest whose target, whose item's every source, or whose
  hand-in has no place outdoors is now listed apart ("no place outdoors
  known: a dungeon?"). Still not caught before you take the quest: a few
  dungeon or elite quests the data gives no sign of (WANTED: Murkdeep!,
  Jail Break!); once in your log the game's own tag marks them.
- Ordinary quests were rated too high (Goretusk Liver Pie, Westfall Stew,
  Zenn's Bidding): the mob level came from whichever mob drops the item
  most, anywhere. Now from ordinary mobs in the quest's own zone, near its
  level.
- Quests of the other side were offered (object-started quests such as
  Wanted: Maggot Eye; Forever's quests in the starting zones). Faction now
  also comes from who the quest is handed in to, from All The Things'
  headers, and from the zone.
- Forever quests: only ids Forever added (five old ones had slipped in),
  and only with a known level.
- The walk starts from the last hand-in, not from where you stand.
- "Tried once": a press while mounted or dead no longer counts, and a buff
  given up on stays away for five minutes instead of coming back after
  every fight.
- Rogue: the changelog of the first fix overstated it. Two strikes that
  both miss still leave Slice and Dice without a combo point, and F then
  waits. The HUD now says "NO COMBO POINT: Gouge: Alt+F"; Gouge gives one.
- The mage's hints (Frost Nova, Ice Lance, Cone of Cold, Ice Barrier) also
  name nothing from a cooldown that could not be read. Cooldowns are read
  as a fight begins and then counted from your casts.
- Scanner: `_G` under another name, API names spelt with escapes and code
  inside a data file are caught; 27 planted faults, each caught.
- `/okd solo reset` puts the list and the Q button back.

Fixes from the first review:

- Rogue: Slice and Dice comes after two Sinister Strikes, not one. A
  strike that misses still moves the sequence on, and a finisher with no
  combo point would have held F for the rest of the fight.
- "Tried once" (0.34.0) did not hold when F was hammered: the offer stayed
  as long as the key was pressed. Now it is over two seconds after the
  first press of F. A key-up or another key no longer counts as the try, a
  buff given up on does not come back with every new target, and a spell
  the game says cannot be cast now (Battle Shout with no rage) is not
  offered at all.
- Priest: the wand stays the last line of F with Shadowform too. With
  Mind Flay there instead, F had nothing it could cast once the mana was
  gone. Mind Flay is on your own action bar.
- Hints fail closed: a helper key is named only when the game gave a plain
  answer. When the cooldown is hidden in a fight it is counted from your
  own cast, and with neither nothing is named.
- Weakened Soul is found by its spell, not its English name.
- The security scanner also catches a forbidden call behind another name
  (`m.RunMacroText`), a button clicked from Lua and a secret value taken
  under another name.
- SECURITY.md says what the in-combat hints are: text, from plain values.

## 0.34.0

The other seven classes, set against the WoW Forever levelling guides
(Warcraft Tavern and Method; read 23.11.2026). None of this has been
played yet: the macros are tested in the simulated client only.

- New for every class: the HUD names a helper key when its spell can be
  used. A reactive spell (after a dodge or a parry, under 20 % health) is
  named when the game says it is usable; a cooldown spell when it is ready.
- New for every class: what F offers before a fight (a buff, a shield, a
  weapon imbue, an opener) is tried once. A press that does not help (no
  rage or mana, out of range) no longer holds the key; the next press
  attacks.
- Warrior:
  - With Mortal Strike or Bloodthirst learned, F is Rend once and the
    strike. Heroic Strike on every press took the rage the strike needs;
    it stays on your own action bar for a full rage bar. Without a strike
    talent F is Rend and Heroic Strike, as before.
  - The HUD says "OVERPOWER: Ctrl+F" after a dodge and "EXECUTE: Shift+F"
    under 20 % health.
- Rogue:
  - Slice and Dice is the first finisher, right after the first Sinister
    Strike (the guides: as soon as possible). Then the stun chain as
    before.
  - Ctrl+F in a fight is Riposte; the HUD says so after a parry. From
    stealth it is still Ambush.
- Hunter:
  - Aimed Shot and Arcane Shot are one sequence, the last line of F, so
    each goes out when it is ready.
  - With Summon Hawk (level 25): hawk, Aimed Shot, hawk, Arcane Shot. Two
    hawks stay up, as the guides ask (the hawk shares Arcane Shot's
    cooldown).
  - Hunter's Mark and Serpent Sting are one line, once per target, so that
    the macro fits.
- Priest:
  - Before a pull, from level 10: Power Word: Shield (not under Weakened
    Soul), then Mind Blast as the opener, then the fight: Shadow Word:
    Pain and the wand.
  - In the fight the HUD says "MIND BLAST: Ctrl+F" when it is ready.
  - Before Mind Blast, Smite opens from range.
  - From Shadowform Mind Flay fills, not the wand.
- Warlock: Bane of Agony first, then Corruption, then Siphon Life. The
  wand stays the filler on F: Drain Life, the guides' filler from level 30,
  reaches less far than the wand, and a cast out of range stops the key.
  It is on Shift+F.
- Paladin:
  - In Forever Judgement no longer uses the seal up. The seal is now kept
    up out of combat like a buff (Seal of Command once learned), with
    Retribution Aura (before it Devotion Aura) and Blessing of Might.
  - F is Judgement, Holy Strike, Judgement, Holy Strike, then the seal
    again, in one sequence: each when it is ready. It was the seal and
    Judgement by turns, and Holy Strike was missing.
- Shaman:
  - Out of combat F puts on Windfury Weapon (Rockbiter Weapon before
    level 30) when the main hand has no imbue.
  - F is Flame Shock, Stormstrike, Earth Shock in one sequence. The shocks
    share a cooldown and Flame Shock burns for 12 seconds, so it is renewed
    as it ends, and Stormstrike goes in between.
- Left out, and why:
  - Victory Rush, Blade Flurry, Adrenaline Rush, Rapid Fire, Bestial
    Wrath, Devouring Plague, Shadow Word: Death, Consecration, totems:
    no free key, a long cooldown, or a use the addon cannot judge. Use
    them from your own action bar.
  - Shank (rogue) and the other new Forever spells whose cost and cooldown
    the guides do not give.
  - Summon Hawk and Holy Strike are found by their English names.

## 0.33.0

Frost mage, set against the WoW Forever guides (Icy Veins, Wowhead, Method,
Warcraft Tavern; read 22.11.2026). Their priority at level 60: Ice Barrier
up, Cone of Cold at five stacks of Winter's Chill, Ice Lance on a frozen
target or with Fingers of Frost, Frostbolt for everything else.

- F from level 15: Frostbolt from the first press. It is the faster cast,
  the mob is slowed from the first hit, and every hit can freeze it
  (Frostbite), give Fingers of Frost and build Winter's Chill. Below
  level 15 Fireball still opens once per target, as before.
- F before a pull, level 40: with an enemy picked, Ice Barrier first when
  it is not up and not on cooldown; the next press attacks. Its Frigid
  Power buff adds damage for a minute. A press that does not bring the
  shield (no mana) is tried once, then the key attacks.
- Ctrl+G: Ice Barrier in a fight. The HUD asks for it a minute after the
  last cast ("Ice Barrier: Ctrl+G").
- Shift+F: Frost Nova, then Frostbolt, then Ice Lance, so that both land on
  the frozen mob (Shatter). It was Nova, Ice Lance. The HUD says "FROZEN:
  step back, Shift+F x2". Left alone for 10 seconds the sequence starts
  over, so the next Nova is the first press again (before, the key could
  be left waiting on Ice Lance).
- Winter's Chill, level 35: the HUD counts your Frostbolt and Ice Lance
  casts on the target and at five asks for Cone of Cold ("WINTER'S CHILL
  x5: close in, Ctrl+F until Cone of Cold"). The stacks themselves are
  secret in combat, so a resisted cast is counted too. `/okd cone off`
  turns the hint off (for a build without the talent).
- Ice Armor (or Frost Armor) is the armour F keeps up, before Mage Armor:
  alone in the world the armour and the chill on attackers are worth more.
- Not done, because the addon cannot see it: Fingers of Frost and Frostbite
  procs are auras, and auras are secret in combat. When the game lights up
  Ice Lance at range, press Ice Lance on your own action bar right after
  a Frostbolt (Shift+F would start with Frost Nova).

## 0.32.4

- Druid, F (reported 22.11.: "F turns me from cat into caster form now
  and then"): in cat or bear form with an enemy picked, F no longer leaves
  the form to renew a Mark of the Wild that still has time on it (it
  renewed five minutes early). The Mark is renewed in caster form or with
  no target; a Mark that is gone altogether is still put back.
  (In the log the other changes to caster form in a fight were Shift+F.)
- Druid, F in a party: out of combat, a party member in range without
  Mark of the Wild gets it (`/cast [@party2] Mark of the Wild`); the HUD
  says who. Not in a raid, and not while you are in form with a target.

## 0.32.3

- The AFK alarm (every class) keeps sounding for as long as the fight
  lasts, up to three minutes: every 2 s for half a minute, then every 3 s.
  In the log of 22.11. a Rabid Dire Wolf took 78 seconds to kill the druid
  while away, and the alarm had gone quiet after 30 seconds.

## 0.32.2

- Druid, cat F (from the log of 22.11.): Ferocious Bite came with only two
  Claws behind it, so it hit with two or three combo points. The sequence is
  now Faerie Fire, Rake, Claw, Claw, Rip, Claw, Claw, Claw, Ferocious Bite:
  Rip with three combo points (Rake and two Claws), the Bite with three
  Claws more.
- Shorter, sturdier macros:
  - Druid, Shift+G is now one short line: `/cast [form:3] Bear Form; Cat
    Form` (cat to bear, anything else, water and travel form too, to cat).
  - Warrior, F: Overpower and Execute were first on F, but they can be
    used only after a dodge or under 20 % health, and a spell that cannot
    be used stops the macro, so Rend and Heroic Strike were seldom reached.
    F is now Rend once and Heroic Strike; Ctrl+F is Overpower, Shift+F
    Execute, Shift+G Bloodrage. The macro test now knows these spells.
- The trainer hints follow Forever: Shred at 20, Rake and Ferocious Bite at
  24 (Classic had 22 and 32).

## 0.32.1

From the log of 21.11. evening (a death at a gnoll camp: a Wrath pull,
seven gnolls on, 35 hits in 42 seconds):

- Druid, F: before a pull the HUD counts the other living enemies within
  Wrath's range (from their nameplates). Two or three: an orange "careful,
  N more mobs close". Four or more: "DO NOT PULL", and F does not pull, as
  for an elite. `/okd brave on` lets you pull anyway.
- Druid, cat F: once Ferocious Bite is learned (level 32) the sequence
  finishes with Rip first and Ferocious Bite second (before, Bite replaced
  Rip in both rounds). Short of space, two rounds with a Claw fewer instead
  of one round, so Faerie Fire is not recast every round.
- Druid, G in bear form stays in the bear and drinks the potion: leaving
  the form near death dropped its armour, and Rejuvenation and Nature's
  Grasp came too late. From cat or caster form G heals as before.

## 0.32.0

- Priest, F: Shadow Word: Pain goes on once per target, then the wand
  shoots until the mob dies. Before, Mind Flay or Smite was the last spell
  and the wand line after it was never reached: a spell with no mana stops
  the macro instead of being skipped, so the priest ran dry. With no wand
  on, Mind Flay and Smite are the filler as before; Mind Blast stays on
  Ctrl+F. (The same fix the warlock got in 0.31.0.)

## 0.31.3

- Druid, G: when the mana is too short for the heal and the bear, G drinks
  a mana potion (if you carry one) once in the fight, then takes the bear
  on the same press. A macro cannot read your mana; this is the fight-start
  budget of 0.31.2. No healing potion follows it (potions share a cooldown).
- A potion still on its cooldown as a fight starts is left out of G: a
  failed use stops the macro, and the bear behind it never came.

## 0.31.2

- Druid, G (from the log of 21.11.): the death came when G left cat form
  with two mobs on, healed, cast Nature's Grasp, and then could not afford
  Bear Form: the pull (Wrath twice, Rejuvenation, Moonfire, cat form,
  Faerie Fire) had spent the mana. Eight seconds in caster form, and dead.
  - G is set when the fight starts, so it now counts the pull's mana too.
    It leaves cat form to heal only when the pull, Rejuvenation and the bear
    all fit in your mana; Nature's Grasp only when it fits as well.
  - Otherwise G takes a cat straight into the bear (one shift) and the
    potion; heal with Shift+F.

## 0.31.1

- Druid: Prowl on the action bars now really becomes the OKD Prowl macro.
  The swap looked Prowl up in the spellbook through functions this client
  does not have, so it never found it (and rank upgrades never ran either).
  It now reads the spellbook through C_SpellBook too, and knows Prowl on a
  bar by its name.
  - First press in caster form: cat form. Second press: Prowl. (The game
    cannot do both on one press: the form changes only after the press.)
  - `/okd prowlkey on` says what it did, or that Prowl was not found on the
    bars (then drag OKD Prowl from /macro onto the bar).

## 0.31.0

- Warlock, F: the pet goes in, then Corruption, Bane of Agony and Siphon
  Life (when learned) go on once per target, and then the wand shoots until
  the mob dies. Before, Shadow Bolt was the filler: it spent all the mana,
  and the wand line after it was never reached.
  - With no wand on, Shadow Bolt is the filler as before.
  - No line of F cuts Drain Life (Shift+F) short.
  - Ctrl+F: Immolate once, then Shadow Bolt, for a mob that must die fast.
- Every class now writes the session log, like the druid (on by default,
  `/okd log on|off|clear`): fights, casts, key presses, experience, deaths,
  level-ups, zones. `tools/analyze_log.py` reads it. Other players are
  written as "player".

## 0.30.4

- Hunter, in melee: when the mob is on you, a large HUD line says "IN
  MELEE: Ctrl+F Raptor Strike, then step back and F".
  - F cannot switch to melee by itself: a macro cannot see the range, and
    the game stops it on "target too close".
  - Ctrl+F is now Wing Clip (once per target, to slow the mob so you can
    step back), Mongoose Bite after a dodge, then Raptor Strike.
- Every class: the game's spoken error ("not ready yet", "target too
  close") is off while the addon runs. One key pressed again and again set
  it off all the time. The red text stays. `/okd errorvoice on` brings the
  voice back as it was.

## 0.30.3

- Druid: the OKD Prowl macro prowls again.
  - It names cat form by its stance number. When it was made before the game
    had listed your forms, it got a guessed number. Your cat form has another
    number, so the macro turned cat form off and on ("Ability is not ready
    yet") instead of prowling.
  - The macro is now made only once your forms are known.
  - If the existing macro has the wrong number, the addon corrects it out of
    combat. It changes no other macro.

## 0.30.2

- Druid, water: the shift into and out of Aquatic Form now goes into F's
  macro as the game's own `[swimming]` condition. The game checks it at
  the moment you press. In 0.30.1 the addon tried to find out itself
  whether you were swimming, and on WoW: Forever that did not work. Out of
  combat, in water F goes into Aquatic Form; out of the water, still in
  Aquatic Form, it goes into your fighting form. The long fight macro has
  no room for these lines.

## 0.30.1

- Druid, out of combat: in water F shifts you into Aquatic Form, and back on
  land it shifts you into your fighting form (cat, or bear in bear mode).
  Each shift takes one press. The HUD shows what F will do. In combat F
  stays the fight key.

## 0.30.0

- Druid: pressing Prowl outside cat form now shifts into cat form first; the
  next press prowls. The addon makes the macro "OKD Prowl" once and puts it
  in place of Prowl on your action bars. This happens out of combat, once
  per slot: if you put Prowl back by hand, it stays. `/okd prowlkey off`
  leaves your bars alone. Pressing it again while you prowl does not end
  the stealth.

## 0.29.6

- Druid G: the heal comes first. In order: Rejuvenation together with the
  potion, then Nature's Grasp, then Bear Form. In the death to Ilkrud
  Magthrull, Nature's Grasp came first and took the global cooldown when
  the heal was needed.
- Druid Shift+G (break free from roots) swaps forms: cat to bear, bear to
  cat, caster form to your fighting form. WoW: Forever has no
  powershifting, so the 0.29.1 way of shifting back into the same form
  did not work.

## 0.29.5

- Druid: Faerie Fire is cast again.
  - In 0.29.2 it moved to a line after the cat sequence, on the idea that
    a spell without energy is skipped. The game instead stops on "not
    enough energy", so Faerie Fire was never reached.
  - Cat: Faerie Fire now opens the sequence, and the sequence runs two
    rounds (Claw ×3, Rip, Claw ×3, Rip) before it starts over. That makes
    it once a fight rather than every round. From level 32 there is only
    room for one round.
  - Bear: Faerie Fire once per target, before Maul. A Maul without rage
    stops the macro, so Faerie Fire placed after it never came.

## 0.29.4

- Druid G (the emergency key), reworked after "no Nature's Grasp and no
  bear with two mobs on me". Press it repeatedly:
  1. Nature's Grasp: the next mob to hit you is rooted. Once per fight,
     and only when it is ready as the fight starts; the key is set then.
  2. Rejuvenation on yourself, plus the potion.
  3. Bear Form: more health and armour while they are on you. The old key
     went into cat or travel form instead.
  4. After that, only the potion, until 20 s without a press or the end
     of the fight.
  The old key looped back to the start, where a spell on cooldown stops
  the whole macro. From cat form the key leaves the form first; from
  bear form Rejuvenation leaves it by itself, so a later press does not
  drop the bear again.
- The simulated client keeps spell cooldowns.

## 0.29.3

- Druid: F no longer heals at full health before a pull. When a mob type
  has usually cost over 60 % of your health (a tough mob at +1 or +2
  levels), F healed before every pull, even at full health, and only then
  cast Thorns and Mark of the Wild. A heal before a pull now needs at
  least 15 % of your health missing, so the buffs come first.

## 0.29.2

From the log of 20.11. (three sessions, level 22-23, Ashenvale and
Stonetalon, three deaths):

- Cat: Faerie Fire is no longer part of the Claw-Rip sequence, where it came
  back every round (about 60 times in 29 fights), each time taking a global
  cooldown away from Claw. It now comes after the sequence, so it is cast
  only while the sequence waits for energy. Feral Faerie Fire costs no
  energy, so this uses time the cat would otherwise stand idle. When space
  runs out, the cat drops the start-attack line first, because Claw starts
  the swing by itself.
- Bear: Maul comes before Faerie Fire. On its cooldown (a new mob within
  6 s), Faerie Fire would have stopped the Maul.
- Ctrl+F (Shred/Ravage from behind) follows the pull guard. On an elite or
  a mob three levels above you it does nothing, unless you have typed
  `/okd brave on`. One death came from opening on Taskmaster Whipfang, a
  rare elite, with Shred from stealth.
- After a corpse run the addon counts you at half health, so F heals and
  rests before the next pull. One death came from a pull right after a
  resurrection, against three mobs.

## 0.29.1

- Druid, rooted: the HUD shows "ROOTED: Shift+G breaks free".
  - In cat or bear form, Shift+G powershifts straight back into the same
    form, which removes the roots. Without enough mana the game refuses the
    shift, so you are never left rooted in caster form.
  - In caster form, Shift+G goes into your fighting form, which also
    removes the roots. For 8 seconds after that the HUD shows "Back to
    caster form: Ctrl+G".
  - A macro cannot remember the form you came from, and keys cannot change
    in combat, so the return to caster form takes its own press.

## 0.29.0

- The addon's texts are in English by default, for release. Characters
  that had Finnish switch to English once; `/okd lang fi` brings Finnish
  back and stays.

## 0.28.3

- Rogue: F chains the stuns, as the WoW Forever guides advise:
  - Cheap Shot from stealth, Sinister Strike up to 5 combo points, then
    Kidney Shot.
  - One more Sinister Strike while the mob is stunned, then Gouge as the
    stun ends (the energy comes back while Gouge holds).
  - Then Sinister Strike again and Eviscerate.
  - Kidney Shot and Gouge sit inside one sequence: on cooldown, a press
    waits for them instead of stopping the whole key.
  - Before Kidney Shot (level 30): Sinister Strike to 5 points, Eviscerate,
    Gouge, and round again.
- Mage: the Frostbolt slow never lapses. Fireball opens once per target,
  and every press after that is Frostbolt, whose slow lasts longer than its
  cast. Fireball no longer comes back mid-fight.

## 0.28.2

From the log of 19.11. (a death in Ashenvale against three furbolgs):

- The emergency key G did nothing after the first press. Its first lines
  (the potion, Bash, Nature's Grasp) were on cooldown, and the game stops
  a macro at the first failed cast, so 49 presses in 13 seconds did
  nothing.
  - Druid G now: out of the form, Rejuvenation on yourself, back into a
    form (travel, cat or bear), with the potion last. The potion does not
    trigger the global cooldown, so it goes in on the same press.
  - Bash stays on Alt+F, and Nature's Grasp is on the action bar.
- All other classes: G is one emergency spell, then the potion.
  - Mage: Mana Shield. Warrior: Demoralizing Shout. Rogue: Evasion.
  - Hunter: Feign Death. Priest: Power Word: Shield. Warlock: Fear.
  - Paladin: Divine Shield. Shaman: Healing Wave.
- Druid Alt+F: Entangling Roots before Hibernate. Hibernate fails on
  anything but beasts and dragonkin, and so stopped the roots. Bash is now
  last.
- The test now checks every macro: F, G and all the druid keys. Run on the
  old code, it found 20 such problems.

## 0.28.1

- Druid, cat in stealth: F opens with Pounce, or with Claw before Pounce is
  learned. Ravage and Shred fail from the front of a mob, and a failed
  cast stops the macro, so F in stealth did nothing from the front. They
  stay on Ctrl+F, the key for when you are behind the mob. The HUD says
  so.
- Hunter: Arcane Shot is the last line of F, after Auto Shot, so its
  cooldown cannot stop anything. Ctrl+F is the melee key: Mongoose Bite
  after a dodge, otherwise Raptor Strike. Shots fail inside their minimum
  range, so F cannot also hold the melee attacks.
- Priest: a press during Mind Flay no longer cuts it short. The wand waits
  for channels to end for every class.
- The test that keeps cooldown spells away from the start of F now also
  covers spells that need you behind the target (Shred, Ravage, Backstab,
  Ambush).

## 0.28.0

The game stops a macro at the first spell that fails, for example one on
cooldown or out of range, and the lines after it never run. Spells the game
cannot use at all (no mana, not learned) are skipped. The old macros
assumed that a spell on cooldown was skipped too, so a cooldown early in a
macro could block the whole key.

- Mage:
  - F: Fireball (the longest range), then Frostbolt ×4, which keeps the mob
    slowed. The wand fires when you are out of mana. No cooldown spells
    remain on F.
  - Shift+F: Frost Nova, then Ice Lance on the frozen mob (Shatter).
  - Ctrl+F: Fire Blast, then Cone of Cold, for instant damage while moving.
  - In combat, a large HUD line says when a mob has reached you
    ("IN MELEE: Shift+F Frost Nova"), and after the Nova "FROZEN: Shift+F
    Ice Lance, then step back and F". It only shows text: the key cannot
    see range or cooldowns, and macros are locked in combat.
- Druid: Enrage and Feral Charge are no longer on F. With Enrage on cooldown
  or Feral Charge too close to the mob, they stopped the macro before Maul
  or the cat sequence.
- Priest: Mind Blast moved to Ctrl+F. Shaman: Stormstrike moved to Ctrl+F.
  Hunter: Arcane Shot moved to Ctrl+F (after Mongoose Bite).
- A new test checks that no fight macro has a cooldown spell before
  another spell.

## 0.27.1

- Mage: F pulls with Fireball, the longest-range spell (35 yd), then casts
  Frostbolt twice to slow the mob as it runs in, then Fireball again.
  Fire Blast goes in whenever it is ready once the fight has started and
  the mob is within 20 yards. A new target or the end of the fight starts
  over at Fireball. Before this, F opened with Frostbolt and never cast
  Fireball in a fight.

## 0.27.0

The addon is now called **OneKey Forever** (the folder and the saved
settings keep their names, so nothing is lost). Restart the game once: the
addon's title changed.

Fixes from an independent bug hunt and security review:

- With no enemy targeted, the key now only picks a target. The next update
  checks its level and class, so the "do not pull: elite or +3" guard can no
  longer be skipped in the same press.
- The AFK alarm sounds again (it switched itself off at the start of every
  fight).
- Quest hints no longer offer Horde quests to Alliance players (for example
  Grom'gol in Stranglethorn): a quest's faction now also comes from its quest
  giver. Hints are worked out twice as fast.
- Druid: Faerie Fire stays in the bear macro, and the Wrath pull stays in the
  cat macro from level 32 (the cat sequence uses two Claws when space is
  short). "Faerie Fire (Feral)" is written so that the game does not read it
  as a rank. Macros are never cut in the middle of a line.
- Other classes: the main spell (Shadow Bolt, Raptor Strike, ...) is no
  longer dropped when the macro is long. Paladins no longer recast the seal
  on every press: the seal, then Judgement when ready, then the seal again.
- `/okd bind` and `/okd sos` accept only real keys (no `shift-f`, no `F G`)
  and refuse each other's key.
- After a `/reload` in combat the keys start working when the fight ends.
- Other classes count only damage taken as hits (heals and dodges used to
  set off RUN AWAY).
- `/okd hud` (and the other switches) without on/off now tells the setting
  instead of turning it off.
- `/okd alarm off` gives back the game's "sound in background" setting.
- The session log writes "player" instead of other players' names.

Testing (see docs/TEST_STRATEGY.md): a test strategy with a risk register,
quality gates and a requirement-to-test table; property-based fuzzing
(4,500 random sessions before a release); line coverage with a 65 % gate
(74 % now); 13 planted faults, each of which must be caught with the right
message, after a passing baseline; a static scanner with a real Lua
tokenizer that also sees `_G` lookups, strings that name an API and XML
scripts; the quest-data generator runs pfQuest's files in a sandbox and only
at the pinned revision.

## 0.26.0

- When you learn a new rank of a spell, the spell on your action bars moves
  up to it (out of combat, after training). A lower rank you put back on
  purpose stays. `/okd ranks` checks the bars now, `/okd ranks off` turns it
  off.

## 0.25.0

- Quest hints now come from pfQuest's own database only (MIT), built by
  `tools/extract_pfquest.py`. Positions are corrected for mobs that span two
  zones (for example Redridge and Swamp of Sorrows mobs).
- Forever's new zones and quests are not in pfQuest, so they get no hints.

## 0.24.3

First packaged version.

- Druid: one key for buffs, cures, pulls and fights as caster, bear or cat.
  Cat pulls with Prowl and Shred/Ravage from behind; Faerie Fire opens the
  cat's builder-finisher sequence. Shift+G switches cat ↔ bear and breaks
  roots. G is the emergency key; Ctrl+G hides (Shadowmeld) before going away.
- Every other class: a general engine with class lists (mage tuned most).
- Health and mana shown from the game's own values (secret to addons in
  WoW: Forever); low-health, "DO NOT PULL" and "RUN AWAY" warnings; an alarm
  when attacked while away.
- Quest hints (hand in, take, do) with coordinates and a map pin
  (`/okd go`), `/okd skip`, automatic skip of a quest the giver will not
  offer.
- XP per hour, time to the next level, rested XP; zone advice; what to buy;
  raw meat to cook; Find Herbs on the minimap.

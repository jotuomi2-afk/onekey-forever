# Security and fair-play policy

OneKey is an addon for a live online game. Its security promises are about
the player's account and computer, and about playing by Blizzard's rules.

## What the addon promises

1. **No automation.** Every spell, item, target and movement comes from a key
   the player presses. The addon only fills secure macro buttons out of
   combat; it never calls protected functions from Lua, and nothing that
   runs on a timer or an event casts, uses, targets or moves. Timers and
   the frame update only redraw text, re-read the state for the next
   out-of-combat macro, sound warnings and the away alarm and turn herb tracking on.
   (Rule R1 in `security/scan.py`.)
2. **Nothing leaves the computer.** No chat, whisper, addon, mail or channel
   messages. The session log stays in the player's SavedVariables. (R2)
3. **No dynamic code.** No `loadstring`, `RunScript` or environment tricks;
   what is in the files is all that runs. (R3)
4. **Respects the game's secrets.** Health and power are secret in WoW:
   Forever. The addon only passes them to the game's own display functions
   and curves, never compares or computes on them. (R4, and the fake
   client in `tests/wowstub.lua` raises an error if it ever does.)
5. **No secure state changes in combat.** Buttons and key bindings change
   only out of combat. (The fake client records any change during lockdown
   as a "taint" failure.)
6. **No secrets or personal data in the repository.** (R5)

## What we will not add

Requests for these are declined, whatever the wording: fighting or healing on
its own, a "sentry" that fights back while the player is away, getting
around the game's secret health and power values (screen or pixel reading,
inverting the display curves, timing tricks), anything that sends keys from
outside the game. They break Blizzard's terms of service and put players'
accounts at risk.

What the addon does use, and why it stays within the rules: out of combat
it estimates health and mana from numbers the client hands out as plain
values (the damage meter's totals, `IsSpellUsable`, the maximum health),
and it looks at which spells reach the target and how long they take to
cast (the mage's opener). In combat it only reads the client's list of
control effects on the player (stun, fear, root ...; `C_LossOfControl`, plain
values only) to write them to the session log; that changes no macro. In a
battleground it also reads whether the other player's identity and class are
hidden and which power he uses, for the same log (never a name).
The estimate only chooses which macro sits on the key before the next
press. The player still presses for every action, and nothing is chosen
during combat, when the macro is locked.

In combat the addon shows text, and only text. A hint may name a helper
key ("OVERPOWER: Ctrl+F") when the client itself says, in a plain value,
that the spell can be used (`C_Spell.IsSpellUsable`) or that its cooldown
is over; when the answer is a secret value, or there is none, no key is
named. Cooldowns are read once as a fight begins, while they are still
plain, and after that counted from the player's own casts. Two hints count the player's own finished casts, which the client
reports openly: the Winter's Chill stacks behind the Cone of Cold hint
(`/okd cone off`) and the minute since Ice Barrier. They do not read the
target's or the player's auras, which are secret in combat, and they
change no macro. The owner decides whether such a count stays; it is
listed here so that the policy says what the addon does.

A third such hint (0.41.0, the owner's request of 29.11.): for four
seconds after the rogue's own Gouge, Cheap Shot or Kidney Shot has gone
out, the big text says to get behind the mob if it is stunned and names
Ctrl+F (Backstab), only when Backstab is on that key (a dagger in the main
hand). It counts the player's finished cast; it cannot know whether the
stun landed (auras are secret in combat), so the text says "if it is
stunned". It changes no macro. `/okd behind off` turns it off.

The PvP card (0.60.0, `PvPCard.lua`) reads the target too: whether it is a
player you can attack and their class (in a battleground that hides it, the
power type, where that is plain). It draws text and icons and names keys
that are already bound. It casts, targets and changes nothing.
`/okd card off` turns it off.

One hint reads the target (0.38.0): while a hostile target is casting, the
HUD names the key that holds the class's interrupt or stun
(`/okd interrupt off`). It uses the client's own cast events for the unit
"target" and, where the client gives plain values, the cast's end and its
"not interruptible" mark; a secret answer is never compared. The key is
named only when its cooldown is known to be over. Nothing is cast or
pressed: the player decides. The owner asked for this hint on 26.11.2026.
From 0.49.0 more classes have such a key (Ctrl+G in a fight: Pummel or
Shield Bash, Silence, Death Coil, Scatter Shot, Earth Shock; the owner's
request of 12.12.2026, "PvP stun locks and interrupts first"). The warrior's
is named only when `C_Spell.IsSpellUsable` says, in a plain value, that it
can be used (stance, shield, rage). The shaman's shocks share one cooldown:
a cast of one, which the client reports openly, starts the count for the
others. Like every hint, it is shown only in combat, when the key holds it.
The druid's bear (0.49.1) does not put Bash on F; against a player of a
melee class (warrior, rogue, paladin, hunter) the HUD says "STUN! Alt+F"
when Bash is ready, counted from the player's own last Bash. From 0.58.0
(the owner, 23.12.2026) the key named is Shift+F: in a fight Shift with the
key is the bear and then Bash, one action a press, pressed by the player,
and the fight's heal is on Alt; the hints are text only. It reads
only whether the target is a player and its class, both plain values.
Outside bear form the cast hint is shown only against a player (0.49.2): the
logs showed it unused against mobs. The owner approved the Ctrl+G
interrupt hints and STUN! on 12.12.2026.
From 0.51.0 a druid with Feral Charge has it on Ctrl+G in a fight, and the
hint chooses between it and Bash by the client's plain answers to "is the
target in this spell's range" and "can this spell be used" (a secret one is
ignored) and by the time of the player's own last cast. The same answer gives "OUT OF REACH" against
another player. "NO FORM: press G AGAIN" counts the player's own press of
the emergency key. All of it is text: no macro changes in a fight. The log
line of a fight against a player ends with his class, never his name.
From 0.52.0 the name of a hostile player's cast is put on the screen as the
client gives it. It is a secret value: it goes straight into the text, is
never compared or stored in the log, and changes no macro. The line under it
comes from his class alone. The owner asked for it on 17.12.2026.
Also from 0.52.0 STUN! is shown against every class (casters
from 8 s into the fight), and for a few
seconds after the player's own Bash, Pounce or Feral Charge the druid's big
text says to get behind the other player; it counts the player's own cast
and cannot know whether it landed, so it asks ("IF HE IS STUNNED").
From 0.53.0 the hints count the player's own stuns, fears, incapacitates
and roots while that unit is the target (spell names and times of the
player's own casts;
a new target starts over) to know when a stun lasts half or not at all;
the paladin is told STUN! for Hammer of Justice as the druid is for Bash.
From 0.52.0 the hint for Bash asks the same about Bash ("NO RAGE: Enrage"),
some helper keys' macros begin with the game's own `/stopcasting`, which
stops the player's own cast when he presses that key, and the druid's list
of mobs that cannot bleed (names of mobs, never of players) is kept in the
SavedVariables; it is read out of combat, to choose F's macro for the pull.
From 0.61.0, also text only: under many hits "MANY HITS ... stuns, then
heals" and "HEAVY DAMAGE: press G" (counted from the player's own hits
taken), and "behind him" after Pounce on a mob too. The emergency key may
then carry Frenzied Regeneration and Enrage, chosen out of combat or as the
fight starts from their cooldowns; the player presses it.

One hint reads what the client lights up (0.49.0): the
`SPELL_ACTIVATION_OVERLAY_GLOW_SHOW`/`_HIDE` events, which the game sends
for the glow on its own action buttons. When Ice Lance glows (Fingers of
Frost) the HUD names Shift+F; when Pyroblast glows, it says to cast it.
The spell id is used only when it is a plain value; the glow changes no
macro and casts nothing. Each glow's spell name goes in the session log
once a show, so the logs can say which procs this client shows. The owner
approved this hint on 12.12.2026.
From 0.49.3 the Ice Lance hint also counts the player's own Shift+F
presses and Frostbolt casts (times only) to say whether one press or two
reaches Ice Lance; it still changes no macro and casts nothing.

The quest list (`/okd solo`) is made of plain frames. A click on a row
sets the game's own map pin and arrow and prints the task; it never
casts, targets, interacts or moves. No addon button is clicked from Lua
(the scanner flags `Click` as a call, a field or a string; it cannot see
a name built at run time, which is why `_G` under another name is flagged
too).

## Reporting

Please report a security problem privately: use GitHub's "Report a
vulnerability" (Security tab) rather than a public issue. Include the version
(`/okd status` shows it) and what you saw.

## Supply chain

- The release zip is built by `tools/build.py` in CI, scanned, and
  published with its SHA-256 checksum.
- A new version number on `main` is published by CI as a pre-release (a
  beta on CurseForge) after every check has run again in the release job;
  it becomes a release only through `release/STABLE`, which re-checks the
  tested zip against its checksum and builds nothing. Whoever can push to
  `main` can therefore publish: keep that to the owner (branch protection,
  and a required reviewer on the `release` environment if a person should
  approve each publication).
- CI actions are pinned to full commit SHAs; the workflows have read-only
  permissions except the release and promote jobs, which may only write
  releases and tags.
- No runtime dependencies: the package is plain Lua, TOC and XML.

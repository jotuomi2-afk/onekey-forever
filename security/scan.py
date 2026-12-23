#!/usr/bin/env python3
"""Static security and policy scan for the OneKey addon.

    python3 security/scan.py [addon_dir]      # exit 1 on any finding

What it enforces (see docs/ARCHITECTURE.md, "Security"):

  R1 no automation   - no API that acts without a key press: casting, using,
                       targeting or moving from Lua (CastSpellByName, UseAction,
                       TargetUnit, MoveForwardStart, ...). Everything goes
                       through secure buttons the player clicks. The same
                       behind another door: the slash command tables, the
                       chat edit box, permanent key bindings, attribute and
                       state drivers, /run and /click in macro text, a
                       field called by a name that is put together, and a
                       secure attribute set from a timer.
  R2 no network      - nothing leaves the computer: no chat/whisper/addon
                       messages, no mail, no guild/channel calls.
  R3 no dynamic code - no loadstring/RunScript/getfenv/setfenv, no
                       executing strings.
  R4 no secret maths - health and power values are never compared or
                       computed on (WoW: Forever keeps them secret), under
                       their own name or a local's, unless secret() was
                       asked about that local first.
  R5 secrets/PII     - no tokens, keys or e-mail addresses in the code.
  R6 data licence    - QuestData.lua keeps the pfQuest MIT notice, QuestDataNew.lua
                       the All The Things MIT notice; no other source in either.
  R7 package content - only .lua/.toc/.xml/.md/LICENSE files in the addon.
  R8 no secret tests - a value is never tested ("x and ...", "if x") before
                       secret(x) was asked: the client stops the code on a
                       boolean test of a secret value too (UnitIsAFK in a
                       battleground, 23.12.2026). The test client cannot
                       show this: its secret values pass a test.
"""
import os, re, sys

FORBIDDEN_CALLS = {
    "R1": ["CastSpellByName", "CastSpellByID", "CastSpell", "CastShapeshiftForm", "UseAction", "UseItemByName",
           "UseInventoryItem", "UseContainerItem", "C_Container.UseContainerItem", "TargetUnit", "TargetNearestEnemy",
           "TargetNearest", "AssistUnit", "AttackTarget", "StartAttack", "MoveForwardStart", "MoveBackwardStart",
           "TurnLeftStart", "TurnRightStart", "StrafeLeftStart", "StrafeRightStart", "JumpOrAscendStart",
           "ToggleAutoRun", "InteractUnit", "SpellStopCasting", "CancelShapeshiftForm", "RunMacro", "RunMacroText",
           "PetAttack", "CameraOrSelectOrMoveStart", "AcceptTrade", "AcceptGroup", "ConfirmLootSlot", "LootSlot",
           "BuyMerchantItem", "PickupContainerItem", "PlaceAction", "PickupSpell", "C_Spell.PickupSpell",
           "CreateMacro", "EditMacro", "SetOverrideBindingSpell", "SetOverrideBindingMacro",
           "SetOverrideBindingItem", "SetBindingSpell", "SetBindingMacro", "SetBindingItem", "C_Timer.NewTicker",
           "C_Timer.NewTimer", "SecureCmdOptionParse", "Click", "securecall", "securecallfunction", "RunBinding",
           "FollowUnit", "TargetLastEnemy", "TargetLastTarget", "ClearTarget", "PetFollow", "PetPassiveMode",
           "DoEmote", "RepopMe", "AcceptResurrect", "AcceptQuest", "CompleteQuest", "GetQuestReward",
           "SelectGossipOption", "ChatEdit_ParseText", "MoveAndSteerStart", "ToggleRun", "SitStandOrDescendStart",
           # the player's permanent bindings, and secure state that changes by itself
           "SetBinding", "SetBindingClick", "SetOverrideBinding", "SaveBindings", "LoadBindings",
           "RegisterAttributeDriver", "RegisterStateDriver", "SecureHandlerWrapScript", "SecureHandlerExecute",
           "SecureHandlerSetFrameRef", "WrapScript", "ChatFrame_OpenChat", "ChatEdit_ActivateChat",
           "ChatEdit_InsertLink", "ChatEdit_GetActiveWindow", "ChatEdit_ChooseBoxForSend", "ChatEdit_OnEnterPressed"],
    "R2": ["SendChatMessage", "SendAddonMessage", "C_ChatInfo.SendAddonMessage", "C_ChatInfo.SendAddonMessageLogged",
           "SendMail", "BNSendWhisper", "BNSendGameData", "GuildInvite", "InviteUnit", "JoinChannelByName",
           "C_ChatInfo.SendChatMessage", "ChatEdit_SendText", "C_Club.SendMessage", "C_BattleNet.SendWhisper"],
    "R3": ["loadstring", "RunScript", "getfenv", "setfenv", "load", "dofile", "loadfile", "require", "getglobal",
           "setglobal", "rawget", "rawset", "string.char", "string.reverse", "strchar", "strrev"],
}
# Uses that were reviewed and are allowed, each with its reason. A name that
# is allowed here is still a finding anywhere else.
ALLOWED_USES = {
    ("Ranks.lua", "PlaceAction"): "replaces a lower rank on the player's own bars, out of combat, once",
    ("Ranks.lua", "PickupSpell"): "the spell to place, see PlaceAction",
    ("Ranks.lua", "C_Spell.PickupSpell"): "the spell to place, see PlaceAction",
    ("Core.lua", "CreateMacro"): "/okd macros, and the OKD Prowl macro once: macros the player presses himself",
    ("Core.lua", "EditMacro"): "puts the addon's own OKD Prowl macro right (its cat form number); no other macro",
}
# Findings that were reviewed and are allowed, each a fixed number of times
# in one file: one more of the same in that file is a finding again.
ALLOWED_FINDINGS = {
    ("Core.lua", "R3", "_G used as a value"): (1, "/okd probe walks a dotted API path to show what the client lets an addon read; it only prints"),
    ("Core.lua", "R4", "string names UnitPower"): (1, "/okd probe prints whether the value is secret; it is never compared"),
    ("Core.lua", "R4", "string names UnitHealth"): (1, "/okd probe, as above"),
    ("Core.lua", "R4", "string names UnitHealthPercent"): (1, "/okd probe prints whether the percentage is secret (0.39.0); never compared"),
    ("Core.lua", "R4", "string names UnitPowerPercent"): (1, "/okd probe, as above"),
}
# the game's own tables of slash commands: calling an entry is casting from Lua
SLASH_TABLES = ("SlashCmdList", "SecureCmdList", "hash_SlashCmdList", "hash_SecureCmdList", "hash_EmoteTokenList",
                "hash_ChatTypeInfoList")
# the chat edit box, where a typed "/cast ..." would run
EDIT_BOX = re.compile(r"^(?:ChatFrame\d*EditBox|editBox|ACTIVE_CHAT_EDIT_BOX|LAST_ACTIVE_CHAT_EDIT_BOX)$")
# macro text that runs Lua or presses another button
MACRO_CODE = re.compile(r"(?:^|\n|\\n|;)\s*/(run|script|click|console|dump)\b", re.I)
SLASH_TEXT = re.compile(r"^\s*/[A-Za-z]")
TIMER_CALLS = ("After", "NewTimer", "NewTicker")
COMPARE_OPS = ("<", ">", "<=", ">=", "==", "~=", "+", "-", "*", "/", "%", "^", "..")
COMPUTE_CALLS = ("math", "string", "bit", "tonumber", "tostring", "format", "floor", "ceil", "abs", "min", "max")
BLOCK_OPEN, BLOCK_CLOSE = ("function", "if", "do", "repeat"), ("end", "until")
STATEMENT_WORDS = ("then", "do", "end", "else", "elseif", "return", "function", "if", "while", "repeat", "until",
                   "for", "in")
SECRET_APIS = ["UnitHealth", "UnitPower", "UnitHealthPercent", "UnitPowerPercent", "UnitHealthMissing"]
TOKEN_PATTERNS = [r"ghp_[A-Za-z0-9]{20,}", r"github_pat_[A-Za-z0-9_]{20,}", r"sk-[A-Za-z0-9]{20,}",
                  r"AKIA[0-9A-Z]{16}", r"xox[baprs]-[A-Za-z0-9-]{10,}", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}"]
ALLOWED_EXT = (".lua", ".toc", ".xml", ".md")
ALLOWED_NAMES = ("LICENSE",)
ALL_FORBIDDEN = {fn: rule for rule, names in FORBIDDEN_CALLS.items() for fn in names}
# the last part of every forbidden name: as a field of any table
# (m.RunMacroText, C_Item.UseItemByName, button:Click) it is the same call
# behind another name. Lua's own library words are left to their bare form.
FORBIDDEN_FIELDS = {fn.split(".")[-1]: rule for fn, rule in ALL_FORBIDDEN.items()
                    if fn.split(".")[-1] not in ("load", "require", "rawget", "rawset")}
# _G may only be written with a literal key prefix, for the binding labels
_G_WRITE_OK = ("BINDING_HEADER_", "BINDING_NAME_")


# The player's own state: plain in the open world, but any of them can be a
# secret value where the client hides more (a battleground).
STATE_APIS = ["UnitIsAFK", "UnitIsDND", "UnitIsDeadOrGhost", "UnitIsDead", "UnitOnTaxi", "IsMounted", "IsFlying",
              "IsSwimming", "IsStealthed", "IsResting", "UnitAffectingCombat", "IsInGroup", "IsInRaid", "GetUnitSpeed",
              "UnitExists", "UnitIsPlayer", "UnitCanAttack", "UnitIsConnected", "GetShapeshiftForm", "UnitLevel", "UnitName",
              "UnitGUID", "GetRealZoneText", "GetXPExhaustion", "GetMoney", "UnitIsUnit", "UnitThreatSituation",
              "UnitClassification", "UnitIsTrivial", "UnitIsTapDenied", "UnitHealthMax", "UnitPowerMax",
              "GetInventoryItemDurability", "UnitXP", "UnitXPMax"]


def tokenize(src):
    """A Lua 5.1 lexer: yields (kind, text, line). Comments are dropped;
    strings come out as one token with their decoded-enough content."""
    i, n, line, out = 0, len(src), 1, []
    while i < n:
        c = src[i]
        if c == "\n":
            line += 1; i += 1; continue
        if c in " \t\r":
            i += 1; continue
        if src.startswith("--", i):
            m = re.match(r"--\[(=*)\[", src[i:])
            if m:
                close = "]" + m.group(1) + "]"
                j = src.find(close, i)
                j = n if j < 0 else j + len(close)
            else:
                j = src.find("\n", i)
                j = n if j < 0 else j
            line += src.count("\n", i, j); i = j; continue
        m = re.match(r"\[(=*)\[", src[i:])
        if m:
            close = "]" + m.group(1) + "]"
            j = src.find(close, i)
            j = n if j < 0 else j + len(close)
            out.append(("str", src[i + len(m.group(0)):j - len(close)], line))
            line += src.count("\n", i, j); i = j; continue
        if c in "\"'":
            j, buf = i + 1, []
            while j < n and src[j] != c:
                if src[j] == "\\" and j + 1 < n:
                    buf.append(src[j:j + 2]); j += 2; continue
                if src[j] == "\n":
                    break
                buf.append(src[j]); j += 1
            out.append(("str", "".join(buf), line)); i = j + 1; continue
        m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", src[i:])
        if m:
            out.append(("name", m.group(0), line)); i += len(m.group(0)); continue
        m = re.match(r"0[xX][0-9a-fA-F]+|\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+", src[i:])
        if m:
            out.append(("num", m.group(0), line)); i += len(m.group(0)); continue
        m = re.match(r"\.\.\.|\.\.|==|~=|<=|>=|.", src[i:], re.S)
        out.append(("op", m.group(0), line)); i += len(m.group(0))
    return out


def blank_code(tokens):
    """Code lines with every string replaced by "" (for the R4 line regexes)."""
    lines = {}
    for kind, text, line in tokens:
        lines.setdefault(line, []).append('""' if kind == "str" else text)
    return {ln: " ".join(parts) for ln, parts in lines.items()}


def scan_lua(name, src, findings):
    toks = tokenize(src)

    def hit(line, rule, msg):
        findings.append((name, line, rule, msg))

    def check_name(full, line):
        rule = ALL_FORBIDDEN.get(full)
        if rule and (name, full) not in ALLOWED_USES:
            hit(line, rule, "uses " + full)

    for k, (kind, text, line) in enumerate(toks):
        prev = toks[k - 1] if k else ("op", "", 0)
        if kind == "name":
            if prev[1] in (".", ":"):
                # a field: only _G.X and C_Something.X count
                base = toks[k - 2] if k >= 2 else ("op", "", 0)
                if base[0] == "name" and base[1] == "_G":
                    check_name(text, line)
                    nxt = toks[k + 1] if k + 1 < len(toks) else ("op", "", 0)
                    if text in SECRET_APIS and nxt[1] != "(":
                        hit(line, "R4", "takes " + text + " as a value")
                elif base[0] == "name" and (k < 3 or toks[k - 3][1] not in (".", ":")):
                    check_name(base[1] + "." + text, line)
                rule = FORBIDDEN_FIELDS.get(text)
                if rule and not any(f == name and a.split(".")[-1] == text for f, a in ALLOWED_USES):
                    full = (base[1] + "." if base[0] == "name" else "") + text
                    if not any(n == name and msg == "uses " + full for n, _, _, msg in findings[-2:]):
                        hit(line, rule, "uses " + text + " as a field of " + (base[1] if base[0] == "name" else "a value"))
                continue
            check_name(text, line)
            # /okd probe's helper calls a global by its dotted path: the
            # path must be written out, never put together
            nxt0 = toks[k + 1] if k + 1 < len(toks) else ("op", "", 0)
            arg0 = toks[k + 2] if k + 2 < len(toks) else ("op", "", 0)
            after0 = toks[k + 3] if k + 3 < len(toks) else ("op", "", 0)
            if text == "call" and nxt0[1] == "(" and prev[1] != "function" and \
                    not (arg0[0] == "str" and after0[1] in (",", ")")):
                hit(line, "R3", "call with a path that is not a literal")
            if text in SECRET_APIS:
                # health and power may be called, or handed to pcall; taken
                # as a value under another name they escape the R4 check
                nxt = toks[k + 1] if k + 1 < len(toks) else ("op", "", 0)
                in_pcall = k >= 2 and prev[1] == "(" and toks[k - 2][1] == "pcall"
                # "if UnitHealthPercent then", "UnitHealthPercent and ...": is it there at all
                if nxt[1] not in ("(", "and", "then") and not in_pcall:
                    hit(line, "R4", "takes " + text + " as a value")
            if text == "_G":
                nxt = toks[k + 1] if k + 1 < len(toks) else ("op", "", 0)
                # _G only as _G.NAME or _G["literal"]: under another name,
                # as an argument or as a metatable it hides every lookup
                if nxt[1] not in (".", "["):
                    hit(line, "R3", "_G used as a value")
                if nxt[1] == "[":
                    key = toks[k + 2] if k + 2 < len(toks) else ("op", "", 0)
                    after = toks[k + 3] if k + 3 < len(toks) else ("op", "", 0)
                    literal = key[0] == "str" and after[1] == "]"
                    if literal:
                        check_name(key[1], line)
                    elif not (key[0] == "str" and key[1].startswith(_G_WRITE_OK)):
                        hit(line, "R3", "_G indexed with a computed key")
        elif kind == "str":
            # an API name as a whole string is a lookup waiting to happen;
            # "\97" is "a", so decimal escapes are read first
            plain = re.sub(r"\\(\d{1,3})", lambda m: chr(int(m.group(1)) % 256), text)
            if plain in ALL_FORBIDDEN and (name, plain) not in ALLOWED_USES:
                hit(line, ALL_FORBIDDEN[plain], "string names " + plain)
            elif plain in SECRET_APIS:
                hit(line, "R4", "string names " + plain)
    scan_doors(name, toks, hit)
    scan_secret_flow(toks, hit)
    for i, line in blank_code(toks).items():
        m = re.search(r"(?<![\w.])([\w.]+)\s+and\s+not\s+secret\s*\(\s*\1\s*\)", line)
        if not m:
            m = re.search(r"\bnot\s+([\w.]+)\s+or\s+secret\s*\(\s*\1\s*\)", line)
        if m:
            hit(i, "R8", "tests %s before asking whether it is secret" % m.group(1))
        # "F and F(...)" only asks whether the client has F
        bare = re.sub(r"(?<![\w.])([\w.]+)\s+and\s+(?=\1\s*\()", "", line)
        for api in STATE_APIS:
            if re.search(r"\b(?:if|elseif|and|or|not|while|until)\s+%s\s*\(" % api, bare) or \
               re.search(r"(?<![\w.])%s\s*\([^()]*\)\s+(?:and|or|then)\b" % api, bare):
                hit(i, "R8", "tests the answer of %s without asking whether it is secret" % api)
        for api in SECRET_APIS:
            if re.search(r"(?<![\w.])%s\s*\([^)]*\)\s*(?:[<>]=?|==|~=|[-+*/%%^]|\.\.)" % api, line) or \
               re.search(r"(?:[<>]=?|==|~=|[-+*/%%^]|\.\.)\s*%s\s*\(" % api, line):
                hit(i, "R4", "compares or computes on " + api)


def _tok(toks, k):
    return toks[k] if 0 <= k < len(toks) else ("op", "", 0)


def _close(toks, k, opener="(", closer=")"):
    """Index of the bracket that closes the one at k (len(toks) if none)."""
    depth = 0
    for j in range(k, len(toks)):
        if toks[j][0] == "op":
            if toks[j][1] == opener:
                depth += 1
            elif toks[j][1] == closer:
                depth -= 1
                if depth == 0:
                    return j
    return len(toks)


def _is_call(toks, k):
    """Is the "(" at k the start of a call's arguments (and not brackets around a value)?"""
    before = _tok(toks, k - 1)
    if before[0] == "name":
        return before[1] not in STATEMENT_WORDS + ("and", "or", "not")
    return before[0] == "str" or before[1] in (")", "]")


def scan_doors(name, toks, hit):
    """R1/R3 behind another door: slash command tables, the chat edit box,
    names put together, macro text that runs code, attributes set on a timer."""
    blocks, calls = [], []   # open blocks (True = a timer callback), open calls (callee, first argument)
    for k, (kind, text, line) in enumerate(toks):
        prev, nxt = _tok(toks, k - 1), _tok(toks, k + 1)
        if kind == "name":
            if text in SLASH_TABLES:
                # only SlashCmdList.NAME = ..., the addon's own command
                own = text == "SlashCmdList" and prev[1] not in (".", ":") and nxt[1] == "." and \
                    _tok(toks, k + 2)[0] == "name" and _tok(toks, k + 3)[1] == "="
                if not own:
                    hit(line, "R1", "uses the slash command table " + text)
            if EDIT_BOX.match(text):
                hit(line, "R1", "uses the chat edit box " + text)
            if text in ("SetText", "Insert") and nxt[1] == "(" and _tok(toks, k + 2)[0] == "str" and \
                    re.match(r"\s*/(?:cast|castsequence|use|run|script|click|target|assist|focus|equip|"
                             r"startattack|stopattack|petattack|cancelaura|cancelform|console)\b", _tok(toks, k + 2)[1], re.I):
                hit(line, "R1", "writes a slash command into a text box")
            if text == "SetAttribute" and any(blocks):
                hit(line, "R1", "SetAttribute in a timer or OnUpdate callback")
            if text in BLOCK_OPEN:
                timer = False
                if text == "function" and calls:
                    callee, first = calls[-1]
                    timer = callee in TIMER_CALLS or (callee in ("SetScript", "HookScript") and first == "OnUpdate")
                blocks.append(timer or (text == "function" and any(blocks)))
            elif text in BLOCK_CLOSE and blocks:
                blocks.pop()
        elif kind == "str":
            if MACRO_CODE.search(text):
                hit(line, "R1", "macro text runs code or clicks a button: /" + MACRO_CODE.search(text).group(1).lower())
            if text == "SetAttribute" and any(blocks):
                hit(line, "R1", "SetAttribute in a timer or OnUpdate callback")
            # "Cl" .. "ick", and a name written backwards
            if prev[1] != "..":
                parts, j = [text], k
                while _tok(toks, j + 1)[1] == ".." and _tok(toks, j + 2)[0] == "str":
                    parts.append(toks[j + 2][1]); j += 2
                whole = "".join(parts)
                if len(parts) > 1 and (whole in ALL_FORBIDDEN or whole in FORBIDDEN_FIELDS or whole in SECRET_APIS
                                       or whole in SLASH_TABLES):
                    hit(line, "R3", "strings put together name " + whole)
            back = text[::-1]
            if len(text) > 3 and back != text and (back in ALL_FORBIDDEN or back in FORBIDDEN_FIELDS or back in SECRET_APIS):
                hit(line, "R3", "string names " + back + " backwards")
        elif text == "(":
            callee = prev[1] if prev[0] == "name" else ""
            first = nxt[1] if nxt[0] == "str" else ""
            calls.append((callee, first))
        elif text == ")" and calls:
            calls.pop()
        elif text == "[":
            # x[...]: a C_ table only with a literal key; any table's field
            # called by a key that is put together is a hidden call
            end = _close(toks, k, "[", "]")
            inner = toks[k + 1:end]
            literal = len(inner) == 1 and inner[0][0] in ("str", "num")
            indexed = prev[0] == "name" and prev[1] not in STATEMENT_WORDS + ("and", "or", "not", "local") \
                or prev[1] in (")", "]")
            if not indexed:
                continue
            base, before = prev, _tok(toks, k - 2)
            if prev[1] == ")":
                # (C_Spell)[key], ((C_Spell))[key], (x or C_Spell)[key]: the
                # brackets only hide the table, so look for a C_ table inside
                depth, j = 0, k - 1
                while j >= 0:
                    if toks[j][0] == "op" and toks[j][1] == ")":
                        depth += 1
                    elif toks[j][0] == "op" and toks[j][1] == "(":
                        depth -= 1
                        if depth == 0:
                            break
                    j -= 1
                for t in range(j + 1, k - 1):
                    # C_X or _G.C_X; not C_X.Func(...) or C_X:m(), whose result is indexed
                    via_g = _tok(toks, t - 1)[1] == "." and _tok(toks, t - 2)[1] == "_G"
                    if toks[t][0] == "name" and toks[t][1].startswith("C_") and \
                            (_tok(toks, t - 1)[1] not in (".", ":") or via_g) and _tok(toks, t + 1)[1] not in (".", ":"):
                        base, before = toks[t], ("op", "", 0)
                        break
            if base[0] == "name" and base[1].startswith("C_") and before[1] not in (".", ":"):
                if literal and inner[0][0] == "str":
                    full = base[1] + "." + inner[0][1]
                    if full in ALL_FORBIDDEN and (name, full) not in ALLOWED_USES:
                        hit(line, ALL_FORBIDDEN[full], "uses " + full)
                elif not literal:
                    hit(line, "R3", base[1] + " indexed with a computed key")
            computed = any(t[1] == ".." or (t[0] == "op" and t[1] in ("(", ":")) for t in inner)
            if computed and _tok(toks, end + 1)[1] == "(":
                hit(line, "R3", "calls a field by a computed name")


def scan_secret_flow(toks, hit):
    """R4 past the first line: a health or power value compared in
    brackets, handed to a function that computes, or kept in a local and
    compared later without asking secret() about it first."""
    n = len(toks)
    # where each function body ends, to keep a local inside its function
    ends, stack = {}, []
    for k, (kind, text, _) in enumerate(toks):
        if kind != "name":
            continue
        if text in BLOCK_OPEN:
            stack.append((k, text))
        elif text in BLOCK_CLOSE and stack:
            start, word = stack.pop()
            if word == "function":
                ends[start] = k

    def scope_end(k):
        best = n
        for start, end in ends.items():
            if start < k < end and end < best:
                best = end
        return best

    tainted = []   # (local name, from token, to token, api)
    for k, (kind, text, line) in enumerate(toks):
        if kind != "name" or text not in SECRET_APIS or _tok(toks, k - 1)[1] in (".", ":"):
            continue
        called = _tok(toks, k + 1)[1] == "("
        in_pcall = _tok(toks, k - 1)[1] == "(" and _tok(toks, k - 2)[1] == "pcall"
        if not (called or in_pcall):
            continue
        # the whole value: the call, or the pcall around the name
        lo = k - 2 if in_pcall else k
        hi = _close(toks, k - 1 if in_pcall else k + 1)
        if called and not in_pcall:
            # (UnitHealth(...)) < 50: brackets around it change nothing
            a, b = lo, hi
            while _tok(toks, a - 1)[1] == "(" and _tok(toks, b + 1)[1] == ")" and \
                    not _is_call(toks, a - 1):
                a, b = a - 1, b + 1
            before, after = _tok(toks, a - 1), _tok(toks, b + 1)
            if after[1] in COMPARE_OPS or (before[0] == "op" and before[1] in COMPARE_OPS):
                hit(line, "R4", "compares or computes on " + text)
            # math.max(UnitHealth(...), 1): the innermost call it is an argument of
            depth = 0
            for j in range(lo - 1, max(lo - 60, -1), -1):
                t = toks[j]
                if t[0] == "name" and t[1] in STATEMENT_WORDS:
                    break
                if t[1] == ")":
                    depth += 1
                elif t[1] == "(":
                    if depth:
                        depth -= 1
                        continue
                    callee, base = _tok(toks, j - 1), _tok(toks, j - 3)
                    if callee[0] == "name" and (callee[1] in COMPUTE_CALLS or
                                                (_tok(toks, j - 2)[1] in (".", ":") and base[1] in COMPUTE_CALLS)):
                        hit(line, "R4", "computes on " + text + " with " + callee[1])
                    break
        # local h = UnitHealth(...), ok, h = pcall(UnitHealth, ...): h carries it
        j = lo - 1
        while _tok(toks, j)[1] == "(" or (_tok(toks, j)[1] == "and" and _tok(toks, j - 1)[1] in SECRET_APIS and j > 1):
            j -= 2 if _tok(toks, j)[1] == "and" else 1
        if _tok(toks, j)[1] != "=":
            continue
        names, j = [], j - 1
        while _tok(toks, j)[0] == "name" and _tok(toks, j)[1] not in STATEMENT_WORDS and \
                _tok(toks, j - 1)[1] not in (".", ":"):
            names.insert(0, toks[j][1])
            if _tok(toks, j - 1)[1] != ",":
                break
            j -= 2
        if in_pcall:
            names = names[1:]
        for nm in names:
            if nm != "_":
                tainted.append((nm, hi, scope_end(k), text))
    for nm, start, end, api in tainted:
        asked = False
        for k in range(start + 1, end):
            kind, text, line = toks[k]
            if kind != "name" or text != nm or _tok(toks, k - 1)[1] in (".", ":"):
                continue
            if _tok(toks, k - 1)[1] == "(" and _tok(toks, k - 2)[1] in ("secret", "issecretvalue"):
                asked = True
                continue
            if _tok(toks, k + 1)[1] == "=" and _tok(toks, k - 1)[1] not in COMPARE_OPS:
                break   # the name gets another value
            if asked:
                continue
            a, b = k, k
            while _tok(toks, a - 1)[1] == "(" and _tok(toks, b + 1)[1] == ")" and \
                    not _is_call(toks, a - 1):
                a, b = a - 1, b + 1
            before, after = _tok(toks, a - 1), _tok(toks, b + 1)
            if after[1] in COMPARE_OPS or (before[0] == "op" and before[1] in COMPARE_OPS):
                hit(line, "R4", "compares or computes on %s, a value from %s" % (nm, api))


def xml_scripts(src):
    """Inline Lua in an XML file: <Script> bodies and On* handler bodies or attributes."""
    for m in re.finditer(r"<(Script|Binding|On\w+)([^>]*)>(.*?)</\1>", src, re.S):
        yield src.count("\n", 0, m.start()) + 1, m.group(3)
    for m in re.finditer(r"\b(On\w+)\s*=\s*\"([^\"]*)\"", src):
        yield src.count("\n", 0, m.start()) + 1, m.group(2)


DATA_FRAME = {"QuestData.lua": ("local _, ns = ...", "ns.QDB = { q = {", "}, n = {", "}, o = {", "}, i = {", "} }"),
              "QuestDataNew.lua": ("local _, ns = ...", "ns.QDBX = {", "}")}


def scan(addon_dir):
    findings = []
    for name in sorted(os.listdir(addon_dir)):
        path = os.path.join(addon_dir, name)
        if os.path.isdir(path):
            findings.append((name, 0, "R7", "directory in the package"))
            continue
        if not (name.endswith(ALLOWED_EXT) or name in ALLOWED_NAMES):
            findings.append((name, 0, "R7", "file type not allowed in the package"))
            continue
        raw = open(path, encoding="utf-8", errors="replace").read()
        for pat in TOKEN_PATTERNS:
            for m in re.finditer(pat, raw):
                line = raw.count("\n", 0, m.start()) + 1
                findings.append((name, line, "R5", "looks like a secret or an address: " + m.group(0)[:12] + "..."))
        if name.endswith(".lua") and name not in ("QuestData.lua", "QuestDataNew.lua"):
            scan_lua(name, raw, findings)
        elif name.endswith(".xml"):
            for line, body in xml_scripts(raw):
                sub = []
                scan_lua(name, body, sub)
                findings += [(n, line + l - 1, r, "inline script: " + msg) for n, l, r, msg in sub]
                if re.search(r"\bfile\s*=", body):
                    findings.append((name, line, "R3", "script loaded from a file"))
            for m in re.finditer(r"<Script[^>]*\bfile\s*=", raw):
                findings.append((name, raw.count("\n", 0, m.start()) + 1, "R3", "XML loads a script file"))
            # a handler given by name runs code the scan cannot see from here
            for m in re.finditer(r"<On\w+[^>]*\b(function|method|inherit)\s*=", raw):
                findings.append((name, raw.count("\n", 0, m.start()) + 1, "R3", "XML handler given by " + m.group(1)))
    # the two data files: each from one named MIT source, by its generator
    for fname, marks, what in (("QuestData.lua", ("pfQuest", "MIT", "extract_pfquest.py"), "pfQuest"),
                               ("QuestDataNew.lua", ("All The Things", "MIT", "extract_att.py"), "All The Things")):
        qd = os.path.join(addon_dir, fname)
        if not os.path.exists(qd):
            continue
        text = open(qd, encoding="utf-8").read()
        head = text[:2000]
        if any(m not in head for m in marks):
            findings.append((fname, 1, "R6", what + " MIT notice or generator line missing"))
        low = text.lower()
        others = ["questie", "polestar", "wago.tools", "wowhead", "classicdb", "aowow"]
        others += ["allthethings", "all the things"] if fname == "QuestData.lua" else ["pfquest"]
        for other in others:
            at = low.find(other, 2000 if other == "pfquest" else 0)
            if at >= 0:
                findings.append((fname, text.count("\n", 0, at) + 1, "R6", "data from another source: " + other))
        # data only, line by line: a comment, one of the few lines that
        # open and close the tables, or one record [id]="text",
        for n, ln in enumerate(text.split("\n"), 1):
            if ln == "" or ln.startswith("--") or ln in DATA_FRAME[fname]:
                continue
            if not re.match(r'^\[\d+\]="(?:[^"\\]|\\.)*",$', ln):
                findings.append((fname, n, "R3", "not a data record: " + ln[:40]))
                break
        toks = tokenize(text)
        for k, (kind, t, line) in enumerate(toks):
            if kind == "name" and t not in ("local", "return", "true", "false", "nil", "QuestData", "ns",
                                             "select", "Q", "N", "O", "I", "_", "ADDON", "addon") \
                    and k + 1 < len(toks) and toks[k + 1][1] == "(":
                if t not in ("select",):
                    findings.append((fname, line, "R3", "data file calls " + t))
                    break
    # reviewed exceptions, by count
    seen, kept = {}, []
    for f in findings:
        key = (f[0], f[2], f[3])
        seen[key] = seen.get(key, 0) + 1
        if key in ALLOWED_FINDINGS and seen[key] <= ALLOWED_FINDINGS[key][0]:
            continue
        kept.append(f)
    return kept


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "OneKeyDruid")
    f = scan(d)
    for x in f:
        print("%s:%d [%s] %s" % x)
    print("%d finding(s)" % len(f))
    sys.exit(1 if f else 0)

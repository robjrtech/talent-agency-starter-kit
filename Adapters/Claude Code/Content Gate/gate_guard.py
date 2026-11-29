#!/usr/bin/python3 -I
"""Tamper guard for the Untrusted Content Gate (PreToolUse on Bash).

Installed root-owned at /Library/Application Support/ClaudeCode/hooks/ and
wired in through managed settings. Denies any shell command that touches
Claude Code settings, the gate's files, or hook-disabling switches, unless
it is a plain read (cat/grep/jq/... with no redirection or chaining).
Edit/Write tools are blocked separately by permissions.deny.

The root-owned install is the hard lock; this guard is the speed bump that
keeps agents from even trying through the shell. Fails closed.
It only sees the command text, so a script file that builds the path at run
time still gets past it. Only an OS-level write restriction (the Claude Code
sandbox) closes that. See README.md.
Must stay Python 3.9 compatible (/usr/bin/python3).
"""
import json
import re
import sys

PROTECTED = re.compile(
    r"settings(\.local)?\.json|managed-settings|ClaudeCode|\.claude/hooks|content.?gate|gate_guard|"
    r"disableAllHooks|allowManagedHooksOnly|CLAUDE_CODE_DISABLE",
    re.IGNORECASE,
)
# The same targets reached by globs, variables or encoded names
# (e.g. `cd ~/.claude && cd cont*gate`, `~/.claude/$d-$e`).
CLAUDE_DIR = re.compile(r"\.claude\b")
OBFUSCATION = re.compile(r"[*?\[$`\\]|\b(printf|base64|xxd|rev|tr|eval|od)\b|\bcont[*?]|[*?]gate\b", re.IGNORECASE)
READ_ONLY = re.compile(r"^\s*(cat|head|tail|less|grep|rg|jq|ls|stat|wc|diff|shasum|file)\s")
CHAINING = re.compile(r"[>;&`]|\$\(|\|\s*(tee|sh|bash|zsh|python|perl|ruby|node|xargs|dd|sponge)\b")


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason}}))


def touches_protected(cmd):
    if PROTECTED.search(cmd):
        return True
    return bool(CLAUDE_DIR.search(cmd) and OBFUSCATION.search(cmd))


def main():
    try:
        cmd = json.load(sys.stdin).get("tool_input", {}).get("command", "")
    except Exception as e:
        deny(f"Tamper guard could not read the command ({e!r}); blocked to be safe.")
        return
    if not touches_protected(cmd):
        return
    if READ_ONLY.match(cmd) and not CHAINING.search(cmd):
        return
    deny("Blocked by the Untrusted Content Gate tamper guard: agents may not modify Claude Code "
         "settings, the gate's hooks, or its trusted-task files. The user must make this change by hand.")


if __name__ == "__main__":
    main()

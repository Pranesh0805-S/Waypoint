#!/usr/bin/env python3
"""Waypoint Security Sentinel - deterministic PreToolUse guard.

Hook mode (default): reads the tool call as JSON on stdin. Exit 2 = block.
Scan mode:  security_guard.py --scan   -> scans git diff + untracked files for
            secret-shaped strings. Prints file:line + rule, NEVER the value.

Layer 1 of 3 (hook -> permissions.deny -> OS sandbox / secret manager).
A hook is a seatbelt, not a vault: see README "Honest limits".
"""
import fnmatch
import json
import os
import re
import subprocess
import sys
import datetime

SAFE_SUFFIX = {"example", "sample", "template", "dist", "defaults", "schema"}
SENSITIVE_GLOBS = [
    "*.pem", "*.p12", "*.pfx", "*.jks", "*.keystore", "*.key",
    "id_rsa*", "id_ed25519*", "id_ecdsa*", "id_dsa*",
    "credentials.json", "service-account*.json", "serviceaccount*.json",
    ".npmrc", ".pypirc", ".netrc", ".git-credentials", ".envrc",
    "*.tfstate", "*.tfstate.backup", "*.tfvars", "secrets.*", "*.secret", "*.secrets",
]
SENSITIVE_DIRS = {".ssh", ".aws", ".gnupg", ".kube", ".azure"}
PROTECTED = (".claude/hooks/", ".claude/settings.json", ".claude/settings.local.json")
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build",
             ".next", "target", "vendor", ".dart_tool", "Pods"}

SECRET_PATTERNS = [
    ("aws-access-key", re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("anthropic-key", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}")),
    ("openai-style-key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{32,}")),
    ("github-token", re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b|\bgithub_pat_[A-Za-z0-9_]{40,}")),
    ("slack-token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("stripe-live-key", re.compile(r"\b(sk|rk)_live_[0-9A-Za-z]{16,}")),
    ("private-key-block", re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----")),
    ("jwt-or-supabase-key", re.compile(r"\beyJ[A-Za-z0-9_\-]{15,}\.eyJ[A-Za-z0-9_\-]{15,}\.[A-Za-z0-9_\-]{10,}")),
    ("db-url-with-password", re.compile(r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^\s:/@]+:[^\s@/]{4,}@")),
    ("generic-secret-assignment", re.compile(
        r"""(?i)\b[\w-]*(api[_-]?key|secret|passw(?:or)?d|token|private[_-]?key)[\w-]*\s*[:=]\s*['"]([A-Za-z0-9/+_\-=.]{16,})['"]""")),
    ("client-bundle-secret", re.compile(
        r"\b(VITE|NEXT_PUBLIC|REACT_APP|EXPO_PUBLIC|PUBLIC)_[A-Z0-9_]*(SECRET|PRIVATE|SERVICE_ROLE|ANTHROPIC|OPENAI)[A-Z0-9_]*\b")),
]
PLACEHOLDER = re.compile(r"(?i)(your|xxx|example|changeme|placeholder|dummy|sample|<|>|\.\.\.|process\.env|os\.environ|getenv|todo|redacted|fake|:(?:password|pass|pwd|secret|\*+)@)")

# --- helpers ---------------------------------------------------------------

def log(rule, tool, target=""):
    d = os.path.join(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd(), ".waypoint")
    if not os.path.isdir(d):
        return
    try:
        with open(os.path.join(d, "security.log"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": datetime.datetime.now().isoformat(timespec="seconds"),
                                "tool": tool, "rule": rule, "target": str(target)[:120]}) + "\n")
    except OSError:
        pass


def block(rule, tool, msg, target=""):
    log(rule, tool, target)
    sys.stderr.write("[Waypoint Security] BLOCKED (%s): %s\n"
                     "Do not look for a workaround. Ask the user to do this step themselves, "
                     "or use a placeholder / environment variable name instead of the value.\n" % (rule, msg))
    sys.exit(2)


def norm(p):
    return str(p).replace("\\", "/")


def sensitive_reason(path):
    """Return a short reason if `path` points at a secret-bearing file, else None."""
    if not path:
        return None
    low = norm(path).lower()
    parts = [x for x in low.split("/") if x]
    base = parts[-1] if parts else ""
    if base == ".env":
        return ".env file"
    if base.startswith(".env."):
        return None if base.split(".")[-1] in SAFE_SUFFIX else ".env variant"
    if any(x in SENSITIVE_DIRS for x in parts) or ".config/gcloud" in low:
        return "credentials directory"
    if low.startswith("/proc/") and low.endswith("/environ"):
        return "process environment"
    for g in SENSITIVE_GLOBS:
        if fnmatch.fnmatch(base, g):
            return "secret/key file (%s)" % g
    return None


def is_protected(path):
    low = norm(path).lower()
    return any(p in low for p in PROTECTED)


CMD_SENSITIVE = [
    (re.compile(r"(?<![\w.-])\.env(?![\w-])(?!\.(?:example|sample|template|dist|defaults|schema)\b)(?:\.[\w.-]+)?"), ".env file"),
    (re.compile(r"(?<![\w-])\.envrc\b"), ".envrc"),
    (re.compile(r"[\w-]+\.(?:pem|p12|pfx|jks|keystore)\b"), "key/cert file"),
    (re.compile(r"(?:(?<=[\s'\"=/])|^)[\w./~-]*[\w-]\.key(?=[\s'\";|&]|$)"), "key file"),
    (re.compile(r"\bid_(?:rsa|ed25519|ecdsa|dsa)\b"), "ssh key"),
    (re.compile(r"\.(?:aws|ssh|gnupg|kube|azure)/"), "credentials directory"),
    (re.compile(r"\.config/gcloud"), "gcloud credentials"),
    (re.compile(r"\.(?:git-credentials|netrc|npmrc|pypirc)\b"), "credential file"),
    (re.compile(r"/proc/[^\s]*/environ"), "process environment"),
    (re.compile(r"\.tfstate\b|\.tfvars\b"), "terraform state/vars"),
    (re.compile(r"service-?account[\w-]*\.json|(?<![\w-])credentials\.json", re.I), "service-account file"),
]
BENIGN_VERBS = {"ls", "stat", "test", "[", "[[", "file", "touch", "wc"}
SELF_WRITE = re.compile(r"(\bsed\s+-i|\bperl\s+-i|>>?|\btee\b|\brm\b|\bmv\b|\bcp\b|\bchmod\b|\btruncate\b|\bln\b|\bdd\b)")
ENV_DUMP = re.compile(r"(?:^|[;&|(]\s*|\bsudo\s+)(printenv|env|set|compgen\s+-e|export\s+-p|declare\s+-x)\s*(?:$|[;&|>)])")
SECRET_VAR_ECHO = re.compile(r"\b(echo|printf)\b[^;&|]*\$\{?\w*(KEY|SECRET|TOKEN|PASSW|PRIVATE|CREDENTIAL)\w*", re.I)


def first_verb(seg):
    s = seg.strip()
    s = re.sub(r"^(?:\w+=\S*\s+)+", "", s)
    s = re.sub(r"^(?:sudo|command|time|nohup)\s+", "", s)
    toks = s.split()
    if not toks:
        return ""
    if toks[0] == "git" and len(toks) > 1:
        return "git " + toks[1]
    return toks[0].lower()


def unignored_sensitive(cwd):
    if not os.path.isdir(os.path.join(cwd, ".git")):
        return []
    found = []
    base_depth = cwd.rstrip("/").count("/")
    for dp, dn, fn in os.walk(cwd):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        if dp.count("/") - base_depth > 3:
            dn[:] = []
        for f in fn:
            full = os.path.join(dp, f)
            if sensitive_reason(full):
                rc = subprocess.run(["git", "check-ignore", "-q", full], cwd=cwd,
                                    capture_output=True).returncode
                if rc == 1:
                    found.append(os.path.relpath(full, cwd))
        if len(found) >= 5:
            break
    return found


def check_bash(cmd, cwd):
    if ENV_DUMP.search(cmd):
        block("env-dump", "Bash", "dumping the whole environment would expose every secret in it. "
              "Ask for the single non-secret variable you need.", "env")
    if SECRET_VAR_ECHO.search(cmd):
        block("echo-secret-var", "Bash", "printing a secret-named variable puts its value into model context.", "echo")
    segs = re.split(r";|&&|\|\||\||\n", cmd)
    for seg in segs:
        verb = first_verb(seg)
        if re.search(r"\.claude/(?:hooks/|settings(?:\.local)?\.json)", seg) and SELF_WRITE.search(seg) \
                and verb not in ("ls", "cat", "grep", "head", "tail", "git diff", "git status", "git log"):
            block("self-protection", "Bash", "Waypoint's hooks/settings can only be changed by the user, by hand.", seg[:80])
        for rx, why in CMD_SENSITIVE:
            if rx.search(seg):
                if verb in BENIGN_VERBS or verb == "git check-ignore":
                    continue
                if verb in ("echo", "printf") and re.search(r">>?\s*\S*(?:\.gitignore|\.dockerignore)\b", seg):
                    continue
                block("secret-file-in-command", "Bash", "command touches a %s." % why, why)
        if verb == "git add" and re.search(r"(?:\s-A\b|\s--all\b|\s\.(?:\s|$)|\s\*(?:\s|$))", seg):
            bad = unignored_sensitive(cwd)
            if bad:
                block("git-add-unignored-secret", "Bash",
                      "`git add` would stage secret-bearing files that are not gitignored: %s. "
                      "Add them to .gitignore first." % ", ".join(bad), ",".join(bad))


def content_findings(text):
    out = []
    for name, rx in SECRET_PATTERNS:
        for m in rx.finditer(text):
            val = m.group(0)
            if name == "generic-secret-assignment":
                val = m.group(2)
            if PLACEHOLDER.search(val) or PLACEHOLDER.search(m.group(0)):
                continue
            out.append(name)
            break
    return out


def tool_texts(ti):
    texts = []
    for k in ("content", "new_string", "new_source"):
        if isinstance(ti.get(k), str):
            texts.append(ti[k])
    for e in ti.get("edits") or []:
        if isinstance(e, dict) and isinstance(e.get("new_string"), str):
            texts.append(e["new_string"])
    return texts


def hook():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0  # fail open on malformed input (documented limit)
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    cwd = data.get("cwd") or os.getcwd()
    path = ti.get("file_path") or ti.get("notebook_path") or ""
    if tool in ("Read", "NotebookRead"):
        r = sensitive_reason(path)
        if r:
            block("read-secret-file", tool, "%s is a %s. Its contents must never enter model context. "
                  "Use .env.example for variable names." % (os.path.basename(path), r), path)
    elif tool == "Grep":
        for k in ("path", "glob"):
            r = sensitive_reason(ti.get(k) or "")
            if r:
                block("grep-secret-file", tool, "searching a %s is not allowed." % r, ti.get(k))
    elif tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        if path and is_protected(path):
            block("self-protection", tool, "Waypoint's hooks/settings can only be changed by the user, by hand.", path)
        r = sensitive_reason(path)
        if r:
            block("write-secret-file", tool, "do not write to a %s. Write .env.example with placeholder names and "
                  "ask the user to fill the real file." % r, path)
        for t in tool_texts(ti):
            f = content_findings(t)
            if f:
                block("secret-in-code", tool, "the content you are writing contains a %s. Read it from an "
                      "environment variable instead (process.env.X / os.environ['X'])." % f[0], path)
    elif tool == "Bash":
        check_bash(ti.get("command") or "", cwd)
    return 0


def scan():
    root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()

    def git(*a):
        try:
            return subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, timeout=20).stdout
        except Exception:
            return ""
    files = set(git("diff", "HEAD", "--name-only").split()) | set(git("ls-files", "--others", "--exclude-standard").split())
    findings = []
    for rel in sorted(files):
        full = os.path.join(root, rel)
        why = sensitive_reason(rel)
        if why:
            findings.append("%s  [%s present and not gitignored - NOT read]" % (rel, why))
            continue
        try:
            if not os.path.isfile(full) or os.path.getsize(full) > 500_000:
                continue
            with open(full, "r", encoding="utf-8", errors="ignore") as f:
                for n, line in enumerate(f, 1):
                    for rule in content_findings(line):
                        findings.append("%s:%d  [%s]" % (rel, n, rule))
        except OSError:
            continue
    if findings:
        print("SECURITY SCAN: %d finding(s) (values intentionally not shown)" % len(findings))
        print("\n".join(findings))
        return 1
    print("SECURITY SCAN: clean (%d changed/untracked files checked)" % len(files))
    return 0


if __name__ == "__main__":
    sys.exit(scan() if "--scan" in sys.argv else hook())

#!/usr/bin/env python3
"""wp.py - Waypoint's deterministic helpers. Local only; never opens secret files.

  wp.py discover   markdown snapshot of the project (so nobody has to be asked what it is)
  wp.py hollow     find stubs / placeholders / empty bodies ("hollow skeleton" detector)
  wp.py drift      compare .waypoint/ARCH.md module map with the real tree
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

SKIP = {".git", "node_modules", ".venv", "venv", "env", "__pycache__", "dist", "build", ".next", ".nuxt",
        "target", "vendor", ".idea", ".vscode", "coverage", ".turbo", ".waypoint", ".claude", ".dart_tool",
        "Pods", ".gradle", ".pytest_cache", ".mypy_cache"}
SRC = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".java", ".kt", ".go", ".rs", ".dart", ".php",
       ".rb", ".cs", ".swift", ".vue", ".svelte", ".cpp", ".c", ".h"}
FRAMEWORKS = {
    "react": "React", "next": "Next.js", "vite": "Vite", "vue": "Vue", "svelte": "Svelte", "express": "Express",
    "fastify": "Fastify", "@nestjs/core": "NestJS", "mongoose": "Mongoose/MongoDB", "prisma": "Prisma",
    "@supabase/supabase-js": "Supabase", "@anthropic-ai/sdk": "Anthropic SDK", "openai": "OpenAI SDK",
    "tailwindcss": "Tailwind", "three": "Three.js", "@react-three/fiber": "React Three Fiber",
    "jest": "Jest", "vitest": "Vitest", "mocha": "Mocha", "playwright": "Playwright", "cypress": "Cypress",
    "typescript": "TypeScript", "electron": "Electron", "react-native": "React Native", "expo": "Expo",
    "fastapi": "FastAPI", "django": "Django", "flask": "Flask", "sqlalchemy": "SQLAlchemy", "pytest": "pytest",
    "anthropic": "Anthropic SDK", "langchain": "LangChain", "torch": "PyTorch", "pandas": "pandas",
}


def root():
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def files(base, maxdepth=6):
    base = Path(base)
    for dp, dn, fn in os.walk(base):
        dn[:] = [d for d in dn if d not in SKIP]
        if len(Path(dp).relative_to(base).parts) >= maxdepth:
            dn[:] = []
        for f in fn:
            yield Path(dp) / f


def run(cmd, cwd):
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return ""


def read(p, limit=200_000):
    try:
        return Path(p).read_text(encoding="utf-8", errors="ignore")[:limit]
    except OSError:
        return ""


def discover():
    r = root()
    out = ["# Project snapshot (auto-discovered, no questions asked)", ""]
    found, stack, gaps = [], set(), []
    scripts = {}
    pj = r / "package.json"
    if pj.exists():
        found.append("package.json")
        try:
            j = json.loads(read(pj))
            deps = {**j.get("dependencies", {}), **j.get("devDependencies", {})}
            scripts = j.get("scripts", {})
            out.append("**Name:** %s" % j.get("name", "?"))
            stack |= {v for k, v in FRAMEWORKS.items() if k in deps}
        except ValueError:
            gaps.append("package.json is not valid JSON")
    for m in ("requirements.txt", "pyproject.toml", "Pipfile"):
        if (r / m).exists():
            found.append(m)
            txt = read(r / m).lower()
            stack |= {v for k, v in FRAMEWORKS.items() if re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(k), txt)}
    for m, label in (("pubspec.yaml", "Flutter/Dart"), ("go.mod", "Go"), ("Cargo.toml", "Rust"),
                     ("pom.xml", "Java/Maven"), ("build.gradle", "Gradle"), ("composer.json", "PHP"),
                     ("Gemfile", "Ruby")):
        if (r / m).exists():
            found.append(m)
            stack.add(label)
    out.append("**Manifests:** " + (", ".join(found) or "none"))
    out.append("**Stack signals:** " + (", ".join(sorted(stack)) or "unknown"))
    if scripts:
        out.append("**Scripts:** " + ", ".join("%s" % k for k in list(scripts)[:10]))

    allf = list(files(r))
    ext = Counter(p.suffix for p in allf if p.suffix in SRC)
    out.append("**Source files:** %d (%s)" % (sum(ext.values()), ", ".join("%s %d" % kv for kv in ext.most_common(5)) or "none"))
    tops = sorted(p.name + ("/" if p.is_dir() else "") for p in r.iterdir() if p.name not in SKIP and not p.name.startswith(".git"))
    out.append("**Top level:** " + ", ".join(tops[:25]))

    entry = [str(p.relative_to(r)) for p in allf
             if re.fullmatch(r"(main|index|app|server|manage)\.(py|js|ts|tsx|jsx|dart|go)", p.name)
             and len(p.relative_to(r).parts) <= 3]
    out.append("**Entry points:** " + (", ".join(entry[:6]) or "none found"))
    tests = [p for p in allf if re.search(r"(\.test\.|\.spec\.|_test\.|(^|/)test_|(^|/)tests?/|__tests__)", str(p.relative_to(r)).replace("\\", "/"))]
    out.append("**Tests:** %d file(s)" % len(tests))

    ci = (r / ".github" / "workflows").exists()
    out.append("**CI:** %s | **Docker:** %s" % ("GitHub Actions" if ci else "none",
               "yes" if (r / "Dockerfile").exists() or (r / "docker-compose.yml").exists() else "no"))

    env_present = (r / ".env").exists()
    ignored = subprocess.run(["git", "check-ignore", "-q", ".env"], cwd=r, capture_output=True).returncode == 0 \
        if (r / ".git").exists() else None
    out.append("**.env:** %s%s | **.env.example:** %s" % (
        "present (NOT read)" if env_present else "absent",
        (", gitignored" if ignored else ", NOT gitignored!") if env_present and ignored is not None else "",
        "yes" if (r / ".env.example").exists() else "no"))

    for rd in ("README.md", "readme.md", "README"):
        if (r / rd).exists():
            t = [x.strip() for x in read(r / rd, 4000).splitlines() if x.strip()]
            title = next((x.lstrip("# ") for x in t if x.startswith("#")), "")
            para = next((x for x in t if not x.startswith(("#", "!", "[", "<", "-", "|", "`"))), "")
            out.append("**README:** %s - %s" % (title, para[:240]))
            break

    if (r / ".git").exists():
        out.append("**Git:** branch `%s`, %s uncommitted file(s)" % (
            run(["git", "branch", "--show-current"], r) or "?", len(run(["git", "status", "--porcelain"], r).splitlines())))
        log = run(["git", "log", "--oneline", "-8"], r)
        if log:
            out.append("**Recent commits:**\n" + "\n".join("- " + x for x in log.splitlines()))
    else:
        gaps.append("not a git repository")

    todo = 0
    for p in allf:
        if p.suffix in SRC and p.stat().st_size < 1_000_000:
            todo += len(re.findall(r"\b(TODO|FIXME)\b", read(p)))
    out.append("**TODO/FIXME markers:** %d" % todo)
    out.append("**Waypoint state:** " + ("exists (.waypoint/STATE.md)" if (r / ".waypoint" / "STATE.md").exists() else "none yet"))

    if not found:
        gaps.append("no dependency manifest")
    if not entry:
        gaps.append("no recognisable entry point")
    if not tests:
        gaps.append("no tests")
    if not (r / ".gitignore").exists():
        gaps.append("no .gitignore")
    if env_present and ignored is False:
        gaps.append(".env is NOT gitignored (critical)")
    if not any((r / x).exists() for x in ("README.md", "readme.md", "README")):
        gaps.append("no README")
    out += ["", "## Base gaps (builder fixes only the blocking ones)", ""] + (["- " + g for g in gaps] or ["- none: base is healthy"])
    print("\n".join(out))
    return 0


HOLLOW = [
    ("not-implemented", re.compile(r"NotImplemented(?:Error)?|not implemented|unimplemented!|todo!\(|throw new Error\(['\"]\s*(?:todo|not implemented)", re.I)),
    ("empty-body", re.compile(r"def \w+\([^)]*\)[^:\n]*:\s*\n\s+(?:pass|\.\.\.)\s*(?:\n|$)")),
    ("placeholder", re.compile(r"\b(lorem ipsum|dummy data|mock data|coming soon|your code here|placeholder text)\b", re.I)),
    ("todo-marker", re.compile(r"\b(TODO|FIXME|XXX)\b")),
]


def hollow():
    r = root()
    per, tot = {}, Counter()
    for p in files(r):
        if p.suffix not in SRC or p.stat().st_size > 1_000_000:
            continue
        rel = str(p.relative_to(r)).replace("\\", "/")
        if re.search(r"(\.test\.|\.spec\.|_test\.|(^|/)test_|(^|/)tests?/|__tests__)", rel):
            continue
        txt = read(p)
        c = Counter({n: len(rx.findall(txt)) for n, rx in HOLLOW if rx.search(txt)})
        if c:
            per[rel] = c
            tot.update(c)
    hard = sum(v for k, v in tot.items() if k != "todo-marker")
    print("# Hollow scan: %s" % ("HOLLOW CODE FOUND" if hard else "clean (TODO markers only)" if tot else "clean"))
    for rel, c in sorted(per.items(), key=lambda kv: -sum(kv[1].values()))[:25]:
        print("- %s: %s" % (rel, ", ".join("%s x%d" % kv for kv in c.items())))
    print("Totals:", dict(tot) or "{}")
    return 1 if hard else 0


def drift():
    r = root()
    arch = r / ".waypoint" / "ARCH.md"
    if not arch.exists():
        print("# Drift: no .waypoint/ARCH.md yet - architect has not run")
        return 0
    txt = read(arch)
    m = re.search(r"^##\s+Module map\s*$(.*?)(?=^##\s|\Z)", txt, re.S | re.M | re.I)
    paths = [p.strip("/") for p in re.findall(r"`([\w@./\\-]+)`", m.group(1) if m else "") if "/" in p or "." in p]
    missing = [p for p in paths if not (r / p).exists()]
    srcdirs = set()
    for p in files(r, 4):
        if p.suffix in SRC:
            parts = p.relative_to(r).parts[:-1]
            for n in (1, 2):
                if len(parts) >= n:
                    srcdirs.add("/".join(parts[:n]))
    uncovered = sorted(d for d in srcdirs if not any(a == d or a.startswith(d + "/") or d.startswith(a + "/") for a in paths))
    uncovered = [d for d in uncovered if d.count("/") == 0 or not any(u != d and d.startswith(u + "/") for u in uncovered)]
    print("# Drift report (ARCH.md vs real tree)")
    print("- Module map entries: %d" % len(paths))
    print("- In ARCH but missing on disk: %s" % (", ".join(missing) or "none"))
    print("- In code but not in ARCH: %s" % (", ".join(uncovered[:15]) or "none"))
    return 1 if (missing or uncovered) else 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    fn = {"discover": discover, "hollow": hollow, "drift": drift}.get(cmd)
    if not fn:
        print(__doc__)
        sys.exit(2)
    sys.exit(fn())

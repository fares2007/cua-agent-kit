#!/usr/bin/env bash
# Install cua-driver and configure supported coding-agent MCP clients on macOS/Linux.
set -euo pipefail

KIT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DRY_RUN=0
SKIP_DRIVER_INSTALL=0
NO_SKILLS=0
DRIVER_PATH=""
AGENTS=""
HYBRID_SKILLS=""
SUPPORTED="antigravity claude codex cursor gemini devin"

usage() {
  cat <<USAGE
Usage: ./install.sh [--dry-run] [--agents a,b] [--hybrid-skills a,b|all] [--driver-path PATH] [--skip-driver-install] [--no-skills]
Agents: antigravity, claude, codex, cursor, gemini, devin. Default: detect installed agents.
USAGE
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --skip-driver-install) SKIP_DRIVER_INSTALL=1 ;;
    --no-skills) NO_SKILLS=1 ;;
    --driver-path) DRIVER_PATH="${2:?missing path}"; shift ;;
    --agents) AGENTS="${2:?missing agents}"; shift ;;
    --hybrid-skills) HYBRID_SKILLS="${2:?missing hybrid skills}"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

plan() { if [ "$DRY_RUN" = 1 ]; then echo "[dry-run] $*"; else echo "$*"; fi; }

resolve_driver() {
  if [ -n "$DRIVER_PATH" ]; then
    [ -x "$DRIVER_PATH" ] && printf '%s\n' "$DRIVER_PATH" && return 0
    echo "driver path is not executable: $DRIVER_PATH" >&2; return 1
  fi
  if command -v cua-driver >/dev/null 2>&1; then command -v cua-driver; return 0; fi
  for candidate in "$HOME/.cua-driver/bin/cua-driver" "$HOME/.local/bin/cua-driver" "/usr/local/bin/cua-driver"; do
    [ -x "$candidate" ] && printf '%s\n' "$candidate" && return 0
  done
  return 1
}

install_driver_from_github() {
  local os_name arch_name
  case "$(uname -s)" in
    Darwin) os_name="darwin" ;;
    Linux) os_name="linux" ;;
    *) echo "unsupported OS for GitHub fallback: $(uname -s)" >&2; return 1 ;;
  esac
  case "$(uname -m)" in
    arm64|aarch64) arch_name="arm64" ;;
    x86_64|amd64) arch_name="x86_64" ;;
    *) echo "unsupported arch for GitHub fallback: $(uname -m)" >&2; return 1 ;;
  esac
  python3 - "$os_name" "$arch_name" "$HOME/.cua-driver/bin" <<'PY'
import json
import os
import re
import shutil
import stat
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path
import sys

os_name, arch_name, dest_dir = sys.argv[1], sys.argv[2], Path(sys.argv[3])
req = urllib.request.Request(
    "https://api.github.com/repos/trycua/cua/releases?per_page=30",
    headers={"User-Agent": "cua-agent-kit-installer"},
)
with urllib.request.urlopen(req, timeout=30) as resp:
    releases = json.loads(resp.read().decode("utf-8"))

pattern = re.compile(rf"cua-driver-rs-.*-{re.escape(os_name)}-{re.escape(arch_name)}-binary\.(zip|tar\.gz|tgz)$")
chosen = None
for rel in releases:
    tag = str(rel.get("tag_name") or "")
    if not tag.startswith("cua-driver-rs-v") or tag.startswith("nightly-"):
        continue
    for asset in rel.get("assets") or []:
        name = str(asset.get("name") or "")
        if pattern.search(name):
            chosen = (tag, name, str(asset.get("browser_download_url") or ""))
            break
    if chosen:
        break

if not chosen:
    raise SystemExit(f"no matching {os_name}-{arch_name} cua-driver release found on trycua/cua")

tag, name, url = chosen
dest_dir.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    archive = Path(tmp) / name
    dl_req = urllib.request.Request(url, headers={"User-Agent": "cua-agent-kit-installer"})
    with urllib.request.urlopen(dl_req, timeout=120) as resp:
        archive.write_bytes(resp.read())
    if name.endswith(".zip"):
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(tmp)
    else:
        with tarfile.open(archive) as tf:
            tf.extractall(tmp)
    binary = next((p for p in Path(tmp).rglob("cua-driver") if p.is_file()), None)
    if binary is None:
        raise SystemExit(f"cua-driver binary missing from {name}")
    target = dest_dir / "cua-driver"
    shutil.copy2(binary, target)
    target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
print(f"installed cua-driver ({tag}) to {dest_dir / 'cua-driver'}")
PY
}

if ! DRIVER="$(resolve_driver)"; then
  if [ "$SKIP_DRIVER_INSTALL" = 1 ]; then
    echo "cua-driver not found and --skip-driver-install was set" >&2; exit 1
  fi
  if [ "$DRY_RUN" = 1 ]; then
    plan "would install cua-driver with the official shell installer (fallback: trycua/cua GitHub releases)"
    DRIVER="/path/to/cua-driver"
  else
    if ! /bin/bash -c "$(curl -fsSL https://cua.ai/driver/install.sh)"; then
      echo "official cua.ai installer failed; falling back to trycua/cua GitHub releases" >&2
      install_driver_from_github
    fi
    DRIVER="$(resolve_driver)" || { echo "installer finished but cua-driver was not found" >&2; exit 1; }
  fi
fi
echo "cua-driver: $DRIVER"

if [ -z "$AGENTS" ]; then
  detected=""
  if [ -d "$HOME/.gemini" ] || command -v antigravity >/dev/null 2>&1; then detected="$detected antigravity"; fi
  if [ -d "$HOME/.claude" ] || command -v claude >/dev/null 2>&1; then detected="$detected claude"; fi
  if [ -d "$HOME/.codex" ] || command -v codex >/dev/null 2>&1; then detected="$detected codex"; fi
  if [ -d "$HOME/.cursor" ] || command -v cursor >/dev/null 2>&1; then detected="$detected cursor"; fi
  if command -v gemini >/dev/null 2>&1; then detected="$detected gemini"; fi
  if [ -d "$HOME/.config/devin" ]; then detected="$detected devin"; fi
  AGENTS="$(echo "$detected" | tr ' ' ',' | sed 's/^,//;s/,$//')"
  [ -n "$AGENTS" ] || AGENTS="antigravity,claude,codex,cursor,gemini"
fi

python3 - "$KIT_ROOT" "$DRIVER" "$AGENTS" "$DRY_RUN" "$NO_SKILLS" "$HYBRID_SKILLS" <<'PY'
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

kit = Path(sys.argv[1])
driver = sys.argv[2]
agents = []
for item in sys.argv[3].split(','):
    item = item.strip().lower()
    if item and item not in agents:
        agents.append(item)
dry_run = sys.argv[4] == "1"
no_skills = sys.argv[5] == "1"
hybrid_raw = [x.strip().lower() for x in sys.argv[6].split(',') if x.strip()]
supported = {"antigravity", "claude", "codex", "cursor", "gemini", "devin"}
invalid = sorted(set(agents) - supported)
if invalid:
    raise SystemExit(f"unsupported agent(s): {', '.join(invalid)}")
hybrid_root = kit / "skills" / "hybrid"
available_hybrid = sorted(p.name.lower() for p in hybrid_root.iterdir() if p.is_dir()) if hybrid_root.exists() else []
if not hybrid_raw:
    selected_hybrid = []
elif "all" in hybrid_raw:
    selected_hybrid = available_hybrid
else:
    bad_hybrid = sorted(set(hybrid_raw) - set(available_hybrid))
    if bad_hybrid:
        raise SystemExit(f"unsupported hybrid skill(s): {', '.join(bad_hybrid)}. Valid: {', '.join(available_hybrid)}, all")
    selected_hybrid = []
    for item in hybrid_raw:
        if item not in selected_hybrid:
            selected_hybrid.append(item)
home = Path.home()
changes = []
manual = []

def backup(path: Path) -> None:
    if not path.exists():
        return
    dest = path.with_name(f"{path.name}.bak-{time.strftime('%Y%m%d%H%M%S')}")
    if dry_run:
        print(f"[dry-run] would back up {path} to {dest}")
    else:
        shutil.copy2(path, dest)
        changes.append(f"backup: {dest}")

def merge_json(path: Path, include_type: bool) -> None:
    data = {}
    if path.exists() and path.read_text(encoding="utf-8").strip():
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise SystemExit(f"refusing to merge non-object JSON: {path}")
    servers = data.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        raise SystemExit(f"refusing to merge non-object mcpServers in {path}")
    entry = {"command": driver, "args": ["mcp"]}
    if include_type:
        entry["type"] = "stdio"
    if servers.get("cua-driver") == entry:
        print(f"unchanged: {path}")
        return
    backup(path)
    if dry_run:
        print(f"[dry-run] would write cua-driver MCP entry to {path}")
        return
    servers["cua-driver"] = entry
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    changes.append(f"mcp config: {path}")

def merge_codex(path: Path) -> None:
    section = f'[mcp_servers.cua-driver]\ncommand = {json.dumps(driver)}\nargs = ["mcp"]\n'
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    pattern = re.compile(r"(?ms)^\[mcp_servers\.cua-driver\]\s*.*?(?=^\[|\z)")
    if re.search(r"(?m)^\[mcp_servers\.cua-driver\]", text):
        new = pattern.sub(section, text, count=1)
    else:
        new = text
        if new and not new.endswith("\n"):
            new += "\n"
        if new:
            new += "\n"
        new += section
    if new == text:
        print(f"unchanged: {path}")
        return
    backup(path)
    if dry_run:
        print(f"[dry-run] would write cua-driver MCP section to {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new, encoding="utf-8")
    changes.append(f"mcp config: {path}")

def tree_same(src: Path, dest: Path) -> bool:
    if not dest.exists():
        return False
    src_files = {p.relative_to(src): p for p in src.rglob("*") if p.is_file()}
    dest_files = {p.relative_to(dest): p for p in dest.rglob("*") if p.is_file()}
    return src_files.keys() == dest_files.keys() and all(
        src_files[rel].read_bytes() == dest_files[rel].read_bytes() for rel in src_files
    )

def copy_skill(dest: Path, skill_name: str = "cua-computer-use", source_rel: str | None = None) -> None:
    src = kit / "skills" / (source_rel or skill_name)
    if tree_same(src, dest):
        print(f"unchanged: {dest}")
        return
    if dry_run:
        print(f"[dry-run] would copy {src} to {dest}")
        return
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(src, dest)
    changes.append(f"skill: {dest}")

for agent in agents:
    if agent == "antigravity":
        merge_json(home / ".gemini" / "config" / "mcp_config.json", False)
    elif agent == "claude":
        merge_json(home / ".claude.json", True)
    elif agent == "cursor":
        merge_json(home / ".cursor" / "mcp.json", True)
    elif agent == "gemini":
        merge_json(home / ".gemini" / "settings.json", False)
    elif agent == "codex":
        merge_codex(home / ".codex" / "config.toml")
    elif agent == "devin":
        manual.append(f"Devin: not writing {home / '.config' / 'devin' / 'config.json'} because the schema could not be verified without running devin CLI. Add command {driver!r} with args ['mcp'] using your Devin version's documented MCP syntax.")

def install_skill_bundle(skills_root: Path) -> None:
    copy_skill(skills_root / "cua-computer-use")
    copy_skill(skills_root / "hybrid-chromium-browser", source_rel="hybrid/chromium-browser")
    copy_skill(skills_root / "small-model-cascade")
    for app in selected_hybrid:
        if app == "chromium-browser":
            continue
        copy_skill(skills_root / f"hybrid-{app}", source_rel=f"hybrid/{app}")


if not no_skills:
    if "claude" in agents:
        install_skill_bundle(home / ".claude" / "skills")
    if "antigravity" in agents:
        install_skill_bundle(home / ".gemini" / "config" / "skills")
    if any(a in agents for a in ("antigravity", "codex", "gemini", "devin")):
        install_skill_bundle(home / ".agents" / "skills")
    if "cursor" in agents:
        dest = home / ".cursor" / "rules" / "cua-computer-use.mdc"
        body = (kit / "rules" / "AGENTS.md").read_text(encoding="utf-8")
        text = "---\ndescription: Use cua-driver for exact-window GUI automation\nalwaysApply: false\n---\n\n" + body
        if dest.exists() and dest.read_text(encoding="utf-8") == text:
            print(f"unchanged: {dest}")
        elif dry_run:
            print(f"[dry-run] would write Cursor rule {dest}")
        else:
            backup(dest)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
            changes.append(f"cursor rule: {dest}")

agent_browser = shutil.which("agent-browser") or (
    str(home / ".local" / "bin" / "agent-browser") if (home / ".local" / "bin" / "agent-browser").is_file() else None
)
if agent_browser:
    print(f"browser lane: agent-browser detected at {agent_browser} (winner for DOM/page work; use cua-driver for exact-window/browser chrome)")
else:
    manual.append("Optional browser lane: install agent-browser 0.43.0 or newer (for example 'npm install -g agent-browser@0.43.0 && agent-browser install', or standalone release binaries from https://github.com/vercel-labs/agent-browser/releases/latest) for DOM/page work. cua-driver remains installed for exact-window browser control.")
cascade_tool = kit / "tools" / "cascade_form.py"
if cascade_tool.exists():
    print("cascade tool: tools/cascade_form.py present (two-phase form filling; needs torch + cua-s1-forms checkpoint + agent-browser; see skills/small-model-cascade)")

print(f"Selected agents: {', '.join(agents)}")
if changes:
    print("Changes:")
    for item in changes:
        print(f"  {item}")
else:
    print("No files changed.")
if manual:
    print("Manual step:")
    for item in manual:
        print(f"  {item}")
PY

echo "Verify with: cua-driver doctor"

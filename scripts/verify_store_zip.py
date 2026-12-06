"""Verify Chat2Local store ZIPs meet the minimal-permission contract before upload.

Usage: python scripts/verify_store_zip.py [store_assets/Chat2Local-v1.1.0-Store.zip ...]
Defaults to the Store and Firefox zips of the current manifest version.
"""

import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AI_HOSTS = {
    "https://gemini.google.com/*", "https://chatgpt.com/*", "https://chat.openai.com/*",
    "https://claude.ai/*", "https://chat.deepseek.com/*",
}
PERMISSIONS = ["storage", "nativeMessaging"]
HOSTS = ["http://127.0.0.1:18923/*"]
FORBIDDEN_PERMS = {"tabs", "activeTab", "scripting", "webRequest", "cookies", "history", "downloads", "<all_urls>"}


def check(path: Path) -> list[str]:
    errors: list[str] = []
    firefox = "Firefox" in path.name
    with zipfile.ZipFile(path) as zf:
        names = set(zf.namelist())
        if "manifest.json" not in names:
            return ["manifest.json must be at ZIP root"]
        m = json.loads(zf.read("manifest.json"))
        if m.get("manifest_version") != 3:
            errors.append("manifest_version must be 3")
        if "key" in m:
            errors.append("'key' must be stripped from store builds")
        if sorted(m.get("permissions", [])) != sorted(PERMISSIONS):
            errors.append(f"permissions must be exactly {PERMISSIONS}, got {m.get('permissions')}")
        if m.get("host_permissions") != HOSTS:
            errors.append(f"host_permissions must be exactly {HOSTS}")
        if FORBIDDEN_PERMS & set(m.get("permissions", [])):
            errors.append("forbidden permission present")
        if m.get("optional_permissions") or m.get("optional_host_permissions"):
            errors.append("no optional permissions expected")
        for cs in m.get("content_scripts", []):
            if not set(cs.get("matches", [])) <= AI_HOSTS:
                errors.append("content script matches outside the 4 AI sites")
        for war in m.get("web_accessible_resources", []):
            if not set(war.get("matches", [])) <= AI_HOSTS:
                errors.append("web_accessible_resources matches outside the 4 AI sites")
        if not re.fullmatch(r"\d+(\.\d+){1,3}", m.get("version", "")):
            errors.append("invalid version")
        if len(m.get("description", "")) > 132:
            errors.append("description exceeds 132 chars (Chrome limit)")
        popup = m.get("action", {}).get("default_popup")
        if not popup or popup not in names:
            errors.append("default_popup missing from ZIP")
        for icon in m.get("icons", {}).values():
            if icon not in names:
                errors.append(f"missing icon {icon}")
        for cs in m.get("content_scripts", []):
            for js in cs.get("js", []):
                if js not in names:
                    errors.append(f"missing content script {js}")
        for token in ("popup.html", "popup.css", "popup.js", "background.js", "content.js"):
            if token not in names:
                errors.append(f"missing {token}")
        # No remote code / external loads in popup
        html = zf.read("popup.html").decode("utf-8") if "popup.html" in names else ""
        if re.search(r'(src|href)="https?://', html) and "<script" in html and re.search(r'<script[^>]+src="https?://', html):
            errors.append("popup loads remote script")
        if re.search(r"\son\w+=|<script>(?!\s*</script>)", html):
            errors.append("inline script/handler in popup (CSP)")
        for n in names:
            if n.endswith((".bak", ".pyc", ".map")) or "__pycache__" in n or n.startswith(("..", "/")):
                errors.append(f"junk file: {n}")
        for n in ("popup.js", "background.js", "content.js"):
            src = zf.read(n).decode("utf-8", "ignore") if n in names else ""
            if re.search(r"\beval\(|new Function\(|importScripts\(\s*['\"]https?:", src):
                errors.append(f"remote/dynamic code pattern in {n}")
        if firefox:
            g = m.get("browser_specific_settings", {}).get("gecko", {})
            if not g.get("id"):
                errors.append("Firefox gecko.id missing")
            if g.get("data_collection_permissions", {}).get("required") != ["none"]:
                errors.append("Firefox data_collection_permissions.required must be ['none']")
            if "service_worker" in m.get("background", {}):
                errors.append("Firefox build must use background.scripts")
        elif "scripts" in m.get("background", {}):
            errors.append("Chromium build must use service_worker")
    return errors


def main(argv: list[str]) -> int:
    version = json.loads((ROOT / "extension" / "manifest.json").read_text("utf-8"))["version"]
    targets = [Path(a) for a in argv] or [
        ROOT / "store_assets" / f"Chat2Local-v{version}-Store.zip",
        ROOT / "store_assets" / f"Chat2Local-v{version}-Firefox.zip",
    ]
    failed = 0
    for t in targets:
        errs = check(t) if t.exists() else [f"not found: {t}"]
        print(("PASS " if not errs else "FAIL ") + t.name)
        for e in errs:
            print("   -", e)
        failed += bool(errs)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

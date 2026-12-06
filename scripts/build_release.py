"""Build GitHub Release & Store zip archives for Chat2Local v1.1.0."""

import argparse
import json
from pathlib import Path
import zipfile

VERSION = "1.1.0"
ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
STORE = ROOT / "store_assets"
DIST.mkdir(parents=True, exist_ok=True)


def zip_dir(src_dir: Path, out_zip: Path, include_files: list[str] | None = None, manifest_transform=None):
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if include_files:
            for rel in include_files:
                p = src_dir / rel
                if p.exists():
                    zf.write(p, arcname=rel)
        else:
            for p in sorted(src_dir.rglob("*")):
                if not p.is_file() or "__pycache__" in p.parts or p.name.endswith(".bak"):
                    continue
                rel = p.relative_to(src_dir).as_posix()
                if rel == "manifest.json" and manifest_transform is not None:
                    data = json.loads(p.read_text(encoding="utf-8"))
                    data = manifest_transform(data)
                    zf.writestr(rel, json.dumps(data, ensure_ascii=False, indent=2))
                else:
                    zf.write(p, arcname=rel)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--direct-only", action="store_true", help="Build only the three GitHub download ZIPs")
    args = parser.parse_args(argv)
    # 1. All-in-One zip for website & GitHub users (unzip -> load extension/ -> double-click 1-click installer)
    aio_zip = DIST / f"Chat2Local-AllInOne-v{VERSION}.zip"
    with zipfile.ZipFile(aio_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in [
            "一键安装并开启自动连接.bat",
            "install_mac_linux.sh",
            "server/bridge_server.py",
            "server/ide_autoconfig.py",
            "server/mcp_queue.py",
            "server/mcp_stdio.py",
            "server/native_host.py",
            "server/install_host.py",
            "docs/IDE_DELEGATION_RULE.md",
            "README.md",
            "README_ZH.md",
            "docs/TUTORIAL_EN.md",
            "docs/TUTORIAL_ZH.md",
            "PROTOCOL.md",
            "LICENSE",
        ]:
            p = ROOT / rel
            if p.exists():
                zf.write(p, arcname=rel)
        for p in sorted((ROOT / "extension").rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".bak"):
                zf.write(p, arcname=f"extension/{p.relative_to(ROOT / 'extension').as_posix()}")

    # 2. Separate extension & server zips (for existing release structure)
    ext_zip = DIST / f"Chat2Local-extension-v{VERSION}.zip"
    srv_zip = DIST / f"Chat2Local-server-v{VERSION}.zip"
    zip_dir(ROOT / "extension", ext_zip)
    zip_dir(
        ROOT,
        srv_zip,
        include_files=[
            "一键安装并开启自动连接.bat",
            "install_mac_linux.sh",
            "server/bridge_server.py",
            "server/ide_autoconfig.py",
            "server/mcp_queue.py",
            "server/mcp_stdio.py",
            "server/native_host.py",
            "server/install_host.py",
            "docs/IDE_DELEGATION_RULE.md",
            "extension/selectors.default.json",
            "README.md",
            "README_ZH.md",
            "docs/TUTORIAL_EN.md",
            "docs/TUTORIAL_ZH.md",
            "PROTOCOL.md",
            "LICENSE",
        ],
    )

    for archive in (aio_zip, ext_zip, srv_zip):
        print(f"BUILT: {archive.relative_to(ROOT)} ({archive.stat().st_size:,} bytes)")
    if args.direct_only:
        return

    STORE.mkdir(parents=True, exist_ok=True)
    # 3. Chrome Web Store / Edge Add-ons zip (strip unpacked "key" field as required by stores)
    store_zip = STORE / f"Chat2Local-v{VERSION}-Store.zip"
    zip_dir(ROOT / "extension", store_zip, manifest_transform=lambda d: {k: v for k, v in d.items() if k != "key"})

    # 4. Firefox AMO zip (strip "key", add gecko id & background scripts)
    def to_firefox(d: dict) -> dict:
        out = {k: v for k, v in d.items() if k != "key"}
        out["background"] = {"scripts": ["background.js"]}
        out["browser_specific_settings"] = {
            "gecko": {
                "id": "chat2local@crypto-winter.xyz",
                "strict_min_version": "142.0",
                "data_collection_permissions": {"required": ["none"]},
            }
        }
        return out

    ff_zip = STORE / f"Chat2Local-v{VERSION}-Firefox.zip"
    zip_dir(ROOT / "extension", ff_zip, manifest_transform=to_firefox)

    for z in (store_zip, ff_zip):
        print(f"BUILT: {z.relative_to(ROOT)} ({z.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()

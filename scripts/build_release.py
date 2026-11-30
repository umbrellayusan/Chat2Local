"""Build GitHub Release zip archives for Chat2Local."""

from pathlib import Path
import zipfile

VERSION = "1.0.1"
ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
DIST.mkdir(parents=True, exist_ok=True)


def zip_dir(src_dir: Path, out_zip: Path, include_files: list[str] | None = None):
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if include_files:
            for rel in include_files:
                p = src_dir / rel
                if p.exists():
                    zf.write(p, arcname=rel)
        else:
            for p in sorted(src_dir.rglob("*")):
                if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".bak"):
                    zf.write(p, arcname=p.relative_to(src_dir))


def main():
    ext_zip = DIST / f"Chat2Local-extension-v{VERSION}.zip"
    srv_zip = DIST / f"Chat2Local-server-v{VERSION}.zip"
    zip_dir(ROOT / "extension", ext_zip)
    zip_dir(
        ROOT,
        srv_zip,
        include_files=[
            "server/bridge_server.py",
            "extension/selectors.default.json",
            "README.md",
            "README_ZH.md",
            "docs/TUTORIAL_EN.md",
            "docs/TUTORIAL_ZH.md",
            "PROTOCOL.md",
            "LICENSE",
        ],
    )
    print(f"BUILT: {ext_zip.name} ({ext_zip.stat().st_size} bytes)")
    print(f"BUILT: {srv_zip.name} ({srv_zip.stat().st_size} bytes)")


if __name__ == "__main__":
    main()

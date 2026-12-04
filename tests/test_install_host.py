import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from server import install_host as ih

STORE_CHROME = "a" * 32
STORE_EDGE = "b" * 16 + "c" * 16
OTHER = "d" * 32


def write_prefs(profile: Path, fname: str, settings: dict) -> None:
    profile.mkdir(parents=True, exist_ok=True)
    (profile / fname).write_text(json.dumps({"extensions": {"settings": settings}}), encoding="utf-8")


class InstallHostDiscoveryTests(unittest.TestCase):
    def test_store_ids_from_every_browser_profile_and_extension_folder(self):
        with TemporaryDirectory() as tmp, patch.dict("os.environ", {"CHAT2LOCAL_EXT_IDS": ""}):
            chrome, edge = Path(tmp) / "chrome", Path(tmp) / "edge"
            write_prefs(chrome / "Default", "Preferences", {
                STORE_CHROME: {"manifest": {"name": "Chat2Local (crypto-winter.xyz)"}},
                OTHER: {"manifest": {"name": "Some Other Extension"}},
                "not-an-id": {"manifest": {"name": "Chat2Local"}},
            })
            write_prefs(chrome / "Profile 2", "Secure Preferences", {"e" * 32: {"path": "C:/x/chat2local/extension"}})
            # Edge store install: only the on-disk manifest names the extension
            ver = edge / "Default" / "Extensions" / STORE_EDGE / "1.1.0_0"
            ver.mkdir(parents=True)
            (ver / "manifest.json").write_text(json.dumps({"name": "Chat2Local (crypto-winter.xyz)"}), encoding="utf-8")
            junk = edge / "Default" / "Extensions" / OTHER / "1.0_0"
            junk.mkdir(parents=True)
            (junk / "manifest.json").write_text(json.dumps({"name": "Unrelated"}), encoding="utf-8")

            ids = ih.discover_installed_chromium_ext_ids([chrome, edge])

            self.assertIn(ih.FIXED_UNPACKED_EXT_ID, ids)
            for expected in (STORE_CHROME, STORE_EDGE, "e" * 32):
                self.assertIn(expected, ids)
            self.assertNotIn(OTHER, ids)
            self.assertNotIn("not-an-id", ids)
            self.assertTrue(all(ih.is_chromium_ext_id(i) for i in ids))

    def test_env_and_manifest_allowed_origins(self):
        with TemporaryDirectory() as tmp, patch.dict("os.environ", {"CHAT2LOCAL_EXT_IDS": f"{STORE_CHROME}; bad"}):
            ids = ih.discover_installed_chromium_ext_ids([])
            self.assertIn(STORE_CHROME, ids)
            self.assertNotIn("bad", ids)
            home = Path(tmp) / "home"
            bin_dir = home / "bin"
            bin_dir.mkdir(parents=True)
            with patch.object(ih, "default_chromium_roots", return_value=[]):
                chromium_json, firefox_json = ih.write_native_wrappers(home, bin_dir, [STORE_EDGE])
            origins = json.loads(chromium_json.read_text(encoding="utf-8"))["allowed_origins"]
            self.assertIn(f"chrome-extension://{STORE_CHROME}/", origins)
            self.assertIn(f"chrome-extension://{STORE_EDGE}/", origins)
            self.assertIn(f"chrome-extension://{ih.FIXED_UNPACKED_EXT_ID}/", origins)
            self.assertEqual(json.loads(firefox_json.read_text(encoding="utf-8"))["allowed_extensions"], [ih.FIREFOX_ADDON_ID])


if __name__ == "__main__":
    unittest.main()

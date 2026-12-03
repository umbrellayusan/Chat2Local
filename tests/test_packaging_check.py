from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from packaging_check import main, parse_project, parse_scaffold_toml, validate_project, validate_wheel

HERE = Path(__file__).resolve().parents[1]
TOML_TEXT = (HERE / "pyproject.toml").read_text(encoding="utf-8")


class PackagingTests(unittest.TestCase):
    def test_metadata_and_python310_parser(self):
        document = parse_project(TOML_TEXT)
        self.assertEqual(parse_scaffold_toml(TOML_TEXT), document)
        self.assertEqual(validate_project(document), "1.1.0")

    def test_rejects_dependencies_and_dynamic_metadata(self):
        for key, value in (
            ("dependencies", ["requests"]), ("dynamic", ["dependencies"]),
            ("optional-dependencies", {"extras": []}), ("requires-python", ">=3.11"),
        ):
            with self.subTest(field=key):
                document = deepcopy(parse_project(TOML_TEXT))
                document["project"][key] = value
                with self.assertRaises(ValueError):
                    validate_project(document)

    def test_parser_rejects_invalid_toml(self):
        bad_values = [
            "[project]\ndependencies = [",
            "[project]\ndependencies = []\ndependencies = [\"requests\"]",
            "[project]\ndependencies = [\"requests\" \"pytest\"]",
            "[project]\n[project]",
        ]
        for document in bad_values:
            with self.subTest(document=document), self.assertRaises(ValueError):
                parse_scaffold_toml(document)

    def test_cli_reports_success_and_error(self):
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(main([str(HERE / "pyproject.toml")]), 0)
        self.assertIn("zero runtime dependencies", out.getvalue())
        with TemporaryDirectory() as tmp, redirect_stderr(StringIO()):
            malformed = Path(tmp) / "broken.toml"
            malformed.write_text("[project", encoding="utf-8")
            self.assertEqual(main([str(malformed)]), 1)

    def test_wheel_rejects_missing_entry_point(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.whl"
            dist_info = "crypto_winter_chat2local-1.1.0.dist-info/"
            with ZipFile(path, "w") as wheel:
                wheel.writestr(dist_info + "METADATA", "Name: crypto-winter-chat2local\n"
                               "Version: 1.1.0\nRequires-Python: >=3.10\nLicense-Expression: MIT\n")
                wheel.writestr(dist_info + "entry_points.txt", "[console_scripts]\nother = other:main\n")
            with self.assertRaisesRegex(ValueError, "entry point"):
                validate_wheel(path, "1.1.0")


if __name__ == "__main__":
    unittest.main()

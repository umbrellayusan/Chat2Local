"""Validate the Chat2Local release scaffold and optionally inspect its built wheel."""

import argparse
import configparser
from email import policy
from email.parser import BytesParser
from pathlib import Path
import re
import sys
from zipfile import BadZipFile, ZipFile

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    tomllib = None

NAME = "crypto-winter-chat2local"
ENTRY = "chat2local.cli:main"
TABLE = re.compile(r"\[([A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*)\]")
ASSIGNMENT = re.compile(r'([A-Za-z0-9_-]+|"[A-Za-z0-9_.-]+")\s*=\s*(.+)', re.S)
QUOTED = r'"[^"\\\x00-\x1f\x7f]*"'
STRING_LIST = re.compile(r'\[\s*(?:' + QUOTED + r'\s*(?:,\s*' + QUOTED + r'\s*)*,?\s*)?\]')


def parse_scaffold_toml(text):
    """Parse the kit's strings, string arrays, flags and tables on Python 3.10."""
    document = {}
    table = document
    defined = set()
    pending = ""
    for raw_line in text.split("\n"):
        parts = raw_line.removesuffix("\r").split('"')
        for index in range(0, len(parts), 2):
            if "#" in parts[index]:
                parts[index:] = [parts[index].split("#", 1)[0]]
                break
        line = '"'.join(parts).strip(" \t")
        if not line:
            continue
        if pending:
            pending += "\n" + line
            if not line.endswith("]"):
                continue
            line, pending = pending, ""
        header = TABLE.fullmatch(line)
        if header:
            name = header[1]
            if name in defined:
                raise ValueError("Duplicate TOML table.")
            defined.add(name)
            table = document
            for part in name.split("."):
                table = table.setdefault(part, {})
                if not isinstance(table, dict):
                    raise ValueError("TOML table conflicts with a value.")
            continue
        assignment = ASSIGNMENT.fullmatch(line)
        if not assignment:
            raise ValueError("Unsupported or malformed TOML assignment.")
        key, value = assignment[1].strip('"'), assignment[2]
        if key in table:
            raise ValueError("Duplicate TOML key.")
        if value.startswith("[") and not value.endswith("]"):
            pending = line
            continue
        if re.fullmatch(QUOTED, value):
            table[key] = value[1:-1]
        elif STRING_LIST.fullmatch(value):
            table[key] = [match[1:-1] for match in re.findall(QUOTED, value)]
        elif value in ("true", "false"):
            table[key] = value == "true"
        else:
            raise ValueError("Unsupported or malformed TOML value.")
    if pending:
        raise ValueError("Unterminated TOML array.")
    return document


def parse_project(text):
    return tomllib.loads(text) if tomllib else parse_scaffold_toml(text)


def validate_project(document):
    project = document.get("project")
    if not isinstance(project, dict):
        raise ValueError("Missing [project] table.")
    requirements = {
        "name": NAME,
        "dependencies": [],
        "requires-python": ">=3.10",
        "license": "MIT",
        "license-files": ["LICENSE"],
        "readme": "README_PYPI.md",
    }
    for key, expected in requirements.items():
        if project.get(key) != expected:
            raise ValueError(f"Unexpected project.{key} value.")
    if any(key in project for key in ("dynamic", "optional-dependencies")):
        raise ValueError("Use static metadata and omit optional dependencies.")
    if project.get("scripts") != {"chat2local": ENTRY}:
        raise ValueError("Invalid chat2local console entry point.")
    version = project.get("version")
    if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+(?:(?:a|b|rc)\d+|\.post\d+|\.dev\d+)?", version):
        raise ValueError("Use an explicit release version.")
    build = document.get("build-system")
    if not isinstance(build, dict) or build.get("build-backend") != "setuptools.build_meta":
        raise ValueError("Missing setuptools PEP 517 build backend.")
    tools = document.get("tool", {})
    setuptools = tools.get("setuptools", {}) if isinstance(tools, dict) else {}
    if not isinstance(setuptools, dict) or setuptools.get("packages") != ["chat2local", "chat2local._sandbox", "chat2local.extension"]:
        raise ValueError("Unexpected wheel package layout.")
    if setuptools.get("package-dir") != {"chat2local._sandbox": "server", "chat2local.extension": "extension"}:
        raise ValueError("The sandbox and default selector asset must use the upstream directories.")
    if setuptools.get("package-data") != {"chat2local.extension": ["selectors.default.json"]}:
        raise ValueError("Bundle the upstream default selector configuration.")
    if build.get("requires") != ["setuptools>=77"]:
        raise ValueError("Expected setuptools as the only build requirement.")
    return version


def validate_wheel(path, version):
    with ZipFile(path) as wheel:
        names = set(wheel.namelist())
        metadata_files = [name for name in names if name.endswith(".dist-info/METADATA")]
        if len(metadata_files) != 1:
            raise ValueError("Expected one wheel metadata file.")
        metadata_file = metadata_files[0]
        dist_info = metadata_file.removesuffix("METADATA")
        metadata = BytesParser(policy=policy.default).parsebytes(wheel.read(metadata_file))
        if (metadata["Name"] != NAME or metadata["Version"] != version
                or metadata["Requires-Python"] != ">=3.10" or metadata["License-Expression"] != "MIT"):
            raise ValueError("Wheel metadata does not match the scaffold.")
        if metadata.get_all("Requires-Dist"):
            raise ValueError("Wheel declares runtime dependencies.")
        entry_points = configparser.ConfigParser(interpolation=None)
        entry_points.read_string(wheel.read(dist_info + "entry_points.txt").decode())
        if not entry_points.has_section("console_scripts") or dict(entry_points["console_scripts"]) != {"chat2local": ENTRY}:
            raise ValueError("Wheel is missing the expected entry point.")
        expected = {"chat2local/cli.py", "chat2local/_sandbox/bridge_server.py",
                    "chat2local/_sandbox/install_host.py", "chat2local/_sandbox/native_host.py", "chat2local/extension/selectors.default.json", dist_info + "licenses/LICENSE"}
        if not expected.issubset(names):
            raise ValueError("Wheel is missing the CLI, sandbox, native installer, selector configuration or license.")
        if any(not name.startswith(("chat2local/", dist_info)) for name in names):
            raise ValueError("Wheel includes files outside the intended Python package.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pyproject", nargs="?", type=Path, default=Path(__file__).with_name("pyproject.toml"))
    parser.add_argument("--wheel", type=Path)
    args = parser.parse_args(argv)
    try:
        version = validate_project(parse_project(args.pyproject.read_text(encoding="utf-8")))
        if args.wheel:
            validate_wheel(args.wheel, version)
    except (OSError, ValueError, KeyError, BadZipFile, configparser.Error) as error:
        print(f"Packaging check failed: {error}", file=sys.stderr)
        return 1
    print("Packaging metadata and zero runtime dependencies verified." if not args.wheel
          else "Packaging metadata, wheel entry point and zero runtime dependencies verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

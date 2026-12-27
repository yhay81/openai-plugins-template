#!/usr/bin/env python3
"""Create, validate and package ChatGPT and Codex plugins. Requires Python 3.11+."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

try:
    from validation import LISTING_URLS, read_object, validate_package
except ModuleNotFoundError as exc:
    sys.exit(
        f"Missing {exc.name}. Activate your virtual environment and run: python3 -m pip install -r requirements.txt"
    )

ROOT = Path(__file__).resolve().parents[1]
CATALOG = Path(".agents/plugins/marketplace.json")
SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
DRAFT = "<!-- DRAFT -->"
POLICY = {"installation": "AVAILABLE", "authentication": "ON_INSTALL"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def slug(value):
    require(
        isinstance(value, str) and len(value) <= 64 and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value),
        f"Use lowercase letters, digits and single hyphens, up to 64 characters: {value!r}",
    )
    return value


def line(value, field):
    require(
        isinstance(value, str) and value.strip() and "\n" not in value and "\r" not in value,
        f"{field} must be a non-empty, single-line string",
    )
    return value.strip()


def version(value, name):
    parts = str(value).split(".")
    require(
        len(parts) == 3 and all(re.fullmatch("0|[1-9][0-9]*", p) for p in parts),
        f"{name}: expected a version like 0.1.0",
    )
    return tuple(map(int, parts))


def save(path, obj):
    data = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        target = Path(tmp) / path.name
        target.write_text(data, encoding="utf-8", newline="\n")
        target.replace(path)


def package_files(folder):
    """Reject unexpected files instead of silently changing the Git and ZIP contents."""
    files = []
    seen = set()
    require(folder.is_dir() and not folder.is_symlink(), f"Expected a regular directory: {folder}")
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder).as_posix()
        require(not p.is_symlink(), f"Cannot ship a symlink: {p}")
        require(rel.casefold() not in seen, f"Case-insensitive path collision: {p}")
        seen.add(rel.casefold())
        require(
            not any(c in rel for c in "\\:\r\n")
            and (not p.name.startswith(".") or rel == ".app.json")
            and p.name.lower()
            not in {"__pycache__", "node_modules", "credentials.json", "id_rsa", "id_ed25519"}
            and p.suffix.lower() not in {".pem", ".key", ".pfx", ".p12", ".pyc", ".zip"},
            f"Check this file before packaging it: {p}",
        )
        if p.is_dir():
            continue
        require(p.is_file(), f"Expected a regular file: {p}")
        files.append(p)
    return files


def check_endpoint(url, path):
    host = (urlsplit(url).hostname or "").rstrip(".")
    placeholders = ("example.com", "example.org", "example.net", "example", "invalid")
    require(
        not any(host == domain or host.endswith("." + domain) for domain in placeholders),
        f"{path}: replace the example URL before distribution",
    )


def release_checks(folder):
    """Keep the supplied integration placeholders out of the release catalog."""
    app = folder / ".app.json"
    if app.is_file():
        for ref in read_object(app)["apps"].values():
            require("replace_me" not in ref["id"], f"{app}: replace the sample app ID before registration")
    mcp = folder / "mcp.json"
    if mcp.is_file():
        for server in read_object(mcp)["mcpServers"].values():
            if server["type"] == "stdio":
                continue
            auth = server.get("extensions", {}).get("com.openai", {}).get("auth", {})
            client = auth.get("client", {})
            require(
                isinstance(client, dict) and client.get("clientId") != "replace-me",
                f"{mcp}: replace the sample OAuth client ID",
            )
            check_endpoint(server["url"], mcp)
            for key in ("authorizationUrl", "tokenUrl", "registrationUrl"):
                if key in auth:
                    check_endpoint(auth[key], mcp)


def inspect_plugin(name, *, public=False, release=False):
    folder = ROOT / "plugins" / slug(name)
    require(not folder.parent.is_symlink(), "plugins must not be a symlink")
    files = package_files(folder)
    manifest = validate_package(folder, public=public)
    require(manifest["name"] == name, f"{folder}: plugin name must match the directory")
    version(manifest.get("version"), name)
    if release or public:
        release_checks(folder)
    if public:
        ui = manifest["extensions"]["com.openai"]["interface"]
        for key in LISTING_URLS:
            if key in ui:
                check_endpoint(ui[key], key)
    return manifest["version"], folder, files


def validate(catalog, *, public=False):
    slug(catalog.get("name"))
    line(catalog["interface"]["displayName"], "interface.displayName")
    entries = catalog.get("plugins")
    require(isinstance(entries, list) and entries, "Register at least one plugin")
    packages = {}
    for entry in entries:
        name = slug(entry["name"])
        require(name not in packages, f"Duplicate plugin: {name}")
        expected = {"source": "local", "path": f"./plugins/{name}"}
        require(entry.get("source") == expected, f"{name}: expected source {expected}")
        policy = entry["policy"]
        require(
            policy["installation"] in ("AVAILABLE", "INSTALLED_BY_DEFAULT", "NOT_AVAILABLE")
            and policy["authentication"] in ("ON_INSTALL", "ON_USE"),
            f"{name}: invalid policy",
        )
        line(entry["category"], f"{name}.category")
        packages[name] = inspect_plugin(name, public=public, release=True)
    return packages


def check_versions(packages, base):
    """Require a version increase when a previously registered package changes."""

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True)

    commit = git("rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}").strip()
    if not git("ls-tree", commit, "--", CATALOG.as_posix()):
        return
    previous = json.loads(git("show", f"{commit}:{CATALOG.as_posix()}"))
    old_names = {entry["name"] for entry in previous["plugins"]}
    for name in old_names & packages.keys():
        path = f"plugins/{name}"
        if git("diff", "--name-only", commit, "--", path):
            old = json.loads(git("show", f"{commit}:{path}/plugin.json"))["version"]
            current = packages[name][0]
            require(
                version(current, name) > version(old, name),
                f"{name}: content changed. Increase version above {old}",
            )


def check_tracked(packages):
    if not (ROOT / ".git").exists():
        print("Warning: no Git checkout. Skipping the tracked-file check.", file=sys.stderr)
        return
    listed = subprocess.check_output(["git", "ls-files", "-z", "--", "plugins"], cwd=ROOT)
    tracked = set(listed.decode("utf-8").split("\0"))
    for _, _, files in packages.values():
        for path in files:
            rel = path.relative_to(ROOT).as_posix()
            require(rel in tracked, f"Untracked file. Review it and use git add before building: {rel}")


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def archive_previous(dist, staged):
    # Only archive previous outputs that still match their checksums.
    previous = dist / "SHA256SUMS"
    require(not previous.is_symlink(), "SHA256SUMS must not be a symlink")
    sums = previous.read_text(encoding="ascii").splitlines() if previous.is_file() else []
    old = []
    for path in dist.glob("*.zip"):
        require(
            not path.is_symlink() and path.is_file() and f"{checksum(path)}  {path.name}" in sums,
            f"Move this unknown or modified ZIP outside dist first: {path}",
        )
        if not (staged / path.name).exists() or checksum(path) != checksum(staged / path.name):
            old.append(path)
    if old:
        history = dist / "old"
        require(not history.is_symlink(), "dist/old must not be a symlink")
        history.mkdir(exist_ok=True)
        target = Path(tempfile.mkdtemp(dir=history, prefix="build-"))
        for path in old:
            path.rename(target / path.name)


def build(packages):
    check_tracked(packages)
    dist = ROOT / "dist"
    require(not dist.is_symlink(), "dist must not be a symlink")
    dist.mkdir(exist_ok=True)
    sums = []
    with tempfile.TemporaryDirectory(dir=dist) as tmp:
        for name, (number, folder, files) in sorted(packages.items()):
            archive = Path(tmp) / f"{name}-{number}.zip"
            with zipfile.ZipFile(archive, "w") as output:
                for path in files:
                    info = zipfile.ZipInfo(path.relative_to(folder).as_posix(), (1980, 1, 1, 0, 0, 0))
                    info.create_system = 3
                    info.external_attr = 0o100644 << 16
                    output.writestr(info, path.read_bytes())
            sums.append(f"{checksum(archive)}  {archive.name}\n")
        (Path(tmp) / "SHA256SUMS").write_text("".join(sums), encoding="ascii", newline="\n")
        archive_previous(dist, Path(tmp))
        for file in sorted(Path(tmp).iterdir()):
            file.replace(dist / file.name)
            print(f"dist/{file.name}")


def scaffold(args, catalog):
    name = slug(args.name)
    parent = ROOT / "plugins"
    require(not parent.is_symlink(), "plugins must not be a symlink")
    parent.mkdir(exist_ok=True)
    target = parent / name
    require(not target.exists() and not target.is_symlink(), f"Already exists: {target}")
    author = line(args.author or catalog["interface"]["displayName"], "author")
    title = line(args.display_name or name, "display name")
    require(len(title) <= 30, "Choose a --display-name of at most 30 characters")

    # Assemble in a sibling directory so a failed copy never leaves a partial plugin.
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        folder = Path(tmp) / name
        if args.source:
            _, source, _ = inspect_plugin(args.source)
            shutil.copytree(source, folder)
            manifest = read_object(folder / "plugin.json")
            for field in ("homepage", "repository"):
                manifest.pop(field, None)
        else:
            description = line(args.description, "--description")
            skill = folder / "skills" / name / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text(
                f"---\nname: {json.dumps(name)}\ndescription: {json.dumps(description, ensure_ascii=False)}\n---\n\n"
                f"{DRAFT}\nDescribe the required input, steps, output and how to handle missing details.\n",
                encoding="utf-8",
                newline="\n",
            )
            manifest = {"$schema": SCHEMA}
        manifest.update(name=name, version="0.1.0", author={"name": author})
        interface = (
            manifest.setdefault("extensions", {}).setdefault("com.openai", {}).setdefault("interface", {})
        )
        interface.update(displayName=title, developerName=author)
        interface.setdefault("category", "Productivity")
        interface.setdefault("capabilities", ["Read"])
        if args.description is not None:
            description = line(args.description, "--description")
            manifest["description"] = description
            interface["shortDescription"] = description[:30].strip()
            interface["longDescription"] = description
        save(folder / "plugin.json", manifest)
        folder.rename(target)
    print(f"Created {target.relative_to(ROOT)} (unregistered).")
    if args.source:
        print("Review inherited skills, permissions, assets and configuration before registering.")
    else:
        print(f"Replace the {DRAFT} block in skills/{name}/SKILL.md with your instructions.")
    print(f"Next: python3 tools/marketplace.py check {name}")


def folders():
    return sorted(p.name for p in (ROOT / "plugins").iterdir() if p.is_dir())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="List local folders and registration status")
    init = commands.add_parser("init", help="Set the marketplace ID and title")
    init.add_argument("name")
    init.add_argument("--display-name")
    new = commands.add_parser("new", help="Start a draft or copy a reviewed plugin")
    new.add_argument("name")
    new.add_argument("--description", help="Required unless copying a plugin")
    new.add_argument(
        "--from", dest="source", metavar="PLUGIN", help="Copy a local plugin as a starting point"
    )
    new.add_argument("--display-name")
    new.add_argument("--author")
    commands.add_parser("register", help="Add a package to the release catalog").add_argument("name")
    commands.add_parser("unregister", help="Remove a catalog entry and keep the files").add_argument("name")
    check = commands.add_parser("check", help="Validate registered plugins, or specific local folders")
    check.add_argument(
        "names", metavar="PLUGIN", nargs="*", help="Local folder names, including unregistered examples"
    )
    check.add_argument(
        "--all", action="store_true", help="Also check every unregistered folder, including drafts"
    )
    check.add_argument("--base", help="Compare registered versions with this Git reference")
    check.add_argument(
        "--public", action="store_true", help="Also check public directory submission metadata"
    )
    commands.add_parser("build", help="Verify registered plugins and produce ZIP files and SHA256SUMS")
    args = parser.parse_args()

    path = ROOT / CATALOG
    require(path.resolve() == path, "The catalog path must not contain symlinks")
    require(not (ROOT / "plugins").is_symlink(), "plugins must not be a symlink")
    catalog = read_object(path)
    entries = catalog["plugins"]
    require(isinstance(entries, list), "Expected a plugins array")
    registered = {slug(entry["name"]) for entry in entries}

    if args.command == "list":
        for name in folders():
            print(f"{'registered' if name in registered else 'local':10}  {name}")
        return
    if args.command == "new":
        scaffold(args, catalog)
        return
    if args.command == "init":
        catalog["name"] = slug(args.name)
        catalog["interface"]["displayName"] = line(args.display_name or args.name, "display name")
    elif args.command == "register":
        name = slug(args.name)
        _, folder, _ = inspect_plugin(name, release=True)
        metadata = read_object(folder / "plugin.json").get("extensions", {}).get("com.openai", {})
        entries.append(
            {
                "name": name,
                "source": {"source": "local", "path": f"./plugins/{name}"},
                "policy": POLICY,
                "category": metadata.get("interface", {}).get("category", "Productivity"),
            }
        )
    elif args.command == "unregister":
        require(args.name in registered, "Plugin is not registered")
        catalog["plugins"] = [e for e in entries if e["name"] != args.name]

    if args.command == "check" and args.names:
        require(not args.all and not args.base, "Use --all or --base without individual plugin names")
        packages = {n: inspect_plugin(n, public=args.public, release=n in registered) for n in args.names}
    else:
        packages = validate(catalog, public=getattr(args, "public", False))
        if args.command == "check":
            if args.base:
                check_versions(packages, args.base)
            if args.all:
                for name in folders():
                    if name not in packages:
                        packages[name] = inspect_plugin(name, public=args.public)
    if args.command in ("init", "register", "unregister"):
        save(path, catalog)
    elif args.command == "build":
        build(packages)
    for name, (number, _, files) in packages.items():
        source = catalog["name"] if args.command != "check" or name in registered else "local"
        print(f"OK  {name}@{source}  {number}  ({len(files)} files)")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, TypeError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Error: {exc}")

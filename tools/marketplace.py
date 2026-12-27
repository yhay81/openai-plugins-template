#!/usr/bin/env python3
"""同じリポジトリにあるチーム用プラグインの作成、検査、配布。Python 3.11+。"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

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
        f"名前には英小文字、数字、単語を区切るハイフンを使ってください（64文字以内）: {value!r}",
    )
    return value


def line(value, field):
    require(
        isinstance(value, str) and value.strip() and "\n" not in value and "\r" not in value,
        f"{field} に空でない1行の文字列が必要です",
    )
    return value.strip()


def version(value, name):
    parts = str(value).split(".")
    require(
        len(parts) == 3 and all(re.fullmatch("0|[1-9][0-9]*", p) for p in parts),
        f"{name} の version は 0.1.0 のように指定してください",
    )
    return tuple(map(int, parts))


def read_object(path):
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: {exc}") from exc
    require(isinstance(obj, dict), f"{path} は JSON オブジェクトにしてください")
    return obj


def save(path, obj):
    data = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        target = Path(tmp) / path.name
        target.write_text(data, encoding="utf-8", newline="\n")
        target.replace(path)


def check_skill(path):
    # このテンプレートでは、機械的に検査できる2項目の短いヘッダーを使う。
    lines = path.read_text(encoding="utf-8").splitlines()
    require(
        len(lines) >= 5 and lines[0] == lines[3] == "---",
        f"{path}: 先頭に --- で囲んだ name と description が必要です",
    )
    fields = {}
    for raw in lines[1:3]:
        key, sep, val = raw.partition(": ")
        require(sep and key in ("name", "description"), f"{path}: ヘッダーを確認してください")
        val = val.strip()
        if val.startswith('"'):
            val = json.loads(val)
        else:
            require(
                val
                and val[0].isalpha()
                and not val.endswith(":")
                and val.casefold() not in {"yes", "no", "true", "false", "on", "off", "null"}
                and ": " not in val
                and " #" not in val,
                f"{path}: 複雑な値は JSON の二重引用符で囲んでください",
            )
        fields[key] = line(val, str(path))
    require(
        fields.get("name") == slug(path.parent.name) and "description" in fields,
        f"{path}: name はフォルダ名と同じにし、description を指定してください",
    )
    body = "\n".join(lines[4:])
    require(body.strip() and DRAFT not in body, f"{path}: 本文を仕上げ、{DRAFT} を消してください")


def package_files(folder):
    """同期されるツリーと配布用 ZIP の差を小さくする。除外対象は黙って捨てない。"""
    files = []
    seen = set()
    require(folder.is_dir() and not folder.is_symlink(), f"通常のディレクトリが必要です: {folder}")
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder).as_posix()
        require(not p.is_symlink(), f"シンボリックリンクは配布できません: {p}")
        require(rel.casefold() not in seen, f"大文字小文字だけが異なるパスです: {p}")
        seen.add(rel.casefold())
        require(
            not any(c in rel for c in "\\:\r\n")
            and (not p.name.startswith(".") or rel == ".app.json")
            and p.name.lower()
            not in {"__pycache__", "node_modules", "credentials.json", "id_rsa", "id_ed25519"}
            and p.suffix.lower() not in {".pem", ".key", ".pfx", ".p12", ".pyc", ".zip"},
            f"配布に適さない名前です。内容を確認してください: {p}",
        )
        if p.is_dir():
            continue
        require(p.is_file(), f"通常のファイルが必要です: {p}")
        if rel in {"mcp.json", ".app.json"}:
            read_object(p)
        files.append(p)
    return files


def validate(catalog):
    slug(catalog.get("name"))
    line(catalog["interface"]["displayName"], "interface.displayName")
    entries = catalog.get("plugins")
    require(isinstance(entries, list) and entries, "配布するプラグインを1件以上登録してください")
    require(not (ROOT / "plugins").is_symlink(), "plugins にリンクは使えません")
    packages = {}
    for entry in entries:
        name = slug(entry["name"])
        require(name not in packages, f"{name} が重複しています")
        expected = {"source": "local", "path": f"./plugins/{name}"}
        require(entry.get("source") == expected, f"{name}: source は {expected} にしてください")
        policy = entry["policy"]
        require(
            policy["installation"] in ("AVAILABLE", "INSTALLED_BY_DEFAULT", "NOT_AVAILABLE")
            and policy["authentication"] in ("ON_INSTALL", "ON_USE"),
            f"{name}: policy が不正です",
        )
        line(entry["category"], f"{name}.category")
        folder = ROOT / "plugins" / name
        files = package_files(folder)
        manifest = read_object(folder / "plugin.json")
        require(
            manifest.get("$schema") == SCHEMA and manifest.get("name") == name,
            f"{name}/plugin.json の $schema と name を確認してください",
        )
        version(manifest.get("version"), name)
        line(manifest.get("description"), f"{name}.description")
        line(manifest["author"]["name"], f"{name}.author.name")
        skills = sorted((folder / "skills").glob("*"))
        require(skills, f"{name}: skills/<name>/SKILL.md が必要です")
        for skill in skills:
            check_skill(skill / "SKILL.md")
        packages[name] = (manifest["version"], folder, files)
    return packages


def check_versions(packages, base):
    """PR のベースに存在した配布対象が変わったら、版の引き上げを求める。"""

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
                f"{name}: 内容が変わったため version を {old} より上げてください",
            )


def check_tracked(packages):
    if not (ROOT / ".git").exists():
        print("注意: Git 管理外です。未追跡ファイルの検査は省略します。", file=sys.stderr)
        return
    listed = subprocess.check_output(["git", "ls-files", "-z", "--", "plugins"], cwd=ROOT)
    tracked = set(listed.decode("utf-8").split("\0"))
    for _, _, files in packages.values():
        for path in files:
            rel = path.relative_to(ROOT).as_posix()
            require(
                rel in tracked, f"未追跡ファイルです。配布対象を確認してから git add してください: {rel}"
            )


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def archive_previous(dist, staged):
    # 前のビルドと一致する旧版だけを退避する。無関係な ZIP や編集された ZIP は触らない。
    previous = dist / "SHA256SUMS"
    require(not previous.is_symlink(), "SHA256SUMS にリンクは使えません")
    sums = previous.read_text(encoding="ascii").splitlines() if previous.is_file() else []
    old = []
    for path in dist.glob("*.zip"):
        require(
            not path.is_symlink() and path.is_file() and f"{checksum(path)}  {path.name}" in sums,
            f"生成元を確認できない ZIP です。別の場所に移動してください: {path}",
        )
        if not (staged / path.name).exists() or checksum(path) != checksum(staged / path.name):
            old.append(path)
    if old:
        history = dist / "old"
        require(not history.is_symlink(), "dist/old にリンクは使えません")
        history.mkdir(exist_ok=True)
        target = Path(tempfile.mkdtemp(dir=history, prefix="build-"))
        for path in old:
            path.rename(target / path.name)


def build(packages):
    check_tracked(packages)
    dist = ROOT / "dist"
    require(not dist.is_symlink(), "dist にリンクは使えません")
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
    title = line(args.display_name or name, "表示名")
    description = line(args.description, "説明")
    author = line(args.author or catalog["interface"]["displayName"], "作成者")
    parent = ROOT / "plugins"
    require(not parent.is_symlink(), "plugins にリンクは使えません")
    parent.mkdir(exist_ok=True)
    folder = parent / name
    folder.mkdir()  # 既存の下書きも上書きしない
    save(
        folder / "plugin.json",
        {
            "$schema": SCHEMA,
            "name": name,
            "version": "0.1.0",
            "description": description,
            "author": {"name": author},
            "extensions": {
                "com.openai": {
                    "interface": {
                        "displayName": title,
                        "shortDescription": description[:30],
                        "longDescription": description,
                        "developerName": author,
                        "category": "Productivity",
                        "capabilities": ["Read"],
                    }
                }
            },
        },
    )
    skill = folder / "skills" / name / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(
        f"---\nname: {json.dumps(name)}\ndescription: {json.dumps(description, ensure_ascii=False)}\n---\n\n"
        f"{DRAFT}\n必要な入力、実行手順、出力の形、判断できない場合の対応を書いてください。\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"下書き: {skill.relative_to(ROOT)}\n完成後に register {name} で登録してください。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="カタログの識別名と表示名を変更")
    init.add_argument("name")
    init.add_argument("--display-name")
    new = commands.add_parser("new", help="プラグインの下書きを作成")
    new.add_argument("name")
    new.add_argument("--description", required=True)
    new.add_argument("--display-name")
    new.add_argument("--author")
    commands.add_parser("register", help="カタログに追加").add_argument("name")
    commands.add_parser("unregister", help="ファイルを残してカタログから外す").add_argument("name")
    commands.add_parser("check", help="登録済みの内容を検査").add_argument(
        "--base", help="版を比較する Git の参照"
    )
    commands.add_parser("build", help="検査し、プラグインごとに ZIP を生成")
    args = parser.parse_args()

    path = ROOT / CATALOG
    require(path.resolve() == path, "カタログにリンクは使えません")
    catalog = read_object(path)
    if args.command == "new":
        scaffold(args, catalog)
        return
    if args.command == "init":
        catalog["name"] = slug(args.name)
        catalog["interface"]["displayName"] = line(args.display_name or args.name, "表示名")
    elif args.command == "register":
        name = slug(args.name)
        catalog["plugins"].append(
            {
                "name": name,
                "source": {"source": "local", "path": f"./plugins/{name}"},
                "policy": POLICY,
                "category": "Productivity",
            }
        )
    elif args.command == "unregister":
        entries = catalog["plugins"]
        catalog["plugins"] = [e for e in entries if e["name"] != args.name]
        require(len(catalog["plugins"]) < len(entries), "指定されたプラグインは未登録です")

    packages = validate(catalog)
    if args.command in ("init", "register", "unregister"):
        save(path, catalog)
    elif args.command == "check" and args.base:
        check_versions(packages, args.base)
    elif args.command == "build":
        build(packages)
    for name, (number, _, files) in packages.items():
        print(f"OK  {name}@{catalog['name']}  {number}  ({len(files)} files)")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, TypeError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(f"エラー: {exc}")

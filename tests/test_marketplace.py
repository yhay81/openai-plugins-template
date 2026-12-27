"""Exercise a fresh marketplace even after a team removes every sample."""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


class MarketplaceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        self.tool = self.root / "tools/marketplace.py"
        shutil.copytree(
            Path(__file__).resolve().parents[1] / "tools",
            self.tool.parent,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        self.catalog = self.root / ".agents/plugins/marketplace.json"
        self.catalog.parent.mkdir(parents=True)
        self.write_json(
            self.catalog,
            {
                "name": "team",
                "interface": {"displayName": "Team"},
                "plugins": [],
            },
        )
        self.folder = self.root / "plugins/report"
        self.manifest = self.folder / "plugin.json"
        self.skill = self.draft("report")
        self.finish(self.skill)
        self.cli("register", "report")
        self.dist = self.root / "dist"

    def cli(self, *args, fail=False):
        result = subprocess.run(
            [sys.executable, self.tool, *args],
            cwd=self.root.parent,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, int(fail), result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stderr if fail else result.stdout

    def git(self, *args):
        subprocess.run(
            [
                "git",
                "-c",
                "user.email=test@example.invalid",
                "-c",
                "user.name=Test",
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            cwd=self.root,
            check=True,
            capture_output=True,
        )

    @staticmethod
    def write_json(path, data):
        path.write_text(json.dumps(data), encoding="utf-8")

    def draft(self, name):
        self.cli("new", name, "--description", 'Display summary: "example" #1')
        return self.root / f"plugins/{name}/skills/{name}/SKILL.md"

    @staticmethod
    def finish(skill):
        header = skill.read_text(encoding="utf-8").split("<!-- DRAFT -->")[0]
        skill.write_text(header + "Summarize the supplied notes.\n", encoding="utf-8")

    def test_catalog_name_and_new_plugins(self):
        self.cli("init", "our-team", "--display-name", "Team Utilities")
        self.assertIn("report@our-team", self.cli("check"))
        other = self.draft("minutes")
        before = self.catalog.read_bytes()
        self.assertIn("DRAFT", self.cli("register", "minutes", fail=True))
        self.assertEqual(self.catalog.read_bytes(), before)
        self.cli("build")
        self.assertEqual(len(list(self.dist.glob("*.zip"))), 1)
        self.finish(other)
        self.cli("register", "minutes")
        self.cli("build")
        self.assertEqual(len(list(self.dist.glob("*.zip"))), 2)
        self.cli("unregister", "report")
        self.assertTrue(self.skill.exists())
        self.assertNotIn("report@", self.cli("check"))
        self.cli("build")
        self.assertFalse((self.dist / "report-0.1.0.zip").exists())
        self.assertTrue(list((self.dist / "old").rglob("report-0.1.0.zip")))
        self.cli("unregister", "minutes", fail=True)

    def test_no_overwrite_or_escape(self):
        before = self.skill.read_bytes()
        for name in ("report", "../evil", "a/b", "a--b", "bad@name", "x" * 65):
            with self.subTest(name=name):
                self.cli("new", name, "--description", "Example", fail=True)
        self.assertEqual(self.skill.read_bytes(), before)
        self.assertFalse((self.root / "evil").exists())
        self.cli("register", "report", fail=True)

    def test_catalog_cannot_escape_root(self):
        data = json.loads(self.catalog.read_bytes())
        data["plugins"][0]["source"]["path"] = "./plugins/../draft"
        self.write_json(self.catalog, data)
        self.cli("build", fail=True)
        self.assertFalse(self.dist.exists())

    def test_reject_bad_manifest(self):
        data = json.loads(self.manifest.read_bytes())
        for key, value in (
            ("version", "1.02.3"),
            ("version", "1.0"),
            ("name", "other"),
            ("description", ""),
            ("$schema", "wrong"),
        ):
            with self.subTest(field=key, value=value):
                self.write_json(self.manifest, {**data, key: value})
                self.cli("check", fail=True)

    def test_reject_bad_skill(self):
        for data in (
            "",
            "---\nname: wrong\ndescription: summary\n---\nbody",
            "---\nname: report\ndescription: summary\n---\n",
        ):
            self.skill.write_text(data, encoding="utf-8")
            self.cli("check", fail=True)
        self.skill.unlink()
        self.cli("check", fail=True)

    def test_refuse_sensitive_files_even_under_skills(self):
        for filename in (".env.local", "key.pem", "credentials.json", "id_ed25519"):
            with self.subTest(filename=filename):
                path = self.skill.parent / filename
                path.touch()
                self.cli("build", fail=True)
                path.unlink()
        self.assertFalse(self.dist.exists())

    def test_refuse_symlinks(self):
        try:
            (self.folder / "references").symlink_to(self.root, target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        self.cli("build", fail=True)
        self.assertFalse(self.dist.exists())

    def test_reproducible_single_plugin_zip(self):
        self.cli("build")
        archive = self.dist / "report-0.1.0.zip"
        before = archive.read_bytes()
        self.skill.touch()
        self.cli("build")
        self.assertEqual(before, archive.read_bytes())
        with zipfile.ZipFile(archive) as package:
            self.assertEqual(package.namelist(), ["plugin.json", "skills/report/SKILL.md"])
            self.assertEqual(package.read("plugin.json"), self.manifest.read_bytes())
            self.assertIsNone(package.testzip())
        self.assertEqual(
            (self.dist / "SHA256SUMS").read_text(encoding="ascii"),
            f"{hashlib.sha256(before).hexdigest()}  {archive.name}\n",
        )

    def test_version_must_increase_on_change(self):
        self.git("init", "-b", "main")
        self.git("add", ".")
        self.git("commit", "-m", "initial")
        self.cli("check", "--base", "HEAD")
        self.skill.write_text(self.skill.read_text(encoding="utf-8") + "Include a title.", encoding="utf-8")
        self.assertIn("version", self.cli("check", "--base", "HEAD", fail=True))
        data = json.loads(self.manifest.read_bytes())
        self.write_json(self.manifest, {**data, "version": "0.0.9"})
        self.cli("check", "--base", "HEAD", fail=True)
        self.write_json(self.manifest, {**data, "version": "0.1.1"})
        self.cli("check", "--base", "HEAD")

    def test_untracked_or_ignored_files_do_not_enter_release(self):
        self.git("init", "-b", "main")
        (self.root / ".gitignore").write_text("personal.txt\n", encoding="utf-8")
        self.git("add", ".")
        self.cli("build")
        for filename in ("personal.txt", "notes.txt"):
            path = self.folder / filename
            path.touch()
            self.assertIn(filename, self.cli("build", fail=True))
            path.unlink()

    def test_unknown_zip_is_not_removed(self):
        self.cli("build")
        extra = self.dist / "my-file.zip"
        extra.write_bytes(b"private")
        self.cli("build", fail=True)
        self.assertEqual(extra.read_bytes(), b"private")

    def test_reject_ambiguous_yaml(self):
        for desc in ("@team", "[list]", "title:", "no", "foo: text"):
            self.skill.write_text(
                f"---\nname: report\ndescription: {desc}\n---\nWrite a report.", encoding="utf-8"
            )
            self.cli("check", fail=True)

    def test_copy_is_independent_and_only_registered_plugins_ship(self):
        before = self.manifest.read_bytes()
        self.cli("new", "digest", "--from", "report", "--display-name", "Digest")
        local = self.root / "plugins/digest"
        data = json.loads((local / "plugin.json").read_bytes())
        self.assertEqual(data["name"], "digest")
        self.assertEqual(data["extensions"]["com.openai"]["interface"]["displayName"], "Digest")
        self.assertEqual(data["version"], "0.1.0")
        self.assertEqual(self.manifest.read_bytes(), before)
        self.assertIn("local       digest", self.cli("list"))
        self.assertIn("digest@local", self.cli("check", "digest"))
        self.assertIn("digest@local", self.cli("check", "--all"))
        self.cli("new", "danger", "--from", "../report", fail=True)
        self.cli("build")
        self.assertEqual([p.name for p in self.dist.glob("*.zip")], ["report-0.1.0.zip"])

    def test_preflight_and_registration_reject_placeholders(self):
        app = self.folder / ".app.json"
        self.write_json(app, {"apps": {"documents": {"id": "asdk_app_replace_me", "required": True}}})
        manifest = json.loads(self.manifest.read_bytes())
        manifest["extensions"]["com.openai"]["apps"] = "./.app.json"
        self.write_json(self.manifest, manifest)
        self.assertIn("replace", self.cli("build", fail=True))
        app.unlink()
        del manifest["extensions"]["com.openai"]["apps"]
        self.write_json(self.manifest, manifest)
        mcp = self.folder / "mcp.json"
        self.write_json(
            mcp,
            {
                "$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
                "mcpServers": {"example": {"type": "streamable-http", "url": "https://demo.example.com/mcp"}},
            },
        )
        self.assertIn("example URL", self.cli("check", fail=True))
        mcp.unlink()
        self.assertIn("logo", self.cli("check", "--public", fail=True))
        self.assertFalse(self.dist.exists())

    def test_new_generates_english_and_handles_complex_yaml(self):
        skill = self.draft("example")
        self.assertIn("Describe the required input", skill.read_text(encoding="utf-8"))
        self.assertIn("DRAFT", self.cli("check", "--all", fail=True))
        self.assertIn("report@team", self.cli("check"))
        self.finish(skill)
        self.cli("check", "example")
        self.cli("new", "blank", fail=True)
        self.assertFalse((self.root / "plugins/blank").exists())

    def test_catalog_rejects_duplicate_json_keys(self):
        self.catalog.write_text('{"name":"first","name":"second","plugins":[]}', encoding="utf-8")
        self.assertIn("duplicate", self.cli("check", fail=True).lower())

    def test_public_listing_rejects_example_urls(self):
        data = json.loads(self.manifest.read_bytes())
        ui = data["extensions"]["com.openai"]["interface"]
        ui.update(logo="./logo.svg", websiteURL="https://product.example.invalid")
        self.write_json(self.manifest, data)
        (self.folder / "logo.svg").write_text('<svg viewBox="0 0 64 64"/>', encoding="utf-8")
        self.cli("check")
        self.assertIn("example URL", self.cli("check", "--public", fail=True))

    def test_reject_sample_oauth_client_before_registration(self):
        self.cli("new", "remote", "--from", "report")
        mcp = self.root / "plugins/remote/mcp.json"
        self.write_json(
            mcp,
            {
                "$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
                "mcpServers": {
                    "test": {
                        "type": "streamable-http",
                        "url": "https://example.invalid/mcp",
                        "extensions": {
                            "com.openai": {
                                "auth": {
                                    "type": "oauth",
                                    "client": {"mode": "provided", "clientId": "replace-me"},
                                }
                            }
                        },
                    }
                },
            },
        )
        self.cli("check", "remote")
        before = self.catalog.read_bytes()
        self.assertIn("sample OAuth client ID", self.cli("register", "remote", fail=True))
        self.assertEqual(self.catalog.read_bytes(), before)

"""Exercise package validation with generated fixtures, independently of the starter plugins."""

import json
import tempfile
import unittest
from pathlib import Path

from tools.validation import read_object, validate_mcp, validate_package

BASE = "https://agent-plugins.org/schemas/1.0.0/"
MCP = BASE + "mcp.schema.json"
REMOTE = {"type": "streamable-http", "url": "https://catalog.example.invalid/mcp"}
SKILL = """---
name: brief
description: >
  Summarize a short project brief.
license: MIT
---
Use the supplied text. Ask for the brief when it is missing.
"""


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    content = data if isinstance(data, str) else json.dumps(data)
    path.write_text(content, encoding="utf-8")


def server_config(server):
    return {"$schema": MCP, "mcpServers": {"catalog": server}}


class PackageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ui = {
            "displayName": "Briefs",
            "shortDescription": "Summarize a brief",
            "longDescription": "Summarize short project briefs supplied by the user.",
            "developerName": "Example",
            "category": "Productivity",
            "logo": "./assets/logo.svg",
        }
        self.settings = {"interface": self.ui}
        self.manifest = {
            "$schema": BASE + "plugin.schema.json",
            "name": "briefs",
            "version": "1.2.3",
            "extensions": {"com.openai": self.settings},
        }
        self.logo = self.root / "assets/logo.svg"
        write(self.logo, '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"/>')
        self.skill = self.root / "skills/brief/SKILL.md"
        write(self.skill, SKILL)

    def check(self, **kwargs):
        write(self.root / "plugin.json", self.manifest)
        return validate_package(self.root, **kwargs)

    def test_duplicate_json_keys_and_nonstandard_numbers(self):
        path = self.root / "example.json"
        for content in ('{"a":{"x":1,"x":2}}', '{"n":NaN}', '{"n":Infinity}', "[]"):
            with self.subTest(content=content), self.assertRaises(ValueError):
                write(path, content)
                read_object(path)

    def test_portable_schema_and_openai_extension(self):
        self.assertEqual(self.check(public=True), self.manifest)
        self.manifest["skills"] = "./skills/"
        with self.assertRaisesRegex(ValueError, "unexpected field"):
            self.check()
        del self.manifest["skills"]
        self.settings["interface"] = 3
        with self.assertRaisesRegex(ValueError, "interface"):
            self.check()

    def test_skill_yaml_and_onboarding(self):
        self.settings["onboardingSkill"] = "./skills/brief/SKILL.md"
        self.check()
        for invalid in ("", "name: different", "name: brief\nname: brief", "name: !!python/name:os.getcwd"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                write(self.skill, SKILL.replace("name: brief", invalid))
                self.check()
        write(self.skill, SKILL)
        write(self.root / "SKILL.md", SKILL)
        for path in ("./SKILL.md", "../SKILL.md", "./missing/SKILL.md", "skills/brief/SKILL.md"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "onboardingSkill"):
                self.settings["onboardingSkill"] = path
                self.check()

    def test_skill_metadata_and_tool_dependencies(self):
        metadata = self.skill.parent / "agents/openai.yaml"
        write(metadata, "policy:\n  allow_implicit_invocation: false\n")
        self.check()
        for content in (
            "policy: {allow_implicit_invocation: 'false'}",
            "dependencies: {tools: [{type: mcp}]}",
            "interface: {icon_large: ../logo.svg}",
        ):
            with self.subTest(content=content), self.assertRaises(ValueError):
                write(metadata, content)
                self.check()

    def test_public_skill_identity_and_metadata(self):
        metadata = self.skill.parent / "agents/openai.yaml"
        for invalid in (
            "policy: {}",
            "interface: {display_name: Briefs}",
            "interface: {short_description: Summarize documents}",
        ):
            with self.subTest(content=invalid), self.assertRaisesRegex(ValueError, "interface"):
                write(metadata, invalid)
                self.check(public=True)
        ui = {"display_name": "Briefs", "short_description": "Summarize documents"}
        for invalid in ({"policy": {"products": ["OTHER"]}}, {"dependencies": {"other": []}}):
            with self.subTest(config=invalid), self.assertRaises(ValueError):
                write(metadata, {"interface": ui, **invalid})
                self.check(public=True)
        write(metadata, {"interface": ui, "policy": {"products": ["CHAT", "CODEX"]}})
        self.manifest["name"] = "a" * 58
        self.check(public=True)
        self.manifest["name"] += "b"
        with self.assertRaisesRegex(ValueError, "plugin-name:skill-name"):
            self.check(public=True)

    def test_icon_references_and_dimensions(self):
        for reference in ("./../outside.svg", "./assets/missing.svg", "/tmp/logo.svg", ".\\logo.svg"):
            with self.subTest(reference=reference), self.assertRaisesRegex(ValueError, "logo"):
                self.ui["logo"] = reference
                self.check()
        self.ui["logo"] = "./assets/logo.svg"
        for svg in ("<xml/>", "<svg/>", '<svg viewBox="0 0 16 16"/>', '<svg width="96" height="48"/>'):
            with self.subTest(svg=svg), self.assertRaises(ValueError):
                write(self.logo, svg)
                self.check()
        write(self.logo, '<svg width="96px" height="96px"/>')
        self.check()

    def test_public_listing_and_translation_limits(self):
        for key, value in (
            ("displayName", "x" * 31),
            ("defaultPrompt", ["Same text", "Same  text"]),
            ("defaultPrompt", ["Ask @catalog for details"]),
            ("brandColor", "#ffffff"),
            ("brandColorDark", "#212121"),
            ("capabilities", ["Read"] * 21),
        ):
            with self.subTest(key=key):
                original = dict(self.ui)
                self.ui[key] = value
                self.check()
                with self.assertRaisesRegex(ValueError, key):
                    self.check(public=True)
                self.ui.clear()
                self.ui.update(original)
        self.settings["publication"] = {"translations": {"en-GB": {"subtitle": "x" * 31}}}
        with self.assertRaisesRegex(ValueError, "subtitle"):
            self.check()

    def test_app_references(self):
        path = self.root / ".app.json"
        write(path, {"apps": 17})
        with self.assertRaisesRegex(ValueError, "apps"):
            self.check()
        self.settings["apps"] = "./.app.json"
        with self.assertRaisesRegex(ValueError, "apps"):
            self.check()
        write(path, {"apps": {"notes": {"id": "plugin_example", "required": True}}})
        with self.assertRaisesRegex(ValueError, "app ID"):
            self.check()
        write(path, {"apps": {"notes": {"id": "asdk_app_example", "required": True}}})
        self.check()
        with self.assertRaisesRegex(ValueError, "app references"):
            self.check(public=True)

    def test_public_rejects_implicit_and_explicit_hooks(self):
        write(self.root / "hooks/hooks.json", {"hooks": {"SessionStart": []}})
        for source in (None, "./hooks/hooks.json", [{"hooks": {"SessionStart": []}}]):
            if source is not None:
                self.settings["hooks"] = source
            self.check()
            with self.assertRaisesRegex(ValueError, "hooks"):
                self.check(public=True)

    def test_hook_groups_and_handlers(self):
        command = {
            "type": "command",
            "command": "python3 check.py",
            "async": True,
            "additionalContextLimit": 0,
        }
        tool = {"type": "mcp_tool", "server": "catalog", "tool": "lookup", "input": {"item": "abc"}}
        group = {"matcher": "", "hooks": [command, tool]}
        self.settings["hooks"] = {"hooks": {"SessionStart": [group]}}
        self.check()
        del self.settings["hooks"]
        for invalid in (
            0,
            {},
            {"hooks": []},
            {**group, "matcher": 3},
            {"hooks": [0]},
            {"hooks": [{"type": "unsupported"}]},
            {"hooks": [{"type": "command"}]},
            {"hooks": [{**command, "command": " "}]},
            {"hooks": [{**command, "timeout": False}]},
            {"hooks": [{**command, "async": "false"}]},
            {"hooks": [{**tool, "input": 7}]},
            {"hooks": [{**tool, "server": ""}]},
        ):
            with self.subTest(group=invalid), self.assertRaisesRegex(ValueError, "hooks.SessionStart"):
                write(self.root / "hooks/hooks.json", {"hooks": {"SessionStart": [invalid]}})
                self.check()

    def test_stdio_package_relative_command_and_cwd(self):
        path = self.root / "mcp.json"
        server = {"type": "stdio", "command": "./bin/server"}
        write(path, server_config(server))
        with self.assertRaisesRegex(ValueError, "command"):
            self.check()
        write(self.root / "bin/server", "a placeholder executable")
        (self.root / "empty/nested").mkdir(parents=True)
        for cwd in (
            "./missing",
            "./empty",
            "./bin/server",
            "${PLUGIN_ROOT}/../bin",
            "${PLUGIN_ROOT}/empty",
        ):
            with self.subTest(cwd=cwd), self.assertRaisesRegex(ValueError, "cwd"):
                write(path, server_config({**server, "cwd": cwd}))
                self.check()
        for cwd in ("./", "./skills/", "${PLUGIN_ROOT}", "${PLUGIN_ROOT}/bin", "${PLUGIN_DATA}/runtime"):
            with self.subTest(cwd=cwd):
                write(path, server_config({**server, "cwd": cwd}))
                self.check()

    def test_mcp_only_and_packaged_server_path(self):
        self.skill.unlink()
        self.skill.parent.rmdir()
        with self.assertRaisesRegex(ValueError, "skill"):
            self.check()
        server = {"type": "stdio", "command": "python3", "args": ["${PLUGIN_ROOT}/server.py"]}
        write(self.root / "mcp.json", server_config(server))
        with self.assertRaisesRegex(ValueError, "server.py"):
            self.check()
        write(self.root / "server.py", "raise AssertionError('never executed')")
        self.check()

    def test_public_remote_server_requires_listing_urls(self):
        anonymous = {"extensions": {"com.openai": {"auth": {"type": "none"}}}}
        write(self.root / "mcp.json", server_config({**REMOTE, **anonymous}))
        self.check()
        with self.assertRaisesRegex(ValueError, "websiteURL"):
            self.check(public=True)
        for key in ("websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL"):
            self.ui[key] = "https://catalog.example.invalid/"
        self.check(public=True)


class McpTest(unittest.TestCase):
    def test_stdio_rejects_remote_auth_and_invalid_commands(self):
        server = {"type": "stdio", "command": "python3"}
        for auth in (17, None, {"type": "none"}, {"type": "oauth"}):
            with self.subTest(auth=auth), self.assertRaisesRegex(ValueError, "auth"):
                validate_mcp(server_config({**server, "extensions": {"com.openai": {"auth": auth}}}))
        for command in ("../server", "/bin/server", "${PLUGIN_ROOT}/bin/server", "python3 server.py"):
            with self.subTest(command=command), self.assertRaisesRegex(ValueError, "command"):
                validate_mcp(server_config({**server, "command": command}))

    def test_malformed_mcp(self):
        for config in (
            {"$schema": MCP, "mcpServers": 17},
            {"mcpServers": {"docs": REMOTE}},
            server_config({**REMOTE, "command": "local"}),
            server_config({**REMOTE, "extensions": {"com.openai": 1}}),
            server_config({"type": "stdio", "command": "run", "cwd": "./../parent"}),
            server_config({"type": "stdio", "command": "run", "env": {"PLUGIN_ROOT": "."}}),
        ):
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_mcp(config)

    def test_authentication_profile_and_urls(self):
        validate_mcp(server_config(REMOTE))
        with self.assertRaisesRegex(ValueError, "auth"):
            validate_mcp(server_config(REMOTE), public=True)
        auth = {
            "type": "oauth",
            "client": {"mode": "dcr"},
            "authorizationUrl": "https://example.invalid/authorize",
            "tokenUrl": "https://example.invalid/token",
        }
        config = server_config({**REMOTE, "extensions": {"com.openai": {"auth": auth}}})
        with self.assertRaisesRegex(ValueError, "registrationUrl"):
            validate_mcp(config, public=True)
        auth["registrationUrl"] = "https://example.invalid/register"
        validate_mcp(config, public=True)
        auth["client"] = {"mode": "provided", "clientId": "example"}
        validate_mcp(config, public=True)
        auth["client"]["clientSecret"] = None
        with self.assertRaisesRegex(ValueError, "credentials"):
            validate_mcp(config)
        for url in (
            "http://catalog.example.invalid/mcp",
            "https://example.invalid/mcp#fragment",
            "not a url",
        ):
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "HTTPS"):
                validate_mcp(server_config({**REMOTE, "url": url}))
        validate_mcp(server_config({**REMOTE, "url": "http://localhost:8000/mcp"}))

    def test_oauth_discovery_requires_valid_url_templates(self):
        settings = {"auth": {"type": "oauth"}}
        config = server_config({**REMOTE, "extensions": {"com.openai": settings}})
        for invalid in (None, True, [], ["https://*.example.invalid/mcp"], [REMOTE["url"]]):
            with self.subTest(value=invalid), self.assertRaisesRegex(ValueError, "urlTemplates"):
                settings["urlTemplates"] = invalid
                validate_mcp(config, public=True)
        settings["urlTemplates"] = ["https://{tenant}.example.invalid/mcp"]
        validate_mcp(config, public=True)

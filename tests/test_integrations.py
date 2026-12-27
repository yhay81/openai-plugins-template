"""Exercise the example server over stdio, without contacting an external service."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.validation import validate_mcp, validate_package

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "plugins/mcp-plugin"
APP = ROOT / "plugins/app-integration"
OAUTH = ROOT / "examples/authentication/mcp.oauth.json"
VERSION = "2026-07-28"


def request(number, method, **params):
    return {"jsonrpc": "2.0", "id": number, "method": method, "params": params}


def modern(number, method, **params):
    return request(
        number,
        method,
        _meta={
            "io.modelcontextprotocol/protocolVersion": VERSION,
            "io.modelcontextprotocol/clientInfo": {"name": "test", "version": "1.0.0"},
            "io.modelcontextprotocol/clientCapabilities": {},
        },
        **params,
    )


@unittest.skipUnless(CATALOG.exists(), "Local catalog sample removed")
class CatalogTest(unittest.TestCase):
    def exchange(self, *messages):
        # Reproduce the installed layout, including an installation path with spaces.
        with tempfile.TemporaryDirectory() as tmp:
            plugin = Path(tmp) / "Demo Catalog"
            shutil.copytree(CATALOG, plugin)
            config = json.loads((plugin / "mcp.json").read_text(encoding="utf-8"))
            server = config["mcpServers"]["demo-catalog"]
            self.assertEqual(server["command"], "python3")
            self.assertEqual(server["cwd"], "${PLUGIN_ROOT}")
            args = [arg.replace("${PLUGIN_ROOT}", str(plugin)) for arg in server["args"]]
            process = subprocess.run(
                [sys.executable, *args],
                cwd=plugin,
                input="".join(json.dumps(message) + "\n" for message in messages),
                text=True,
                capture_output=True,
                timeout=10,
                check=True,
            )
            self.assertEqual(process.stderr, "")
            replies = [json.loads(line) for line in process.stdout.splitlines()]
            self.assertEqual([r["id"] for r in replies], [m["id"] for m in messages if "id" in m])
            self.assertTrue(all(r["jsonrpc"] == "2.0" for r in replies))
            return replies

    def test_discovery_and_lookup(self):
        validate_package(CATALOG)
        info, listing, reply = self.exchange(
            modern(1, "server/discover"),
            modern(2, "tools/list"),
            modern(3, "tools/call", name="lookup_item", arguments={"sku": "DEMO-001"}),
        )
        self.assertIn(VERSION, info["result"]["supportedVersions"])
        self.assertIn("tools", info["result"]["capabilities"])
        (tool,) = listing["result"]["tools"]
        self.assertEqual(tool["name"], "lookup_item")
        self.assertTrue(tool["annotations"]["readOnlyHint"])
        result = reply["result"]
        self.assertEqual(result["resultType"], "complete")
        record = {"sku": "DEMO-001", "name": "Pocket notebook", "units": 12}
        self.assertEqual(result["structuredContent"], record)
        self.assertEqual(json.loads(result["content"][0]["text"]), record)

    def test_legacy_initialization_and_zero_stock(self):
        version = "2025-11-25"
        info, reply = self.exchange(
            request(
                1,
                "initialize",
                protocolVersion=version,
                capabilities={},
                clientInfo={"name": "test", "version": "1"},
            ),
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            request(2, "tools/call", name="lookup_item", arguments={"sku": "DEMO-002"}),
        )
        self.assertEqual(info["result"]["protocolVersion"], version)
        self.assertEqual(reply["result"]["structuredContent"]["units"], 0)

    def test_invalid_requests_do_not_break_following_calls(self):
        missing, unknown, extra, invalid, ping = self.exchange(
            modern(1, "tools/call", name="lookup_item", arguments={}),
            modern(2, "tools/call", name="lookup_item", arguments={"sku": "DEMO-999"}),
            modern(3, "tools/call", name="lookup_item", arguments={"sku": "DEMO-001", "extra": True}),
            modern(4, "tools/call", name="place_order", arguments={}),
            modern(5, "ping"),
        )
        for response in (missing, unknown, extra):
            self.assertTrue(response["result"]["isError"])
            self.assertNotIn("structuredContent", response["result"])
        self.assertEqual(invalid["error"]["code"], -32602)
        self.assertEqual(ping["result"]["resultType"], "complete")

    def test_client_can_retry_with_an_advertised_version(self):
        unsupported = modern(1, "server/discover")
        unsupported["params"]["_meta"]["io.modelcontextprotocol/protocolVersion"] = "2099-01-01"
        error, reply = self.exchange(unsupported, modern(2, "server/discover"))
        self.assertEqual(error["error"]["code"], -32022)
        self.assertIn(VERSION, error["error"]["data"]["supported"])
        self.assertIn(VERSION, reply["result"]["supportedVersions"])


class AuthenticationTest(unittest.TestCase):
    @unittest.skipUnless(APP.is_dir(), "Existing app sample removed")
    def test_workspace_mapping(self):
        manifest = validate_package(APP)
        mapping = APP / manifest["extensions"]["com.openai"]["apps"]
        refs = json.loads(mapping.read_text(encoding="utf-8"))["apps"]
        self.assertTrue(refs["documents"]["required"])

    @unittest.skipUnless(OAUTH.is_file(), "Remote OAuth sample removed")
    def test_remote_oauth_configuration(self):
        template = json.loads(OAUTH.read_text(encoding="utf-8"))
        validate_mcp(template, public=True)

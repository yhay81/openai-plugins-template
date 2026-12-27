"""Minimal stdio MCP example with a fixed, fictional inventory and one read-only tool."""

import json
import re
import sys

SERVER = {"name": "demo-catalog", "version": "0.1.0"}
MODERN = "2026-07-28"
LEGACY = ("2025-11-25", "2025-06-18", "2025-03-26")
VERSIONS = [MODERN, *LEGACY]
META = "io.modelcontextprotocol/"
ITEMS = {"DEMO-001": ("Pocket notebook", 12), "DEMO-002": ("Canvas pouch", 0)}
PATTERN = r"^DEMO-[0-9]{3}$"
TOOL = {
    "name": "lookup_item",
    "description": "Read one item from the fictional demo catalog by exact SKU.",
    "inputSchema": {
        "type": "object",
        "properties": {"sku": {"type": "string", "pattern": PATTERN}},
        "required": ["sku"],
        "additionalProperties": False,
    },
    "annotations": {
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
}


def lookup_item(arguments):
    sku = arguments.get("sku")
    if set(arguments) != {"sku"} or not isinstance(sku, str) or not re.fullmatch(PATTERN, sku):
        return {"isError": True, "content": [{"type": "text", "text": "Provide one SKU like DEMO-001."}]}
    if sku not in ITEMS:
        return {"isError": True, "content": [{"type": "text", "text": "Unknown demo SKU."}]}
    name, units = ITEMS[sku]
    record = {"sku": sku, "name": name, "units": units}
    return {"content": [{"type": "text", "text": json.dumps(record)}], "structuredContent": record}


def error(request_id, code, message, **data):
    details = {"code": code, "message": message}
    if data:
        details["data"] = data
    return {"jsonrpc": "2.0", "id": request_id, "error": details}


def respond(line):
    try:
        request = json.loads(line)
    except (ValueError, RecursionError):
        return error(None, -32700, "Parse error")
    if (
        not isinstance(request, dict)
        or request.get("jsonrpc") != "2.0"
        or not isinstance(request.get("method"), str)
    ):
        return error(None, -32600, "Invalid request")
    if "id" not in request:
        return None  # Notifications, including notifications/initialized, receive no response.
    request_id = request["id"]
    if type(request_id) not in (str, int, float):
        return error(None, -32600, "Invalid request ID")
    method = request["method"]
    params = request.get("params", {})
    if not isinstance(params, dict) or not isinstance(params.get("_meta", {}), dict):
        return error(request_id, -32602, "Invalid parameters")

    # Modern clients declare their version on every request. Older ones send initialize.
    meta = params.get("_meta", {})
    version = meta.get(META + "protocolVersion")
    if version is not None and version != MODERN:
        return error(
            request_id, -32022, "Unsupported protocol version", requested=version, supported=VERSIONS
        )
    if version == MODERN and not isinstance(meta.get(META + "clientCapabilities"), dict):
        return error(request_id, -32602, "Missing client capabilities")

    if method == "server/discover":
        result = {"supportedVersions": VERSIONS, "capabilities": {"tools": {}}}
    elif method == "initialize" and version is None:
        requested = params.get("protocolVersion")
        result = {
            "protocolVersion": requested if requested in LEGACY else LEGACY[0],
            "capabilities": {"tools": {}},
            "serverInfo": SERVER,
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        if "cursor" in params:
            return error(request_id, -32602, "Invalid cursor")
        result = {"tools": [TOOL]}
    elif method == "tools/call":
        if params.get("name") != TOOL["name"]:
            return error(request_id, -32602, "Unknown tool")
        arguments = params.get("arguments", {})
        if not isinstance(arguments, dict):
            return error(request_id, -32602, "Expected an arguments object")
        result = lookup_item(arguments)
    else:
        return error(request_id, -32601, "Method not found")

    if version == MODERN:
        result.update(resultType="complete", _meta={META + "serverInfo": SERVER})
        if method in ("server/discover", "tools/list"):
            result.update(ttlMs=60000, cacheScope="public")
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


if __name__ == "__main__":
    for message in sys.stdin.buffer:
        response = respond(message)
        if response is not None:
            print(json.dumps(response), flush=True)

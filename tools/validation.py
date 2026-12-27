"""Validate portable Agent Plugins and OpenAI settings locally, without executing plugin code."""

import json
import math
import re
import struct
import unicodedata
import xml.etree.ElementTree as ET
from functools import cache
from pathlib import Path
from urllib.parse import urlsplit

import yaml
from jsonschema import Draft202012Validator

SCHEMAS = Path(__file__).resolve().with_name("schemas")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
LISTING_URLS = ("websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL")


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _text(value, field, limit=None):
    _require(isinstance(value, str) and value.strip(), f"{field}: expected non-empty text")
    if limit is not None:
        _require(len(value) <= limit, f"{field}: maximum length is {limit} characters")
    return value


def _object(value, field):
    _require(isinstance(value, dict), f"{field}: expected an object")
    return value


def _array(value, field):
    _require(isinstance(value, list), f"{field}: expected a list")
    return value


def _unique(pairs):
    result = {}
    for key, value in pairs:
        _require(isinstance(key, str), "expected a text key")
        _require(key not in result, f"duplicate key: {key}")
        result[key] = value
    return result


def _read(path):
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"{path}: cannot read UTF-8 file ({exc})") from exc


def _reject_number(_):
    raise ValueError("invalid JSON number")


def read_object(path: Path) -> dict:
    """Read strict UTF-8 JSON and reject duplicate keys, infinities and NaN."""
    source = _read(path)
    try:
        data = json.loads(source, object_pairs_hook=_unique, parse_constant=_reject_number)
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc
    return _object(data, path)


class _SafeLoader(yaml.SafeLoader):
    """Use PyYAML's safe constructors and reject ambiguous duplicate keys."""

    def construct_mapping(self, node, deep=False):
        return _unique(self.construct_pairs(node, deep=deep))


def _yaml(source, path):
    try:
        return _object(yaml.load(source, Loader=_SafeLoader), path)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        location = f" at line {mark.line + 1}" if mark else ""
        raise ValueError(f"{path}: invalid YAML{location}") from None
    except ValueError as exc:
        raise ValueError(f"{path}: invalid YAML ({exc})") from exc


@cache
def _validator(kind):
    # Only bundled schemas are trusted. Never fetch a URL supplied by a package.
    return Draft202012Validator(read_object(SCHEMAS / f"{kind}.schema.json"))


def _check_schema(kind, data):
    error = next(_validator(kind).iter_errors(data), None)
    if error:
        field = ".".join(str(k) for k in error.absolute_path)
        # Schema diagnostics can echo the entire input, including connection details.
        message = {
            "type": f"expected {error.validator_value}",
            "const": f"expected {error.validator_value}",
            "required": error.message,
            "additionalProperties": "unexpected field",
            "oneOf": "invalid server type or fields",
        }.get(error.validator, f"failed {error.validator} validation")
        raise ValueError(f"{kind}.json {field}: {message}")


def _file(root, value, field):
    path = _text(value, field)
    _require(
        path.startswith("./")
        and path.strip() == path
        and not re.search(r"[\x00-\x1f\x7f:\\]", path)
        and not {"", ".", ".."}.intersection(path[2:].split("/")),
        f"{field}: use a ./ path inside the package",
    )
    target = root / path
    _require(
        target.resolve().is_relative_to(root.resolve()) and target.is_file(),
        f"{field}: missing or out-of-package file {path}",
    )
    return target


def _url(value, field, *, local=False):
    value = _text(value, field)
    try:
        parts = urlsplit(value)
        _ = parts.port
    except ValueError as exc:
        raise ValueError(f"{field}: invalid URL") from exc
    loopback = local and parts.scheme == "http" and parts.hostname in ("localhost", "127.0.0.1", "::1")
    _require(
        (parts.scheme == "https" or loopback)
        and parts.hostname
        and parts.username is None
        and not re.search(r"[\s\\#]", value),
        f"{field}: expected HTTPS without credentials or fragments",
    )


def _check_skill(directory, *, public):
    path = directory / "SKILL.md"
    lines = _read(path).splitlines()
    _require(lines and lines[0] == "---" and "---" in lines[1:], f"{path}: missing YAML frontmatter")
    end = lines.index("---", 1)
    header = _yaml("\n".join(lines[1:end]), path)
    name = _text(header.get("name"), f"{path} name", 64)
    _require(name == directory.name and SLUG.fullmatch(name), f"{path}: name must match the skill slug")
    _text(header.get("description"), f"{path} description", 1024)
    body = "\n".join(lines[end + 1 :])
    _require(body.strip() and "<!-- DRAFT -->" not in body, f"{path}: finish the DRAFT skill instructions")

    metadata = directory / "agents/openai.yaml"
    if not metadata.exists():
        return
    config = _yaml(_read(metadata), metadata)
    ui = _object(config.get("interface", {}), f"{metadata} interface")
    for key in ("display_name", "short_description", "default_prompt"):
        if key in ui or (public and key != "default_prompt"):
            _text(ui.get(key), f"{metadata} interface.{key}")
    for key in ("icon_small", "icon_large"):
        if key in ui:
            icon = _text(ui[key], f"{metadata} {key}")
            _file(directory, "./" + icon.removeprefix("./"), f"{metadata} {key}")
    if "brand_color" in ui:
        _require(
            COLOR.fullmatch(_text(ui["brand_color"], "brand_color")), f"{metadata}: invalid brand_color"
        )
    policy = _object(config.get("policy", {}), f"{metadata} policy")
    _require(
        isinstance(policy.get("allow_implicit_invocation", True), bool),
        f"{metadata}: allow_implicit_invocation must be a boolean",
    )
    dependencies = _object(config.get("dependencies", {}), f"{metadata} dependencies")
    if public:
        _require(
            policy.keys() <= {"products", "allow_implicit_invocation"}, f"{metadata}: unsupported policy"
        )
        if "products" in policy:
            products = _array(policy["products"], f"{metadata} policy.products")
            _require(
                products and all(p in ("CHAT", "CODEX") for p in products),
                f"{metadata}: policy.products must contain CHAT, CODEX or both",
            )
        _require(dependencies.keys() <= {"tools"}, f"{metadata}: only dependencies.tools is supported")
    for tool in _array(dependencies.get("tools", []), f"{metadata} dependencies.tools"):
        _object(tool, f"{metadata} tool")
        for key in ("type", "value"):
            _text(tool.get(key), f"{metadata} tool.{key}")
        for key in ("description", "transport"):
            if key in tool:
                _text(tool[key], f"{metadata} tool.{key}")
        if "url" in tool:
            _url(tool["url"], f"{metadata} tool.url", local=True)


def _svg_dimensions(data, path):
    try:
        xml = data.decode("utf-8")
        _require("<!DOCTYPE" not in xml, f"{path}: SVG document types are unsupported")
        svg = ET.fromstring(xml)
        _require(svg.tag in ("svg", "{http://www.w3.org/2000/svg}svg"), "expected an SVG root")
        if "viewBox" in svg.attrib:
            _, _, width, height = map(float, re.split(r"[\s,]+", svg.attrib["viewBox"].strip()))
            return width, height
        return tuple(float(svg.attrib[k].removesuffix("px")) for k in ("width", "height"))
    except (ValueError, ET.ParseError, KeyError) as exc:
        raise ValueError(f"{path}: supply an SVG with a numeric viewBox or width and height") from exc


def _icon(path):
    _require(0 < path.stat().st_size <= 5 * 1024**2, f"{path}: expected an image up to 5 MiB")
    data = path.read_bytes()
    suffix = path.suffix.lower()
    if suffix == ".svg":
        width, height = _svg_dimensions(data, path)
    elif suffix == ".png" and data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR") and len(data) >= 33:
        width, height = struct.unpack(">II", data[16:24])
    elif suffix in (".jpeg", ".jpg") and data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9"):
        return  # JPEG and WebP signatures only. See tools/schemas/README.md.
    elif suffix == ".webp" and data[:4] == b"RIFF" and data[8:15] == b"WEBPVP8":
        return
    else:
        raise ValueError(f"{path}: expected a PNG, JPEG, WebP or SVG icon")
    _require(
        width == height and math.isfinite(width) and width >= 48,
        f"{path}: expected a square icon of at least 48 px",
    )
    _require(suffix == ".svg" or width <= 4096, f"{path}: raster icons cannot exceed 4096 px")


def _luminance(color):
    """Relative luminance of an sRGB #RRGGBB color for listing contrast checks."""
    channels = (v / 255 for v in bytes.fromhex(color[1:]))
    linear = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return sum(v * weight for v, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


def _interface(root, ui, public, remote):
    _object(ui, "interface")
    limits = {
        "displayName": 30,
        "shortDescription": 30,
        "longDescription": 4000,
        "developerName": 80,
        "category": None,
    }
    for key, limit in limits.items():
        if public or key in ui:
            _text(ui.get(key), f"interface.{key}", limit if public else None)
    for key in LISTING_URLS:
        if key in ui or (public and remote):
            _url(_text(ui.get(key), key, 1024 if public else None), f"interface.{key}")
    for key in ("composerIcon", "composerIconDark", "logo", "logoDark"):
        if key in ui or (public and key == "logo"):
            _icon(_file(root, ui.get(key), f"interface.{key}"))
    for key, background in (("brandColor", "#FFFFFF"), ("brandColorDark", "#212121")):
        if key in ui:
            _require(COLOR.fullmatch(_text(ui[key], key)), f"interface.{key}: expected #RRGGBB")
            if public:
                low, high = sorted((_luminance(ui[key]), _luminance(background)))
                _require((high + 0.05) / (low + 0.05) >= 2, f"{key}: use 2:1 contrast against {background}")
    capabilities = _array(ui.get("capabilities", []), "interface.capabilities")
    _require(not public or len(capabilities) <= 20, "interface.capabilities: maximum 20 entries")
    for value in capabilities:
        _text(value, "interface.capabilities", 120 if public else None)
    prompts = ui.get("defaultPrompt", [])
    prompts = [prompts] if isinstance(prompts, str) else _array(prompts, "interface.defaultPrompt")
    for prompt in prompts:
        _text(prompt, "interface.defaultPrompt", 128 if public else None)
        if public:
            _require(
                not re.search(r"[\r\n]|(?<!\w)@\w", prompt), "defaultPrompt: use one line without @mentions"
            )
    if public:
        normalized = {" ".join(unicodedata.normalize("NFC", prompt).split()) for prompt in prompts}
        _require(
            len(normalized) == len(prompts) <= 3,
            "interface.defaultPrompt: use up to three unique prompts",
        )


def _auth(auth, public, template):
    kind = _object(auth, "auth").get("type")
    _require(not template or kind == "oauth", "urlTemplates require OAuth authentication")
    client = _object(auth.get("client", {}), "auth.client")
    forbidden = {"clientSecret", "client_secret", "privateKey", "apiKey", "accessToken", "token"}
    _require(
        not forbidden.intersection(auth.keys() | client.keys()),
        "auth: keep credentials outside the package",
    )
    if kind == "api_key":
        _require(not public, "auth: public submissions cannot use a fixed API key")
        scheme = auth.get("headerScheme")
        _require(scheme in ("bearer", "basic", "custom_header"), "auth: invalid headerScheme")
        if scheme == "custom_header":
            _require(
                _text(auth.get("headerName"), "headerName").lower() != "host", "auth: Host is reserved"
            )
        else:
            _require("headerName" not in auth, "auth: headerName requires custom_header")
        return
    _require(kind in ("none", "oauth", "mixed"), "auth.type: expected none, oauth, mixed or api_key")
    if kind == "none":
        return
    required = public and not template
    mode = client.get("mode")
    if required or "client" in auth:
        _require(mode in ("provided", "dcr", "cimd"), "auth.client.mode: expected provided, dcr or cimd")
    if mode == "provided":
        _text(client.get("clientId"), "auth.client.clientId")
        _require(
            client.get("tokenEndpointAuthMethod", "none")
            in ("none", "client_secret_basic", "client_secret_post", "private_key_jwt"),
            "auth.client.tokenEndpointAuthMethod: invalid method",
        )
    else:
        _require(not client.keys() - {"mode"}, "auth.client: dcr and cimd accept only mode")
    for key in (
        "authorizationUrl",
        "tokenUrl",
        "registrationUrl",
        "authorizationServerBase",
        "resource",
        "oidcConfigurationUrl",
        "oidcUserinfoEndpoint",
    ):
        if key in auth or (
            required
            and (key in ("authorizationUrl", "tokenUrl") or (key == "registrationUrl" and mode == "dcr"))
        ):
            _url(auth.get(key), f"auth.{key}")
    for key in ("baseScopes", "defaultScopes", "oidcScopesSupported"):
        for scope in _array(auth.get(key, []), f"auth.{key}"):
            _text(scope, f"auth.{key}")
    _require(isinstance(auth.get("oidcEnabled", False), bool), "auth.oidcEnabled: expected a boolean")


def _url_templates(settings):
    patterns = _array(settings["urlTemplates"], "urlTemplates")
    _require(patterns, "urlTemplates: include at least one URL pattern")
    placeholder = re.compile(r"\{[A-Za-z][A-Za-z0-9_]*\}")
    for pattern in patterns:
        _url(pattern, "urlTemplates")
        names = placeholder.findall(pattern)
        _require(
            names
            and len(names) == len(set(names))
            and not re.search(r"[*{}]", placeholder.sub("", pattern)),
            "urlTemplates: use distinct {name} placeholders and no wildcards",
        )
    _require(len(patterns) == len(set(patterns)), "urlTemplates: duplicate URL pattern")
    for key, value in _object(settings.get("templateHelpUrls", {}), "templateHelpUrls").items():
        _url(value, f"templateHelpUrls.{key}")


def validate_mcp(obj: dict, *, public: bool = False) -> None:
    """Validate MCP transports and the OpenAI extension separately. See schemas/README.md."""
    servers = _object(_object(obj, "mcp.json").get("mcpServers"), "mcp.json mcpServers")
    _require(servers, "mcp.json: configure at least one MCP server")
    portable = {}
    for name, server in servers.items():
        _text(name, "mcpServers key")
        _object(server, f"mcpServers.{name}")
        portable[name] = {k: v for k, v in server.items() if k != "extensions"}
    _check_schema("mcp", {**obj, "mcpServers": portable})
    for name, server in servers.items():
        extensions = _object(server.get("extensions", {}), f"{name} extensions")
        for key, value in extensions.items():
            _object(value, f"{name} extensions.{key}")
        settings = extensions.get("com.openai", {})
        template = "urlTemplates" in settings
        if template:
            _require(
                len(servers) == 1 and server["type"] != "stdio", "urlTemplates require one remote server"
            )
            _url_templates(settings)
        if server["type"] == "stdio":
            _require("auth" not in settings, f"{name}: stdio does not support remote auth")
            command = _text(server["command"], f"{name} command")
            _require(
                (command.startswith("./") or not re.search(r"[/\s]", command))
                and not re.search(r"[\x00-\x1f:\\$]", command)
                and ".." not in command.split("/"),
                f"{name} command: use one executable name or a ./ path, with arguments in args",
            )
            cwd = server.get("cwd", "./")
            _require(
                ".." not in cwd.split("/") and "//" not in cwd and not re.search(r"[\x00-\x1f:\\]", cwd),
                f"{name} cwd: keep the directory within its root",
            )
            continue
        _url(server["url"], f"{name} url", local=not public and not template)
        if "auth" in settings or public or template:
            _auth(settings.get("auth"), public, template)


def _stdio_paths(folder, server):
    # A bare command uses PATH. A ./ command is relative to the plugin, even with a custom cwd.
    if server["command"].startswith("./"):
        _file(folder, server["command"], "MCP command")
    for arg in server.get("args", []):
        if arg.startswith("${PLUGIN_ROOT}/"):
            _file(folder, arg.replace("${PLUGIN_ROOT}/", "./", 1), "MCP argument")

    # PLUGIN_DATA is created by the client. Our ZIP contains files only, so empty directories vanish.
    root, _, relative = server.get("cwd", "./").partition("/")
    if root != "${PLUGIN_DATA}" and relative:
        cwd = folder / relative
        _require(
            cwd.resolve().is_relative_to(folder.resolve())
            and cwd.is_dir()
            and any(p.is_file() for p in cwd.rglob("*")),
            f"MCP cwd: expected a directory with packaged files at ./{relative}",
        )


def _apps(folder, settings, public):
    if "apps" not in settings and not (folder / ".app.json").exists():
        return False
    _require(not public, "plugins with app references are ineligible for public submission")
    _require(settings.get("apps") == "./.app.json", "set extensions.com.openai.apps to ./.app.json")
    apps = _object(read_object(folder / ".app.json").get("apps"), ".app.json apps")
    _require(apps, ".app.json: expected an app mapping")
    seen = set()
    for name, mapping in apps.items():
        _text(name, ".app.json app name")
        identifier = _text(_object(mapping, name).get("id"), f".app.json {name}.id")
        _require(
            re.fullmatch(r"(?:asdk_app_|connector_|templated_apps_)[a-zA-Z0-9][a-zA-Z0-9_-]*", identifier),
            f".app.json {name}.id: expected an existing app ID",
        )
        _require(identifier not in seen, ".app.json: duplicate app reference")
        seen.add(identifier)
        _require(
            isinstance(mapping.get("required", False), bool),
            f".app.json {name}.required: expected a boolean",
        )
    return True


def _handler(handler, field):
    _object(handler, field)
    kind = handler.get("type")
    _require(kind in ("command", "mcp_tool"), f"{field}: expected a command or mcp_tool handler")
    if kind == "command":
        _text(handler.get("command"), f"{field}.command")
        if "commandWindows" in handler:
            _text(handler["commandWindows"], f"{field}.commandWindows")
        _require(isinstance(handler.get("async", False), bool), f"{field}.async: expected a boolean")
    else:
        for key in ("server", "tool"):
            _text(handler.get(key), f"{field}.{key}")
        _object(handler.get("input", {}), f"{field}.input")
    for key, minimum in (("timeout", 1), ("additionalContextLimit", 0)):
        if key in handler:
            _require(
                type(handler[key]) is int and handler[key] >= minimum,
                f"{field}.{key}: expected an integer of at least {minimum}",
            )
    if "statusMessage" in handler:
        _text(handler["statusMessage"], f"{field}.statusMessage")


def _hooks(folder, settings, public):
    if "hooks" not in settings and not (folder / "hooks/hooks.json").exists():
        return
    _require(not public, "plugins with lifecycle hooks are ineligible for public submission")
    hooks = settings.get("hooks", "./hooks/hooks.json")
    for item in hooks if isinstance(hooks, list) else [hooks]:
        config = (
            read_object(_file(folder, item, "hooks")) if isinstance(item, str) else _object(item, "hooks")
        )
        for event, groups in _object(config.get("hooks"), "hooks").items():
            for index, group in enumerate(_array(groups, f"hooks.{event}")):
                field = f"hooks.{event}[{index}]"
                _object(group, field)
                _require(isinstance(group.get("matcher", ""), str), f"{field}.matcher: expected a string")
                handlers = _array(group.get("hooks"), f"{field}.hooks")
                _require(handlers, f"{field}.hooks: add at least one handler")
                for number, handler in enumerate(handlers):
                    _handler(handler, f"{field}.hooks[{number}]")


def _publication(settings):
    review = _object(settings.get("review", {}), "review")
    _require(
        not {"test_credentials", "reviewer_instructions"}.intersection(review),
        "review: keep reviewer access instructions and credentials out of the package",
    )
    publication = _object(settings.get("publication", {}), "publication")
    translations = publication.get("translations")
    if translations is not None:
        for locale, translation in _object(translations, "publication.translations").items():
            _text(locale, "translation locale")
            _object(translation, f"translations.{locale}")
            for key, limit in (("subtitle", 30), ("description", 4000)):
                if translation.get(key) is not None:
                    text = _text(translation[key], f"translations.{locale}.{key}", limit)
                    _require(
                        "\t" not in text and (key != "subtitle" or "\n" not in text),
                        f"translations.{locale}.{key}: invalid whitespace",
                    )


def validate_package(folder: Path, *, public: bool = False) -> dict:
    """Return the portable manifest if package checks pass, otherwise raise ValueError."""
    manifest = read_object(folder / "plugin.json")
    _check_schema("plugin", manifest)
    _require(
        VERSION.fullmatch(_text(manifest.get("version"), "version", 64)), "version: use MAJOR.MINOR.PATCH"
    )
    if "description" in manifest:
        _text(manifest["description"], "description", 1024 if public else None)
    if "author" in manifest:
        _text(manifest["author"].get("name"), "author.name", 120 if public else None)
        if "email" in manifest["author"]:
            _text(manifest["author"]["email"], "author.email", 320 if public else None)
        if "url" in manifest["author"]:
            _url(_text(manifest["author"]["url"], "author.url", 2048 if public else None), "author.url")
    if "homepage" in manifest:
        _url(_text(manifest["homepage"], "homepage", 2048 if public else None), "homepage")
    if public:
        _require(SLUG.fullmatch(manifest["name"]), "name: use lowercase letters, digits and single hyphens")
        _require(len(manifest.get("keywords", [])) <= 25, "keywords: maximum 25 entries")

    settings = manifest.get("extensions", {}).get("com.openai", {})
    _require(
        isinstance(settings.get("requires_local_executor", False), bool),
        "requires_local_executor: expected a boolean",
    )
    _publication(settings)
    _hooks(folder, settings, public)
    apps = _apps(folder, settings, public)
    mcp = folder / "mcp.json"
    remote = False
    if mcp.exists():
        obj = read_object(mcp)
        validate_mcp(obj, public=public)
        remote = any(server["type"] != "stdio" for server in obj["mcpServers"].values())
        for server in obj["mcpServers"].values():
            if server["type"] == "stdio":
                _stdio_paths(folder, server)

    skills = sorted((folder / "skills").glob("*"))
    _require(skills or apps or mcp.exists(), "include a skill, MCP server or app mapping")
    for skill in skills:
        if public:
            _require(
                len(manifest["name"]) + 1 + len(skill.name) <= 64,
                f"{skill}: plugin-name:skill-name cannot exceed 64 characters",
            )
        _check_skill(skill, public=public)
    if "onboardingSkill" in settings:
        path = _file(folder, settings["onboardingSkill"], "onboardingSkill")
        _require(
            path.name == "SKILL.md" and path.parent in skills, "onboardingSkill: reference a packaged skill"
        )
    _interface(folder, settings.get("interface", {}), public, remote)
    return manifest

# Where a plugin can run

Choose the clients your users need **before** adding local execution or external access. Test with the same workspace role, client and task environment they use. This guide follows OpenAI's [client overview](https://learn.chatgpt.com/docs/plugins), [packaging guide](https://developers.openai.com/plugins/build/plugins) and [workspace import rules](https://learn.chatgpt.com/docs/enterprise/plugin-management).

| Surface | How to start | What to check |
| --- | --- | --- |
| ChatGPT web | Install from Plugins or import a ZIP when allowed | Use instructions or supported app connections. Desktop-only plugins cannot run here. |
| ChatGPT mobile | Select an available installed plugin | Check the individual plugin and workspace policy. Desktop-only plugins are unavailable. |
| ChatGPT desktop | Install from Plugins or a local marketplace | Use a local thread for desktop-only tools. A cloud task cannot use a local executable. |
| Codex in ChatGPT desktop | Install a plugin and start a fresh session | Review local tools, trust prompts and hook settings. |
| Codex CLI | Add a marketplace and plugin, or open `/plugins` | Confirm the installed version, runtime and tools. Start a new session. |
| Codex IDE extension | Use another supported plugin client | The [current client guide](https://learn.chatgpt.com/docs/plugins#use-plugins-from-a-supported-surface) lists the IDE extension as unsupported for plugins. |

## Choose a package

| Capability | Example | Team distribution | Public directory |
| --- | --- | --- | --- |
| Skills and resources | [Release Desk](../plugins/multi-skill), [Project Brief](../plugins/advanced-plugin) | Start here for broad compatibility. Check onboarding in each client. | Skills-only submissions are supported. |
| Local scripts | [Issue Summary](../plugins/scripted-skill) | This example declares `requires_local_executor`. Provide Python locally. | [Desktop execution rules](https://developers.openai.com/plugins/deploy/desktop-only) apply. |
| Local MCP server | [Demo Catalog](../plugins/mcp-plugin) | Use a local host with Python on PATH. | Local MCP submissions are limited to approved partners. |
| Remote MCP server | [OAuth configuration](../examples/authentication/README.md#remote-oauth) | A direct server declaration can make a GitHub import desktop-only, even with HTTPS. Test after import. | Include authentication and review information. |
| Existing app mapping | [Document Brief](../plugins/app-integration) | Require an approved app and user access. A mapping alone cannot guarantee web support. | App references are excluded from submission. |
| Lifecycle hooks | [SessionStart](../examples/hooks/README.md) | Manually installed Codex desktop plugins only. Review commands before trust. | Hooks are excluded from submission. |

Directory eligibility and client support are separate decisions. [Public submission](publishing.md) also requires verification and review. The catalog's policy settings do not grant permission to read a service or write to it.

## Test a specific release

Record the package version, client version, distribution method, user role and task environment. Check a normal request, missing input, an unrelated request and a denied action. For local tools, test without the required executable as well. For remote tools, confirm the connected account, requested scope and revocation behavior. Use [fictional test cases](../examples/README.md).

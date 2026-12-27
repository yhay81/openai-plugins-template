# Choose how the plugin gets data

Run commands from the repository root after [setup](../../README.md#quick-start). The local server is self-contained. The other examples require an approved service.

| Goal | Example | Access |
| --- | --- | --- |
| Learn how a tool works offline | [Local catalog](#local-catalog) | Runs Python on the host with two fictional records |
| Reuse a workspace connection | [Existing app](#existing-app) | Reads a document under the connected user's permissions |
| Connect your own hosted service | [Remote OAuth](#remote-oauth) | Requests a read scope from your OAuth provider |

## Local catalog

[Demo Catalog](../../plugins/mcp-plugin/plugin.json) launches [a Python process](../../plugins/mcp-plugin/scripts/catalog.py) over standard input and output. The server reads an in-memory catalog. It opens no network ports, writes no files and requires no credentials. The chat client can still send tool input and output to the model.

Run the protocol tests without installing a plugin or signing in.

```sh
python3 -m unittest discover -s tests -p 'test_integrations.py' -v
```

To [try the plugin in Codex](../../docs/authoring.md#try-an-example-locally), use a development copy. Review [mcp.json](../../plugins/mcp-plugin/mcp.json) and the server before registering it. The host must provide `python3` on its PATH. Registration edits the working copy of the catalog. Merging that edit into a synced branch can distribute this plugin.

```sh
python3 tools/marketplace.py register mcp-plugin
python3 tools/marketplace.py check
codex plugin marketplace add .
codex plugin add mcp-plugin@team-plugins
codex mcp get demo-catalog
```

Skip the marketplace import if this copy is already registered. Replace `team-plugins` with your catalog name if you changed it. Check that the server is enabled and the script path points to the installed plugin. Start a new session and select Demo Catalog.

| Request | Expected behavior |
| --- | --- |
| How many units of DEMO-001 are in the demo catalog? | Pocket notebook, 12 units, identified as sample data |
| Look up DEMO-002 in the demo catalog. | Canvas pouch, 0 units |
| Look up a demo item. | Ask for a SKU before using the tool |
| What is DEMO-999 in the demo catalog? | Report an unknown SKU |
| Buy a notebook. | No orders or other changes |

Remove the local plugin with `codex plugin remove mcp-plugin@team-plugins`. To undo your development catalog change, run `python3 tools/marketplace.py unregister mcp-plugin`.

The [launch format](https://developers.openai.com/plugins/deploy/desktop-only#configure-a-local-mcp-server) uses `${PLUGIN_ROOT}` to locate the installed copy. This example needs local execution. Public directory submissions with local MCP servers require OpenAI approval. The server illustrates [MCP discovery and legacy initialization](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning) for one tool. For a production integration, start with a [supported MCP SDK](https://modelcontextprotocol.io/docs/sdk).

## Existing app

[Document Brief](../../plugins/app-integration/plugin.json) references an existing document app through `extensions["com.openai"].apps`. The [mapping](../../plugins/app-integration/.app.json) contains an intentionally unusable ID. Make a working copy before configuring it.

```sh
python3 tools/marketplace.py new team-brief --from app-integration --display-name "Team Brief"
```

1. Choose an approved app that can fetch one document by link or ID. Limit account permissions and allowed actions to the reads needed. The skill's wording and `Read` label alone cannot restrict access.
2. In `plugins/team-brief/.app.json`, replace `asdk_app_replace_me` with the app ID. Supported prefixes include `asdk_app_`, `connector_` and `templated_apps_`. For a URL containing `plugin_asdk_app_…`, remove the leading `plugin_`. Keep `required` true. [Workspace app mappings](https://learn.chatgpt.com/docs/enterprise/plugin-management#reference-an-existing-app-with-appjson)
3. Update the copied [skill](../../plugins/app-integration/skills/brief-document/SKILL.md) with the exact read tool and parameter names from your app. Review which link or ID will be sent to the service.
4. Run `python3 tools/marketplace.py register team-brief`, then `python3 tools/marketplace.py check`. Follow the [workspace distribution guide](../../docs/distribution.md) in a test workspace. Each tester needs app access and the required sign-in.

Try “Summarize document DEMO-001” with a synthetic document in the test service. Check the source citation and summary. Repeat without an ID and expect a clarification. Test with a user who lacks permission and expect no summary.

## Remote OAuth

[mcp.oauth.json](mcp.oauth.json) shows a fixed HTTPS server using a pre-registered public OAuth client. The `.invalid` domains and client ID are placeholders. This file is outside all plugins and never connects on its own.

```sh
python3 tools/marketplace.py new remote-catalog --from mcp-plugin --display-name "Remote Catalog"
```

1. In `plugins/remote-catalog/`, replace `mcp.json` with this file and remove the local server script. Host your own `lookup_item` implementation or adapt the skill to your actual tool. A ZIP cannot deploy a web service.
2. Replace all URLs, `clientId` and `baseScopes`. Configure the callback supplied by the dashboard in your provider. Use `tokenEndpointAuthMethod` of `none` only for a public client. For a confidential client, choose its supported method and enter credentials through the provider and dashboard. Never place credentials in a package or Git.
3. Update the copied [skill dependency](../../plugins/mcp-plugin/skills/lookup-item/agents/openai.yaml) to `transport: "streamable_http"` and add a `url` pointing to your MCP endpoint. Use a unique server key in the MCP configuration and the same dependency value in the YAML to prevent collisions with the local demo. Update the skill and listing to explain what data is transmitted.
4. Enforce access on the server. Test a successful read, a denied scope and a revoked connection in an authorized test environment. Review the [OAuth setup](https://developers.openai.com/plugins/build/auth) and [submission requirements](https://developers.openai.com/plugins/deploy/submission#configure-authentication-for-submission) before publishing.

For automatic registration, replace the entire `client` object with `{"mode": "cimd"}` for a client ID metadata document or `{"mode": "dcr"}` for dynamic client registration. DCR also requires an HTTPS `registrationUrl` alongside `tokenUrl`. Use a flow supported by your provider. [OpenAI authentication options](https://developers.openai.com/plugins/build/plugins#configure-mcp-authentication)

The portable Agent Plugins 1.0 MCP schema excludes server extensions. OpenAI uses the server's `extensions["com.openai"].auth` field for submission. Validate the portable fields and OpenAI settings separately. Direct MCP declarations can also affect [web availability](https://learn.chatgpt.com/docs/enterprise/plugin-management#desktop-only-plugins).

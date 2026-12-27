# Submit to the public plugin directory

A public listing reaches supported surfaces in both ChatGPT and Codex. A GitHub repository, a workspace import and a directory listing each have their own audience. For a private rollout use [team distribution](distribution.md).

## Decide on the integration first

- **Skills only** — Start with [Meeting Notes](../plugins/meeting-notes). If you plan to offer MCP, include it in the first public submission. The current [submission process](https://developers.openai.com/plugins/deploy/submission#create-the-draft) does not support adding a server later to a skills-only listing.
- **Hosted MCP** — Supply an HTTPS server and its [authentication settings](../examples/authentication/README.md#remote-oauth). A package can declare multiple servers. The portal connects one per plugin. Confirm the intended server in the dashboard. Set the website, support, privacy and terms URLs in the listing. Verify that they identify the publisher and are publicly accessible.
- **Local execution** — Confirm [desktop eligibility](https://developers.openai.com/plugins/deploy/desktop-only) before building around this route. Local MCP requires prior approval. A skill that needs desktop execution can declare `requires_local_executor`.
- **Existing app references and hooks** — Keep these packages in their [supported distribution channels](compatibility.md). They are excluded from current public submission.

## Prepare the listing

1. Use your own stable plugin name, verified publisher, clear English listing, example prompts and artwork. Include a square logo and composer icon. Use PNG, JPEG, WebP or SVG, at least 48 × 48 and at most 5 MiB per image. Raster dimensions must not exceed 4096 × 4096.
2. For localization, keep English in the base fields. See the `en-GB` example in [Project Brief](../plugins/advanced-plugin/plugin.json). The importer retains translated subtitles and descriptions. Check the [current display limitations](https://developers.openai.com/plugins/deploy/submission#translate-listing-text).
3. Use the appropriate publisher account and project. Check [submission permissions, identity and review requirements](https://developers.openai.com/plugins/deploy/submission) and [plugin guidelines](https://developers.openai.com/plugins/plugin-guidelines).
4. Run the following on the reviewed version. Substitute your registered name and ZIP filename.

```sh
python3 tools/marketplace.py check --public meeting-notes
python3 -m unittest discover -s tests -v
python3 tools/marketplace.py build
python3 -m zipfile -l dist/meeting-notes-0.2.0.zip
```

These [local checks](../tools/schemas/README.md) cover common submission problems. They cannot determine eligibility or approval. Test a clean install and the primary workflows in each target client.

## Submit and maintain

1. In the [Plugins dashboard](https://platform.openai.com/plugins), choose the verified developer identity. Upload the individual ZIP as a draft. Resolve metadata and skill findings using the [error reference](https://developers.openai.com/plugins/deploy/submission-errors).
2. For MCP, complete domain and authentication checks, connect the server and review tool scan results. Prepare five positive cases, three negative cases, a video walkthrough and release notes. Provide any required synthetic test account through the dashboard. Keep credentials and reviewer instructions outside the package.
3. Submit for review. Review the approved listing, then publish when ready. Confirm discovery, installation and behavior as an ordinary user.
4. For package changes, increase the version and upload a replacement ZIP for review. For a server URL or authentication change, follow the [staged MCP update process](https://developers.openai.com/plugins/deploy/submission#update-your-mcp-server). Monitor tool scans and test the published integration.

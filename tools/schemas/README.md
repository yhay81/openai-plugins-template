# Offline schema checks

These files are unmodified copies of the [Agent Plugins 1.0.0 schemas](https://github.com/agentplugins/agent-plugins-spec/tree/bd383552095128f6effe895b9257cfd580a6d179/schemas/1.0.0). They are distributed under the [Apache License 2.0](Apache-2.0.txt) under the [upstream licensing terms](https://github.com/agentplugins/agent-plugins-spec/blob/v1.0.0/LICENSE.md).

| Upstream file | SHA-256 |
| --- | --- |
| [plugin.schema.json](https://agent-plugins.org/schemas/1.0.0/plugin.schema.json) | `0a4aad95ce337878ad38802ebf0daa3fde76abe3f65400c86bcbb1ec0b3ab883` |
| [mcp.schema.json](https://agent-plugins.org/schemas/1.0.0/mcp.schema.json) | `6539175bfcdf43085855183e86da40ea94b166547a72b47ae9a0a390516d3acb` |

The validator uses local JSON Schema Draft 2020-12 documents. A package cannot select another schema or cause a download. The version follows [OpenAI's portable package requirements](https://developers.openai.com/plugins/deploy/submission#package-identity-and-components). Before changing it, verify client and upload support, compare the files with the upstream release and update the templates, tests and hashes together.

## What gets checked

- **Manifest.** The full `plugin.json` must match the upstream schema. The template also requires a three-part version and a skill, an MCP server or an existing app mapping.
- **MCP.** The 1.0.0 schema rejects every extra server field, including the [per-server extensions shown by OpenAI](https://developers.openai.com/plugins/build/plugins#configure-mcp-authentication). The validator separates only each server's `extensions` before checking the portable fields against the unmodified schema. It checks extension object types and OpenAI authentication settings separately. An OpenAI-specific configuration may fail a strict 1.0.0-only reader. The package and its ZIP retain the original bytes.
- **OpenAI metadata.** Template checks cover common field types, referenced files, onboarding, skill frontmatter, optional skill metadata, app IDs and translation lengths. Icon checks cover formats and size, SVG and PNG dimensions, and JPEG and WebP signatures.
- **Public directory.** The optional public checks add listing limits, brand color contrast, a packaged logo, HTTPS and authentication requirements for remote servers, and exclusions for app mappings and lifecycle hooks. They also check the [combined skill identity and agent metadata](https://developers.openai.com/plugins/deploy/submission-errors#skill-agent-metadata-errors). OpenAI can accept a logo through its dashboard. This template asks for one in the package for reproducible builds.

For public submissions the validator uses the stricter 1,024-character limit for the root `description` in the [upload error reference](https://developers.openai.com/plugins/deploy/submission-errors). The [field table](https://developers.openai.com/plugins/deploy/submission#package-identity-and-components) lists 4,000. Put longer listing text in `interface.longDescription`, which allows 4,000 characters.

## What still needs review

Verify artwork, contrast, the dashboard category, review materials and publisher eligibility. Review credentials, code, hook behavior and requested permissions. Test tool calls, authentication, skill activation and output quality in each supported client. The validator never runs plugin code, visits endpoints or confirms directory approval.

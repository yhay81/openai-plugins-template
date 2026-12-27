# Distribute and update plugins

| Audience | Delivery | Update path |
| --- | --- | --- |
| ChatGPT workspace with a repository on github.com | [GitHub sync](#github-sync) | Daily sync or manual refresh |
| Workspace using another Git host, including self-hosted GitHub or a dedicated enterprise domain | [Single-plugin ZIP](#zip) | Upload each new version |
| Codex CLI users with Git access | [Git marketplace](#cli) | Refresh the source and verify the installed copy |
| Public ChatGPT and Codex users | [Public plugin directory](publishing.md) | Submit for review and publish after approval |

## Before sharing

1. Confirm [client compatibility](compatibility.md), repository visibility and your intended audience. GitHub access and workspace distribution have different boundaries. An [internal GitHub repository](https://docs.github.com/en/enterprise-cloud@latest/repositories/creating-and-managing-repositories/about-repositories#about-internal-repositories) can be visible across an enterprise.
2. Inspect the [release catalog](../.agents/plugins/marketplace.json), all package files and any external connections. Test the [sample requests](../examples/README.md) with an ordinary member in an authorized test workspace. Default installation alone may leave skills-only plugins available to other eligible users. Check [workspace controls](https://help.openai.com/en/articles/11509118-admin-controls-security-and-compliance-for-plugins-and-apps).
3. Protect your distribution branch before import. New valid entries can be imported automatically. Prefer a fixed commit for a limited trial.

## GitHub sync

OpenAI documents workspace imports from public and private repositories on **github.com**. For other hosts, use a ZIP until support is confirmed. The importing admin needs read access, including any required organization approvals and SSO.

1. Open the [Admin Console](https://admin.openai.com/), select the workspace and choose **Plugins → Add → Import marketplace**.
2. Set **Source** to the repository URL, for example `https://github.com/ORG/REPO`. Omit the branch and folder. Leave **Path** blank for this template. The catalog lives at `.agents/plugins/marketplace.json`.
3. For **Branch, tag, or commit**, use a reviewed commit for a fixed snapshot or a protected branch such as `main` for ongoing updates. Authorize GitHub access.
4. Read **Import results** for each entry. Set **Available** or **Installed** as appropriate. Configure authentication, access to apps and allowed actions separately. Workspace sync ignores installation and authentication policies in the repository.
5. Ask a member to open **Plugins → workspace name**, install if needed and try the plugin in a new chat.

For a previously uploaded workspace plugin, see [moving it to GitHub management](https://learn.chatgpt.com/docs/enterprise/plugin-management#move-an-existing-plugin-to-github-management). The existing `pluginId` belongs in the marketplace entry. Confirm the ID and workspace before changing ownership of updates.

## ZIP

Use a clean checkout of the reviewed commit with the [development environment](../README.md#2-set-up-the-development-tools) active.

```sh
python3 tools/marketplace.py build
python3 -m zipfile -l dist/meeting-notes-0.2.0.zip
python3 -m zipfile -t dist/meeting-notes-0.2.0.zip
(cd dist && shasum -a 256 -c SHA256SUMS)
```

Use `sha256sum -c SHA256SUMS` on Linux. Compare checksums with a trusted build. Each upload must contain one plugin, with `plugin.json` at the ZIP root. Replace the example filename with the package and version you selected.

On supported GitHub hosts, a successful **Verify plugins** run on `main` uploads the individual ZIP or an outer `plugins.zip` for multiple packages. Extract the outer archive before uploading individual plugins. Download `SHA256SUMS` separately. The workflow skips artifact uploads on GitHub Enterprise Server.

- **Personal trial** — On ChatGPT web, choose **Plugins → Add ZIP file** if available.
- **Workspace upload** — An authorized admin selects **Plugins → Add → Upload plugin** and configures access. For subsequent manual uploads, select **Upload new version** on the existing plugin. Update GitHub-managed copies through GitHub.

See [ChatGPT plugin management](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt).

## CLI

Each user needs Git access to the repository. Substitute the actual host, organization and repository. Use your configured Git credential manager.

```sh
repo='https://HOST/ORG/REPO.git'
GIT_TERMINAL_PROMPT=0 git ls-remote "$repo" HEAD
codex plugin marketplace add "$repo" --ref main
codex plugin add meeting-notes@team-plugins
codex plugin list -m team-plugins --json
```

Use the catalog ID after `@`. Start a new session. Run `codex plugin marketplace upgrade team-plugins` to refresh a Git source, then verify the installed version. If the installed copy is stale, remove and reinstall the plugin. For a local checkout, see the [local trial](authoring.md#try-an-example-locally).

To remove the example and its source, run the following only if no other plugin needs that marketplace.

```sh
codex plugin remove meeting-notes@team-plugins
codex plugin marketplace remove team-plugins
```

See the [CLI reference](https://learn.chatgpt.com/docs/developer-commands#codex-plugin).

## Protect the distribution branch

For team repositories, add a real owner with write access in `.github/CODEOWNERS`, for example `* @ORG/plugin-maintainers`. Use a visible team with direct write access. In **Settings → Rules → Rulesets**, require pull requests, owner review, renewed approval after changes and both Python verification checks. Confirm exact check names from a successful run. See [CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners) and [rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets).

## Updates and recovery

| Situation | Action |
| --- | --- |
| New version | Increase the version, review the ZIP, merge and wait for daily sync or use **Plugins → Marketplaces → select marketplace → Sync now**. Test as a member. |
| Update missing | Inspect the saved report for individual errors. An invalid update leaves the previous working version installed. Correct it and sync again. |
| Regression | Limit access if needed. Restore the known working contents with a higher version and redistribute through the same channel. |
| Admin changes | The new admin imports with the same Source, Path and revision. Keep the existing marketplace during handover. |
| Retire one plugin | Unregister it, then disable the remaining workspace copy. Removing the entry leaves the copy in place. Deleting the marketplace removes all plugins imported through it. |

[OpenAI GitHub sync guide](https://help.openai.com/en/articles/20001504-importing-and-syncing-plugin-marketplaces-from-github) | [Ownership and deletion](https://learn.chatgpt.com/docs/enterprise/plugin-management)

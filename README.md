# ChatGPT & Codex Plugin Template

Build a plugin, try it locally, and distribute it through a team marketplace or a ZIP. Start with **Meeting Notes**, a working skill that needs no external service, or copy one of six examples into your own plugin.

[Quick start](#quick-start) | [Examples](#choose-a-starting-point) | [Authoring](docs/authoring.md) | [Compatibility](docs/compatibility.md) | [Distribution](docs/distribution.md) | [Public directory](docs/publishing.md)

## Quick start

Choose **Use this template → Create a new repository** on GitHub. Clone your copy, open its root and review the [release catalog](.agents/plugins/marketplace.json). For a private workspace, check your organization's repository and sharing rules before importing anything.

### 1. Try the included plugin

**Codex CLI** can install the example directly from this checkout. These commands change your local Codex settings. Use a unique [marketplace ID](docs/authoring.md#name-your-marketplace) if you already have a catalog named `team-plugins`.

```sh
codex plugin marketplace add .
codex plugin add meeting-notes@team-plugins
codex plugin list -m team-plugins --json
```

**ChatGPT** users can [build a ZIP](#2-set-up-the-development-tools), then select **Plugins → Add ZIP file** on the web if workspace settings permit. Choose `dist/meeting-notes-0.2.0.zip`.

Start a new chat, select **Meeting Notes** and try this prompt.

> Summarize these notes. We agreed to hold the demo on Monday. Design will send the slides by Friday. Book a room. The venue is undecided.

Look for the Monday decision, two tasks and an open question about the venue. The room booking should have no invented owner or date. [See a complete answer and edge cases](examples/meeting-notes.md).

### 2. Set up the development tools

Use **Python 3.11+** and Git. The examples do not depend on the validator's Python environment. On Windows, use `py -3` instead of `python3` to create the environment, run `.venv\Scripts\Activate.ps1` in PowerShell, then use `python` for the remaining commands.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --require-hashes -r requirements.txt
python3 tools/marketplace.py check
python3 tools/marketplace.py build
```

The build creates one ZIP per registered plugin and `dist/SHA256SUMS`. Validation uses [bundled schemas](tools/schemas/README.md) offline. Only **Meeting Notes** is registered in a fresh checkout.

### 3. Make your first plugin

```sh
python3 tools/marketplace.py list
python3 tools/marketplace.py new team-editor --from basic-skill --display-name "Team Editor"
python3 tools/marketplace.py check team-editor
```

Edit the copy in `plugins/team-editor/`. The original stays intact. Review the publisher, instructions, assets and inherited permissions. Follow [Authoring](docs/authoring.md) to start from scratch, test your changes and register a finished package.

## Choose a starting point

| Example | What you can reuse | Runtime |
| --- | --- | --- |
| [Meeting Notes](plugins/meeting-notes) | Decisions, owners, missing inputs and corrections | Instructions only |
| [Plain English](plugins/basic-skill) | A short skill with a precise trigger and output | Instructions only |
| [Release Desk](plugins/multi-skill) | Two skills for release notes and rollout plans | Instructions only |
| [Issue Summary](plugins/scripted-skill) | A CSV validator, fixture, reference guide and repeatable counts | Local Python |
| [Demo Catalog](plugins/mcp-plugin) | A working, read-only MCP tool with synthetic inventory | Local Python over stdio |
| [Document Brief](plugins/app-integration) | A reference to an approved workspace app | Requires your app ID |
| [Project Brief](plugins/advanced-plugin) | Onboarding, reusable references, a template and localized listing metadata | Packaged files |

[Run the example checks](examples/README.md) | [Connect a service with OAuth](examples/authentication/README.md#remote-oauth) | [Try an optional desktop hook](examples/hooks/README.md) | [Design an onboarding flow](examples/onboarding/README.md)

## Release workflow

1. **Develop** in a local folder. Use `check NAME` for one plugin or `check --all` for every folder, including drafts.
2. **Register** only the plugins you intend to share. A workspace sync can import new catalog entries automatically.
3. **Verify** with the [test suite](CONTRIBUTING.md#verify-a-change) and [version checks](docs/authoring.md#update-or-remove-a-plugin). Inspect each ZIP before sharing it.
4. **Distribute** through [GitHub sync, ZIP or Codex CLI](docs/distribution.md). Use [public submission](docs/publishing.md) for the shared ChatGPT and Codex directory.

The [CI workflow](.github/workflows/verify.yml) tests Python 3.11 and 3.15, checks version changes and builds reproducible archives. Successful runs on `main` can upload artifacts. Workspace administration and public submission remain separate steps.

## Scope and license

This independent community template uses the [OpenAI portable package layout](https://developers.openai.com/plugins/build/plugins#plugin-structure) and same-repository marketplace entries. Client support varies by [surface and distribution channel](docs/compatibility.md).

[MIT license](LICENSE) for the template and sample plugins. The [vendored schemas](tools/schemas/README.md) use Apache 2.0. See [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md).

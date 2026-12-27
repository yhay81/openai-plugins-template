# Contributing

Thanks for helping people build usable ChatGPT and Codex plugins. Keep each change focused on a workflow someone can try. Write docs, messages, tests and examples in English and use fictional data.

## Start a change

1. Set up the [Python environment](README.md#2-set-up-the-development-tools). Use a development copy for installation experiments.
2. Read [Authoring](docs/authoring.md). Keep optional demos and new integrations out of the release catalog unless the change explicitly calls for distribution.
3. Include a working example, a missing-input case and a request that should leave the plugin inactive. When changing an existing registered plugin, increase its version and document the effect on users.

## Verify a change

Stage the reviewed files first. The build refuses untracked files inside registered packages.

```sh
python3 tools/marketplace.py check
python3 -m unittest discover -s tests -v
python3 tools/marketplace.py build
```

Use `check --base origin/main` to compare with the release branch. Run `check --all` for a complete template checkout or `check NAME` for a single example. For public packages, add `--public`. Inspect the ZIP file list, checksum and included scripts. In your pull request record which clients you tested and any untested behavior.

The test suite executes the sample Python helpers and the local MCP server with fictional fixtures. Review code from untrusted contributions before running it. The suite needs no model credentials, workspace connection or live OAuth service. Its CLI tests build isolated catalogs so generated repositories can retire examples.

## Maintain dependencies and schemas

- Development dependencies live in `requirements.in`. To refresh pins with [uv](https://docs.astral.sh/uv/), run `uv pip compile requirements.in --universal --python-version 3.11 --generate-hashes --upgrade --output-file requirements.txt`. Review the resolved versions and hashes. Test clean environments for the Python versions in CI.
- Follow the [schema provenance notes](tools/schemas/README.md) before updating the offline validator. Preserve third-party licenses.
- Pin GitHub Actions to reviewed full commit IDs and keep the tag in a comment. Run `actionlint` if you edit workflows.

## Review and release

Describe new permissions, actions, hosts and rollback steps in the [pull request template](.github/pull_request_template.md). A merged change can be picked up automatically by a workspace. Follow [distribution](docs/distribution.md) for team updates and [publishing](docs/publishing.md) for directory submissions. Report sensitive issues using [Security](SECURITY.md).

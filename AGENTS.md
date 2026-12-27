# Working in this repository

- Write repository content, examples, CLI output and generated files in English. Answer users in their language.
- Follow [Authoring](docs/authoring.md). Keep drafts out of the catalog until registration is requested. Use fictional data. Never include credentials, private records or customer documents.
- Increase the version of each changed registered plugin. Test a normal request, missing input and a request that should not trigger it. Identify new connections, permissions, scripts and side effects in review.
- Activate the environment from the [quick start](README.md#quick-start). Run `python3 tools/marketplace.py check` and `python3 -m unittest discover -s tests -v`. Check unregistered examples by name. Before distribution, run `python3 tools/marketplace.py build` and inspect the archives.
- Treat GitHub changes, workspace settings and public publication as separate actions. A push to a synced branch can affect members on the next sync. See [Distribution](docs/distribution.md).

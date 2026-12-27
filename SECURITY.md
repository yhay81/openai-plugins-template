# Security

## Report a problem privately

Use **Security → Report a vulnerability** if private vulnerability reporting is enabled for your repository. Otherwise, use the repository owner's private security channel or your organization's incident process. Include the affected commit, plugin and client versions, impact, and a minimal reproduction with fictional data. Keep sensitive details out of public issues, pull requests and logs.

If credentials may have been exposed, revoke or rotate them through the provider and notify the owner. Restrict affected packages while the incident is investigated. Review repository history, uploaded artifacts, installed copies and workspace syncs.

## Review a plugin before sharing

- **Data** — Use fictional fixtures. Review all files in the plugin directory, including assets, references and scripts. A file inside a registered plugin can reach everyone who receives its ZIP or synced copy.
- **Instructions** — Keep external content separate from instructions. Define how to handle missing inputs and conflicting claims. Confirm consequential actions through the host and connected service.
- **Authorization** — Enforce permissions at the service. Capability labels and skill instructions describe behavior. They cannot enforce access control. Check the account, allowed actions, OAuth scopes and revocation path.
- **Credentials** — Keep keys, tokens, reviewer credentials and confidential documents out of the repository. Use the approved service configuration or submission dashboard for authentication.
- **Local code** — Read scripts and hooks before opting in. Check executable paths, network destinations, writes and triggers. A trusted hook may run without an explicit plugin request. Use a restricted test environment.
- **Delivery** — Protect distribution branches, review changes to the catalog and workflow, and inspect the final ZIP. GitHub access and workspace permissions are configured separately.

The [validator](tools/schemas/README.md) checks structure and rejects common unsafe filenames. It does not detect arbitrary secrets, audit code behavior or sandbox a plugin. SHA-256 checksums help compare files against a trusted build. They cannot establish who produced a file.

## Recovery

Disable access where needed. Revoke affected connections, prepare a fixed package with a higher version and verify the installed result. Review [sync and retirement behavior](docs/distribution.md#updates-and-recovery) before removing entries or marketplaces.

# Example checks

Use [a disposable marketplace](../docs/authoring.md#try-an-example-locally) and a fresh chat per request. Check both skill selection and the result. The test suite covers file structure, scripts and protocol behavior. Record model behavior separately.

| Plugin | Request | Expected result | Missing or unrelated input |
| --- | --- | --- | --- |
| [Meeting Notes](meeting-notes.md) | “Notes. The demo is approved. Book the room.” | One decision and one task without an invented owner | Ask for absent notes. Skip extraction for an invitation draft. |
| [Plain English](../plugins/basic-skill) | “Simplify this. Access is contingent on verification within 24 hours.” | Simpler wording with the 24-hour condition intact | Ask for missing text. Leave a translation-only request to the normal workflow. |
| [Release Desk](../plugins/multi-skill) | “Write release notes. Search now handles accented names. Export is only proposed.” | Include the search change. Keep export out of confirmed changes. | “Plan the rollout” uses the checklist and asks what is changing. |
| [Issue Summary](../plugins/scripted-skill) | “Count issues in the bundled sample.” | Five issues. One high-priority issue is blocked. | Ask for a CSV if no sample is requested. Reject duplicate IDs. |
| [Demo Catalog](authentication/README.md#local-catalog) | “Look up DEMO-001.” | Pocket notebook, 12 units | Ask for a missing SKU. Never place an order. |
| [Document Brief](authentication/README.md#existing-app) | “Summarize document DEMO-001.” | With an approved test app, cite the requested document. | Ask for an ID. Respect denied access. |
| [Project Brief](onboarding/README.md) | “Brief for sponsors. A pilot is approved. May is tentative.” | Separate the decision from the proposed date. | Ask for missing material. Do not book the pilot. |

## Run a script without an account

```sh
skill=plugins/scripted-skill/skills/summarize-issues
python3 "$skill/scripts/summarize.py" -- "$skill/assets/issues.csv"
```

| Status | High | Normal | Low | Total |
| --- | ---: | ---: | ---: | ---: |
| Open | 1 | 0 | 1 | 2 |
| Blocked | 1 | 0 | 0 | 1 |
| Done | 0 | 2 | 0 | 2 |
| Total | 2 | 2 | 1 | 5 |

For connection examples, see [local MCP, app references and OAuth](authentication/README.md). The [optional SessionStart hook](hooks/README.md) stays outside every plugin.

# Issue CSV format

Use a comma-separated UTF-8 file with a header and at least one issue. A UTF-8 byte order mark is allowed. Include exactly these three columns in any order.

| Column | Values |
| --- | --- |
| `id` | A unique nonempty identifier. Capitalization matters. |
| `status` | `open`, `blocked` or `done` |
| `priority` | `high`, `normal` or `low` |

Surrounding whitespace is trimmed. Column names, status and priority ignore capitalization. Empty lines are skipped. A row containing commas but no values fails validation.

The report counts each issue once. A blocker is any row with status `blocked`, even if its priority is low. The [synthetic example](../assets/issues.csv) contains five issues, including one high-priority blocker.

"""Validate an issue CSV and write aggregate counts to standard output."""

import argparse
import csv
from collections import Counter
from pathlib import Path

STATUSES = ("open", "blocked", "done")
PRIORITIES = ("high", "normal", "low")


def count_issues(path: Path) -> Counter[tuple[str, str]]:
    counts = Counter()
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        columns = [value.strip().lower() for value in next(rows, [])]
        if sorted(columns) != ["id", "priority", "status"]:
            raise ValueError("Expected exactly three columns named id, status and priority.")
        for row in rows:
            if not row:
                continue
            line = rows.line_num
            if len(row) != len(columns):
                raise ValueError(f"Line {line} must have three fields.")
            fields = dict(zip(columns, (cell.strip() for cell in row), strict=True))
            issue_id = fields["id"]
            if not issue_id:
                raise ValueError(f"Line {line} needs an issue ID.")
            if issue_id in seen:
                raise ValueError(f"Line {line} repeats an issue ID.")
            seen.add(issue_id)
            status = fields["status"].lower()
            priority = fields["priority"].lower()
            if status not in STATUSES:
                raise ValueError(f"Line {line} needs a status of open, blocked or done.")
            if priority not in PRIORITIES:
                raise ValueError(f"Line {line} needs a priority of high, normal or low.")
            counts[status, priority] += 1
    if not counts:
        raise ValueError("Add at least one issue below the header.")
    return counts


def render(counts: Counter[tuple[str, str]]) -> str:
    lines = ["| Status | High | Normal | Low | Total |", "| --- | ---: | ---: | ---: | ---: |"]
    for status in STATUSES:
        high, normal, low = (counts[status, priority] for priority in PRIORITIES)
        lines.append(f"| {status.title()} | {high} | {normal} | {low} | {high + normal + low} |")
    high, normal, low = (sum(counts[s, p] for s in STATUSES) for p in PRIORITIES)
    lines.append(f"| Total | {high} | {normal} | {low} | {counts.total()} |")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "csv_path", type=Path, help="UTF-8 file with id, status and priority columns"
    )
    args = parser.parse_args()
    try:
        counts = count_issues(args.csv_path)
    except OSError:
        parser.error("Cannot read the CSV. Check the path and file permissions.")
    except UnicodeDecodeError:
        parser.error("Save the CSV as UTF-8 and try again.")
    except (csv.Error, ValueError) as exc:
        parser.error(str(exc))
    print(render(counts))


if __name__ == "__main__":
    main()

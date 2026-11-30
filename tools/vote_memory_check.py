"""Will a real test vote fit in memory now? (10.2.0)

The 00:15 night run runs this before a real test vote, after it has stopped Msty's other programs. It measures
memory the way a vote does: free RAM plus free graphics memory plus the models the voters' model server holds
(each voter unloads them first), against the largest voter's first model plus 3 GB to spare. Before, the night
run asked for 16 GB of RAM alone and so skipped votes that would have fitted.

    .venv\\Scripts\\python.exe tools\\vote_memory_check.py

Prints one line of JSON. Exit code 0: it fits; 1: it does not; 2: it cannot tell (for example, the voters'
model server did not answer).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    from integrations.mcp.tribunal_job import memory_report

    report = memory_report()
    print(json.dumps(report))
    return {True: 0, False: 1}.get(report.get("fits"), 2)


if __name__ == "__main__":
    raise SystemExit(main())

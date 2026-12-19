"""Ledger + README entries for the modular candidates (src/candidates.py -> submissions/sub_XXX.ipynb).

    python3 src/ledger_modular.py sub_018=b2-fixed sub_019=b2-fixed-grounding ...      # idempotent (keyed by file)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import inputs  # noqa: E402
from candidates import CANDIDATES  # noqa: E402
from submission_utils import record_submission_ledger  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def main(pairs: list[str]) -> None:
    for pair in pairs:
        sub, key = pair.split("=")
        c = CANDIDATES[key]
        nb = json.loads((REPO / "submissions" / f"{sub}.ipynb").read_text())
        record_submission_ledger({
            "file": f"{sub}.ipynb", "variant": c.key, "parent": "sub_016", "features": sorted(c.flags) or ["bug-fixes"],
            "base": "src/agent/* modules (B2 line, bug-fixed) packaged by src/package_agent.py",
            "hypothesis": c.hypothesis, "decision_rule": c.success, "risks": c.risks, "flags": dict(c.flags),
            "pinned_inputs": nb["metadata"]["kaggle"]["dataSources"], "public_lb": None, "local_eval": None, "kernel_eval": None,
        }, REPO / "results" / "submissions_ledger.json")
        print("ledger:", sub, key)


if __name__ == "__main__":
    main(sys.argv[1:])

"""Allow running `python3 -m agent_rules`."""

from __future__ import annotations

import sys

from agent_rules.cli import main

if __name__ == "__main__":
    sys.exit(main())

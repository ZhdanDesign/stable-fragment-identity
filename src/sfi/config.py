"""Runtime configuration."""

from __future__ import annotations

import os
from pathlib import Path

#: Where benchmark reports and metrics are written.
RESULTS_DIR = Path(os.environ.get("SFI_RESULTS", "results"))

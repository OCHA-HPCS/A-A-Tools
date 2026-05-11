"""Allow running the initial-impact CLI as: python -m scripts.initial_impact"""

import sys

from .cli import main

sys.exit(main())

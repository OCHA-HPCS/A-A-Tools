"""Allow running validation pipeline as a module.

Usage: python -m scripts.validation.run [collect|validate|full] ...
"""

from .run import main

main()

"""Allow ``python -m hydroterrain ...`` (without ``.cli``).

This is a courtesy alias: ``python -m hydroterrain inspect ...`` is
equivalent to ``python -m hydroterrain.cli inspect ...``. Many users
expect the shorter form by analogy with ``python -m pytest``.
"""
from hydroterrain.cli import main

raise SystemExit(main())

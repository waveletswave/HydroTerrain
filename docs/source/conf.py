"""Minimal Sphinx configuration for HydroTerrain.

Build with::

    cd docs/source && sphinx-build -b html . ../build

To install Sphinx (not required for test/CLI use)::

    pip install sphinx sphinx-rtd-theme
"""
import os
import sys

# Make the package importable so autodoc can find it
sys.path.insert(0, os.path.abspath("../.."))

import hydroterrain  # noqa: E402

# -- Project info -----------------------------------------------------------
project = "HydroTerrain"
author = "Yiyun Song"
release = hydroterrain.__version__
copyright = "2026, Yiyun Song"

# -- General config ---------------------------------------------------------
extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",   # NumPy-style docstrings
    "sphinx.ext.viewcode",
]

templates_path = ["_templates"]
exclude_patterns = []
napoleon_numpy_docstring = True
autodoc_member_order = "bysource"

# -- HTML output ------------------------------------------------------------
html_theme = "sphinx_rtd_theme"
html_static_path = []

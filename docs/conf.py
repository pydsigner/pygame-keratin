"""Sphinx configuration for pygame-keratin."""

import os
import sys
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

project = 'pygame-keratin'
author = 'Daniel Foerster'
copyright = '2026, Daniel Foerster'

extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.intersphinx',
    'sphinx.ext.napoleon',
]

autodoc_member_order = 'bysource'
autodoc_typehints = 'description'
autodoc_class_signature = 'mixed'
autoclass_content = 'both'
autodoc_inherit_docstrings = True
autodoc_default_options = {
    'members': True,
    'show-inheritance': True,
}

napoleon_google_docstring = True
napoleon_numpy_docstring = False
napoleon_include_init_with_doc = False
napoleon_use_param = True
napoleon_use_rtype = True

intersphinx_mapping = {
    'python': ('https://docs.python.org/3', None),
}

exclude_patterns = ['_build']
html_theme = 'alabaster'
html_title = 'pygame-keratin'

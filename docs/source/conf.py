# Configuration file for the Sphinx documentation builder.
#
# Minihorn Spectrometer Documentation
# BINGO Collaboration - 2026
#
# This file only contains a selection of the most common options. For a full
# list see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Path setup --------------------------------------------------------------

# If extensions (or modules to document) are in another directory,
# add these directories to sys.path here. If the directory is relative to the
# documentation root, use os.path.abspath to make it absolute, like shown here.

import os
import sys

sys.path.insert(0, os.path.abspath("../../src"))

# Import version information
try:
    from minihorn._version import __author__, __copyright__, __version__
except ImportError:
    __version__ = "1.0.0"
    __author__ = "BINGO Collaboration"
    __copyright__ = "Copyright (c) 2026 BINGO Collaboration"

# -- Project information -----------------------------------------------------

project = "Minihorn Spectrometer"
copyright = __copyright__
author = __author__

# The full version, including alpha/beta/rc tags
release = __version__
version = __version__

# -- General configuration ---------------------------------------------------

# Add any Sphinx extension module names here, as strings. They can be
# extensions coming with Sphinx (named 'sphinx.ext.*') or your custom
# ones.
extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "sphinx.ext.doctest",
    "sphinx.ext.intersphinx",
    "sphinx.ext.todo",
    "sphinx.ext.coverage",
    "sphinx.ext.mathjax",
    "sphinx.ext.ifconfig",
    "sphinx.ext.viewcode",
    "sphinx.ext.githubpages",
    "sphinx.ext.napoleon",
    "sphinx.ext.linkcode",
    "myst_parser",
]

# Add any paths that contain templates here, relative to this directory.
templates_path = ["_templates"]

# List of patterns, relative to source directory, that match files and
# directories to ignore when looking for source files.
# This pattern also affects html_static_path and html_extra_path.
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]

# The master toctree document.
master_doc = "index"

# Source file suffixes - simplified for myst_parser
source_suffix = [".rst", ".md"]

# MyST parser configuration
myst_enable_extensions = [
    "deflist",
    "tasklist",
    "dollarmath",
    "amsmath",
    "colon_fence",
    "attrs_inline",
    "html_image",
]

# Enable markdown in autosummary
autosummary_generate = True

# -- Options for HTML output -------------------------------------------------

# The theme to use for HTML and HTML Help pages.  See the documentation for
# a list of builtin themes.
html_theme = "sphinx_rtd_theme"

# Add any paths that contain custom static files (such as style sheets) here,
# relative to this directory. They are copied after the builtin static files,
# so a file named "default.css" will overwrite the builtin "default.css".
html_static_path = ["_static"]

# Custom CSS files
html_css_files = [
    "custom.css",
]

# Theme options are theme-specific and customize the look and feel of a theme
# further.  For a list of options available for each theme, see the
# documentation.
html_theme_options = {
    "canonical_url": "",
    "analytics_id": "",  #  Provided by Google in your dashboard
    "logo_only": False,
    "display_version": True,
    "prev_next_buttons_location": "bottom",
    "style_external_links": False,
    "vcs_pageview_mode": "",
    "style_nav_header_background": "#2980B9",
    # Toc options
    "collapse_navigation": True,
    "sticky_navigation": True,
    "navigation_depth": 4,
    "includehidden": True,
    "titles_only": False,
}

# The name of the Pygments (syntax highlighting) style to use.
pygments_style = "sphinx"

# -- Options for intersphinx extension ---------------------------------------

# Example configuration for intersphinx: refer to the Python standard library.
intersphinx_mapping = {
    "python": ("https://docs.python.org/3/", None),
    "numpy": ("https://numpy.org/doc/stable/", None),
    "scipy": ("https://docs.scipy.org/doc/scipy/", None),
    "matplotlib": ("https://matplotlib.org/stable/", None),
    "h5py": ("https://docs.h5py.org/en/stable/", None),
}

# -- Options for autodoc extension ------------------------------------------

# Automatically extract typehints
autodoc_typehints = "description"
autodoc_typehints_description_target = "documented"

# Include both class docstring and __init__ docstring
autoclass_content = "both"

# Order members by source order
autodoc_member_order = "bysource"

# Mock imports for modules that might not be available during doc build
autodoc_mock_imports = ["gnuradio", "uhd", "osmosdr", "rtlsdr", "pyrtlsdr"]

# -- Options for Napoleon extension -----------------------------------------

napoleon_google_docstring = True
napoleon_numpy_docstring = True
napoleon_include_init_with_doc = False
napoleon_include_private_with_doc = False
napoleon_include_special_with_doc = True
napoleon_use_admonition_for_examples = False
napoleon_use_admonition_for_notes = False
napoleon_use_admonition_for_references = False
napoleon_use_ivar = False
napoleon_use_param = True
napoleon_use_rtype = True

# -- Options for todo extension ---------------------------------------------

# If true, `todo` and `todoList` produce output, else they produce nothing.
todo_include_todos = True

# -- Options for linkcode extension -----------------------------------------


def linkcode_resolve(domain, info):
    """Resolve function to link source code to GitHub."""
    if domain != "py":
        return None
    if not info["module"]:
        return None

    # This would link to GitHub source - customize as needed
    filename = info["module"].replace(".", "/")
    return (
        f"https://github.com/BINGO-Collaboration/Minihorn/blob/main/src/{filename}.py"
    )


# -- Custom configuration ---------------------------------------------------

# HTML context for templating
html_context = {
    "display_github": True,
    "github_user": "BINGO-Collaboration",
    "github_repo": "Minihorn",
    "github_version": "main",
    "conf_py_path": "/docs/source/",
}

# HTML title
html_title = f"{project} v{version}"

# HTML short title
html_short_title = "Minihorn"

# Favicon
# html_favicon = '_static/favicon.ico'

# Logo
# html_logo = '_static/logo.png'

# Last updated format
html_last_updated_fmt = "%b %d, %Y"

# Show source link
html_show_sourcelink = True

# Show Sphinx link
html_show_sphinx = True

# Show copyright
html_show_copyright = True

# Search language
html_search_language = "pt"

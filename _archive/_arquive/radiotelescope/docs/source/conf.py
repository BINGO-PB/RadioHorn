# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = 'Radiotelescope'
copyright = '2024, Luciano Barosi'
author = 'Luciano Barosi'
release = '2024'

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

# Extensões do Sphinx
extensions = [
    'sphinx.ext.autodoc',          # Gera documentação do código automaticamente
    'sphinx.ext.napoleon',         # Suporte a docstrings estilo Google/Numpy
    'sphinx.ext.viewcode',         # Links para o código-fonte
    'sphinx_autodoc_typehints',    # Suporte a type hints do Python
]

# Configuração do tema Read the Docs
html_theme = 'sphinx_rtd_theme'

# Pastas para arquivos estáticos (como CSS)
html_static_path = ['_static']

# Pastas para ignorar durante o build
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store']

# Configurações do autodoc
autodoc_member_order = 'bysource'    # Ordem dos membros conforme aparecem no código
autodoc_typehints = 'description'   # Mostra type hints como parte da descrição

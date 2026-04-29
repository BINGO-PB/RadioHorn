# src/minihorn/viewer/__init__.py
"""
Módulo de visualização científica do Minihorn.

Fornece visualizador interativo baseado em Panel + HoloViews
para análise de dados espectrais em tempo real.

Copyright (c) 2026 BINGO Collaboration
Last modified: 2026-03-06
"""

from .viewer import MinihornScientificViewer, create_app, main

__version__ = "2.0.0"
__all__ = ["main", "create_app", "MinihornScientificViewer"]

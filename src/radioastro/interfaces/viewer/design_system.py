"""Sistema de design centralizado (CSS e Temas Bokeh/HoloViews)."""

from __future__ import annotations

PALETTE = {
    # Tema Slate Dark (o experimento Hermathena foi revertido)
    "fundo": "#030712",
    "superficie": "#0f172a",
    "superficie_clara": "#1e293b",
    "borda": "rgba(255, 255, 255, 0.10)",
    # Grades com contraste suficiente sobre o fundo escuro
    "grade": "rgba(203, 213, 225, 0.30)",
    "grade_fraca": "rgba(203, 213, 225, 0.15)",
    "texto": "#f8fafc",
    "texto_suave": "#cbd5e1",
    "texto_fraco": "#94a3b8",
    "primaria": "#0f172a",
    "secundaria": "#f59e0b",
    "acento_1": "#06b6d4",
    "acento_2": "#2ecc71",
    "tempo": "#e74c3c",
    "sucesso": "#10b981",
    "perigo": "#ef4444",
    # Espectro integrado: baseline contínua azul, métrica suavizada em tom
    # mais escuro e limites com cores quentes/frias de alto contraste.
    "baseline": "#3b82f6",
    "suavizada": "#0e7490",
    "minimo": "#1d4ed8",
    "maximo": "#f97316",
}

# CSS Global injetável para customização estética avançada
RAW_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700&display=swap');

/* Aplicar fonte Plus Jakarta Sans e cor clara globalmente */
body, .bk-root, .bk-root label, .bk-root span, .bk-root .bk-slider-title, .bk-root .bk-slider-value, .bk-root .bk-label {
    font-family: 'Plus Jakarta Sans', sans-serif !important;
    color: #cbd5e1 !important;
}

/* Customização dos painéis e cards do Panel (Antigravity Glassmorphism) */
.bk-card {
    background-color: rgba(15, 23, 42, 0.4) !important; /* Slate 900 com 40% opacidade */
    backdrop-filter: blur(16px) !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    border-radius: 16px !important;
    box-shadow: 0 20px 40px rgba(0, 0, 0, 0.2) !important; /* Sombra profunda difusa */
    overflow: hidden !important;
    margin-bottom: 16px !important;
    transition: all 0.4s cubic-bezier(0.16, 1, 0.3, 1) !important; /* Butter-smooth */
}

.bk-card:hover {
    box-shadow: 0 30px 60px rgba(0, 0, 0, 0.3) !important;
    transform: translateY(-2px) !important; /* Efeito flutuante */
}

.bk-card-header {
    background-color: #0f172a !important; /* Slate 900 */
    border-bottom: 1px solid rgba(255, 255, 255, 0.08) !important;
    padding: 12px 16px !important;
    color: #f8fafc !important; /* Slate 50 */
    font-weight: 600 !important;
    font-size: 14px !important;
    /* Harden: Text overflow protection */
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
}

/* Customização dos widgets de entrada */
.bk-input {
    background-color: rgba(15, 23, 42, 0.6) !important; /* Slate 900 translúcido */
    backdrop-filter: blur(8px) !important;
    color: #f8fafc !important;
    border: 1px solid #334155 !important; /* Slate 700 */
    border-radius: 8px !important;
    padding: 8px 12px !important;
    font-size: 13px !important;
    transition: all 0.2s ease !important;
}

.bk-input:focus {
    border-color: #06b6d4 !important; /* Cyan 500 */
    box-shadow: 0 0 0 2px rgba(6, 182, 212, 0.25) !important;
    outline: none !important;
}

.bk-input:focus-visible {
    border-color: #06b6d4 !important;
    box-shadow: 0 0 0 4px rgba(6, 182, 212, 0.4) !important;
    outline: none !important;
}

/* Botões do Bokeh/Panel */
.bk-btn {
    border-radius: 8px !important;
    font-weight: 600 !important;
    font-size: 13px !important;
    transition: all 0.2s cubic-bezier(0.25, 1, 0.5, 1) !important; /* Mais responsivo e elástico */
    padding: 8px 16px !important;
    outline: none !important;
    /* Harden: text overflow */
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
}

.bk-btn:active {
    transform: translateY(2px) !important; /* Clique mecânico profundo */
    box-shadow: inset 0 4px 8px rgba(0,0,0,0.4) !important;
}

.bk-btn:focus-visible {
    box-shadow: 0 0 0 4px rgba(6, 182, 212, 0.4) !important;
}

.bk-btn-success {
    background-color: #10b981 !important; /* Emerald 500 */
    border-color: #10b981 !important;
}
.bk-btn-success:hover {
    background-color: #059669 !important;
    transform: translateY(-1px);
    box-shadow: 0 4px 12px rgba(16, 185, 129, 0.2) !important;
}

.bk-btn-danger {
    background-color: #ef4444 !important; /* Red 500 */
    border-color: #ef4444 !important;
}
.bk-btn-danger:hover {
    background-color: #dc2626 !important;
    transform: translateY(-1px);
    box-shadow: 0 4px 12px rgba(239, 68, 68, 0.2) !important;
}

.bk-btn-primary {
    background-color: #06b6d4 !important; /* Cyan 500 */
    border-color: #06b6d4 !important;
}
.bk-btn-primary:hover {
    background-color: #0891b2 !important;
    transform: translateY(-1px);
    box-shadow: 0 4px 12px rgba(6, 182, 212, 0.2) !important;
}

.bk-btn-light {
    background-color: #334155 !important; /* Slate 700 */
    border-color: #475569 !important;
    color: #f8fafc !important;
}
.bk-btn-light:hover {
    background-color: #475569 !important;
    transform: translateY(-1px);
}

/* Customização de Sliders */
.noUi-connect {
    background: #06b6d4 !important; /* Cyan 500 */
}
.noUi-handle {
    background: #f8fafc !important;
    border: 1px solid #06b6d4 !important;
    border-radius: 50% !important;
    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1) !important;
    outline: none !important;
}

.noUi-handle:focus-visible {
    box-shadow: 0 0 0 4px rgba(6, 182, 212, 0.4) !important;
}

/* Caixas discretas da coluna de parâmetros de aquisição */
.param-box {
    background: rgba(2, 6, 23, 0.55) !important;
    border: 1px solid rgba(148, 163, 184, 0.16) !important;
    border-left: 2px solid rgba(245, 158, 11, 0.45) !important;
    border-radius: 10px !important;
    padding: 10px 12px 12px 12px !important;
    gap: 4px !important;
}

.param-box label,
.param-box .bk-slider-title {
    font-size: 11px !important;
    text-transform: none !important;
    letter-spacing: 0 !important;
    color: #94a3b8 !important;
}

/* Painel de configurações da suíte (cogwheel da barra lateral). O Panel
   renderiza dentro de um shadow root, então estas regras precisam vir do
   raw_css injetado (o CSS do template.html não alcança). */
.config-overlay {
    position: fixed !important;
    inset: 0 !important;
    z-index: 1000 !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    background: rgba(3, 7, 18, 0.72) !important;
    backdrop-filter: blur(6px) !important;
    padding: 24px !important;
}

.config-card {
    background: #0f172a !important;
    border: 1px solid rgba(255, 255, 255, 0.12) !important;
    border-radius: 14px !important;
    padding: 18px !important;
    box-shadow: 0 24px 48px rgba(0, 0, 0, 0.55) !important;
    margin: auto !important;
}

.config-hidden {
    display: none !important;
}

/* Abas */
.bk-tabs-header .bk-tab {
    font-size: 13px !important;
    font-weight: 500 !important;
    padding: 10px 16px !important;
    border-bottom: 2px solid transparent !important;
    transition: all 0.2s ease !important;
}
.bk-tabs-header .bk-tab.bk-active {
    color: #06b6d4 !important;
    border-bottom: 2px solid #06b6d4 !important;
}

/* Removidas definições de scrollbar duplicadas (agora são controladas pelo template.html) */
"""


def apply_plot_theme(plot, element) -> None:
    """Hook do HoloViews para aplicar o tema Slate Dark nas figuras do Bokeh."""
    fig = plot.state

    # Cores de Fundo (Weightless/Translúcido para o Antigravity UI)
    fig.background_fill_color = None  # Transparente para herdar o fundo de vidro
    fig.border_fill_color = None  # Transparente para herdar o fundo de vidro
    fig.outline_line_color = "rgba(255, 255, 255, 0.1)"

    # Linhas de Grade
    for grid in fig.grid:
        grid.grid_line_color = PALETTE["grade"]
        grid.grid_line_alpha = 1.0

    # Eixos e Rótulos
    for axis in fig.axis:
        axis.axis_label_text_font = "Plus Jakarta Sans"
        axis.axis_label_text_color = "#cbd5e1"  # Slate 300 (mais contraste)
        axis.axis_label_text_font_style = "normal"

        axis.major_label_text_font = "Plus Jakarta Sans"
        axis.major_label_text_color = "#94a3b8"  # Slate 400 (mais contraste)
        axis.major_label_text_font_size = "9pt"

        axis.major_tick_line_color = "#1e293b"
        axis.minor_tick_line_color = None

    # Título do Gráfico
    if fig.title:
        fig.title.text_font = "Plus Jakarta Sans"
        fig.title.text_color = "#f8fafc"  # Slate 50
        fig.title.text_font_style = "bold"
        fig.title.text_font_size = "11pt"

    # Legenda (se houver)
    for legend in fig.legend:
        legend.background_fill_color = "rgba(15, 23, 42, 0.7)"  # Translúcido
        legend.border_line_color = "rgba(255, 255, 255, 0.1)"
        legend.label_text_font = "Plus Jakarta Sans"
        legend.label_text_color = "#cbd5e1"  # Slate 300

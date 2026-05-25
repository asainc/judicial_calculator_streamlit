"""Fábrica de gráficos da camada Streamlit.

Este módulo implementa um pequeno padrão **Factory** para gráficos Altair:
as telas pedem um gráfico de barras ou linha e a fábrica devolve um objeto
já padronizado com fundo, eixos, legenda e paleta da aplicação.

Nada neste arquivo altera o motor de cálculo em ``src``.
"""
from __future__ import annotations

from typing import Any

import altair as alt
import pandas as pd

# ---------------------------------------------------------------------------
# Tokens de cor dos gráficos do Dashboard.
# Altere estes valores para mudar barras, linhas, eixos, legendas e grade.
# ---------------------------------------------------------------------------
BRADESCO_RED = "#D71945"          # Barras e linhas principais
BRADESCO_RED_DARK = "#A10D2F"     # Série alternativa em gráficos comparativos
BRADESCO_CARD = "#EEEEEF"         # Fundo dos gráficos/cards
BRADESCO_GRAY_DARK = "#6F7074"    # Série alternativa
BRADESCO_GRAY_TEXT = "#5A626E"    # Eixos e legendas
BRADESCO_GRID = "#C9C9CC"         # Linhas de grade


def bradesco_bar_chart(
    data: pd.DataFrame,
    *,
    x: str,
    y: str,
    x_title: str,
    y_title: str,
    tooltip: list[str],
    height: int = 360,
) -> alt.Chart:
    """Cria gráfico de barras com identidade visual padronizada.

    Entrada:
        ``data``: DataFrame do gráfico;
        ``x`` e ``y``: colunas/eixos no formato aceito pelo Altair;
        ``x_title`` e ``y_title``: rótulos dos eixos;
        ``tooltip``: colunas exibidas ao passar o mouse;
        ``height``: altura do gráfico em pixels.

    Saída:
        ``alt.Chart`` pronto para ``st.altair_chart``.
    """
    return (
        alt.Chart(data)
        .mark_bar(color=BRADESCO_RED)
        .encode(
            x=alt.X(x, title=x_title, axis=alt.Axis(labelColor=BRADESCO_GRAY_TEXT, titleColor=BRADESCO_GRAY_TEXT, gridColor=BRADESCO_GRID)),
            y=alt.Y(y, title=y_title, sort="-x", axis=alt.Axis(labelColor=BRADESCO_GRAY_TEXT, titleColor=BRADESCO_GRAY_TEXT, gridColor=BRADESCO_GRID, labelLimit=0)),
            tooltip=tooltip,
        )
        .properties(height=height, background=BRADESCO_CARD)
        .configure_view(fill=BRADESCO_CARD, stroke=BRADESCO_CARD)
        .configure_axis(labelColor=BRADESCO_GRAY_TEXT, titleColor=BRADESCO_GRAY_TEXT, gridColor=BRADESCO_GRID, domainColor=BRADESCO_GRAY_TEXT, tickColor=BRADESCO_GRAY_TEXT)
        .configure_legend(labelColor=BRADESCO_GRAY_TEXT, titleColor=BRADESCO_GRAY_TEXT)
    )


def bradesco_line_chart(
    data: pd.DataFrame,
    *,
    x: str,
    y: str,
    color: str | None,
    x_title: str,
    y_title: str,
    tooltip: list[str],
    height: int = 360,
) -> alt.Chart:
    """Cria gráfico de linha com a identidade visual da aplicação.

    Entrada:
        ``data``: DataFrame do gráfico;
        ``x`` e ``y``: colunas/eixos no formato aceito pelo Altair;
        ``color``: coluna opcional usada como legenda/série;
        ``x_title`` e ``y_title``: rótulos dos eixos;
        ``tooltip``: colunas exibidas ao passar o mouse;
        ``height``: altura do gráfico em pixels.

    Saída:
        ``alt.Chart`` pronto para ``st.altair_chart``.
    """
    encodings: dict[str, Any] = {
        "x": alt.X(x, title=x_title, axis=alt.Axis(labelColor=BRADESCO_GRAY_TEXT, titleColor=BRADESCO_GRAY_TEXT, gridColor=BRADESCO_GRID)),
        "y": alt.Y(y, title=y_title, axis=alt.Axis(labelColor=BRADESCO_GRAY_TEXT, titleColor=BRADESCO_GRAY_TEXT, gridColor=BRADESCO_GRID)),
        "tooltip": tooltip,
    }
    if color:
        encodings["color"] = alt.Color(color, title="Processo", scale=alt.Scale(range=[BRADESCO_RED, BRADESCO_GRAY_DARK, BRADESCO_RED_DARK, "#9AA0A8"]))

    # Altair/Vega-Lite v4 não aceita ``color=None`` dentro de ``mark_line``.
    # Quando há uma coluna de cor, a cor fica somente no encoding; quando não
    # há série, aplicamos o vermelho padrão diretamente no mark.
    mark_kwargs: dict[str, Any] = {"point": True, "strokeWidth": 3}
    if not color:
        mark_kwargs["color"] = BRADESCO_RED

    return (
        alt.Chart(data)
        .mark_line(**mark_kwargs)
        .encode(**encodings)
        .properties(height=height, background=BRADESCO_CARD)
        .configure_view(fill=BRADESCO_CARD, stroke=BRADESCO_CARD)
        .configure_axis(labelColor=BRADESCO_GRAY_TEXT, titleColor=BRADESCO_GRAY_TEXT, gridColor=BRADESCO_GRID, domainColor=BRADESCO_GRAY_TEXT, tickColor=BRADESCO_GRAY_TEXT)
        .configure_legend(labelColor=BRADESCO_GRAY_TEXT, titleColor=BRADESCO_GRAY_TEXT)
    )

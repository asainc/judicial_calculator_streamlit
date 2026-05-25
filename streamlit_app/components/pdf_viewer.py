"""Componente de visualização de PDF."""
from __future__ import annotations

import base64

import streamlit as st


def render_pdf_viewer(pdf_bytes: bytes, *, height: int = 850) -> None:
    """Renderiza um PDF em iframe base64.

    Entrada:
        ``pdf_bytes``: conteúdo binário do PDF;
        ``height``: altura do visualizador em pixels.

    Saída:
        ``None``. Escreve o iframe no Streamlit.
    """
    encoded = base64.b64encode(pdf_bytes).decode("utf-8")
    st.markdown(
        f'''
        <iframe
            src="data:application/pdf;base64,{encoded}#toolbar=1&navpanes=0&scrollbar=1"
            width="100%"
            height="{height}"
            style="border: 1px solid #DDD; border-radius: 14px; background: white;"
            type="application/pdf">
        </iframe>
        ''',
        unsafe_allow_html=True,
    )

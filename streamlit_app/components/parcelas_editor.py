"""Funções de apoio do editor de parcelas."""
from __future__ import annotations

from typing import Any

import pandas as pd

from streamlit_app.config import PARCELAS_EDITOR_COLUMNS


def parcelas_to_editor_dataframe(parcelas: list[dict[str, Any]]) -> pd.DataFrame:
    """Converte parcelas em DataFrame editável.

    Entrada:
        ``parcelas``: lista de parcelas do payload.

    Saída:
        ``DataFrame`` com coluna ``excluir`` e colunas ordenadas.
    """
    df = pd.DataFrame(parcelas or [])
    for column in PARCELAS_EDITOR_COLUMNS:
        if column not in df.columns:
            df[column] = False if column == "excluir" else ""
    df = df[PARCELAS_EDITOR_COLUMNS + [col for col in df.columns if col not in PARCELAS_EDITOR_COLUMNS]]
    df["excluir"] = df["excluir"].fillna(False).astype(bool)
    return df


def clean_parcelas_from_editor(editor_df: pd.DataFrame) -> list[dict[str, Any]]:
    """Limpa DataFrame editado antes de salvar no payload.

    Entrada:
        ``editor_df``: DataFrame do ``st.data_editor``.

    Saída:
        Lista de parcelas sem a coluna visual ``excluir`` e sem linhas vazias.
    """
    if editor_df is None or editor_df.empty:
        return []
    df = editor_df.copy()
    if "excluir" in df.columns:
        df = df.loc[~df["excluir"].fillna(False).astype(bool)].drop(columns=["excluir"], errors="ignore")
    signal_cols = [col for col in ["item", "descricao", "data", "valor_singelo"] if col in df.columns]
    if signal_cols:
        signal = df[signal_cols].fillna("").astype(str).apply(lambda row: "".join(row).strip(), axis=1)
        df = df.loc[signal != ""]
    df = df.where(pd.notnull(df), "")
    return df.to_dict("records")

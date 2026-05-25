from __future__ import annotations

from pathlib import Path

import pandas as pd

from judicial_calc.core.types import ResultadoCalculo


def salvar_resultado_excel(resultado: ResultadoCalculo, caminho: str | Path) -> None:
    """Salva a memória e o resumo do cálculo em Excel.

    Entrada:
        ``resultado``: ``ResultadoCalculo`` com ``memoria`` e ``resumo``;
        ``caminho``: ``str`` ou ``Path`` do arquivo ``.xlsx`` de destino.

    Saída:
        ``None``. Cria duas abas: ``memoria`` e ``resumo``.

    Exemplo:
        ``salvar_resultado_excel(resultado, "output/calculo.xlsx")``.
    """
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(caminho, engine="openpyxl") as writer:
        resultado.memoria.to_excel(writer, sheet_name="memoria", index=False)
        resultado.resumo.to_excel(writer, sheet_name="resumo", index=False)

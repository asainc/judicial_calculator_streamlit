"""Execução em lote de cálculos judiciais.

Este módulo é voltado para cenários corporativos em que milhares de processos
precisam ser calculados com a mesma biblioteca. A função pública recebe uma
lista de payloads independentes e devolve um resumo tabular, evitando que a
camada Streamlit contenha regra de negócio de lote.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from decimal import Decimal
from typing import Any

import pandas as pd

from judicial_calc.services.calculation_service import calcular_debitos


def _valor_resumo(resultado: Any, campo: str) -> Any:
    """Obtém um valor específico do DataFrame de resumo.

    Entrada:
        ``resultado``: objeto ``ResultadoCalculo``;
        ``campo``: nome da linha desejada no resumo.

    Saída:
        Valor encontrado ou ``None`` quando o campo não existir.
    """
    resumo = resultado.resumo
    linha = resumo[resumo["campo"] == campo]
    if linha.empty:
        return None
    return linha.iloc[0]["valor"]


def _calcular_um_processo(payload: dict[str, Any]) -> dict[str, Any]:
    """Calcula um único processo e devolve uma linha de resumo.

    Entrada:
        ``payload`` com ``processo_id``, ``parcelas`` e ``params``.

    Saída:
        ``dict`` com totais principais ou erro capturado.
    """
    processo_id = payload.get("processo_id") or payload.get("id") or payload.get("numero_processo") or "sem_id"
    try:
        parcelas = payload.get("parcelas")
        params = payload.get("params") or {}
        if not parcelas:
            raise ValueError("payload sem parcelas")
        resultado = calcular_debitos(parcelas, **params)
        return {
            "processo_id": processo_id,
            "status": "ok",
            "qtd_parcelas": len(parcelas),
            "competencia_atualizacao": _valor_resumo(resultado, "competencia_atualizacao"),
            "indice": _valor_resumo(resultado, "indice"),
            "total_singelo": _valor_resumo(resultado, "total_singelo"),
            "total_atualizado": _valor_resumo(resultado, "total_atualizado"),
            "total_juros_compensatorios": _valor_resumo(resultado, "total_juros_compensatorios"),
            "total_juros_moratorios": _valor_resumo(resultado, "total_juros_moratorios"),
            "total_multa": _valor_resumo(resultado, "total_multa"),
            "honorarios": _valor_resumo(resultado, "honorarios"),
            "total_art_523": _valor_resumo(resultado, "total_art_523"),
            "total_geral": _valor_resumo(resultado, "total_geral"),
            "erro": "",
        }
    except Exception as exc:  # pragma: no cover - preserva continuidade do lote.
        return {
            "processo_id": processo_id,
            "status": "erro",
            "qtd_parcelas": len(payload.get("parcelas") or []),
            "competencia_atualizacao": None,
            "indice": None,
            "total_singelo": Decimal("0.00"),
            "total_atualizado": Decimal("0.00"),
            "total_juros_compensatorios": Decimal("0.00"),
            "total_juros_moratorios": Decimal("0.00"),
            "total_multa": Decimal("0.00"),
            "honorarios": Decimal("0.00"),
            "total_art_523": Decimal("0.00"),
            "total_geral": Decimal("0.00"),
            "erro": str(exc),
        }


def calcular_debitos_em_lote(processos: list[dict[str, Any]], *, max_workers: int = 1) -> pd.DataFrame:
    """Calcula vários processos e devolve um resumo tabular.

    Entrada:
        ``processos``: lista de payloads, cada um com ``processo_id``,
        ``parcelas`` e ``params``; ``max_workers``: quantidade de workers para
        paralelismo. Use ``1`` para execução sequencial determinística.

    Saída:
        ``DataFrame`` com uma linha por processo, status, principais totais e
        mensagem de erro quando houver falha.

    Exemplo:
        ``df = calcular_debitos_em_lote([{"processo_id": "A", "parcelas": [...], "params": {...}}], max_workers=4)``.
    """
    if not isinstance(processos, list):
        raise ValueError("processos deve ser uma lista de dicionários")
    if not processos:
        return pd.DataFrame()

    workers = max(1, int(max_workers or 1))
    if workers == 1 or len(processos) == 1:
        rows = [_calcular_um_processo(payload) for payload in processos]
    else:
        rows = []
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = [executor.submit(_calcular_um_processo, payload) for payload in processos]
            for future in as_completed(futures):
                rows.append(future.result())

    df = pd.DataFrame(rows)
    if not df.empty and "processo_id" in df.columns:
        df = df.sort_values("processo_id").reset_index(drop=True)
    return df

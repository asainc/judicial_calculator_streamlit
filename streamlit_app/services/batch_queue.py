"""Fila simples de execução em lote para a camada Streamlit.

A fila é síncrona para facilitar execução local em Streamlit, mas modela estados
por processo: pendente, processando, concluído e erro. O motor de cálculo em
``src/judicial_calc`` não é alterado.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import pandas as pd

from judicial_calc import calcular_debitos


@dataclass
class BatchJob:
    """Representa um cálculo na fila."""

    processo_id: str
    parcelas: list[dict[str, Any]]
    params: dict[str, Any]
    status: str = "pendente"
    total_geral: str = ""
    erro: str = ""
    started_at: str = ""
    finished_at: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Retorna o job em formato tabular."""
        return {
            "processo_id": self.processo_id,
            "status": self.status,
            "total_geral": self.total_geral,
            "erro": self.erro,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
        }


def build_queue(processos: list[dict[str, Any]]) -> list[BatchJob]:
    """Cria fila a partir de uma lista JSON de processos."""
    queue: list[BatchJob] = []
    for idx, item in enumerate(processos):
        processo_id = str(item.get("processo_id") or f"processo_{idx + 1}")
        queue.append(BatchJob(processo_id=processo_id, parcelas=item.get("parcelas") or [], params=item.get("params") or {}, metadata={"index": idx}))
    return queue


def queue_to_dataframe(queue: list[BatchJob]) -> pd.DataFrame:
    """Converte fila para DataFrame usado na tela de execução em lote."""
    return pd.DataFrame([job.to_dict() for job in queue])


def run_queue(queue: list[BatchJob], *, continue_on_error: bool = True) -> pd.DataFrame:
    """Executa todos os jobs pendentes da fila.

    Entrada:
        queue: lista de jobs criada por ``build_queue``;
        continue_on_error: se False, interrompe na primeira falha.

    Saída:
        DataFrame com status final por processo.
    """
    for job in queue:
        if job.status not in {"pendente", "erro"}:
            continue
        job.status = "processando"
        job.started_at = datetime.now().isoformat(timespec="seconds")
        try:
            resultado = calcular_debitos(job.parcelas, **job.params)
            resumo = resultado.resumo
            total_rows = resumo[resumo["campo"] == "total_geral"] if "campo" in resumo.columns else pd.DataFrame()
            if not total_rows.empty:
                job.total_geral = str(total_rows.iloc[0].get("valor", ""))
            job.status = "concluido"
            job.erro = ""
        except Exception as exc:  # pragma: no cover - depende dos dados de entrada.
            job.status = "erro"
            job.erro = str(exc)
            if not continue_on_error:
                raise
        finally:
            job.finished_at = datetime.now().isoformat(timespec="seconds")
    return queue_to_dataframe(queue)

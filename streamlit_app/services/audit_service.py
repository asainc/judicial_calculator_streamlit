"""Serviço de auditoria e score de confiança da extração.

O termo usado aqui é "score de confiança", e não acurácia real. A aplicação não
possui gabarito humano para medir acurácia estatística; por isso, estima a
confiabilidade do campo com base na confiança do modelo, evidências, conflitos e
revisões manuais.
"""
from __future__ import annotations

import json
from typing import Any

import pandas as pd


CONFIDENCE_PENALTIES = {
    "manual_revision": 0.20,
    "conflict": 0.15,
    "missing_evidence": 0.15,
    "wrong_document_role": 0.10,
}

EXPECTED_SOURCE_BY_FIELD_PREFIX = {
    "parcelas": {"extratos_pagamento", "demonstrativo_pagamento", "outro"},
    "params.indice": {"sentenca", "acordao", "cumprimento_sentenca"},
    "params.juros": {"sentenca", "acordao", "cumprimento_sentenca"},
    "params.multa": {"sentenca", "acordao", "cumprimento_sentenca"},
    "params.honorarios": {"sentenca", "acordao", "cumprimento_sentenca"},
    "params.art_523": {"sentenca", "acordao", "cumprimento_sentenca"},
}


def is_missing_value(value: Any) -> bool:
    """Retorna True quando o valor é vazio, None, NaN ou NA do pandas.

    Essa função evita erros como ``ValueError: cannot convert float NaN to
    integer`` no Dashboard quando campos opcionais de auditoria chegam vazios.
    """
    if value is None:
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def safe_float(value: Any, default: float = 0.0) -> float:
    """Converte valor para float tratando None/NaN/string vazia com segurança."""
    if is_missing_value(value):
        return default
    if isinstance(value, str) and not value.strip():
        return default
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    if is_missing_value(result):
        return default
    return result


def safe_int(value: Any, default: int = 0) -> int:
    """Converte valor para int tratando None/NaN/string vazia com segurança."""
    if is_missing_value(value):
        return default
    if isinstance(value, str) and not value.strip():
        return default
    try:
        result = int(float(value))
    except (TypeError, ValueError):
        return default
    return result


def safe_text(value: Any, default: str = "") -> str:
    """Converte valor para texto, transformando None/NaN em string vazia."""
    if is_missing_value(value):
        return default
    return str(value)



def flatten_payload(value: Any, prefix: str = "") -> dict[str, Any]:
    """Achata dicionários/listas para comparar alterações.

    Entrada:
        ``value``: payload ou subestrutura;
        ``prefix``: caminho inicial.

    Saída:
        Dicionário ``{caminho: valor}``, ignorando metadados de auditoria.
    """
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in value.items():
            if key in {"extraction_audit", "document_roles"}:
                continue
            result.update(flatten_payload(item, f"{prefix}.{key}" if prefix else str(key)))
        return result
    if isinstance(value, list):
        result = {}
        for index, item in enumerate(value):
            result.update(flatten_payload(item, f"{prefix}[{index}]"))
        return result
    return {prefix: value}


def as_audit_text(value: Any) -> str:
    """Converte valor para texto seguro no log/auditoria.

    Entrada:
        Qualquer valor vindo da interface, pandas ou payload.

    Saída:
        ``str``. Valores ausentes, como ``None`` e ``NaN``, retornam string
        vazia para não poluir o log com textos como ``nan``.
    """
    if is_missing_value(value):
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, default=str)
    return str(value)


def is_auditable_field(field_path: str) -> bool:
    """Define se uma alteração deve impactar o score de confiança."""
    return field_path.startswith("params.") or field_path.startswith("parcelas")


def expected_document_roles_for_field(field_path: str) -> set[str]:
    """Retorna os tipos documentais esperados para um campo.

    Entrada:
        ``field_path`` como ``params.indice`` ou ``parcelas[0].valor_singelo``.

    Saída:
        Conjunto de tipos documentais esperados. Conjunto vazio significa que a
        aplicação não aplica penalidade por tipo documental.
    """
    for prefix, roles in EXPECTED_SOURCE_BY_FIELD_PREFIX.items():
        if field_path.startswith(prefix):
            return roles
    return set()


def compute_confidence_score(row: dict[str, Any]) -> tuple[float, list[str]]:
    """Calcula score de confiança de um campo auditado.

    Entrada:
        ``row``: linha de auditoria contendo pelo menos ``confidence`` e, quando
        possível, ``manual_revision_count``, ``conflict_count``, ``evidence`` e
        ``document_type``.

    Saída:
        Tupla ``(score, reasons)`` em que ``score`` fica entre 0 e 1 e
        ``reasons`` lista penalidades aplicadas.
    """
    original = row.get("original_confidence")
    base = safe_float(original, default=safe_float(row.get("confidence"), default=0.0))
    base = max(0.0, min(base, 1.0))
    reasons: list[str] = []
    penalty = 0.0

    revisions = safe_int(row.get("manual_revision_count"), default=0)
    if revisions:
        penalty += CONFIDENCE_PENALTIES["manual_revision"] * revisions
        reasons.append(f"{revisions} revisão(ões) manual(is)")

    conflicts = safe_int(row.get("conflict_count"), default=0)
    if conflicts:
        penalty += CONFIDENCE_PENALTIES["conflict"] * conflicts
        reasons.append(f"{conflicts} conflito(s) entre documentos")

    if not safe_text(row.get("evidence")).strip():
        penalty += CONFIDENCE_PENALTIES["missing_evidence"]
        reasons.append("sem evidência textual")

    field_path = safe_text(row.get("field_path"))
    document_type = safe_text(row.get("document_type") if not is_missing_value(row.get("document_type")) else row.get("source_document_type"))
    expected_roles = expected_document_roles_for_field(field_path)
    if expected_roles and document_type and document_type not in expected_roles:
        penalty += CONFIDENCE_PENALTIES["wrong_document_role"]
        reasons.append(f"fonte documental incomum: {document_type}")

    score = max(0.0, min(base, base - penalty))
    return round(score, 4), reasons


def sync_manual_audit_rows(payload: dict[str, Any], changed_fields: list[dict[str, Any]], *, timestamp: str) -> None:
    """Atualiza a auditoria após alterações manuais.

    Entrada:
        ``payload``: payload atual do processo;
        ``changed_fields``: alterações detectadas pela interface;
        ``timestamp``: data/hora da revisão.

    Saída:
        ``None``. Atualiza ``payload['extraction_audit']`` in-place.
    """
    processo_id = str(payload.get("processo_id") or "")
    audit_rows = list(payload.get("extraction_audit") or [])
    by_field: dict[str, dict[str, Any]] = {}
    ordered_fields: list[str] = []
    for row in audit_rows:
        field = str(row.get("field_path", ""))
        if not field:
            continue
        if field not in by_field:
            ordered_fields.append(field)
        by_field[field] = dict(row)

    for change in changed_fields:
        field = str(change.get("campo", ""))
        if not is_auditable_field(field):
            continue
        if field not in by_field:
            ordered_fields.append(field)

        previous_row = by_field.get(field, {})
        previous_original = previous_row.get("original_confidence")
        original_confidence = safe_float(previous_original, default=safe_float(previous_row.get("confidence"), default=1.0))
        revision_count = safe_int(previous_row.get("manual_revision_count"), default=0) + 1
        status = "removido_manual" if change.get("valor_novo") is None else "revisado_manual"

        row = {
            "processo_id": processo_id,
            "field_path": field,
            "extracted_value": as_audit_text(change.get("valor_novo")),
            "source_file": "Edição manual na interface",
            "source_page": "",
            "confidence": original_confidence,
            "original_confidence": original_confidence,
            "manual_revision_count": revision_count,
            "conflict_count": safe_int(previous_row.get("conflict_count"), default=0),
            "evidence": (
                f"Campo revisado manualmente em {timestamp}. "
                f"Valor anterior: {as_audit_text(change.get('valor_anterior'))} | "
                f"Valor atual: {as_audit_text(change.get('valor_novo'))}"
            ),
            "status": status,
            "document_type": safe_text(previous_row.get("document_type"), default="revisao_manual") or "revisao_manual",
        }
        score, reasons = compute_confidence_score(row)
        row["confidence"] = score
        row["score_reason"] = "; ".join(reasons) if reasons else "sem penalidades"
        by_field[field] = row

    payload["extraction_audit"] = [by_field[field] for field in ordered_fields if field in by_field]


def build_audit_dataframe(payload: dict[str, Any]) -> pd.DataFrame:
    """Converte auditoria do payload em DataFrame com score calculado.

    Entrada:
        ``payload``: payload do processo.

    Saída:
        ``DataFrame`` com colunas padronizadas para o Dashboard.
    """
    audit = payload.get("extraction_audit") or []
    df = pd.DataFrame(audit)
    required = ["processo_id", "field_path", "source_file", "source_page", "confidence", "evidence", "status"]
    if df.empty:
        return pd.DataFrame(columns=required + ["score_confianca_%", "score_reason"])
    if "processo_id" not in df.columns:
        df.insert(0, "processo_id", str(payload.get("processo_id") or ""))
    scores = []
    reasons = []
    for row in df.to_dict("records"):
        score, reason = compute_confidence_score(row)
        scores.append(score)
        reasons.append("; ".join(reason) if reason else str(row.get("score_reason") or "sem penalidades"))
    df["confidence"] = scores
    df["score_confianca_%"] = (pd.Series(scores) * 100).round(1)
    df["acuracia_estimada_%"] = df["score_confianca_%"]  # compatibilidade visual com versões antigas.
    df["score_reason"] = reasons
    return df

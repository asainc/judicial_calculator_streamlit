"""Pipeline de extração multi-documento da camada Streamlit.

Este serviço organiza o fluxo em três etapas: classificação documental,
extração estruturada e consolidação/auditoria. A chamada real ao modelo fica no
módulo oficial do projeto ``judicial_calc.ai``; aqui apenas orquestramos o uso
para múltiplos documentos e enriquecemos a trilha de auditoria.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from judicial_calc.ai import extract_calculation_input_from_files, normalize_extracted_payload


ROLE_PRIORITY = {
    "extratos_pagamento": 40,
    "demonstrativo_pagamento": 40,
    "acordao": 35,
    "sentenca": 30,
    "cumprimento_sentenca": 25,
    "peticao_inicial": 10,
    "outro": 0,
}


@dataclass(frozen=True)
class ExtractionPipelineResult:
    """Resultado do pipeline de extração.

    Entrada/Saída:
        ``payload`` contém parcelas, parâmetros e auditoria;
        ``document_roles`` contém a classificação de cada documento;
        ``conflicts`` lista conflitos simples encontrados na consolidação.
    """

    payload: dict[str, Any]
    document_roles: list[dict[str, Any]]
    conflicts: list[dict[str, Any]]


def classify_document(filename: str) -> dict[str, Any]:
    """Classifica um documento pelo nome do arquivo.

    Entrada:
        ``filename``: nome do PDF.

    Saída:
        Dicionário com ``filename``, ``document_type``, ``summary`` e
        ``confidence``. Esta classificação é heurística e serve como apoio para
        roteamento e auditoria.
    """
    lower = filename.lower()
    if re.search(r"extrato|pagamento|demonstrativo|planilha", lower):
        doc_type = "extratos_pagamento"
        summary = "Fonte preferencial para parcelas, datas e valores singelos."
        confidence = 0.92
    elif re.search(r"acord[aã]o|segunda[_\- ]instancia|tribunal", lower):
        doc_type = "acordao"
        summary = "Fonte preferencial para regra final quando houver reforma ou confirmação da sentença."
        confidence = 0.90
    elif re.search(r"senten[cç]a", lower):
        doc_type = "sentenca"
        summary = "Fonte preferencial para critérios fixados em primeiro grau."
        confidence = 0.90
    elif re.search(r"peti[cç][aã]o|inicial", lower):
        doc_type = "peticao_inicial"
        summary = "Fonte de pedidos, contexto e valor base alegado."
        confidence = 0.88
    elif re.search(r"cumprimento|execu[cç][aã]o", lower):
        doc_type = "cumprimento_sentenca"
        summary = "Fonte de cumprimento de sentença e comandos executivos."
        confidence = 0.84
    else:
        doc_type = "outro"
        summary = "Documento complementar sem tipo reconhecido pelo nome."
        confidence = 0.50
    return {"filename": filename, "document_type": doc_type, "summary": summary, "confidence": confidence}


def classify_documents(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Classifica todos os documentos de um processo."""
    return [classify_document(str(doc.get("filename", ""))) for doc in documents]


def enrich_audit_with_document_roles(payload: dict[str, Any], document_roles: list[dict[str, Any]]) -> None:
    """Adiciona tipo documental em cada linha de auditoria quando possível.

    Entrada:
        ``payload``: payload extraído;
        ``document_roles``: saída de ``classify_documents``.

    Saída:
        ``None``. Atualiza ``payload['extraction_audit']`` in-place.
    """
    role_by_file = {row["filename"]: row for row in document_roles}
    for row in payload.get("extraction_audit", []) or []:
        role = role_by_file.get(str(row.get("source_file", "")))
        if role:
            row["document_type"] = role["document_type"]
            row["document_role_confidence"] = role["confidence"]


def detect_simple_conflicts(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Detecta conflitos simples a partir de linhas de auditoria repetidas.

    Entrada:
        ``payload`` normalizado.

    Saída:
        Lista de conflitos. Como a extração já retorna um payload consolidado,
        esta heurística procura campos repetidos com valores divergentes em
        ``extraction_audit``.
    """
    conflicts: list[dict[str, Any]] = []
    seen: dict[str, dict[str, Any]] = {}
    for row in payload.get("extraction_audit", []) or []:
        field = str(row.get("field_path", ""))
        value = str(row.get("extracted_value", ""))
        if not field:
            continue
        previous = seen.get(field)
        if previous and str(previous.get("extracted_value", "")) != value:
            conflicts.append(
                {
                    "field_path": field,
                    "first_value": previous.get("extracted_value"),
                    "second_value": value,
                    "first_source": previous.get("source_file"),
                    "second_source": row.get("source_file"),
                }
            )
            row["conflict_count"] = int(row.get("conflict_count") or 0) + 1
            row["status"] = "conflito_resolvido"
        seen[field] = row
    return conflicts


def run_extraction_pipeline(*, files: list[dict[str, Any]], model: str, api_key: str) -> ExtractionPipelineResult:
    """Executa extração estruturada com classificação e auditoria enriquecida.

    Entrada:
        ``files``: documentos do processo no formato usado pela aplicação;
        ``model``: modelo OpenAI;
        ``api_key``: chave da API.

    Saída:
        ``ExtractionPipelineResult`` com payload normalizado, papéis dos
        documentos e conflitos simples.
    """
    document_roles = classify_documents(files)
    payload = extract_calculation_input_from_files(files=files, model=model, api_key=api_key)
    payload = normalize_extracted_payload(payload)
    payload["document_roles"] = payload.get("document_roles") or document_roles
    enrich_audit_with_document_roles(payload, document_roles)
    conflicts = detect_simple_conflicts(payload)
    payload["document_conflicts"] = conflicts
    return ExtractionPipelineResult(payload=payload, document_roles=document_roles, conflicts=conflicts)

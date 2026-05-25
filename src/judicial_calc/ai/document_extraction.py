"""Extração estruturada de parâmetros de cálculo a partir de múltiplos documentos judiciais.

O módulo aceita vários arquivos do mesmo processo, porque, na prática, a
informação necessária ao cálculo costuma estar distribuída entre petição
inicial, extratos de pagamento, sentença, acórdão e eventual cumprimento de
sentença. A extração retorna os parâmetros de cálculo, as parcelas e uma trilha
de auditoria por campo, informando arquivo, página, evidência e confiança.
"""
from __future__ import annotations

import base64
import json
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Iterable


@dataclass(frozen=True)
class DocumentFile:
    """Representa um arquivo enviado à extração por IA.

    Entrada:
        ``filename``: nome exibido ao modelo e à auditoria;
        ``content``: bytes do arquivo, preferencialmente PDF;
        ``mime_type``: MIME type do arquivo. PDFs usam ``application/pdf``.

    Saída:
        Instância imutável usada por ``extract_calculation_input_from_files``.
    """

    filename: str
    content: bytes
    mime_type: str = "application/pdf"


DEFAULT_PARCELAS: list[dict[str, Any]] = [
    {
        "item": 1,
        "descricao": "Parcela contratual vencida em janeiro de 2011",
        "data": "2011-01-01",
        "valor_singelo": "740.00",
        "source_file": "02_extratos_pagamento_mockado.pdf",
        "source_page": 1,
        "confidence": 0.98,
    },
    {
        "item": 2,
        "descricao": "Parcela contratual vencida em fevereiro de 2011",
        "data": "2011-02-01",
        "valor_singelo": "740.00",
        "source_file": "02_extratos_pagamento_mockado.pdf",
        "source_page": 1,
        "confidence": 0.98,
    },
]

DEFAULT_PARAMS: dict[str, Any] = {
    "mes_atualizacao": "Agosto",
    "ano_atualizacao": 2024,
    "indice": "tjsp_inpc_ipca15_lei_14905",
    "juros_compensatorios_taxa": "0",
    "juros_compensatorios_periodicidade": "mensal",
    "juros_compensatorios_pro_rata": False,
    "juros_compensatorios_tipo": "capitalizacao_simples",
    "juros_compensatorios_data_inicio": None,
    "juros_moratorios_taxa": "1",
    "juros_moratorios_periodicidade": "mensal",
    "juros_moratorios_pro_rata": False,
    "juros_moratorios_tipo": "juros_moratorios_stj1368_lei_14905",
    "juros_moratorios_data_inicio": None,
    "juros_moratorios_sobre_compensatorios": False,
    "incidir_multa_sobre_juros_compensatorios": False,
    "incidir_multa_sobre_juros_moratorios": False,
    "incidir_multa_sobre_parcelas_a_vencer": False,
    "incidir_honorarios_sobre_multa": False,
    "multa_percentual": "0",
    "honorarios": "0",
    "honorarios_tipo": "percentual",
    "art_523": "nao_aplicar",
}

DEFAULT_DOCUMENT_ROLES: list[dict[str, Any]] = [
    {
        "filename": "01_peticao_inicial_mockada.pdf",
        "document_type": "peticao_inicial",
        "summary": "Contém partes, causa de pedir, pedido de atualização e valor base alegado.",
        "confidence": 0.98,
    },
    {
        "filename": "02_extratos_pagamento_mockado.pdf",
        "document_type": "extratos_pagamento",
        "summary": "Contém parcelas, datas de vencimento e valores singelos.",
        "confidence": 0.99,
    },
    {
        "filename": "03_sentenca_mockada.pdf",
        "document_type": "sentenca",
        "summary": "Contém critérios de correção, juros, multa e honorários fixados em primeiro grau.",
        "confidence": 0.96,
    },
    {
        "filename": "04_acordao_mockado.pdf",
        "document_type": "acordao",
        "summary": "Confirma o índice e ajusta a regra de juros moratórios conforme Lei 14.905/2024.",
        "confidence": 0.96,
    },
]

DEFAULT_EXTRACTION_AUDIT: list[dict[str, Any]] = [
    {
        "field_path": "parcelas",
        "extracted_value": "2 parcelas de R$ 740.00 vencidas em 2011-01-01 e 2011-02-01",
        "source_file": "02_extratos_pagamento_mockado.pdf",
        "source_page": 1,
        "confidence": 0.98,
        "evidence": "Tabela de extratos com vencimento e valor singelo.",
        "status": "extraido",
    },
    {
        "field_path": "params.indice",
        "extracted_value": "tjsp_inpc_ipca15_lei_14905",
        "source_file": "04_acordao_mockado.pdf",
        "source_page": 1,
        "confidence": 0.95,
        "evidence": "Acórdão mantém INPC até 08/2024 e IPCA-15 após a Lei 14.905/2024.",
        "status": "extraido",
    },
    {
        "field_path": "params.juros_moratorios_tipo",
        "extracted_value": "juros_moratorios_stj1368_lei_14905",
        "source_file": "04_acordao_mockado.pdf",
        "source_page": 1,
        "confidence": 0.94,
        "evidence": "Acórdão determina Taxa Legal/Lei 14.905/2024 no período de transição.",
        "status": "extraido",
    },
    {
        "field_path": "params.multa_percentual",
        "extracted_value": "0",
        "source_file": "03_sentenca_mockada.pdf",
        "source_page": 1,
        "confidence": 0.90,
        "evidence": "Sentença não fixa multa contratual autônoma.",
        "status": "padrao_confirmado",
    },
]

EXTRACTION_PROMPT = """
Você é um assistente técnico de cálculos judiciais. Leia todos os arquivos do
mesmo processo e consolide um único payload para a calculadora.

Regras de prioridade dos documentos:
1. Extratos, demonstrativos ou planilhas de pagamento são a fonte preferencial
   para parcelas, datas de vencimento e valores singelos.
2. Sentença e acórdão são as fontes preferenciais para índice de correção,
   juros compensatórios, juros moratórios, multa, honorários e art. 523.
3. Havendo conflito entre sentença e acórdão, use o acórdão como regra final,
   salvo se ele não tratar do ponto.
4. Petição inicial ajuda a identificar pedidos, partes, valor base e contexto,
   mas não prevalece sobre decisões posteriores.
5. Não invente parcelas ou parâmetros. Quando um campo não estiver informado,
   use o valor padrão mais conservador do schema e marque o campo na auditoria
   como "padrao_aplicado".

Formato e normalização:
- Datas devem ficar em AAAA-MM-DD.
- Valores monetários e percentuais devem ficar como string decimal com ponto e
  sem símbolo de moeda. Exemplo: "740.00".
- Booleans devem ser booleanos reais.
- Para cada campo relevante, preencha extraction_audit com field_path,
  extracted_value, source_file, source_page, confidence de 0 a 1, evidence e status.
- Retorne também document_roles, classificando cada arquivo.
""".strip()


def _field_audit_schema() -> dict[str, Any]:
    """Retorna o schema de auditoria por campo.

    Entrada:
        Nenhuma.

    Saída:
        ``dict`` JSON Schema usado dentro do schema principal.
    """
    return {
        "type": "object",
        "properties": {
            "field_path": {"type": "string"},
            "extracted_value": {"type": "string"},
            "source_file": {"type": "string"},
            "source_page": {"type": ["integer", "null"]},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "evidence": {"type": "string"},
            "status": {
                "type": "string",
                "enum": ["extraido", "padrao_aplicado", "padrao_confirmado", "conflito_resolvido", "revisar"],
            },
        },
        "required": ["field_path", "extracted_value", "source_file", "source_page", "confidence", "evidence", "status"],
        "additionalProperties": False,
    }


def _document_role_schema() -> dict[str, Any]:
    """Retorna o schema de classificação dos documentos analisados.

    Entrada:
        Nenhuma.

    Saída:
        ``dict`` JSON Schema usado na saída estruturada.
    """
    return {
        "type": "object",
        "properties": {
            "filename": {"type": "string"},
            "document_type": {
                "type": "string",
                "enum": [
                    "peticao_inicial",
                    "extratos_pagamento",
                    "sentenca",
                    "acordao",
                    "cumprimento_sentenca",
                    "outro",
                ],
            },
            "summary": {"type": "string"},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        },
        "required": ["filename", "document_type", "summary", "confidence"],
        "additionalProperties": False,
    }


def build_extraction_schema() -> dict[str, Any]:
    """Monta o JSON Schema esperado na extração multi-documento pela OpenAI.

    Entrada:
        Nenhuma.

    Saída:
        ``dict[str, Any]`` compatível com ``text.format`` da Responses API,
        contendo ``parcelas``, ``params``, ``document_roles`` e
        ``extraction_audit``.

    Exemplo:
        ``schema = build_extraction_schema()`` pode ser usado em
        ``client.responses.create(..., text={"format": {...}})``.
    """
    parcela_schema = {
        "type": "object",
        "properties": {
            "item": {"type": "integer"},
            "descricao": {"type": "string"},
            "data": {"type": "string", "description": "Data ISO no formato AAAA-MM-DD."},
            "valor_singelo": {"type": "string", "description": "Valor monetário decimal sem R$."},
            "source_file": {"type": "string"},
            "source_page": {"type": ["integer", "null"]},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        },
        "required": ["item", "descricao", "data", "valor_singelo", "source_file", "source_page", "confidence"],
        "additionalProperties": False,
    }
    params_schema = {
        "type": "object",
        "properties": {
            "mes_atualizacao": {"type": "string"},
            "ano_atualizacao": {"type": "integer"},
            "indice": {"type": "string"},
            "juros_compensatorios_taxa": {"type": "string"},
            "juros_compensatorios_periodicidade": {"type": "string", "enum": ["mensal", "anual", "diaria"]},
            "juros_compensatorios_pro_rata": {"type": "boolean"},
            "juros_compensatorios_tipo": {"type": "string"},
            "juros_compensatorios_data_inicio": {"type": ["string", "null"]},
            "juros_moratorios_taxa": {"type": "string"},
            "juros_moratorios_periodicidade": {"type": "string", "enum": ["mensal", "anual", "diaria"]},
            "juros_moratorios_pro_rata": {"type": "boolean"},
            "juros_moratorios_tipo": {"type": "string"},
            "juros_moratorios_data_inicio": {"type": ["string", "null"]},
            "juros_moratorios_sobre_compensatorios": {"type": "boolean"},
            "incidir_multa_sobre_juros_compensatorios": {"type": "boolean"},
            "incidir_multa_sobre_juros_moratorios": {"type": "boolean"},
            "incidir_multa_sobre_parcelas_a_vencer": {"type": "boolean"},
            "incidir_honorarios_sobre_multa": {"type": "boolean"},
            "multa_percentual": {"type": "string"},
            "honorarios": {"type": "string"},
            "honorarios_tipo": {"type": "string", "enum": ["percentual", "fixo"]},
            "art_523": {
                "type": "string",
                "enum": ["nao_aplicar", "aplicar_multa", "aplicar_multa_honorarios"],
            },
        },
        "required": list(DEFAULT_PARAMS),
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {
            "parcelas": {"type": "array", "items": parcela_schema, "minItems": 1},
            "params": params_schema,
            "document_roles": {"type": "array", "items": _document_role_schema()},
            "extraction_audit": {"type": "array", "items": _field_audit_schema()},
        },
        "required": ["parcelas", "params", "document_roles", "extraction_audit"],
        "additionalProperties": False,
    }


def normalize_extracted_payload(payload: dict[str, Any] | None) -> dict[str, Any]:
    """Normaliza o payload extraído antes de exibir na tela ou calcular.

    Entrada:
        ``payload``: dicionário com ``parcelas``, ``params`` e metadados de
        auditoria. Pode vir incompleto se for carregado manualmente.

    Saída:
        ``dict[str, Any]`` sempre contendo parcelas, todos os campos de params,
        ``document_roles`` e ``extraction_audit``. Quando listas vazias são
        informadas, elas são preservadas para não inventar dados ausentes.

    Exemplo:
        ``normalize_extracted_payload({"params": {"ano_atualizacao": 2024}})``
        preserva os padrões e substitui apenas o ano informado.
    """
    base = {
        "parcelas": deepcopy(DEFAULT_PARCELAS),
        "params": deepcopy(DEFAULT_PARAMS),
        "document_roles": deepcopy(DEFAULT_DOCUMENT_ROLES),
        "extraction_audit": deepcopy(DEFAULT_EXTRACTION_AUDIT),
    }
    if not payload:
        return base

    parcelas = payload.get("parcelas")
    if isinstance(parcelas, list):
        base["parcelas"] = parcelas

    params = payload.get("params")
    if isinstance(params, dict):
        base["params"].update({key: params.get(key, value) for key, value in DEFAULT_PARAMS.items()})

    document_roles = payload.get("document_roles")
    if isinstance(document_roles, list):
        base["document_roles"] = document_roles

    extraction_audit = payload.get("extraction_audit")
    if isinstance(extraction_audit, list):
        base["extraction_audit"] = extraction_audit

    if isinstance(payload, dict) and payload.get("processo_id") is not None:
        base["processo_id"] = str(payload.get("processo_id"))

    return base


def _load_response_json(response: Any) -> dict[str, Any]:
    """Converte a resposta da OpenAI em dicionário Python.

    Entrada:
        ``response``: objeto retornado por ``client.responses.create``.

    Saída:
        ``dict[str, Any]`` parseado a partir de ``response.output_text``.

    Exemplo:
        Uma resposta com ``output_text='{"parcelas": [], "params": {}}'``
        retorna o dicionário correspondente.
    """
    output_text = getattr(response, "output_text", None)
    if not output_text:
        raise ValueError("A resposta da OpenAI não retornou output_text com JSON estruturado.")
    return json.loads(output_text)


def _as_document_files(files: Iterable[DocumentFile | dict[str, Any]]) -> list[DocumentFile]:
    """Converte entradas flexíveis em ``DocumentFile``.

    Entrada:
        Iterável de ``DocumentFile`` ou dicionários com ``filename`` e
        ``content``/``bytes``.

    Saída:
        Lista validada de ``DocumentFile``.
    """
    documentos: list[DocumentFile] = []
    for file in files:
        if isinstance(file, DocumentFile):
            documentos.append(file)
            continue
        filename = str(file.get("filename") or file.get("name") or "documento.pdf")
        content = file.get("content", file.get("bytes"))
        if not isinstance(content, (bytes, bytearray)):
            raise ValueError(f"Arquivo {filename!r} sem conteúdo binário válido.")
        documentos.append(DocumentFile(filename=filename, content=bytes(content), mime_type=str(file.get("mime_type", "application/pdf"))))
    if not documentos:
        raise ValueError("Informe pelo menos um documento para extração.")
    return documentos


def _openai_file_content(document: DocumentFile) -> dict[str, Any]:
    """Monta um bloco ``input_file`` para a Responses API.

    Entrada:
        ``document``: arquivo com nome, bytes e MIME type.

    Saída:
        ``dict`` no formato aceito pelo SDK da OpenAI.
    """
    base64_file = base64.b64encode(document.content).decode("utf-8")
    return {
        "type": "input_file",
        "filename": document.filename,
        "file_data": f"data:{document.mime_type};base64,{base64_file}",
    }


def extract_calculation_input_from_files(
    *,
    files: Iterable[DocumentFile | dict[str, Any]],
    model: str = "gpt-4o-mini",
    api_key: str | None = None,
) -> dict[str, Any]:
    """Usa a OpenAI para extrair parcelas e parâmetros de vários documentos.

    Entrada:
        ``files``: lista de documentos do mesmo processo, cada um com nome e
        bytes; ``model``: modelo compatível com leitura de arquivos; ``api_key``:
        chave opcional. Quando omitida, o SDK lê ``OPENAI_API_KEY``.

    Saída:
        ``dict[str, Any]`` normalizado, com ``parcelas``, ``params`` e auditoria
        prontos para revisão e cálculo.

    Exemplo:
        ``payload = extract_calculation_input_from_files(files=[{"filename":
        "sentenca.pdf", "content": pdf_bytes}])``.
    """
    try:
        from openai import OpenAI
    except ImportError as exc:  # pragma: no cover - depende do ambiente local.
        raise RuntimeError("Instale a dependência `openai` para habilitar a extração por IA.") from exc

    documentos = _as_document_files(files)
    content: list[dict[str, Any]] = [
        {"type": "input_text", "text": EXTRACTION_PROMPT},
        {"type": "input_text", "text": "Arquivos enviados: " + ", ".join(doc.filename for doc in documentos)},
    ]
    content.extend(_openai_file_content(doc) for doc in documentos)

    client = OpenAI(api_key=api_key) if api_key else OpenAI()
    response = client.responses.create(
        model=model,
        input=[{"role": "user", "content": content}],
        text={
            "format": {
                "type": "json_schema",
                "name": "judicial_calculation_multi_document_extraction",
                "strict": True,
                "schema": build_extraction_schema(),
            }
        },
    )
    return normalize_extracted_payload(_load_response_json(response))


def extract_calculation_input_from_pdf(
    *,
    pdf_bytes: bytes,
    filename: str = "documento.pdf",
    model: str = "gpt-4o-mini",
    api_key: str | None = None,
) -> dict[str, Any]:
    """Compatibilidade: extrai parâmetros de um único PDF judicial.

    Entrada:
        ``pdf_bytes``: conteúdo binário do PDF; ``filename``: nome lógico do
        arquivo; ``model`` e ``api_key``: repassados à extração multi-documento.

    Saída:
        ``dict[str, Any]`` no mesmo formato da extração de múltiplos arquivos.
    """
    return extract_calculation_input_from_files(
        files=[DocumentFile(filename=filename, content=pdf_bytes)],
        model=model,
        api_key=api_key,
    )

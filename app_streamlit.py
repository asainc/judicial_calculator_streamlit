"""Aplicação Streamlit para leitura multi-documento e cálculo judicial.

Execute na raiz do projeto com:
    streamlit run app_streamlit.py

A chave da OpenAI deve estar em OPENAI_API_KEY ou em .streamlit/secrets.toml.
A extração dos parâmetros ocorre automaticamente quando a chave está configurada.

A estilização fica em ``streamlit_ui/styles.py`` e os gráficos ficam em
``streamlit_ui/charts.py``. O motor de cálculo em ``src`` não é alterado pela
camada Streamlit.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import sys
import tempfile
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
SRC_PATH = PROJECT_ROOT / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from judicial_calc import available_indices, calcular_debitos, salvar_resultado_excel
from judicial_calc.ai import DEFAULT_PARAMS, extract_calculation_input_from_files, normalize_extracted_payload
from judicial_calc.services.batch import calcular_debitos_em_lote
from streamlit_ui.charts import bradesco_bar_chart as _bradesco_bar_chart, bradesco_line_chart as _bradesco_line_chart
from streamlit_ui.styles import apply_brand_style
from streamlit_app.components.pdf_viewer import render_pdf_viewer
from streamlit_app.components.parcelas_editor import clean_parcelas_from_editor, parcelas_to_editor_dataframe
from streamlit_app.config import (
    ART_523_OPCOES,
    BATCH_TEMPLATE_PATH,
    HONORARIOS_TIPOS,
    JUROS_LABELS,
    LOCAL_STATE_ROOT,
    MESES,
    PERIODICIDADES,
    PROCESS_MOCK_ROOT,
    TIPOS_JUROS,
)
from streamlit_app.repositories.process_repository import ProcessRepository
from streamlit_app.services.audit_service import build_audit_dataframe, flatten_payload, sync_manual_audit_rows
from streamlit_app.services.extraction_pipeline import classify_documents, run_extraction_pipeline
from streamlit_app.services.workflow import (
    STATUS_ORDER,
    has_blocking_issues,
    set_workflow_status,
    validate_payload_for_calculation,
    workflow_label,
)
from streamlit_app.services.batch_queue import build_queue, queue_to_dataframe, run_queue
from streamlit_app.services.security import current_user, governance_event, require_authentication


@st.cache_data(show_spinner=False)
def get_available_indices_df() -> pd.DataFrame:
    """Carrega os índices disponíveis uma única vez por sessão.

    Entrada:
        Nenhuma.

    Saída:
        ``DataFrame`` retornado por ``available_indices``.

    Performance:
        A tela de parâmetros é reconstruída a cada interação do Streamlit.
        Sem cache, a aplicação poderia reler arquivos/tabelas de índices a cada
        clique. Este cache afeta somente a visualização e não altera o motor de
        cálculo.
    """
    return available_indices()


@st.cache_data(show_spinner=False)
def read_file_bytes(path: Path) -> bytes:
    """Lê um arquivo local em bytes com cache do Streamlit.

    Entrada:
        ``path``: caminho do arquivo.

    Saída:
        ``bytes`` com o conteúdo do arquivo.
    """
    return path.read_bytes()


@st.cache_resource(show_spinner=False)
def get_process_repository() -> ProcessRepository:
    """Retorna o repositório local de processos da camada Streamlit.

    Entrada:
        Nenhuma.

    Saída:
        ``ProcessRepository`` apontando para ``data/processos``.

    Design pattern:
        Repository. A interface chama este objeto para salvar/ler payloads,
        logs e resultados sem acoplar a tela ao formato físico dos arquivos.
    """
    return ProcessRepository(LOCAL_STATE_ROOT)


def _blank_payload(processo_id: str) -> dict[str, Any]:
    """Cria um payload vazio para processos ainda não extraídos.

    Entrada:
        ``processo_id``: identificador do processo selecionado.

    Saída:
        ``dict`` com listas vazias e parâmetros mínimos, evitando inventar
        dados quando a IA não está configurada ou não encontra evidências.
    """
    params = deepcopy(DEFAULT_PARAMS)
    params.update(
        {
            "juros_compensatorios_taxa": "",
            "juros_moratorios_taxa": "",
            "multa_percentual": "",
            "honorarios": "",
            "juros_compensatorios_data_inicio": None,
            "juros_moratorios_data_inicio": None,
        }
    )
    return {
        "processo_id": processo_id,
        "parcelas": [],
        "params": params,
        "document_roles": [],
        "extraction_audit": [],
        "document_conflicts": [],
        "workflow_status": "aguardando_documentos",
        "workflow_status_reason": "Payload inicial sem extração consolidada.",
    }


# Metadados usados apenas pela camada Streamlit. A função
# ``normalize_extracted_payload`` pertence ao pacote do motor/extrator e não
# conhece o ciclo de vida corporativo; por isso preservamos esses campos aqui.
APP_PAYLOAD_METADATA_KEYS = [
    "workflow_status",
    "workflow_status_reason",
    "document_conflicts",
    "human_validation_confirmed",
    "human_validation_hash",
    "human_validation_at",
    "human_validation_user",
]


def _preserve_app_payload_metadata(source: dict[str, Any] | None, target: dict[str, Any]) -> dict[str, Any]:
    """Copia metadados da interface para um payload normalizado.

    Entrada:
        ``source``: payload original antes da normalização;
        ``target``: payload normalizado.

    Saída:
        ``target`` com metadados de workflow/divergências preservados.

    Motivo:
        A normalização técnica garante os campos de cálculo, mas não deve apagar
        informações da interface, como ``workflow_status``. Sem isso, um
        processo revisado voltava a aparecer como pendente na aba Validação.
    """
    if not isinstance(source, dict):
        return target
    for key in APP_PAYLOAD_METADATA_KEYS:
        if key in source:
            target[key] = deepcopy(source[key])
    target.setdefault("document_conflicts", [])
    target.setdefault("workflow_status", "pendente_revisao")
    return target


def _build_app_payload(
    *,
    processo_id: str,
    source_payload: dict[str, Any],
    parcelas: list[dict[str, Any]],
    params: dict[str, Any],
) -> dict[str, Any]:
    """Monta payload da camada Streamlit preservando metadados corporativos.

    Entrada:
        ``processo_id``: processo ativo;
        ``source_payload``: payload atual da sessão;
        ``parcelas``: parcelas salvas ou editadas;
        ``params``: parâmetros exibidos no formulário.

    Saída:
        Payload completo para sessão/persistência, mantendo workflow,
        divergências, auditoria e classificação documental.
    """
    payload = {
        "processo_id": processo_id,
        "parcelas": parcelas,
        "params": params,
        "document_roles": source_payload.get("document_roles", []),
        "extraction_audit": source_payload.get("extraction_audit", []),
        "document_conflicts": source_payload.get("document_conflicts", []),
    }
    return _preserve_app_payload_metadata(source_payload, payload)


def _payload_with_process_id(payload: dict[str, Any] | None, processo_id: str) -> dict[str, Any]:
    """Normaliza um payload e garante que ele contenha ``processo_id``.

    Entrada:
        ``payload``: payload bruto ou ``None``;
        ``processo_id``: identificador que será associado ao payload.

    Saída:
        ``dict`` normalizado para uso na interface.
    """
    normalized = normalize_extracted_payload(payload)
    normalized = _preserve_app_payload_metadata(payload, normalized)
    normalized["processo_id"] = processo_id
    return normalized


@st.cache_data(show_spinner=False)
def load_mock_process_registry() -> dict[str, dict[str, Any]]:
    """Carrega processos mockados organizados por ID.

    Entrada:
        Nenhuma.

    Saída:
        ``dict`` no formato ``{processo_id: {documents, payload}}``.
    """
    registry: dict[str, dict[str, Any]] = {}
    if PROCESS_MOCK_ROOT.exists():
        for process_dir in sorted(path for path in PROCESS_MOCK_ROOT.iterdir() if path.is_dir()):
            processo_id = process_dir.name
            docs = [
                {"filename": path.name, "content": read_file_bytes(path), "mime_type": "application/pdf", "processo_id": processo_id}
                for path in sorted(process_dir.glob("*.pdf"))
            ]
            payload_path = process_dir / "processo_payload_esperado.json"
            payload = json.loads(payload_path.read_text(encoding="utf-8")) if payload_path.exists() else None
            if docs and payload is not None:
                payload = _payload_with_process_id(payload, processo_id)
                payload.setdefault("document_roles", classify_documents(docs))
            if docs:
                registry[processo_id] = {"documents": docs, "payload": payload}
    return registry


def _detect_process_id_from_filename(filename: str, fallback: str = "UPLOAD") -> str:
    """Identifica o processo a partir do nome do arquivo enviado.

    Entrada:
        ``filename``: nome do arquivo, preferencialmente começando com o ID do
        processo, como ``123_peticao_inicial.pdf`` ou
        ``processo_456_acordao.pdf``;
        ``fallback``: ID usado quando não há padrão reconhecível.

    Saída:
        ``str`` com o processo identificado.
    """
    stem = Path(filename).stem
    match = re.match(r"^(?:processo[_\-\s]*)?([A-Za-z0-9.\-]+?)(?:[_\-\s].*)?$", stem, flags=re.IGNORECASE)
    if match:
        candidate = match.group(1).strip()
        if candidate and any(char.isdigit() for char in candidate):
            return candidate
    return fallback


def _group_uploaded_documents_by_process(uploaded_files: list[Any]) -> dict[str, dict[str, Any]]:
    """Agrupa PDFs enviados por ``processo_id``.

    Entrada:
        ``uploaded_files``: lista retornada pelo ``st.file_uploader``.

    Saída:
        ``dict`` no formato ``{processo_id: {documents, payload}}``. Quando o
        nome não permite identificar o processo, o arquivo cai em ``UPLOAD``.
    """
    registry: dict[str, dict[str, Any]] = {}
    for uploaded in uploaded_files or []:
        processo_id = _detect_process_id_from_filename(uploaded.name)
        registry.setdefault(processo_id, {"documents": [], "payload": None})
        registry[processo_id]["documents"].append(
            {"filename": uploaded.name, "content": uploaded.getvalue(), "mime_type": uploaded.type or "application/pdf", "processo_id": processo_id}
        )
    return registry


def _documents_signature(documents: list[dict[str, Any]]) -> str:
    """Gera uma assinatura estável para saber quando refazer extração automática.

    Entrada:
        ``documents``: documentos selecionados para extração.

    Saída:
        ``str`` SHA-256 baseado em nome, tamanho e primeiros bytes de cada PDF.
    """
    digest = hashlib.sha256()
    for doc in sorted(documents, key=lambda item: item["filename"]):
        content = doc.get("content", b"")
        digest.update(doc["filename"].encode("utf-8"))
        digest.update(str(len(content)).encode("utf-8"))
        digest.update(content[:2048])
    return digest.hexdigest()


def _set_active_payload(processo_id: str, payload: dict[str, Any]) -> None:
    """Define o payload do processo ativo sem registrar troca de processo como edição.

    Entrada:
        ``processo_id``: processo selecionado;
        ``payload``: payload normalizado.

    Saída:
        ``None``. Atualiza o estado de sessão.
    """
    previous_process = st.session_state.get("current_process_id")
    is_new_process_payload = processo_id not in st.session_state.get("payload_by_process", {})
    st.session_state.current_process_id = processo_id
    st.session_state.payload = payload
    st.session_state.payload_by_process[processo_id] = payload
    if previous_process != processo_id or is_new_process_payload:
        st.session_state.payload_snapshot = deepcopy(payload)
        st.session_state.payload_version = st.session_state.get("payload_version", 0) + 1


def _auto_extract_payload(
    *,
    processo_id: str,
    selected_documents: list[dict[str, Any]],
    mock_payload: dict[str, Any] | None,
    use_mock: bool,
) -> dict[str, Any]:
    """Executa a extração automática ou reaproveita payload já disponível.

    Entrada:
        ``processo_id``: processo selecionado;
        ``selected_documents``: documentos escolhidos para a extração;
        ``mock_payload``: payload esperado para mocks, quando existir;
        ``use_mock``: indica se a origem atual é mockada.

    Saída:
        ``dict`` com dados do processo. Para uploads sem chave da OpenAI, retorna
        payload vazio para evitar preenchimento inventado.
    """
    signature = _documents_signature(selected_documents)
    cached_payload = st.session_state.payload_by_process.get(processo_id)
    cached_signature = st.session_state.payload_signature_by_process.get(processo_id)
    if cached_payload is not None and cached_signature == signature:
        return cached_payload

    repository = get_process_repository()

    # Para dados mockados, o estado inicial da aplicação deve ser sempre o
    # payload de demonstração recém-carregado: etapa 1 e etapa 2 concluídas,
    # validação humana ainda pendente. Isso evita que payloads persistidos de
    # execuções anteriores façam o diagrama iniciar como revisado/calculado.
    if use_mock and mock_payload is not None:
        payload = _payload_with_process_id(mock_payload, processo_id)
        payload.setdefault("document_roles", classify_documents(selected_documents))
        _clear_human_validation(payload)
        set_workflow_status(payload, "extraido_automaticamente", reason="Payload mockado carregado para demonstração.")
        st.session_state.payload_signature_by_process[processo_id] = signature
        st.session_state.auto_extraction_status[processo_id] = "Payload mockado carregado automaticamente."
        repository.save_payload(processo_id, payload)
        repository.save_version(processo_id, payload, event_type="payload_mockado", user=current_user(), reason="Payload mockado inicial.")
        return payload

    persisted_payload = repository.load_payload(processo_id)
    if persisted_payload is not None:
        payload = _payload_with_process_id(persisted_payload, processo_id)
        st.session_state.payload_signature_by_process[processo_id] = signature
        st.session_state.auto_extraction_status[processo_id] = "Payload revisado carregado de data/processos."
        return payload

    api_key = get_secret_api_key()
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    if api_key and selected_documents:
        try:
            with st.spinner(f"Extraindo parâmetros automaticamente do processo {processo_id}..."):
                pipeline_result = run_extraction_pipeline(files=selected_documents, model=model, api_key=api_key)
            payload = _payload_with_process_id(pipeline_result.payload, processo_id)
            payload["document_roles"] = pipeline_result.document_roles
            payload["document_conflicts"] = pipeline_result.conflicts
            set_workflow_status(payload, "extraido_automaticamente", reason="Extração automática concluída com OpenAI.")
            st.session_state.payload_signature_by_process[processo_id] = signature
            st.session_state.auto_extraction_status[processo_id] = "Extração automática concluída com OpenAI e consolidada por tipo documental."
            repository.save_payload(processo_id, payload)
            repository.save_version(processo_id, payload, event_type="extracao_automatica", user=current_user(), reason="Payload extraído automaticamente pela OpenAI.")
            return payload
        except Exception as exc:  # pragma: no cover - depende de chamada externa.
            st.session_state.auto_extraction_status[processo_id] = f"Falha na extração automática: {exc}"

    payload = _blank_payload(processo_id)
    payload["document_roles"] = classify_documents(selected_documents)
    set_workflow_status(payload, "pendente_revisao", reason="Sem extração automática; campos aguardam revisão manual.")
    st.session_state.payload_signature_by_process[processo_id] = signature
    st.session_state.auto_extraction_status[processo_id] = "Sem extração automática: configure OPENAI_API_KEY ou revise manualmente os campos."
    repository.save_payload(processo_id, payload)
    repository.save_version(processo_id, payload, event_type="payload_pendente_revisao", user=current_user(), reason="Payload vazio criado para revisão manual.")
    return payload

def init_state() -> None:
    """Inicializa o estado de sessão da aplicação.

    Entrada:
        Nenhuma.

    Saída:
        ``None``. Atualiza ``st.session_state``.
    """
    if "payload" not in st.session_state:
        registry = load_mock_process_registry()
        if registry:
            first_process_id = sorted(registry.keys())[0]
            first_payload = registry[first_process_id].get("payload")
            st.session_state.payload = deepcopy(first_payload) if first_payload else _blank_payload(first_process_id)
        else:
            st.session_state.payload = _blank_payload("UPLOAD")
    if "payload_by_process" not in st.session_state:
        st.session_state.payload_by_process = {}
    if "payload_signature_by_process" not in st.session_state:
        st.session_state.payload_signature_by_process = {}
    if "current_process_id" not in st.session_state:
        st.session_state.current_process_id = str(st.session_state.payload.get("processo_id", "123"))
    if "available_processes" not in st.session_state:
        st.session_state.available_processes = []
    if "change_log" not in st.session_state:
        st.session_state.change_log = []
    if "payload_snapshot" not in st.session_state:
        st.session_state.payload_snapshot = deepcopy(st.session_state.payload)
    if "last_result" not in st.session_state:
        st.session_state.last_result = None
    if "last_results_by_process" not in st.session_state:
        st.session_state.last_results_by_process = {}
    if "last_result_excel_bytes_by_process" not in st.session_state:
        st.session_state.last_result_excel_bytes_by_process = {}
    if "payload_version" not in st.session_state:
        st.session_state.payload_version = 0
    if "batch_result" not in st.session_state:
        st.session_state.batch_result = None
    if "auto_extraction_status" not in st.session_state:
        st.session_state.auto_extraction_status = {}
    if "parcelas_editor_by_process" not in st.session_state:
        st.session_state.parcelas_editor_by_process = {}
    if "parcelas_editor_source_hash_by_process" not in st.session_state:
        st.session_state.parcelas_editor_source_hash_by_process = {}
    if "parcelas_editor_version_by_process" not in st.session_state:
        st.session_state.parcelas_editor_version_by_process = {}
    if "dashboard_version" not in st.session_state:
        st.session_state.dashboard_version = 0
    if "batch_queue" not in st.session_state:
        st.session_state.batch_queue = []
    if "governance_access_logged" not in st.session_state:
        st.session_state.governance_access_logged = False
    if "inputs_collapsed_after_calc_by_process" not in st.session_state:
        # Controla apenas a UX da aba Cálculo e documentos.
        # True = recolhe Parcelas/Parâmetros depois do cálculo para deixar
        # Resumo e Memória de cálculo mais visíveis.
        st.session_state.inputs_collapsed_after_calc_by_process = {}
    if "calculation_success_message_by_process" not in st.session_state:
        # Mensagem transitória exibida após calcular e redesenhar a tela.
        st.session_state.calculation_success_message_by_process = {}



def _first_index(options: list[str], value: str) -> int:
    """Retorna a posição de um valor em uma lista de opções.

    Entrada:
        ``options``: lista de strings;
        ``value``: valor procurado.

    Saída:
        ``int`` com o índice encontrado ou ``0`` quando ausente.
    """
    try:
        return options.index(value)
    except ValueError:
        return 0


def _juros_format(value: str) -> str:
    """Formata uma opção de juros sem alterar o valor salvo.

    Entrada:
        ``value``: chave interna do tipo de juros.

    Saída:
        ``str`` amigável para exibição no seletor.
    """
    return JUROS_LABELS.get(value, value)


# As funções genéricas de auditoria e editor de parcelas foram movidas para:
# - streamlit_app.services.audit_service
# - streamlit_app.components.parcelas_editor
# Isso mantém o app_streamlit.py focado na orquestração da tela.

def _stable_hash(value: Any) -> str:
    """Gera hash estável para detectar mudanças em estruturas editáveis.

    Entrada:
        ``value``: listas/dicionários/valores simples serializáveis em JSON.

    Saída:
        ``str`` SHA-256. Usado apenas pela camada Streamlit para saber se a
        edição de parcelas está diferente do payload salvo.
    """
    normalized = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()




def _calculation_input_hash(payload: dict[str, Any]) -> str:
    """Gera hash das informações que exigem validação humana.

    Entrada:
        ``payload``: payload atual do processo.

    Saída:
        ``str`` SHA-256 calculado apenas sobre ``parcelas`` e ``params``.

    Uso na UX:
        O cálculo só é liberado quando o usuário clica em
        **Confirmar validação humana das informações** e o hash salvo naquele
        momento continua igual ao hash atual. Se parcelas/parâmetros mudarem
        depois da confirmação, a validação expira e o cálculo volta a ficar
        bloqueado.
    """
    relevant_payload = {
        "parcelas": payload.get("parcelas") or [],
        "params": payload.get("params") or {},
    }
    return _stable_hash(relevant_payload)


def _has_current_human_validation(payload: dict[str, Any]) -> bool:
    """Indica se o payload atual possui validação humana vigente.

    Entrada:
        ``payload``: payload atual do processo.

    Saída:
        ``bool``. Retorna ``True`` somente se a validação foi confirmada pelo
        botão da interface e se parcelas/parâmetros não mudaram depois disso.
    """
    return (
        bool(payload.get("human_validation_confirmed"))
        and str(payload.get("human_validation_hash") or "") == _calculation_input_hash(payload)
    )


def _clear_human_validation(payload: dict[str, Any]) -> None:
    """Invalida a validação humana quando parcelas/parâmetros são alterados."""
    payload["human_validation_confirmed"] = False
    payload.pop("human_validation_hash", None)
    payload.pop("human_validation_at", None)
    payload.pop("human_validation_user", None)


def _is_user_edit_field(field_path: str) -> bool:
    """Indica se um campo deve invalidar a validação humana.

    Entrada:
        ``field_path``: caminho achatado do payload, como
        ``params.indice`` ou ``human_validation_hash``.

    Saída:
        ``bool``. Retorna ``True`` apenas para campos de parcelas e
        parâmetros que entram no cálculo. Metadados de workflow, auditoria,
        validação humana e divergências não devem limpar a validação recém
        confirmada nem gerar loop de status.
    """
    root = str(field_path or "").split(".", 1)[0].split("[", 1)[0]
    ignored_roots = set(APP_PAYLOAD_METADATA_KEYS) | {
        "document_roles",
        "extraction_audit",
        "document_conflicts",
    }
    return root not in ignored_roots

def _json_dumps_stable(value: Any) -> str:
    """Serializa estruturas da interface de forma estável para cache/comparação.

    Entrada:
        ``value``: dicionário, lista ou valor simples usado pelo Streamlit.

    Saída:
        ``str`` JSON ordenado. Esta função é usada apenas na camada visual para
        invalidar caches do Dashboard quando o usuário altera parcelas ou
        parâmetros.
    """
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def _invalidate_dashboard_after_payload_change(processo_id: str) -> None:
    """Remove caches visuais que ficariam obsoletos após edição do usuário.

    Entrada:
        ``processo_id``: processo alterado.

    Saída:
        ``None``. Atualiza apenas estado de interface; não altera o motor de
        cálculo em ``src``.
    """
    st.session_state.pop("dashboard_calc", None)
    if processo_id in st.session_state.get("last_results_by_process", {}):
        st.session_state.last_results_by_process.pop(processo_id, None)
    st.session_state.get("last_result_excel_bytes_by_process", {}).pop(processo_id, None)
    # Quando o usuário altera dados depois de calcular, a memória anterior fica
    # obsoleta. Reabrimos as seções de entrada para facilitar a nova revisão.
    st.session_state.get("inputs_collapsed_after_calc_by_process", {})[processo_id] = False
    st.session_state.dashboard_version = int(st.session_state.get("dashboard_version", 0)) + 1


def _increment_parcelas_editor_version(processo_id: str) -> None:
    """Força o Streamlit a redesenhar o editor de parcelas quando necessário.

    Entrada:
        ``processo_id``: processo cujo editor deve ser reiniciado.

    Saída:
        ``None``. Atualiza apenas chaves de estado da interface.
    """
    versions = st.session_state.parcelas_editor_version_by_process
    versions[processo_id] = int(versions.get(processo_id, 0)) + 1


def _ensure_parcelas_editor_state(processo_id: str, parcelas: list[dict[str, Any]]) -> None:
    """Inicializa ou sincroniza a área de edição de parcelas.

    Entrada:
        ``processo_id``: processo ativo;
        ``parcelas``: parcelas salvas no payload atual.

    Saída:
        ``None``. Preenche ``st.session_state`` com uma cópia de trabalho.

    Por que isso melhora a experiência:
        A edição fica em uma área temporária própria, separada do payload salvo.
        Assim, interações em outros campos da tela não sobrescrevem o que o
        usuário acabou de digitar no editor.
    """
    store = st.session_state.parcelas_editor_by_process
    source_hashes = st.session_state.parcelas_editor_source_hash_by_process
    versions = st.session_state.parcelas_editor_version_by_process
    source_hash = _stable_hash(parcelas or [])

    if processo_id not in store:
        store[processo_id] = parcelas_to_editor_dataframe(parcelas)
        source_hashes[processo_id] = source_hash
        versions.setdefault(processo_id, 0)
        return

    current_hash = _stable_hash(clean_parcelas_from_editor(store[processo_id]))
    source_hash_changed = source_hashes.get(processo_id) != source_hash
    editor_has_unsaved_changes = current_hash != source_hashes.get(processo_id)

    if source_hash_changed and not editor_has_unsaved_changes:
        store[processo_id] = parcelas_to_editor_dataframe(parcelas)
        source_hashes[processo_id] = source_hash
        _increment_parcelas_editor_version(processo_id)


def _persist_parcelas_editor(
    *,
    processo_id: str,
    payload: dict[str, Any],
    editor_df: pd.DataFrame,
    params: dict[str, Any],
    origem: str,
) -> dict[str, Any]:
    """Salva a edição de parcelas no payload do processo ativo.

    Entrada:
        ``processo_id``: processo ativo;
        ``payload``: payload atual;
        ``editor_df``: DataFrame editado pelo usuário;
        ``params``: parâmetros atuais do formulário;
        ``origem``: rótulo usado no log de alterações.

    Saída:
        ``dict`` com o payload salvo e pronto para cálculo.
    """
    parcelas = clean_parcelas_from_editor(editor_df)
    updated_payload = _build_app_payload(
        processo_id=processo_id,
        source_payload=payload,
        parcelas=parcelas,
        params=params,
    )
    st.session_state.payload = updated_payload
    st.session_state.payload_by_process[processo_id] = updated_payload
    register_payload_changes(updated_payload, origem=origem)
    st.session_state.parcelas_editor_by_process[processo_id] = parcelas_to_editor_dataframe(parcelas)
    st.session_state.parcelas_editor_source_hash_by_process[processo_id] = _stable_hash(parcelas)
    _increment_parcelas_editor_version(processo_id)
    return updated_payload


def register_payload_changes(new_payload: dict[str, Any], *, origem: str = "interface") -> None:
    """Registra alterações e mantém o Dashboard sincronizado com a sessão.

    Entrada:
        ``new_payload``: payload atual; ``origem``: origem da alteração.

    Saída:
        ``None``. Acrescenta eventos em ``st.session_state.change_log``,
        atualiza a auditoria manual e invalida caches visuais do Dashboard.
    """
    old_payload = st.session_state.get("payload_snapshot")
    if not old_payload:
        st.session_state.payload_snapshot = deepcopy(new_payload)
        return

    old_flat = {key: value for key, value in flatten_payload(old_payload).items() if _is_user_edit_field(key)}
    new_flat = {key: value for key, value in flatten_payload(new_payload).items() if _is_user_edit_field(key)}
    now = datetime.now().isoformat(timespec="seconds")
    changed_fields: list[dict[str, Any]] = []
    processo_id = str(new_payload.get("processo_id") or st.session_state.get("current_process_id", ""))

    for field in sorted(set(old_flat) | set(new_flat)):
        old = old_flat.get(field)
        new = new_flat.get(field)
        if old != new:
            change = {"campo": field, "valor_anterior": old, "valor_novo": new}
            changed_fields.append(change)
            st.session_state.change_log.append(
                {
                    "processo_id": processo_id,
                    "timestamp": now,
                    "origem": origem,
                    **change,
                }
            )

    if changed_fields:
        # Alterações manuais em parcelas/parâmetros não equivalem à validação
        # humana final. Elas invalidam validações anteriores e deixam o processo
        # pendente até o usuário clicar em
        # "Confirmar validação humana das informações".
        _clear_human_validation(new_payload)
        set_workflow_status(new_payload, "pendente_revisao", reason=f"Dados alterados em {now}; validação humana obrigatória pendente.")
        sync_manual_audit_rows(new_payload, changed_fields, timestamp=now)
        st.session_state.payload = new_payload
        st.session_state.payload_by_process[processo_id] = new_payload
        repository = get_process_repository()
        repository.save_payload(processo_id, new_payload)
        repository.append_log(processo_id, [dict(row) for row in st.session_state.change_log[-len(changed_fields):]])
        repository.save_version(
            processo_id,
            new_payload,
            event_type=origem,
            user=current_user(),
            reason="Revisão humana consolidada na interface.",
            diff=changed_fields,
        )
        repository.append_governance_log(governance_event("revisao_humana", processo_id=processo_id, details={"origem": origem}))
        _invalidate_dashboard_after_payload_change(processo_id)

    st.session_state.change_log = st.session_state.change_log[-5000:]
    st.session_state.payload_snapshot = deepcopy(new_payload)


def build_params_form(params: dict[str, Any]) -> dict[str, Any]:
    """Renderiza o formulário de parâmetros e devolve os valores editados.

    Entrada:
        ``params``: parâmetros atuais vindos da IA, do mock ou da sessão.

    Saída:
        ``dict[str, Any]`` pronto para ``calcular_debitos``.
    """
    indices_df = get_available_indices_df()
    indices = sorted(set(indices_df["key"].tolist() + [str(params.get("indice", DEFAULT_PARAMS["indice"]))]))
    current_indice = str(params.get("indice", DEFAULT_PARAMS["indice"]))
    form_key_prefix = f"payload_{st.session_state.get('payload_version', 0)}"

    edited: dict[str, Any] = {}
    edited["mes_atualizacao"] = st.selectbox(
        "Mês de atualização",
        MESES,
        index=_first_index(MESES, str(params.get("mes_atualizacao", "Agosto"))),
        key=f"{form_key_prefix}_param_mes_atualizacao",
    )
    # ABA CÁLCULO E DOCUMENTOS > MENU DIREITO > Ano de atualização
    # Usamos text_input em vez de number_input para remover os botões nativos
    # de incremento/decremento (+/-) do Streamlit. A conversão para int é feita
    # logo abaixo, mantendo a entrada compatível com o motor de cálculo.
    ano_atualizacao_raw = st.text_input(
        "Ano de atualização",
        value=str(params.get("ano_atualizacao", 2024)),
        key=f"{form_key_prefix}_param_ano_atualizacao",
        help="Informe o ano com 4 dígitos. Exemplo: 2026.",
    )
    try:
        edited["ano_atualizacao"] = int(str(ano_atualizacao_raw).strip())
    except ValueError:
        st.warning("Ano de atualização inválido. Mantendo o valor anterior até que seja informado um ano numérico.")
        edited["ano_atualizacao"] = int(params.get("ano_atualizacao", 2024))
    edited["indice"] = st.selectbox("Índice de correção", indices, index=_first_index(indices, current_indice), key=f"{form_key_prefix}_param_indice")

    # Bloco interno de parâmetros.
    # Importante: não use st.expander aqui, porque este formulário já pode
    # estar dentro do expander principal "Parâmetros do cálculo".
    # O Streamlit não permite expanders aninhados.
    st.markdown("#### Juros compensatórios")
    with st.container():
        edited["juros_compensatorios_taxa"] = st.text_input(
            "Taxa compensatória (%)", value=str(params.get("juros_compensatorios_taxa", "0")), key=f"{form_key_prefix}_param_comp_taxa"
        )
        edited["juros_compensatorios_periodicidade"] = st.selectbox(
            "Periodicidade compensatória",
            PERIODICIDADES,
            index=_first_index(PERIODICIDADES, str(params.get("juros_compensatorios_periodicidade", "mensal"))),
            key=f"{form_key_prefix}_param_comp_periodicidade",
        )
        edited["juros_compensatorios_pro_rata"] = st.checkbox(
            "Compensatórios pró-rata", value=bool(params.get("juros_compensatorios_pro_rata", False)), key=f"{form_key_prefix}_param_comp_prorata"
        )
        tipo_comp = str(params.get("juros_compensatorios_tipo", "capitalizacao_simples"))
        tipos_comp = list(dict.fromkeys(TIPOS_JUROS + [tipo_comp]))
        edited["juros_compensatorios_tipo"] = st.selectbox(
            "Tipo de juros compensatórios",
            tipos_comp,
            index=_first_index(tipos_comp, tipo_comp),
            format_func=_juros_format,
            key=f"{form_key_prefix}_param_comp_tipo",
        )
        data_comp = params.get("juros_compensatorios_data_inicio")
        edited["juros_compensatorios_data_inicio"] = st.text_input(
            "Data inicial compensatórios (AAAA-MM-DD ou vazio)",
            value="" if data_comp is None else str(data_comp),
            key=f"{form_key_prefix}_param_comp_data_inicio",
        ) or None

    st.markdown("#### Juros moratórios")
    with st.container():
        edited["juros_moratorios_taxa"] = st.text_input(
            "Taxa moratória (%)", value=str(params.get("juros_moratorios_taxa", "1")), key=f"{form_key_prefix}_param_mora_taxa"
        )
        edited["juros_moratorios_periodicidade"] = st.selectbox(
            "Periodicidade moratória",
            PERIODICIDADES,
            index=_first_index(PERIODICIDADES, str(params.get("juros_moratorios_periodicidade", "mensal"))),
            key=f"{form_key_prefix}_param_mora_periodicidade",
        )
        edited["juros_moratorios_pro_rata"] = st.checkbox(
            "Moratórios pró-rata", value=bool(params.get("juros_moratorios_pro_rata", False)), key=f"{form_key_prefix}_param_mora_prorata"
        )
        tipo_mora = str(params.get("juros_moratorios_tipo", "capitalizacao_simples"))
        tipos_mora = list(dict.fromkeys(TIPOS_JUROS + [tipo_mora]))
        edited["juros_moratorios_tipo"] = st.selectbox(
            "Tipo de juros moratórios", tipos_mora, index=_first_index(tipos_mora, tipo_mora), format_func=_juros_format, key=f"{form_key_prefix}_param_mora_tipo"
        )
        data_mora = params.get("juros_moratorios_data_inicio")
        edited["juros_moratorios_data_inicio"] = st.text_input(
            "Data inicial moratórios (AAAA-MM-DD ou vazio)",
            value="" if data_mora is None else str(data_mora),
            key=f"{form_key_prefix}_param_mora_data_inicio",
        ) or None
        edited["juros_moratorios_sobre_compensatorios"] = st.checkbox(
            "Mora sobre compensatórios", value=bool(params.get("juros_moratorios_sobre_compensatorios", False)), key=f"{form_key_prefix}_param_mora_sobre_comp"
        )

    st.markdown("#### Multa, honorários e art. 523")
    with st.container():
        edited["multa_percentual"] = st.text_input("Multa (%)", value=str(params.get("multa_percentual", "0")), key=f"{form_key_prefix}_param_multa_pct")
        edited["incidir_multa_sobre_juros_compensatorios"] = st.checkbox(
            "Incidir multa sobre o juros compensatórios",
            value=bool(params.get("incidir_multa_sobre_juros_compensatorios", False)),
            key=f"{form_key_prefix}_param_multa_sobre_comp",
        )
        edited["incidir_multa_sobre_juros_moratorios"] = st.checkbox(
            "Incidir multa sobre o juros moratórios",
            value=bool(params.get("incidir_multa_sobre_juros_moratorios", False)),
            key=f"{form_key_prefix}_param_multa_sobre_mora",
        )
        edited["incidir_multa_sobre_parcelas_a_vencer"] = st.checkbox(
            "Incidir multa sobre parcelas a vencer",
            value=bool(params.get("incidir_multa_sobre_parcelas_a_vencer", False)),
            key=f"{form_key_prefix}_param_multa_parcelas_vencer",
        )
        edited["honorarios"] = st.text_input("Honorários", value=str(params.get("honorarios", "0")), key=f"{form_key_prefix}_param_honorarios")
        edited["honorarios_tipo"] = st.selectbox(
            "Tipo dos honorários",
            HONORARIOS_TIPOS,
            index=_first_index(HONORARIOS_TIPOS, str(params.get("honorarios_tipo", "percentual"))),
            key=f"{form_key_prefix}_param_honorarios_tipo",
        )
        edited["incidir_honorarios_sobre_multa"] = st.checkbox(
            "Incidir honorários sobre a multa",
            value=bool(params.get("incidir_honorarios_sobre_multa", False)),
            key=f"{form_key_prefix}_param_honorarios_sobre_multa",
        )
        edited["art_523"] = st.selectbox(
            "Art. 523 do CPC",
            ART_523_OPCOES,
            index=_first_index(ART_523_OPCOES, str(params.get("art_523", "nao_aplicar"))),
            key=f"{form_key_prefix}_param_art523",
        )
    return edited


def payload_as_code(parcelas: list[dict[str, Any]], params: dict[str, Any]) -> str:
    """Gera trecho de código Python para colar no ``run_exemplo.py``.

    Entrada:
        ``parcelas``: lista editada de parcelas;
        ``params``: dicionário editado de parâmetros.

    Saída:
        ``str`` contendo código Python reprodutível.
    """
    clean_parcelas = [
        {key: row.get(key) for key in ["item", "descricao", "data", "valor_singelo"] if key in row}
        for row in parcelas
    ]
    return "parcelas = " + json.dumps(clean_parcelas, ensure_ascii=False, indent=4) + "\n\nparams = " + json.dumps(params, ensure_ascii=False, indent=4)


def resultado_excel_bytes(resultado: Any) -> bytes:
    """Converte o resultado calculado em bytes de um arquivo Excel.

    Entrada:
        ``resultado``: objeto retornado por ``calcular_debitos``.

    Saída:
        ``bytes`` do arquivo ``.xlsx`` gerado por ``salvar_resultado_excel``.

    Motivo:
        A interface precisa manter um único botão de download que sempre baixe
        exatamente o último cálculo exibido em Resumo e Memória. Por isso os
        bytes do Excel são recriados e sobrescritos a cada novo cálculo.
    """
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        output_path = Path(tmp.name)
    try:
        salvar_resultado_excel(resultado, output_path)
        return output_path.read_bytes()
    finally:
        output_path.unlink(missing_ok=True)


def calculate_and_render(parcelas: list[dict[str, Any]], params: dict[str, Any]) -> None:
    """Executa o cálculo, persiste o resultado e prepara a UX pós-cálculo.

    Entrada:
        ``parcelas`` e ``params`` no formato aceito por ``calcular_debitos``.

    Saída:
        ``None``. Salva o resultado em ``st.session_state`` e atualiza o
        workflow do processo. A renderização do Resumo/Memória fica em
        ``render_calculation_result`` para permitir que a tela seja redesenhada
        com as seções de entrada recolhidas.
    """
    resultado = calcular_debitos(parcelas, **params)
    processo_id = str(st.session_state.get("current_process_id", ""))
    st.session_state.last_result = resultado
    if processo_id:
        st.session_state.last_results_by_process[processo_id] = resultado
        st.session_state.last_result_excel_bytes_by_process[processo_id] = resultado_excel_bytes(resultado)
        payload = st.session_state.payload_by_process.get(processo_id, st.session_state.payload)
        set_workflow_status(payload, "calculado", reason="Cálculo concluído e salvo na trilha de versões.")
        st.session_state.payload = payload
        st.session_state.payload_by_process[processo_id] = payload
        repository = get_process_repository()
        repository.save_payload(processo_id, payload)
        repository.save_calculation_summary(processo_id, resultado.resumo, resultado.memoria)
        repository.save_version(
            processo_id,
            payload,
            event_type="calculo_concluido",
            user=current_user(),
            reason="Resultado calculado pelo motor judicial.",
            result_summary=resultado.resumo.to_dict("records"),
        )
        repository.append_governance_log(governance_event("calculo_concluido", processo_id=processo_id))
        st.session_state.inputs_collapsed_after_calc_by_process[processo_id] = True
        st.session_state.calculation_success_message_by_process[processo_id] = "Cálculo concluído. Parcelas e parâmetros foram retraídos; Resumo e Memória estão disponíveis abaixo."


def render_calculation_result(processo_id: str) -> None:
    """Mostra Resumo e Memória de cálculo do processo ativo.

    Entrada:
        ``processo_id``: identificador do processo ativo.

    Saída:
        ``None``. Renderiza as duas seções expandidas e o botão de exportação.

    UX:
        Esta função fica separada do cálculo para que, após clicar em
        **Calcular débito**, o Streamlit possa redesenhar a tela com
        **Parcelas extraídas** e **Parâmetros do cálculo** recolhidos, mantendo
        a ordem visual: primeiro entradas/validações, depois resultado.
    """
    resultado = st.session_state.get("last_results_by_process", {}).get(processo_id)
    if resultado is None and processo_id == str(st.session_state.get("current_process_id", "")):
        resultado = st.session_state.get("last_result")
    if resultado is None:
        return

    success_message = st.session_state.get("calculation_success_message_by_process", {}).pop(processo_id, None)
    if success_message:
        st.success(success_message)

    with st.expander("Resumo", expanded=True):
        st.dataframe(resultado.resumo, use_container_width=True)

    with st.expander("Memória de cálculo", expanded=True):
        st.dataframe(resultado.memoria, use_container_width=True)

    excel_bytes_by_process = st.session_state.setdefault("last_result_excel_bytes_by_process", {})
    excel_bytes = excel_bytes_by_process.get(processo_id)
    if excel_bytes is None:
        excel_bytes = resultado_excel_bytes(resultado)
        excel_bytes_by_process[processo_id] = excel_bytes

    download_slot = st.empty()
    with download_slot.container():
        st.download_button(
            "Baixar resultado em Excel",
            data=excel_bytes,
            file_name=f"resultado_calculo_judicial_{processo_id or 'processo'}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=f"download_result_excel_{processo_id or 'processo'}",
            on_click=mark_current_process_as_exported,
        )


def get_secret_api_key() -> str | None:
    """Obtém a chave da OpenAI sem fixá-la no código-fonte.

    Entrada:
        Nenhuma.

    Saída:
        ``str`` com a chave encontrada em ``st.secrets`` ou ``OPENAI_API_KEY``;
        retorna ``None`` quando não configurada.
    """
    try:
        if "OPENAI_API_KEY" in st.secrets:
            return str(st.secrets["OPENAI_API_KEY"])
    except Exception:
        pass
    return os.getenv("OPENAI_API_KEY")



def mark_current_process_as_exported() -> None:
    """Marca o processo atual como exportado quando o usuário baixa o Excel.

    UX:
        A etapa 6 do diagrama representa a exportação do resultado calculado
        para arquivo Excel. Como o Streamlit permite callbacks em
        ``st.download_button``, este método é chamado no clique do download e
        persiste o status ``exportado``.

    Observação:
        Não chama o motor de cálculo. Apenas atualiza metadados da camada
        Streamlit/persistência local.
    """
    processo_id = str(st.session_state.get("current_process_id", ""))
    if not processo_id:
        return
    payload = st.session_state.payload_by_process.get(processo_id, st.session_state.get("payload", {}))
    set_workflow_status(payload, "exportado", reason="Resultado em Excel exportado pelo usuário.")
    st.session_state.payload = payload
    st.session_state.payload_by_process[processo_id] = payload
    repository = get_process_repository()
    repository.save_payload(processo_id, payload)
    repository.save_version(
        processo_id,
        payload,
        event_type="resultado_exportado_excel",
        user=current_user(),
        reason="Usuário clicou em Baixar resultado em Excel.",
    )
    repository.append_governance_log(governance_event("resultado_exportado_excel", processo_id=processo_id))


def render_sidebar_documents() -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Renderiza o menu lateral e devolve documentos do processo selecionado.

    Entrada:
        Nenhuma.

    Saída:
        Tupla ``(todos_documentos, documentos_para_extracao, documento_viewer)``.
        A extração automática usa ``OPENAI_MODEL`` e ``OPENAI_API_KEY`` por
        variável de ambiente ou ``st.secrets``, sem expor esses campos no menu.
    """
    st.sidebar.markdown("## Calculadora Judicial")
    st.sidebar.markdown("**Painel de extração e cálculo**")
    st.sidebar.header("Menu")
    st.sidebar.caption("Envie PDFs de um ou mais processos. Arquivos com prefixo do processo, como `123_peticao.pdf`, serão agrupados automaticamente.")

    uploaded_files = st.sidebar.file_uploader(
        "Arquivos do processo judicial",
        type=["pdf"],
        accept_multiple_files=True,
        help="Inclua petição inicial, extratos de pagamento, sentença, acórdão e outros documentos relevantes.",
    )
    use_mock = st.sidebar.checkbox("Usar processos mockados", value=not uploaded_files)
    process_registry = load_mock_process_registry() if use_mock else _group_uploaded_documents_by_process(uploaded_files or [])

    if not process_registry:
        st.sidebar.error("Nenhum processo disponível. Envie PDFs com o ID do processo no nome do arquivo ou regenere `examples/processos_mockados`.")
        st.stop()

    process_ids = sorted(process_registry.keys())
    st.session_state.available_processes = process_ids
    if use_mock:
        for pid, process_data in process_registry.items():
            mock_payload = process_data.get("payload")
            if mock_payload is not None:
                st.session_state.payload_by_process.setdefault(pid, _payload_with_process_id(mock_payload, pid))
    current_process = str(st.session_state.get("current_process_id", process_ids[0]))
    selected_process = st.sidebar.selectbox(
        "Processo",
        process_ids,
        index=_first_index(process_ids, current_process),
        help="Selecione o processo para visualizar apenas os documentos associados a ele.",
    )

    documents = process_registry[selected_process]["documents"]
    names = [doc["filename"] for doc in documents]
    viewer_name = st.sidebar.selectbox("Arquivo exibido no centro", names)
    selected_names = st.sidebar.multiselect("Arquivos usados na extração", names, default=names)
    selected_documents = [doc for doc in documents if doc["filename"] in selected_names] or documents
    viewer_document = next((doc for doc in documents if doc["filename"] == viewer_name), documents[0])

    payload = _auto_extract_payload(
        processo_id=selected_process,
        selected_documents=selected_documents,
        mock_payload=process_registry[selected_process].get("payload"),
        use_mock=use_mock,
    )
    _set_active_payload(selected_process, payload)
    workflow_status = payload.get("workflow_status", "pendente_revisao")
    st.sidebar.markdown(f"**Status do processo:** {workflow_label(workflow_status)}")
    status = st.session_state.auto_extraction_status.get(selected_process)
    if status:
        st.sidebar.caption(status)

    st.sidebar.markdown("---")
    download_name = st.sidebar.selectbox("Documento para download", names, key=f"download_doc_{selected_process}")
    download_doc = next((doc for doc in documents if doc["filename"] == download_name), documents[0])
    st.sidebar.download_button(
        "Baixar documento",
        data=download_doc["content"],
        file_name=download_doc["filename"],
        mime=download_doc.get("mime_type", "application/pdf"),
    )

    return documents, selected_documents, viewer_document


def render_calculation_tab(viewer_document: dict[str, Any]) -> None:
    """Renderiza a aba principal com PDF ao centro e parâmetros à direita.

    Entrada:
        ``viewer_document``: documento selecionado para visualização.

    Saída:
        ``None``. Atualiza a interface do Streamlit.

    UX:
        **Parcelas extraídas** e **Parâmetros do cálculo** ficam em seções
        recolhíveis. Após o cálculo, essas seções são recolhidas
        automaticamente, mas a ordem visual da tela é preservada: entradas,
        validações, botão de cálculo, Resumo e Memória de cálculo.
    """
    payload = _payload_with_process_id(
        st.session_state.payload,
        str(st.session_state.get("current_process_id", st.session_state.payload.get("processo_id", ""))),
    )
    processo_id = str(st.session_state.get("current_process_id", payload.get("processo_id", "")))
    payload["processo_id"] = processo_id
    st.session_state.payload = payload

    st.title("Calculadora judicial multi-documento")
    st.markdown(f'<div class="app-view-caption">Documento em visualização: {viewer_document["filename"]}</div>', unsafe_allow_html=True)

    center_col, right_col = st.columns([1.55, 1.0], gap="large")
    with center_col:
        st.subheader("Documento judicial")
        render_pdf_viewer(viewer_document["content"])

    with right_col:
        collapse_inputs = bool(st.session_state.get("inputs_collapsed_after_calc_by_process", {}).get(processo_id, False))

        with st.expander("Parcelas extraídas", expanded=not collapse_inputs):
            st.caption(
                "Edite as parcelas na tabela abaixo. A aplicação não recalcula nem grava enquanto você digita; "
                "as mudanças só entram no payload ao clicar em **Salvar alterações na tabela**."
            )

            _ensure_parcelas_editor_state(processo_id, payload.get("parcelas", []))
            editor_version = st.session_state.parcelas_editor_version_by_process.get(processo_id, 0)
            editor_key = f"parcelas_editor_{processo_id}_{editor_version}"
            editor_source_df = st.session_state.parcelas_editor_by_process[processo_id]

            # Mostra aproximadamente 5 linhas. Para alterar a quantidade de
            # linhas visíveis, ajuste este valor em pixels.
            parcelas_editor_height_px = 240
            with st.form(key=f"parcelas_form_{processo_id}_{editor_version}", clear_on_submit=False):
                edited_parcelas_df = st.data_editor(
                    editor_source_df,
                    num_rows="dynamic",
                    use_container_width=True,
                    hide_index=True,
                    height=parcelas_editor_height_px,
                    key=editor_key,
                    column_config={
                        "excluir": st.column_config.CheckboxColumn(
                            "Excluir",
                            help="Marque as parcelas extraídas incorretamente e clique em 'Excluir selecionadas'.",
                            default=False,
                        ),
                        "item": st.column_config.NumberColumn("item", step=1, required=False),
                        "descricao": st.column_config.TextColumn("descricao"),
                        "data": st.column_config.TextColumn("data", help="Formato aceito: AAAA-MM-DD ou DD/MM/AAAA"),
                        "valor_singelo": st.column_config.TextColumn("valor_singelo", help="Decimal sem R$; exemplo: 740.00"),
                        "source_file": st.column_config.TextColumn("arquivo-fonte"),
                        "source_page": st.column_config.NumberColumn("página"),
                        "confidence": st.column_config.NumberColumn("confiança", min_value=0.0, max_value=1.0, format="%.2f"),
                    },
                )
                action_col1, action_col2, action_col3 = st.columns([1.25, 1.0, 1.0])
                with action_col1:
                    submitted_save = st.form_submit_button("Salvar alterações na tabela")
                with action_col2:
                    submitted_delete = st.form_submit_button("Excluir selecionadas")
                with action_col3:
                    submitted_reload = st.form_submit_button("Recarregar extração")

            if submitted_reload:
                st.session_state.parcelas_editor_by_process[processo_id] = parcelas_to_editor_dataframe(payload.get("parcelas", []))
                st.session_state.parcelas_editor_source_hash_by_process[processo_id] = _stable_hash(payload.get("parcelas", []))
                _increment_parcelas_editor_version(processo_id)
                st.rerun()

            if "excluir" not in edited_parcelas_df.columns:
                edited_parcelas_df.insert(0, "excluir", False)
            edited_parcelas_df["excluir"] = edited_parcelas_df["excluir"].fillna(False).astype(bool)

            if submitted_delete:
                parcelas_marcadas = int(edited_parcelas_df["excluir"].sum())
                if parcelas_marcadas == 0:
                    st.warning("Nenhuma parcela marcada para exclusão.")
                else:
                    df_sem_excluidas = edited_parcelas_df.loc[~edited_parcelas_df["excluir"]].drop(columns=["excluir"], errors="ignore")
                    _persist_parcelas_editor(
                        processo_id=processo_id,
                        payload=payload,
                        editor_df=df_sem_excluidas,
                        params=payload.get("params", {}),
                        origem="exclusao_parcela_interface",
                    )
                    st.success("Parcelas selecionadas excluídas.")
                    st.rerun()

            if submitted_save:
                _persist_parcelas_editor(
                    processo_id=processo_id,
                    payload=payload,
                    editor_df=edited_parcelas_df,
                    params=payload.get("params", {}),
                    origem="edicao_parcelas_interface",
                )
                st.success("Alterações na tabela salvas.")
                st.rerun()

        # Fora do formulário, usamos somente as parcelas já salvas no payload.
        # Edições ainda não confirmadas não entram no cálculo nem no log.
        parcelas_para_calculo = payload.get("parcelas", [])

        with st.expander("Parâmetros do cálculo", expanded=not collapse_inputs):
            params = build_params_form(payload["params"])

        clean_payload = _build_app_payload(
            processo_id=processo_id,
            source_payload=payload,
            # Mantém no payload somente as parcelas já salvas. A cópia em edição
            # fica dentro do formulário até o usuário clicar em "Salvar alterações na tabela".
            parcelas=payload.get("parcelas", []),
            params=params,
        )
        st.session_state.payload = clean_payload
        st.session_state.payload_by_process[processo_id] = clean_payload
        register_payload_changes(clean_payload, origem="edicao_parametros_interface")

        validation_issues = validate_payload_for_calculation(clean_payload)
        blocking = has_blocking_issues(validation_issues)
        st.markdown(f"**Status:** {workflow_label(clean_payload.get('workflow_status'))}")
        if validation_issues:
            with st.expander("Validações antes do cálculo", expanded=blocking):
                st.dataframe(pd.DataFrame([issue.to_dict() for issue in validation_issues]), use_container_width=True, hide_index=True)
        else:
            st.success("Validação pré-cálculo sem alertas.")

        current_workflow_status = str(clean_payload.get("workflow_status") or "pendente_revisao")
        human_validated_for_calculation = _has_current_human_validation(clean_payload)

        has_non_blocking_alerts = bool(validation_issues and not blocking)
        alerts_acknowledged = not has_non_blocking_alerts or human_validated_for_calculation

        if current_workflow_status in {"calculado", "exportado"} and human_validated_for_calculation:
            st.caption("Processo já calculado/exportado. Altere e salve algum campo somente se precisar revisar novamente; depois será necessário recalcular.")
        else:
            if has_non_blocking_alerts and not human_validated_for_calculation:
                alerts_acknowledged = st.checkbox(
                    "Confirmo que revisei os alertas e desejo continuar mesmo assim.",
                    key=f"ack_validation_alerts_{processo_id}",
                )

            review_disabled = blocking or (has_non_blocking_alerts and not alerts_acknowledged)
            if blocking:
                st.warning("Corrija os erros bloqueantes antes de confirmar a validação humana.")
            elif has_non_blocking_alerts and not alerts_acknowledged:
                st.warning("Confirme a revisão dos alertas antes da validação humana.")

            if st.button("Confirmar validação humana das informações", disabled=review_disabled, type="primary"):
                clean_payload["human_validation_confirmed"] = True
                clean_payload["human_validation_hash"] = _calculation_input_hash(clean_payload)
                clean_payload["human_validation_at"] = datetime.now().isoformat(timespec="seconds")
                clean_payload["human_validation_user"] = current_user()
                set_workflow_status(clean_payload, "revisado", reason="Usuário confirmou a validação humana dos campos antes do cálculo.")
                st.session_state.payload = clean_payload
                st.session_state.payload_by_process[processo_id] = clean_payload
                repository = get_process_repository()
                repository.save_payload(processo_id, clean_payload)
                repository.save_version(
                    processo_id,
                    clean_payload,
                    event_type="validacao_humana_confirmada",
                    user=current_user(),
                    reason="Usuário confirmou a validação humana dos campos antes do cálculo.",
                )
                # Atualiza o snapshot para que o rerun seguinte não trate
                # metadados de validação como edição de parcelas/parâmetros.
                st.session_state.payload_snapshot = deepcopy(clean_payload)
                st.success("Validação humana confirmada. O cálculo já pode ser executado.")
                st.rerun()

        # O trecho de código para reproduzir o exemplo em `run_exemplo.py`
        # foi mantido apenas como função utilitária interna, mas não é mais
        # exibido na interface para simplificar a experiência do usuário final.

        allow_with_alerts = True if human_validated_for_calculation else alerts_acknowledged

        if not human_validated_for_calculation:
            st.error(
                "🔒 Cálculo bloqueado. Confirme a validação humana das parcelas e dos parâmetros "
                "antes de executar o cálculo."
            )

        calculate_clicked = st.button(
            "Calcular débito",
            type="primary",
            help=(
                "Clique para receber a orientação de validação humana obrigatória."
                if not human_validated_for_calculation
                else "Executa o cálculo com as parcelas e parâmetros já validados."
            ),
        )
        if calculate_clicked:
            try:
                if not human_validated_for_calculation:
                    st.error("O cálculo só pode ser executado após validação humana das informações.")
                elif blocking:
                    st.error("Existem erros bloqueantes. Corrija as validações antes de calcular.")
                elif validation_issues and not allow_with_alerts:
                    st.warning("Confirme a revisão dos alertas antes de calcular.")
                else:
                    # O cálculo usa apenas parcelas salvas no payload. Caso o usuário
                    # esteja editando a tabela, ele deve clicar em "Salvar alterações na tabela"
                    # antes de calcular para consolidar os novos valores.
                    calculate_and_render(clean_payload["parcelas"], params)
                    st.rerun()
            except Exception as exc:
                st.error(f"Erro ao calcular: {exc}")

        # Mantém a ordem original da aba: os resultados aparecem depois das
        # entradas e do botão de cálculo. Após calcular, as entradas ficam
        # apenas retraídas, sem mover Resumo/Memória para cima.
        render_calculation_result(processo_id)


def _audit_dataframe(payload: dict[str, Any]) -> pd.DataFrame:
    """Transforma a auditoria do payload em DataFrame com score de confiança.

    Entrada:
        ``payload``: payload normalizado.

    Saída:
        ``DataFrame`` padronizado pelo serviço de auditoria da camada Streamlit.
    """
    return build_audit_dataframe(payload)


@st.cache_data(show_spinner=False)
def _calculate_payload_for_dashboard_cached(processo_id: str, payload_json: str) -> tuple[pd.DataFrame, pd.DataFrame] | None:
    """Calcula dados de gráficos do Dashboard com cache por versão do payload.

    Entrada:
        ``processo_id``: ID do processo;
        ``payload_json``: JSON estável contendo parcelas e parâmetros atuais.

    Saída:
        Tupla ``(componentes, parcelas)`` ou ``None`` quando não for possível
        calcular por falta de dados obrigatórios.

    Performance:
        O cache é invalidado automaticamente quando o JSON do payload muda.
        Assim, o Dashboard atualiza após edições, mas não recalcula tudo a cada
        troca de aba ou rerun sem alteração real.
    """
    payload = json.loads(payload_json)
    parcelas = payload.get("parcelas") or []
    params = payload.get("params") or {}
    if not parcelas:
        return None

    resultado = calcular_debitos(parcelas, **params)
    componentes = resultado.resumo.copy()
    componentes = componentes[componentes["campo"].isin([
        "total_atualizado",
        "total_juros_compensatorios",
        "total_juros_moratorios",
        "total_multa",
        "honorarios",
        "total_art_523",
    ])].copy()
    componentes["valor"] = pd.to_numeric(componentes["valor"].astype(str), errors="coerce").fillna(0)
    componentes["processo_id"] = processo_id
    componentes["rotulo"] = componentes["processo_id"] + " | " + componentes["campo"].astype(str)

    memoria = resultado.memoria.copy()
    if "total_com_honorarios_e_art_523" in memoria.columns:
        parcelas_df = memoria[["item", "total_com_honorarios_e_art_523"]].copy()
        parcelas_df["total_com_honorarios_e_art_523"] = pd.to_numeric(parcelas_df["total_com_honorarios_e_art_523"].astype(str), errors="coerce").fillna(0)
        parcelas_df["processo_id"] = processo_id
    else:
        parcelas_df = pd.DataFrame(columns=["item", "total_com_honorarios_e_art_523", "processo_id"])
    return componentes, parcelas_df


def _dashboard_payload_json(payload: dict[str, Any]) -> str:
    """Gera o JSON usado como chave de cache dos cálculos do Dashboard.

    Entrada:
        ``payload``: payload do processo.

    Saída:
        ``str`` contendo somente parcelas e parâmetros, que são os dados que
        alteram os gráficos de cálculo.
    """
    return _json_dumps_stable({"parcelas": payload.get("parcelas", []), "params": payload.get("params", {})})


def render_dashboard_tab() -> None:
    """Mostra métricas, filtros e gráficos para auditoria multi-processo.

    Entrada:
        Nenhuma.

    Saída:
        ``None``. Renderiza tabelas, métricas e gráficos no Streamlit.
    """
    st.header("Dashboard de auditoria")
    process_options = sorted(set(st.session_state.get("available_processes", [])) | set(st.session_state.get("payload_by_process", {}).keys()))
    current_process = str(st.session_state.get("current_process_id", ""))
    if not process_options and current_process:
        process_options = [current_process]
    selected_processes = st.multiselect(
        "Filtrar processos para cálculo e auditoria",
        process_options,
        default=[],
        help="Digite parte do ID para encontrar rapidamente um processo. Se nada for selecionado, o Dashboard consolida todos os processos carregados.",
        placeholder="Digite ou selecione um processo específico; deixe vazio para consolidar todos",
    )
    processes_for_dashboard = selected_processes or process_options
    if not selected_processes:
        st.caption("Nenhum processo específico selecionado: exibindo visão consolidada de todos os processos carregados.")
    if not processes_for_dashboard:
        st.info("Nenhum processo disponível para auditoria.")
        return

    payload_by_process = st.session_state.get("payload_by_process", {})
    audit_frames = []
    for processo_id in processes_for_dashboard:
        payload = payload_by_process.get(processo_id)
        if payload is None and processo_id == current_process:
            payload = st.session_state.payload
        if payload is not None:
            audit_frames.append(_audit_dataframe(payload))
    audit_df = pd.concat(audit_frames, ignore_index=True) if audit_frames else pd.DataFrame(columns=["processo_id", "field_path", "source_file", "source_page", "confidence", "evidence", "status"])

    col1, col2, col3, col4 = st.columns(4)
    total_fields = len(audit_df)
    avg_conf = float(audit_df["confidence"].mean()) if total_fields else 0.0
    low_conf = int((audit_df["confidence"] < 0.80).sum()) if total_fields else 0
    sources = int(audit_df["source_file"].nunique()) if total_fields and "source_file" in audit_df else 0
    col1.metric("Campos auditados", total_fields)
    col2.metric("Score médio de confiança", f"{avg_conf:.1%}")
    col3.metric("Campos < 80%", low_conf)
    col4.metric("Arquivos citados", sources)

    if not audit_df.empty:
        st.markdown("### Score de confiança por campo")
        if selected_processes:
            field_chart = audit_df[["processo_id", "field_path", "acuracia_estimada_%"]].copy()
            field_chart["rotulo"] = field_chart["processo_id"].astype(str) + " | " + field_chart["field_path"].astype(str)
            chart_y = "rotulo:N"
            y_title = "Processo | Campo"
            tooltip = ["processo_id", "field_path", "acuracia_estimada_%"]
        else:
            field_chart = (
                audit_df.groupby("field_path", as_index=False)
                .agg(
                    acuracia_estimada_=("acuracia_estimada_%", "mean"),
                    processos=("processo_id", "nunique"),
                    evidencias=("field_path", "size"),
                )
                .rename(columns={"acuracia_estimada_": "acuracia_estimada_%"})
            )
            field_chart["acuracia_estimada_%"] = field_chart["acuracia_estimada_%"].round(1)
            chart_y = "field_path:N"
            y_title = "Campo"
            tooltip = ["field_path", "acuracia_estimada_%", "processos", "evidencias"]
        st.altair_chart(
            _bradesco_bar_chart(
                field_chart,
                x="acuracia_estimada_%:Q",
                y=chart_y,
                x_title="Score médio de confiança (%)" if not selected_processes else "Acurácia estimada (%)",
                y_title=y_title,
                tooltip=tooltip,
            ),
            use_container_width=True,
        )

        st.markdown("### Volume de evidências por arquivo")
        source_chart = audit_df.groupby(["processo_id", "source_file"]).size().rename("campos_extraidos").reset_index()
        source_chart["rotulo"] = source_chart["processo_id"].astype(str) + " | " + source_chart["source_file"].astype(str)
        st.altair_chart(
            _bradesco_bar_chart(
                source_chart,
                x="campos_extraidos:Q",
                y="rotulo:N",
                x_title="Campos extraídos",
                y_title="Processo | Arquivo",
                tooltip=["processo_id", "source_file", "campos_extraidos"],
                height=300,
            ),
            use_container_width=True,
        )

        st.markdown("### Auditoria detalhada")
        st.dataframe(audit_df, use_container_width=True)

        low_df = audit_df[audit_df["confidence"] < 0.80]
        if not low_df.empty:
            st.warning("Há campos com confiança baixa. Revise manualmente antes do cálculo.")
            st.dataframe(low_df, use_container_width=True)
    else:
        st.info("A extração ainda não possui auditoria por campo para os processos selecionados.")

    st.markdown("---")
    st.header("Auditoria do cálculo")
    st.caption(
        "Os gráficos abaixo são calculados a partir do payload atualmente salvo em sessão. "
        "Quando parcelas ou parâmetros são alterados e salvos, o cache visual é invalidado e o Dashboard passa a usar os novos valores."
    )

    max_auto_dashboard_processes = 50
    if len(processes_for_dashboard) > max_auto_dashboard_processes and not selected_processes:
        st.info(
            f"Há {len(processes_for_dashboard)} processos carregados. "
            "Para manter a aplicação fluida, selecione um ou mais processos no filtro antes de calcular os gráficos de valores."
        )
        return

    dashboard_calc: dict[str, tuple[pd.DataFrame, pd.DataFrame]] = {}
    for processo_id in processes_for_dashboard:
        payload = payload_by_process.get(processo_id)
        if payload is None and processo_id == current_process:
            payload = st.session_state.payload
        if payload is None:
            continue
        try:
            calculated = _calculate_payload_for_dashboard_cached(processo_id, _dashboard_payload_json(payload))
            if calculated is not None:
                dashboard_calc[processo_id] = calculated
        except Exception as exc:
            st.warning(f"Não foi possível calcular o processo {processo_id}: {exc}")

    if not dashboard_calc:
        st.info("Não há parcelas/parâmetros suficientes para gerar os gráficos de cálculo dos processos selecionados.")
        return

    comp_frames = [item[0] for pid, item in dashboard_calc.items() if pid in processes_for_dashboard]
    parcela_frames = [item[1] for pid, item in dashboard_calc.items() if pid in processes_for_dashboard]
    componentes = pd.concat(comp_frames, ignore_index=True) if comp_frames else pd.DataFrame()
    parcelas_calc = pd.concat(parcela_frames, ignore_index=True) if parcela_frames else pd.DataFrame()

    st.markdown("### Componentes do total")
    if not componentes.empty:
        st.altair_chart(
            _bradesco_bar_chart(
                componentes,
                x="valor:Q",
                y="rotulo:N",
                x_title="Valor calculado",
                y_title="Processo | Componente",
                tooltip=["processo_id", "campo", "valor"],
                height=320,
            ),
            use_container_width=True,
        )

    st.markdown("### Total por parcela")
    if not parcelas_calc.empty:
        st.altair_chart(
            _bradesco_line_chart(
                parcelas_calc,
                x="item:O",
                y="total_com_honorarios_e_art_523:Q",
                color="processo_id:N" if parcelas_calc["processo_id"].nunique() > 1 else None,
                x_title="Item da parcela",
                y_title="Total com honorários e art. 523",
                tooltip=["processo_id", "item", "total_com_honorarios_e_art_523"],
                height=320,
            ),
            use_container_width=True,
        )

    st.markdown("### Processos calculados")
    st.dataframe(componentes, use_container_width=True)


def render_batch_tab() -> None:
    """Renderiza fila de execução em lote para milhares de cálculos.

    Entrada:
        Nenhuma.

    Saída:
        ``None``. Permite criar fila, acompanhar status por processo,
        reprocessar erros e exportar o resultado consolidado.
    """
    st.header("Execução em lote")
    st.markdown(
        "Envie um JSON com uma lista de processos no formato "
        "`[{\"processo_id\": \"...\", \"parcelas\": [...], \"params\": {...}}]`. "
        "A aplicação cria uma fila com status por processo: pendente, processando, concluído ou erro."
    )

    uploaded = st.file_uploader("JSON de processos para lote", type=["json"], key="batch_json")
    use_template = st.checkbox("Usar lote mockado", value=uploaded is None)
    continue_on_error = st.checkbox("Continuar processamento mesmo com erro", value=True)

    if use_template and BATCH_TEMPLATE_PATH.exists():
        raw = BATCH_TEMPLATE_PATH.read_text(encoding="utf-8")
        st.download_button("Baixar template de lote", data=raw, file_name="lote_processos_mockado.json", mime="application/json")
    elif uploaded is not None:
        raw = uploaded.getvalue().decode("utf-8")
    else:
        raw = "[]"

    with st.expander("Prévia do JSON de lote"):
        st.code(raw[:8000], language="json")

    col_queue, col_run, col_retry = st.columns([1.0, 1.0, 1.0])
    with col_queue:
        if st.button("Criar fila", type="primary"):
            try:
                processos = json.loads(raw)
                if not isinstance(processos, list):
                    raise ValueError("O JSON deve ser uma lista de processos.")
                st.session_state.batch_queue = build_queue(processos)
                st.session_state.batch_result = queue_to_dataframe(st.session_state.batch_queue)
                st.success(f"Fila criada com {len(st.session_state.batch_queue)} processo(s).")
            except Exception as exc:
                st.error(f"Erro ao criar fila: {exc}")
    with col_run:
        if st.button("Executar fila"):
            queue = st.session_state.get("batch_queue", [])
            if not queue:
                st.warning("Crie a fila antes de executar.")
            else:
                progress = st.progress(0)
                # A fila é processada de forma síncrona para manter simplicidade no Streamlit.
                # O status por processo permite reprocessar somente erros em uma futura integração assíncrona.
                st.session_state.batch_result = run_queue(queue, continue_on_error=continue_on_error)
                progress.progress(100)
                get_process_repository().append_governance_log(governance_event("execucao_lote", details={"jobs": len(queue)}))
                st.success("Fila processada.")
    with col_retry:
        if st.button("Reprocessar somente erros"):
            queue = st.session_state.get("batch_queue", [])
            for job in queue:
                if getattr(job, "status", "") != "erro":
                    job.status = "concluido" if getattr(job, "status", "") == "concluido" else getattr(job, "status", "pendente")
            run_queue([job for job in queue if getattr(job, "status", "") == "erro"], continue_on_error=continue_on_error)
            st.session_state.batch_result = queue_to_dataframe(queue)
            st.success("Reprocessamento de erros concluído.")

    queue = st.session_state.get("batch_queue", [])
    if queue:
        st.markdown("### Status da fila")
        queue_df = queue_to_dataframe(queue)
        st.dataframe(queue_df, use_container_width=True, hide_index=True, height=360)
        st.download_button(
            "Baixar status da fila em CSV",
            data=queue_df.to_csv(index=False).encode("utf-8"),
            file_name="status_fila_calculos.csv",
            mime="text/csv",
        )

    if st.session_state.get("batch_result") is not None:
        st.markdown("### Último resultado de lote")
        st.dataframe(st.session_state.batch_result, use_container_width=True, hide_index=True)


def render_log_tab() -> None:
    """Mostra o log de alterações realizadas nos campos.

    Entrada:
        Nenhuma.

    Saída:
        ``None``. Renderiza tabela interativa com filtro por processo,
        rolagem e ordenação pelo cabeçalho das colunas.

    Observação de UX:
        A ordenação agora é feita diretamente no cabeçalho da tabela
        interativa do Streamlit. Clique no título da coluna, especialmente
        ``timestamp``, para alternar entre crescente e decrescente usando as
        setas nativas exibidas no cabeçalho.
    """
    st.header("Log de alterações")
    logs = st.session_state.get("change_log", [])
    if not logs:
        st.info("Nenhuma alteração registrada nesta sessão.")
        return

    df = pd.DataFrame(logs)
    if "processo_id" not in df.columns:
        df.insert(0, "processo_id", "")

    # Garante que processo_id seja a primeira coluna, conforme o cenário multi-processo.
    ordered_cols = ["processo_id"] + [col for col in df.columns if col != "processo_id"]
    df = df[ordered_cols].copy()

    # Ordenação padrão inicial: registros mais recentes primeiro.
    # Depois disso, a ordenação visual é feita pelo próprio cabeçalho da tabela
    # Streamlit, clicando nas setas das colunas.
    if "timestamp" in df.columns:
        df["_timestamp_sort"] = pd.to_datetime(df["timestamp"], errors="coerce")
        df = df.sort_values("_timestamp_sort", ascending=False, na_position="last").drop(columns=["_timestamp_sort"])

    processo_values = (
        df["processo_id"]
        .fillna("")
        .astype(str)
        .str.strip()
        .replace("", pd.NA)
        .dropna()
        .drop_duplicates()
        .sort_values()
        .tolist()
    )

    filter_col, info_col = st.columns([1.35, 2.6], gap="medium")
    with filter_col:
        selected_processo = st.selectbox(
            "Selecionar processo_id",
            ["Todos os processos"] + processo_values,
            index=0,
            key="log_processo_id_filter",
            help="Digite para localizar rapidamente um processo quando houver muitos IDs.",
        )

    if selected_processo != "Todos os processos":
        df = df[df["processo_id"].fillna("").astype(str) == selected_processo].copy()

    with info_col:
        st.caption(
            f"Exibindo {len(df)} registros. Clique nos cabeçalhos da tabela, como `timestamp`, "
            "para ordenar com as setas para cima e para baixo."
        )

    # Tabela principal: mostra cerca de 10 linhas, mantém rolagem vertical e
    # horizontal e permite ordenação nativa pelo cabeçalho das colunas.
    st.dataframe(
        df.fillna(""),
        use_container_width=True,
        hide_index=True,
        height=390,
        column_config={
            "processo_id": st.column_config.TextColumn("processo_id", width="medium"),
            "timestamp": st.column_config.TextColumn("timestamp", width="medium"),
            "origem": st.column_config.TextColumn("origem", width="medium"),
            "campo": st.column_config.TextColumn("campo", width="large"),
            "valor_anterior": st.column_config.TextColumn("valor_anterior", width="large"),
            "valor_novo": st.column_config.TextColumn("valor_novo", width="large"),
        },
    )

    st.download_button(
        "Baixar log filtrado em CSV",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name="log_alteracoes_campos_filtrado.csv",
        mime="text/csv",
    )



def render_workflow_diagram(current_status: str | None, *, documents_loaded: bool = True) -> None:
    """Renderiza um diagrama responsivo do ciclo de vida do processo.

    Entrada:
        ``current_status``: chave interna do workflow;
        ``documents_loaded``: indica se há PDFs associados ao processo.

    Saída:
        ``None``. Escreve um bloco HTML estilizado pelo CSS em
        ``streamlit_ui/styles.py``.

    UX:
        O diagrama mostra apenas quatro macroetapas claras:
        recebimento, extração, validação humana e cálculo. A exportação para
        Excel continua sendo registrada como metadado, mas não aparece no
        diagrama para não criar uma etapa visual redundante.
    """
    status = str(current_status or "pendente_revisao")

    stages = [
        ("documentos", "Recebimento dos documentos"),
        ("extracao", "Extração automática"),
        ("validacao", "Validação humana"),
        ("calculo", "Cálculo"),
    ]

    completed_stage_ids: set[str] = set()
    if documents_loaded or status not in {"aguardando_documentos"}:
        completed_stage_ids.add("documentos")
    if status in {"extraido_automaticamente", "pendente_revisao", "revisado", "calculado", "exportado"}:
        completed_stage_ids.add("extracao")
    if status in {"revisado", "calculado", "exportado"}:
        completed_stage_ids.add("validacao")
    if status in {"calculado", "exportado"}:
        completed_stage_ids.add("calculo")

    # Primeira etapa ainda não concluída = etapa atual. Se todas estiverem
    # concluídas, o cálculo permanece como etapa concluída.
    current_stage_id = next((stage_id for stage_id, _ in stages if stage_id not in completed_stage_ids), None)

    parts: list[str] = ['<div class="workflow-diagram" aria-label="Etapas do ciclo de vida do processo">']
    for index, (stage_id, label_raw) in enumerate(stages):
        if stage_id in completed_stage_ids:
            state_class = "completed"
            badge = "✓"
            state_label = "Concluída"
        elif stage_id == current_stage_id:
            state_class = "current"
            badge = str(index + 1)
            state_label = "Etapa atual"
        else:
            state_class = "pending"
            badge = str(index + 1)
            state_label = "Pendente"

        label = html.escape(label_raw)
        parts.append(
            f"""
            <div class="workflow-step workflow-step-{state_class}">
                <div class="workflow-step-circle">{badge}</div>
                <div class="workflow-step-text">
                    <div class="workflow-step-label">{label}</div>
                    <div class="workflow-step-state">{state_label}</div>
                </div>
            </div>
            """
        )
        if index < len(stages) - 1:
            next_stage_id = stages[index + 1][0]
            connector_class = "completed" if next_stage_id in completed_stage_ids else "pending"
            parts.append(f'<div class="workflow-connector workflow-connector-{connector_class}"></div>')

    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def render_validation_tab() -> None:
    """Mostra ciclo de vida, validações, divergências e versões do processo.

    Esta aba implementa a separação corporativa entre extração, revisão e
    cálculo. O motor em ``src`` não é chamado aqui; a aba apenas ajuda o usuário
    a decidir se o payload está pronto para cálculo.
    """
    st.header("Validação e divergências")
    processo_id = str(st.session_state.get("current_process_id", ""))
    payload = st.session_state.payload_by_process.get(processo_id, st.session_state.payload)
    repository = get_process_repository()
    current_status = str(payload.get("workflow_status") or "pendente_revisao")
    documents_loaded = bool(st.session_state.get("available_processes")) or bool(payload.get("document_roles"))

    render_workflow_diagram(current_status, documents_loaded=documents_loaded)

    st.markdown(f"**Processo:** {processo_id}")
    st.markdown(f"**Status atual:** {workflow_label(payload.get('workflow_status'))}")
    if payload.get("workflow_status_reason"):
        st.caption(str(payload.get("workflow_status_reason")))

    if current_status in {"calculado", "exportado"}:
        st.success("O cálculo foi concluído. Se parcelas ou parâmetros forem alterados, a validação humana deverá ser confirmada novamente antes de recalcular.")
    elif current_status in {"pendente_revisao", "extraido_automaticamente"}:
        st.info("Confira parcelas e parâmetros na aba **Cálculo e documentos**. O cálculo só será liberado após clicar em **Confirmar validação humana das informações**.")

    st.markdown("### Validações pré-cálculo")
    issues = validate_payload_for_calculation(payload)
    if issues:
        st.dataframe(pd.DataFrame([issue.to_dict() for issue in issues]), use_container_width=True, hide_index=True)
    else:
        st.success("Nenhum erro ou alerta encontrado nas validações pré-cálculo.")

    st.markdown("### Divergências entre documentos")
    conflicts = payload.get("document_conflicts") or []
    if conflicts:
        st.warning("Foram encontradas divergências que exigem revisão humana.")
        st.dataframe(pd.DataFrame(conflicts), use_container_width=True, hide_index=True)
    else:
        st.info("Nenhuma divergência documental registrada no payload atual.")

    st.markdown("### Versões salvas do processo")
    versions_df = repository.list_versions(processo_id)
    if versions_df.empty:
        st.info("Ainda não há versões salvas para este processo.")
    else:
        st.dataframe(versions_df.sort_values("created_at", ascending=False), use_container_width=True, hide_index=True, height=320)


def render_help_tab() -> None:
    """Mostra instruções resumidas de uso e configuração.

    Entrada:
        Nenhuma.

    Saída:
        ``None``. Escreve a documentação curta na tela.
    """
    st.header("Ajuda da aplicação")
    st.markdown(
        """
        **Fluxo recomendado**

        1. Envie PDFs de um ou mais processos no menu lateral. Use nomes com prefixo do processo, como `123_peticao.pdf` e `456_acordao.pdf`.
        2. Selecione o processo; a aplicação exibirá somente os documentos associados a ele.
        3. Escolha o PDF exibido no centro e quais arquivos entram na extração.
        4. A extração por OpenAI ocorre automaticamente quando `OPENAI_API_KEY` está configurada. Campos sem evidência ficam para revisão manual.
        5. Revise os campos na coluna direita e confira o Dashboard antes de calcular.

        **Configuração da OpenAI**

        ```bash
        export OPENAI_API_KEY="sua-chave"
        streamlit run app_streamlit.py
        ```

        Também é possível criar `.streamlit/secrets.toml` com:

        ```toml
        OPENAI_API_KEY = "sua-chave"
        ```

        **Otimização para escala**

        Para milhares de cálculos, use a aba **Execução em lote** com JSON de
        processos. A biblioteca evita recarregamentos desnecessários de dados e
        permite paralelismo configurável.
        """
    )


def main() -> None:
    """Ponto de entrada da aplicação Streamlit.

    Entrada:
        Nenhuma.

    Saída:
        ``None``. Configura a página, menu lateral e abas.
    """
    st.set_page_config(page_title="Calculadora judicial multi-documento", layout="wide", page_icon="⚖️")
    apply_brand_style()
    if not require_authentication():
        st.stop()
    init_state()
    if not st.session_state.get("governance_access_logged"):
        get_process_repository().append_governance_log(governance_event("acesso_aplicacao"))
        st.session_state.governance_access_logged = True
    _, _, viewer_document = render_sidebar_documents()

    tab_calc, tab_dashboard, tab_validation, tab_batch, tab_log, tab_help = st.tabs([
        "Cálculo e documentos",
        "Dashboard de auditoria",
        "Validação e divergências",
        "Execução em lote",
        "Log de alterações",
        "Ajuda",
    ])
    with tab_calc:
        render_calculation_tab(viewer_document)
    with tab_dashboard:
        render_dashboard_tab()
    with tab_validation:
        render_validation_tab()
    with tab_batch:
        render_batch_tab()
    with tab_log:
        render_log_tab()
    with tab_help:
        render_help_tab()


if __name__ == "__main__":
    main()

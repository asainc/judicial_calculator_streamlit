"""Segurança e governança leve para a aplicação Streamlit.

Este módulo implementa autenticação opcional por variáveis de ambiente e mantém
logs de acesso. Ele não deve armazenar chaves da OpenAI nem credenciais no código.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import datetime
from typing import Any

try:  # Streamlit pode não estar instalado no ambiente de testes unitários.
    import streamlit as st
except ModuleNotFoundError:  # pragma: no cover - fallback para testes sem Streamlit.
    class _DummyStreamlit:
        session_state = {}

        class sidebar:
            @staticmethod
            def markdown(*args, **kwargs):
                return None

            @staticmethod
            def form(*args, **kwargs):
                class _Form:
                    def __enter__(self):
                        return self
                    def __exit__(self, exc_type, exc, tb):
                        return False
                return _Form()

        @staticmethod
        def text_input(*args, **kwargs):
            return ""

        @staticmethod
        def form_submit_button(*args, **kwargs):
            return False

        @staticmethod
        def info(*args, **kwargs):
            return None

        @staticmethod
        def error(*args, **kwargs):
            return None

    st = _DummyStreamlit()


def _sha256(value: str) -> str:
    """Retorna hash SHA-256 hexadecimal de uma string."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def auth_enabled() -> bool:
    """Indica se a autenticação simples está habilitada."""
    return os.getenv("APP_AUTH_ENABLED", "0").strip().lower() in {"1", "true", "yes", "sim"}


def _load_users() -> dict[str, str]:
    """Carrega usuários em formato JSON de ``APP_USERS_JSON``.

    Formato esperado:
        {"usuario": "sha256_da_senha"}
    """
    raw = os.getenv("APP_USERS_JSON", "{}").strip() or "{}"
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return {str(k): str(v) for k, v in data.items()}


def current_user() -> str:
    """Retorna o usuário autenticado ou usuário local padrão."""
    return str(st.session_state.get("authenticated_user") or os.getenv("APP_USER", "desenvolvimento_local"))


def require_authentication() -> bool:
    """Exibe login quando habilitado e retorna se o usuário pode prosseguir.

    Em desenvolvimento, se ``APP_AUTH_ENABLED`` não estiver ativo, a aplicação
    entra como ``desenvolvimento_local`` para não quebrar o fluxo local.
    """
    if not auth_enabled():
        st.session_state.setdefault("authenticated_user", os.getenv("APP_USER", "desenvolvimento_local"))
        return True

    if st.session_state.get("authenticated_user"):
        return True

    st.sidebar.markdown("### Acesso")
    with st.sidebar.form("auth_form"):
        username = st.text_input("Usuário")
        password = st.text_input("Senha", type="password")
        submitted = st.form_submit_button("Entrar")
    if not submitted:
        st.info("Informe usuário e senha para acessar a aplicação.")
        return False

    users = _load_users()
    expected_hash = users.get(username)
    valid = expected_hash and hmac.compare_digest(_sha256(password), expected_hash)
    if not valid:
        st.error("Usuário ou senha inválidos.")
        return False
    st.session_state.authenticated_user = username
    return True


def governance_event(event_type: str, *, processo_id: str = "", details: dict[str, Any] | None = None) -> dict[str, Any]:
    """Cria evento de governança para logs de auditoria."""
    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "user": current_user(),
        "event_type": event_type,
        "processo_id": processo_id,
        "details": json.dumps(details or {}, ensure_ascii=False, default=str),
    }

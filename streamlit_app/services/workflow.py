"""Ciclo de vida do cálculo judicial na camada Streamlit.

Este módulo não altera o motor de cálculo. Ele organiza o estado do processo na
interface corporativa, separando as etapas:

1. extração documental;
2. revisão/validação humana;
3. cálculo e exportação.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


WORKFLOW_STATUS_LABELS = {
    "aguardando_documentos": "Aguardando documentos",
    "extraido_automaticamente": "Extraído automaticamente",
    "pendente_revisao": "Pendente de revisão",
    "revisado": "Revisado",
    "calculado": "Calculado",
    "exportado": "Exportado para Excel",
    "erro_extracao": "Erro na extração",
}

STATUS_ORDER = [
    "aguardando_documentos",
    "extraido_automaticamente",
    "pendente_revisao",
    "revisado",
    "calculado",
    "exportado",
]


@dataclass(frozen=True)
class ValidationIssue:
    """Alerta de validação pré-cálculo.

    Atributos:
        severity: ``erro`` impede o cálculo; ``alerta`` pede revisão;
        field_path: caminho lógico do campo no payload;
        message: explicação para o usuário;
        suggestion: ação recomendada.
    """

    severity: str
    field_path: str
    message: str
    suggestion: str

    def to_dict(self) -> dict[str, str]:
        """Retorna a issue em formato tabular para exibição no Streamlit."""
        return {
            "severidade": self.severity,
            "campo": self.field_path,
            "mensagem": self.message,
            "sugestao": self.suggestion,
        }


def workflow_label(status: str | None) -> str:
    """Converte o status interno para rótulo em português."""
    return WORKFLOW_STATUS_LABELS.get(str(status or "pendente_revisao"), str(status or "Pendente de revisão"))


def set_workflow_status(payload: dict[str, Any], status: str, *, reason: str | None = None) -> dict[str, Any]:
    """Atualiza o status do processo dentro do payload da camada Streamlit.

    Entrada:
        payload: dicionário do processo ativo;
        status: uma chave de ``WORKFLOW_STATUS_LABELS``;
        reason: observação opcional sobre a mudança.

    Saída:
        O próprio payload atualizado.
    """
    payload["workflow_status"] = status
    if reason:
        payload["workflow_status_reason"] = reason
    return payload


def validate_payload_for_calculation(payload: dict[str, Any]) -> list[ValidationIssue]:
    """Valida dados mínimos antes de enviar ao motor de cálculo.

    Entrada:
        payload com ``parcelas``, ``params`` e ``extraction_audit``.

    Saída:
        Lista de ``ValidationIssue``. Issues com ``severity='erro'`` devem
        bloquear o cálculo; ``alerta`` deve ser revisado pelo usuário.
    """
    issues: list[ValidationIssue] = []
    parcelas = payload.get("parcelas") or []
    params = payload.get("params") or {}

    if not parcelas:
        issues.append(
            ValidationIssue(
                "erro",
                "parcelas",
                "Não há parcelas salvas para cálculo.",
                "Inclua ou salve pelo menos uma parcela na aba Cálculo e documentos.",
            )
        )

    for idx, parcela in enumerate(parcelas):
        prefix = f"parcelas[{idx}]"
        if not str(parcela.get("data") or "").strip():
            issues.append(ValidationIssue("erro", f"{prefix}.data", "Parcela sem data.", "Preencha a data da parcela antes do cálculo."))
        if not str(parcela.get("valor_singelo") or "").strip():
            issues.append(ValidationIssue("erro", f"{prefix}.valor_singelo", "Parcela sem valor singelo.", "Preencha o valor singelo da parcela."))

    for field in ["mes_atualizacao", "ano_atualizacao", "indice"]:
        if not str(params.get(field) or "").strip():
            issues.append(ValidationIssue("erro", f"params.{field}", f"Parâmetro obrigatório ausente: {field}.", "Revise os parâmetros do cálculo."))

    if str(params.get("juros_moratorios_tipo") or "") not in {"", "sem_juros"}:
        if not str(params.get("juros_moratorios_taxa") or "").strip() and str(params.get("juros_moratorios_tipo")) in {"capitalizacao_simples", "capitalizacao_composta"}:
            issues.append(ValidationIssue("alerta", "params.juros_moratorios_taxa", "Juros moratórios selecionados sem taxa preenchida.", "Confirme se a taxa deve ficar vazia ou preencha o percentual."))

    audit = payload.get("extraction_audit") or []
    low_conf = []
    for row in audit:
        try:
            confidence = float(row.get("confidence") or 0)
        except (TypeError, ValueError):
            confidence = 0
        if confidence < 0.70:
            low_conf.append(str(row.get("field_path") or "campo_desconhecido"))
    if low_conf:
        issues.append(
            ValidationIssue(
                "alerta",
                "extraction_audit.confidence",
                f"Há {len(low_conf)} campo(s) com score de confiança abaixo de 70%.",
                "Revise o Dashboard de auditoria antes de calcular.",
            )
        )

    conflicts = payload.get("document_conflicts") or []
    if conflicts:
        issues.append(
            ValidationIssue(
                "alerta",
                "document_conflicts",
                f"Há {len(conflicts)} divergência(s) entre documentos.",
                "Abra a aba Validação e divergências e confirme o valor que prevalece.",
            )
        )
    return issues


def has_blocking_issues(issues: list[ValidationIssue]) -> bool:
    """Indica se existe erro bloqueante na lista de validações."""
    return any(issue.severity == "erro" for issue in issues)

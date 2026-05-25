"""Configurações da camada Streamlit.

Altere este arquivo quando quiser modificar opções exibidas nos formulários da
interface. Ele não altera o motor de cálculo; apenas controla como os campos são
apresentados na aplicação.
"""
from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESS_MOCK_ROOT = PROJECT_ROOT / "examples" / "processos_mockados"
BATCH_TEMPLATE_PATH = PROCESS_MOCK_ROOT / "lote_processos_mockado.json"
LOCAL_STATE_ROOT = PROJECT_ROOT / "data" / "processos"

MESES = [
    "Janeiro",
    "Fevereiro",
    "Março",
    "Abril",
    "Maio",
    "Junho",
    "Julho",
    "Agosto",
    "Setembro",
    "Outubro",
    "Novembro",
    "Dezembro",
]
PERIODICIDADES = ["mensal", "anual", "diaria"]
JUROS_LABELS = {
    # Para reativar opções antigas, remova o comentário e confirme que a chave
    # é aceita pelo serviço de juros em src/judicial_calc/interest.
    # "sem_juros": "Sem juros",
    # "taxa_legal": "Taxa legal genérica",
    # "taxa_legal_oficial": "Taxa Legal oficial",
    # "taxa_legal_14905": "Taxa Legal - Lei 14.905/2024",
    "juros_moratorios_stj1368_lei_14905": "Taxa Legal-art 406/Lei 14.905/24 + STJ Tema 1368 (SELIC - IPCA).",
    # "taxa_legal_diaria_selic_ipcae": "Taxa Legal/STJ 1368: Selic diária menos IPCA-E/IPCA-15",
    "taxa_legal_12_aa_6_aa": "Taxa Legal/art.406 CC: a partir de 30/08/24; antes 12% ou 6% a.a.",
    # "juros_moratorios_ctn_lei_14905": "CTN/Lei 14.905: 1% a.m. antes da Lei e Taxa Legal depois",
    # "stj1368_selic": "STJ 1368 - Selic",
    # "stj1368_selic_sem_deducao": "STJ 1368 - Selic sem dedução",
    # "ctn_lei_14905": "CTN/Lei 14.905 - compatibilidade",
    "capitalizacao_composta": "Capitalização composta",
    "capitalizacao_simples": "Capitalização simples",
}
TIPOS_JUROS = list(JUROS_LABELS)
ART_523_OPCOES = ["nao_aplicar", "aplicar_multa", "aplicar_multa_honorarios"]
HONORARIOS_TIPOS = ["percentual", "fixo"]

PARCELAS_EDITOR_COLUMNS = [
    "excluir",
    "item",
    "descricao",
    "data",
    "valor_singelo",
    "source_file",
    "source_page",
    "confidence",
]

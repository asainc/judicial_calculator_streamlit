"""Estilos visuais da aplicação Streamlit.

Este módulo isola toda a personalização visual da camada Streamlit.
Ele não importa nem altera o motor de cálculo em ``src/judicial_calc``.

Como alterar o visual:
    1. Comece pelos tokens em ``:root`` dentro de ``APP_CSS``.
    2. Cada token tem nome do elemento afetado, por exemplo:
       ``--sidebar-process-select-text-color`` altera somente o texto do
       selectbox ``Processo`` no menu esquerdo.
    3. Cada bloco CSS abaixo possui comentário indicando a aba, o elemento e
       quais propriedades de cor, fundo, borda, preenchimento, tamanho e fonte
       podem ser alteradas.

Observação sobre textos do uploader:
    O componente ``st.file_uploader`` possui textos padrão em inglês no
    Streamlit. A tradução para português do Brasil é feita visualmente via CSS,
    ocultando os textos nativos e substituindo por pseudoelementos.
"""
from __future__ import annotations

import streamlit as st

APP_CSS = """
<style>
:root {
    /* ==============================================================
       TOKENS GLOBAIS DA APLICAÇÃO
       --------------------------------------------------------------
       Altere estes valores para controlar a identidade visual geral.
       ============================================================== */
    --app-font-family: "Inter", "Segoe UI", Arial, sans-serif;
    --app-background-start-color: #FFFFFF;
    --app-background-end-color: #F7F7F7;
    --app-default-text-color: #5A626E;
    --app-muted-text-color: #7B828C;
    --app-border-color: #D8D8DC;
    --app-surface-color: #FFFFFF;
    --app-card-background-color: #EEEEEF;
    --app-card-soft-background-color: #E8E8E9;
    --app-grid-line-color: #C9C9CC;

    /* Vermelhos do projeto. */
    --brand-red-color: #D71945;
    --brand-red-dark-color: #A10D2F;

    /* Cinzas usados em botões, abas e textos. */
    --brand-gray-dark-color: #6F7074;
    --brand-gray-button-hover-color: #595A5E;
    --brand-gray-text-color: #5A626E;

    /* ==============================================================
       APP / BLOCO PRINCIPAL
       --------------------------------------------------------------
       Elemento: fundo geral da aplicação.
       ============================================================== */
    --app-background-gradient: linear-gradient(180deg, var(--app-background-start-color) 0%, var(--app-background-end-color) 100%);
    --app-block-padding-top: 2rem;
    --app-block-padding-bottom: 1.25rem;

    /* ==============================================================
       TÍTULOS DA ÁREA PRINCIPAL
       ============================================================== */
    --main-title-text-color: var(--brand-red-color);
    --main-title-font-size: 2.1rem;
    --main-title-font-weight: 800;
    --main-subtitle-text-color: var(--brand-gray-text-color);
    --document-view-caption-text-color: var(--brand-red-color);
    --right-section-title-text-color: #8A9099;

    /* ==============================================================
       MENU ESQUERDO / SIDEBAR
       ============================================================== */
    --sidebar-background-color: var(--brand-red-color);
    --sidebar-title-text-color: #FFFFFF;
    --sidebar-body-text-color: #FFFFFF;
    --sidebar-caption-text-color: rgba(255, 255, 255, 0.88);
    --sidebar-label-font-size: 0.95rem;
    --sidebar-label-font-weight: 700;

    /* MENU ESQUERDO / BOTÕES GERAIS */
    --sidebar-button-background-color: var(--brand-gray-dark-color);
    --sidebar-button-background-hover-color: var(--brand-gray-button-hover-color);
    --sidebar-button-text-color: #FFFFFF;
    --sidebar-button-border-color: transparent;
    --sidebar-button-border-radius: 8px;
    --sidebar-button-font-size: 0.95rem;
    --sidebar-button-font-weight: 700;
    --sidebar-button-padding-y: 0.50rem;
    --sidebar-button-padding-x: 0.75rem;

    /* MENU ESQUERDO / UPLOADER */
    --sidebar-uploader-background-color: rgba(255, 255, 255, 0.10);
    --sidebar-uploader-border-color: rgba(255, 255, 255, 0.55);
    --sidebar-uploader-border-style: dashed;
    --sidebar-uploader-border-radius: 10px;
    --sidebar-uploader-padding: 0.85rem;
    --sidebar-uploader-main-text-color: #FFFFFF;
    --sidebar-uploader-main-text-size: 0.98rem;
    --sidebar-uploader-main-text-weight: 700;
    --sidebar-uploader-help-text-color: #FFFFFF;
    --sidebar-uploader-help-text-size: 0.92rem;
    --sidebar-uploader-help-text-weight: 600;
    --sidebar-uploader-button-background-color: var(--brand-red-color);
    --sidebar-uploader-button-background-hover-color: var(--brand-red-dark-color);
    --sidebar-uploader-button-text-color: #FFFFFF;
    --sidebar-uploader-button-border-color: rgba(255, 255, 255, 0.65);
    --sidebar-uploader-button-border-radius: 8px;
    --sidebar-uploader-button-font-size: 0.95rem;
    --sidebar-uploader-button-font-weight: 800;

    /* MENU ESQUERDO / SELECTBOX: Processo */
    --sidebar-process-select-background-color: var(--app-card-soft-background-color);
    --sidebar-process-select-border-color: rgba(255, 255, 255, 0.72);
    --sidebar-process-select-border-radius: 10px;
    --sidebar-process-select-text-color: #5A626E;
    --sidebar-process-select-arrow-color: #5A626E;
    --sidebar-process-select-font-size: 0.95rem;
    --sidebar-process-select-font-weight: 600;

    /* MENU ESQUERDO / SELECTBOX: Arquivo exibido no centro */
    --sidebar-viewer-select-background-color: var(--app-card-soft-background-color);
    --sidebar-viewer-select-border-color: rgba(255, 255, 255, 0.72);
    --sidebar-viewer-select-border-radius: 10px;
    --sidebar-viewer-select-text-color: #5A626E;
    --sidebar-viewer-select-arrow-color: #5A626E;
    --sidebar-viewer-select-font-size: 0.95rem;
    --sidebar-viewer-select-font-weight: 600;

    /* MENU ESQUERDO / MULTISELECT: Arquivos usados na extração */
    --sidebar-extraction-multiselect-background-color: var(--app-card-soft-background-color);
    --sidebar-extraction-multiselect-border-color: rgba(255, 255, 255, 0.72);
    --sidebar-extraction-multiselect-border-radius: 10px;
    --sidebar-extraction-multiselect-placeholder-text-color: #5A626E;
    --sidebar-extraction-multiselect-arrow-color: #5A626E;
    --sidebar-extraction-chip-background-color: #FF4B4B;
    --sidebar-extraction-chip-text-color: #FFFFFF;
    --sidebar-extraction-chip-remove-icon-color: #5A626E;
    --sidebar-extraction-chip-border-radius: 7px;
    --sidebar-extraction-chip-font-size: 0.90rem;
    --sidebar-extraction-chip-font-weight: 700;

    /* MENU ESQUERDO / SELECTBOX: Documento para download */
    --sidebar-download-select-background-color: var(--app-card-soft-background-color);
    --sidebar-download-select-border-color: rgba(255, 255, 255, 0.72);
    --sidebar-download-select-border-radius: 10px;
    --sidebar-download-select-text-color: #5A626E;
    --sidebar-download-select-arrow-color: #5A626E;
    --sidebar-download-select-font-size: 0.95rem;
    --sidebar-download-select-font-weight: 600;

    /* MENU ESQUERDO / CHECKBOXES */
    --sidebar-checkbox-empty-background-color: var(--app-card-soft-background-color);
    --sidebar-checkbox-empty-border-color: var(--app-card-soft-background-color);
    --sidebar-checkbox-checked-background-color: var(--brand-red-color);
    --sidebar-checkbox-checked-border-color: var(--brand-red-color);
    --sidebar-checkbox-checkmark-color: #FFFFFF;

    /* ==============================================================
       CONTEÚDO PRINCIPAL / INPUTS E BOTÕES
       ============================================================== */
    --main-input-background-color: #FFFFFF;
    --main-input-border-color: var(--app-border-color);
    --main-input-border-radius: 10px;
    --main-input-text-color: var(--brand-gray-text-color);
    --main-input-placeholder-text-color: #9AA0A8;
    --main-input-font-size: 0.95rem;
    --main-input-font-weight: 500;
    --main-primary-button-background-color: var(--brand-red-color);
    --main-primary-button-background-hover-color: var(--brand-red-dark-color);
    --main-primary-button-text-color: #FFFFFF;
    --main-primary-button-border-radius: 10px;
    --main-primary-button-font-weight: 700;

    /* CONTEÚDO PRINCIPAL / TABS */
    --tabs-background-color: var(--brand-gray-dark-color);
    --tabs-active-background-color: var(--brand-red-color);
    --tabs-text-color: #FFFFFF;
    --tabs-border-radius: 8px;
    --tabs-font-size: 0.94rem;
    --tabs-font-weight: 700;

    /* DASHBOARD / CARDS, MÉTRICAS E GRÁFICOS */
    --dashboard-card-background-color: var(--app-card-background-color);
    --dashboard-card-border-color: var(--app-border-color);
    --dashboard-card-border-radius: 14px;
    --dashboard-metric-label-text-color: var(--brand-gray-text-color);
    --dashboard-metric-value-text-color: var(--brand-red-color);
    --dashboard-chart-background-color: var(--app-card-background-color);
    --dashboard-chart-axis-text-color: var(--brand-gray-dark-color);
    --dashboard-chart-grid-line-color: var(--app-grid-line-color);

    /* TABELAS / DATAFRAMES */
    --table-background-color: #FFFFFF;
    --table-border-color: var(--app-border-color);
    --table-border-radius: 12px;

    /* PDF / ABA CÁLCULO E DOCUMENTOS */
    --pdf-background-color: #FFFFFF;
    --pdf-border-color: var(--app-border-color);
    --pdf-border-radius: 12px;

    /* ==============================================================
       ABA VALIDAÇÃO E DIVERGÊNCIAS / DIAGRAMA DE WORKFLOW
       --------------------------------------------------------------
       Estes tokens controlam o diagrama logo abaixo do título
       "Validação e divergências". Altere aqui as cores, tamanhos,
       bordas, preenchimentos, fontes e conectores de cada etapa.
       ============================================================== */
    --workflow-diagram-background-color: var(--app-card-background-color);
    --workflow-diagram-border-color: var(--app-border-color);
    --workflow-diagram-border-radius: 16px;
    --workflow-diagram-padding: 1rem;
    --workflow-step-gap: 0.65rem;
    --workflow-step-min-width: 150px;
    --workflow-step-flex-basis: 180px;
    --workflow-step-background-color: #FFFFFF;
    --workflow-step-border-color: var(--app-border-color);
    --workflow-step-border-radius: 14px;
    --workflow-step-padding: 0.72rem 0.78rem;
    --workflow-step-label-font-size: 0.86rem;
    --workflow-step-label-font-weight: 800;
    --workflow-step-state-font-size: 0.74rem;
    --workflow-step-state-font-weight: 700;
    --workflow-step-description-font-size: 0.70rem;
    --workflow-step-description-font-weight: 500;
    --workflow-step-description-margin-top: 0.18rem;
    --workflow-step-pending-text-color: var(--brand-gray-text-color);
    --workflow-step-pending-state-text-color: var(--app-muted-text-color);
    --workflow-step-pending-circle-background-color: #DADADD;
    --workflow-step-pending-circle-text-color: var(--brand-gray-text-color);
    --workflow-step-pending-border-color: var(--app-border-color);
    --workflow-step-current-background-color: #FFFFFF;
    --workflow-step-current-text-color: var(--brand-red-dark-color);
    --workflow-step-current-state-text-color: var(--brand-red-color);
    --workflow-step-current-circle-background-color: var(--brand-red-color);
    --workflow-step-current-circle-text-color: #FFFFFF;
    --workflow-step-current-border-color: var(--brand-red-color);
    --workflow-step-completed-background-color: #FFFFFF;
    --workflow-step-completed-text-color: var(--brand-gray-text-color);
    --workflow-step-completed-state-text-color: var(--brand-gray-dark-color);
    --workflow-step-completed-circle-background-color: var(--brand-gray-dark-color);
    --workflow-step-completed-circle-text-color: #FFFFFF;
    --workflow-step-completed-border-color: var(--brand-gray-dark-color);
    --workflow-step-circle-size: 2.05rem;
    --workflow-step-circle-font-size: 0.90rem;
    --workflow-step-circle-font-weight: 900;
    --workflow-connector-height: 3px;
    --workflow-connector-min-width: 22px;
    --workflow-connector-flex-basis: 42px;
    --workflow-connector-completed-color: var(--brand-gray-dark-color);
    --workflow-connector-pending-color: #DADADD;

    /* LOG DE ALTERAÇÕES */
    --log-container-background-color: #FFFFFF;
    --log-container-border-color: var(--app-border-color);
    --log-container-border-radius: 12px;
    --log-container-max-height: 520px;
    --log-table-font-size: 0.86rem;
    --log-table-header-background-color: var(--app-card-background-color);
    --log-table-header-text-color: var(--brand-gray-text-color);
    --log-table-cell-text-color: var(--brand-gray-text-color);
    --log-table-cell-max-width: 620px;
    --log-table-row-min-height: 42px;
}

/* ================================================================
   APP / FUNDO GERAL
   ---------------------------------------------------------------
   Altere: --app-background-gradient, --app-default-text-color.
   ================================================================ */
.stApp {
    background: var(--app-background-gradient) !important;
    color: var(--app-default-text-color) !important;
    font-family: var(--app-font-family) !important;
}

/* APP / ESPAÇAMENTO DO CONTEÚDO PRINCIPAL
   Altere: --app-block-padding-top e --app-block-padding-bottom. */
.block-container {
    padding-top: var(--app-block-padding-top) !important;
    padding-bottom: var(--app-block-padding-bottom) !important;
}

/* APP / TÍTULO PRINCIPAL H1 */
h1 {
    color: var(--main-title-text-color) !important;
    font-size: var(--main-title-font-size) !important;
    font-weight: var(--main-title-font-weight) !important;
}

/* APP / TÍTULOS SECUNDÁRIOS */
h2, h3, h4, h5, h6 {
    color: var(--main-subtitle-text-color) !important;
    font-weight: 700 !important;
}

/* APP / TEXTO PADRÃO */
p, li, label, span, div, .stMarkdown, .stCaption {
    color: var(--app-default-text-color);
}

/* ================================================================
   ABA CÁLCULO E DOCUMENTOS / TEXTO "DOCUMENTO EM VISUALIZAÇÃO"
   Altere: --document-view-caption-text-color.
   ================================================================ */
.app-view-caption {
    color: var(--document-view-caption-text-color) !important;
    font-weight: 700 !important;
    margin-top: -0.35rem !important;
    margin-bottom: 0.75rem !important;
}

/* ABA CÁLCULO E DOCUMENTOS / TÍTULO "PARCELAS EXTRAÍDAS" */
.right-section-title {
    color: var(--right-section-title-text-color) !important;
    font-weight: 700 !important;
    margin-bottom: 0.5rem !important;
}

/* ================================================================
   MENU ESQUERDO / FUNDO DA SIDEBAR
   Altere: --sidebar-background-color.
   ================================================================ */
[data-testid="stSidebar"] {
    background: var(--sidebar-background-color) !important;
    border-right: 0 !important;
}

/* MENU ESQUERDO / TÍTULOS DA SIDEBAR */
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 {
    color: var(--sidebar-title-text-color) !important;
}

/* MENU ESQUERDO / TEXTOS, LABELS E MARKDOWN */
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] .stMarkdown {
    color: var(--sidebar-body-text-color) !important;
    font-size: var(--sidebar-label-font-size) !important;
    font-weight: var(--sidebar-label-font-weight) !important;
}

/* MENU ESQUERDO / CAPTIONS E TEXTOS AUXILIARES */
[data-testid="stSidebar"] .stCaption,
[data-testid="stSidebar"] small,
[data-testid="stSidebar"] .small-note {
    color: var(--sidebar-caption-text-color) !important;
}

/* ================================================================
   MENU ESQUERDO / BOTÕES GERAIS
   Afeta: botões como "Baixar documento".
   Altere tokens --sidebar-button-*.
   ================================================================ */
[data-testid="stSidebar"] .stButton > button {
    background: var(--sidebar-button-background-color) !important;
    color: var(--sidebar-button-text-color) !important;
    border: 1px solid var(--sidebar-button-border-color) !important;
    border-radius: var(--sidebar-button-border-radius) !important;
    font-size: var(--sidebar-button-font-size) !important;
    font-weight: var(--sidebar-button-font-weight) !important;
    padding: var(--sidebar-button-padding-y) var(--sidebar-button-padding-x) !important;
    box-shadow: none !important;
}
[data-testid="stSidebar"] .stDownloadButton > button {
    background: var(--sidebar-button-background-color) !important;
    color: var(--sidebar-button-text-color) !important;
    border: 1px solid var(--sidebar-button-border-color) !important;
    border-radius: var(--sidebar-button-border-radius) !important;
    font-size: var(--sidebar-button-font-size) !important;
    font-weight: var(--sidebar-button-font-weight) !important;
    padding: var(--sidebar-button-padding-y) var(--sidebar-button-padding-x) !important;
    box-shadow: none !important;
}
[data-testid="stSidebar"] .stButton > button:hover {
    background: var(--sidebar-button-background-hover-color) !important;
    color: var(--sidebar-button-text-color) !important;
}
[data-testid="stSidebar"] .stDownloadButton > button:hover {
    background: var(--sidebar-button-background-hover-color) !important;
    color: var(--sidebar-button-text-color) !important;
}
[data-testid="stSidebar"] .stButton > button * {
    color: var(--sidebar-button-text-color) !important;
}
[data-testid="stSidebar"] .stDownloadButton > button * {
    color: var(--sidebar-button-text-color) !important;
}

/* ================================================================
   MENU ESQUERDO / UPLOADER - CAIXA
   Afeta: "Arquivos do processo judicial".
   Altere tokens --sidebar-uploader-*.
   ================================================================ */
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {
    background: var(--sidebar-uploader-background-color) !important;
    border-color: var(--sidebar-uploader-border-color) !important;
    border-style: var(--sidebar-uploader-border-style) !important;
    border-width: 1px !important;
    border-radius: var(--sidebar-uploader-border-radius) !important;
    padding: var(--sidebar-uploader-padding) !important;
}

/* MENU ESQUERDO / UPLOADER - TEXTO PRINCIPAL EM PORTUGUÊS
   Texto original ocultado: "Drag and drop files here".
   Novo texto: "Arraste e solte os arquivos aqui". */
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"] {
    display: flex !important;
    flex-direction: column !important;
    gap: 0.18rem !important;
}
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"] * {
    display: none !important;
}
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"]::before {
    content: "Arraste e solte os arquivos aqui" !important;
    color: var(--sidebar-uploader-main-text-color) !important;
    font-size: var(--sidebar-uploader-main-text-size) !important;
    font-weight: var(--sidebar-uploader-main-text-weight) !important;
    line-height: 1.25rem !important;
}

/* MENU ESQUERDO / UPLOADER - TEXTO DE LIMITE EM PORTUGUÊS
   Texto original ocultado: "Limit 200MB per file • PDF".
   Novo texto: "Limite de 200 MB por arquivo • PDF". */
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"]::after {
    content: "Limite de 200 MB por arquivo • PDF" !important;
    color: var(--sidebar-uploader-help-text-color) !important;
    font-size: var(--sidebar-uploader-help-text-size) !important;
    font-weight: var(--sidebar-uploader-help-text-weight) !important;
    line-height: 1.25rem !important;
}

/* MENU ESQUERDO / UPLOADER - BOTÃO EM PORTUGUÊS
   Texto original ocultado: "Browse files".
   Novo texto: "Selecionar arquivos". */
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button {
    background: var(--sidebar-uploader-button-background-color) !important;
    color: transparent !important;
    border: 1px solid var(--sidebar-uploader-button-border-color) !important;
    border-radius: var(--sidebar-uploader-button-border-radius) !important;
    font-size: 0 !important;
    font-weight: var(--sidebar-uploader-button-font-weight) !important;
    position: relative !important;
}
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button:hover {
    background: var(--sidebar-uploader-button-background-hover-color) !important;
}
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button * {
    color: transparent !important;
    font-size: 0 !important;
}
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button::after {
    content: "Selecionar arquivos" !important;
    color: var(--sidebar-uploader-button-text-color) !important;
    font-size: var(--sidebar-uploader-button-font-size) !important;
    font-weight: var(--sidebar-uploader-button-font-weight) !important;
}

/* ================================================================
   MENU ESQUERDO / SELECTBOX "PROCESSO"
   Altere somente este elemento pelos tokens --sidebar-process-select-*.
   ================================================================ */
[data-testid="stSidebar"] div[data-testid="stSelectbox"]:has(input[aria-label="Processo"]) div[data-baseweb="select"] > div {
    background: var(--sidebar-process-select-background-color) !important;
    border: 1px solid var(--sidebar-process-select-border-color) !important;
    border-radius: var(--sidebar-process-select-border-radius) !important;
    box-shadow: none !important;
}
[data-testid="stSidebar"] div[data-testid="stSelectbox"]:has(input[aria-label="Processo"]) div[data-baseweb="select"] span,
[data-testid="stSidebar"] div[data-testid="stSelectbox"]:has(input[aria-label="Processo"]) div[data-baseweb="select"] input,
[data-testid="stSidebar"] div[data-testid="stSelectbox"]:has(input[aria-label="Processo"]) div[data-baseweb="select"] div {
    color: var(--sidebar-process-select-text-color) !important;
    -webkit-text-fill-color: var(--sidebar-process-select-text-color) !important;
    font-size: var(--sidebar-process-select-font-size) !important;
    font-weight: var(--sidebar-process-select-font-weight) !important;
}
[data-testid="stSidebar"] div[data-testid="stSelectbox"]:has(input[aria-label="Processo"]) div[data-baseweb="select"] svg {
    fill: var(--sidebar-process-select-arrow-color) !important;
    color: var(--sidebar-process-select-arrow-color) !important;
}

/* ================================================================
   MENU ESQUERDO / SELECTBOX "ARQUIVO EXIBIDO NO CENTRO"
   Altere somente este elemento pelos tokens --sidebar-viewer-select-*.
   ================================================================ */
[data-testid="stSidebar"] div[data-testid="stSelectbox"]:has(input[aria-label="Arquivo exibido no centro"]) div[data-baseweb="select"] > div {
    background: var(--sidebar-viewer-select-background-color) !important;
    border: 1px solid var(--sidebar-viewer-select-border-color) !important;
    border-radius: var(--sidebar-viewer-select-border-radius) !important;
    box-shadow: none !important;
}
[data-testid="stSidebar"] div[data-testid="stSelectbox"]:has(input[aria-label="Arquivo exibido no centro"]) div[data-baseweb="select"] span,
[data-testid="stSidebar"] div[data-testid="stSelectbox"]:has(input[aria-label="Arquivo exibido no centro"]) div[data-baseweb="select"] input,
[data-testid="stSidebar"] div[data-testid="stSelectbox"]:has(input[aria-label="Arquivo exibido no centro"]) div[data-baseweb="select"] div {
    color: var(--sidebar-viewer-select-text-color) !important;
    -webkit-text-fill-color: var(--sidebar-viewer-select-text-color) !important;
    font-size: var(--sidebar-viewer-select-font-size) !important;
    font-weight: var(--sidebar-viewer-select-font-weight) !important;
}
[data-testid="stSidebar"] div[data-testid="stSelectbox"]:has(input[aria-label="Arquivo exibido no centro"]) div[data-baseweb="select"] svg {
    fill: var(--sidebar-viewer-select-arrow-color) !important;
    color: var(--sidebar-viewer-select-arrow-color) !important;
}

/* ================================================================
   MENU ESQUERDO / MULTISELECT "ARQUIVOS USADOS NA EXTRAÇÃO" - CAIXA
   Altere somente este elemento pelos tokens --sidebar-extraction-multiselect-*.
   ================================================================ */
[data-testid="stSidebar"] div[data-testid="stMultiSelect"]:has(input[aria-label="Arquivos usados na extração"]) div[data-baseweb="select"] > div {
    background: var(--sidebar-extraction-multiselect-background-color) !important;
    border: 1px solid var(--sidebar-extraction-multiselect-border-color) !important;
    border-radius: var(--sidebar-extraction-multiselect-border-radius) !important;
    box-shadow: none !important;
}
[data-testid="stSidebar"] div[data-testid="stMultiSelect"]:has(input[aria-label="Arquivos usados na extração"]) div[data-baseweb="select"] > div > div {
    flex-wrap: wrap !important;
    row-gap: 0.25rem !important;
}
[data-testid="stSidebar"] div[data-testid="stMultiSelect"]:has(input[aria-label="Arquivos usados na extração"]) input {
    color: var(--sidebar-extraction-multiselect-placeholder-text-color) !important;
    -webkit-text-fill-color: var(--sidebar-extraction-multiselect-placeholder-text-color) !important;
}
[data-testid="stSidebar"] div[data-testid="stMultiSelect"]:has(input[aria-label="Arquivos usados na extração"]) svg {
    fill: var(--sidebar-extraction-multiselect-arrow-color) !important;
    color: var(--sidebar-extraction-multiselect-arrow-color) !important;
}

/* MENU ESQUERDO / MULTISELECT "ARQUIVOS USADOS NA EXTRAÇÃO" - CHIPS
   Altere: fundo, texto, tamanho, quebra de linha e raio das seleções. */
[data-testid="stSidebar"] div[data-testid="stMultiSelect"]:has(input[aria-label="Arquivos usados na extração"]) [data-baseweb="tag"] {
    background: var(--sidebar-extraction-chip-background-color) !important;
    border-radius: var(--sidebar-extraction-chip-border-radius) !important;
    max-width: 100% !important;
    height: auto !important;
    white-space: normal !important;
    align-items: flex-start !important;
}
[data-testid="stSidebar"] div[data-testid="stMultiSelect"]:has(input[aria-label="Arquivos usados na extração"]) [data-baseweb="tag"] span,
[data-testid="stSidebar"] div[data-testid="stMultiSelect"]:has(input[aria-label="Arquivos usados na extração"]) [data-baseweb="tag"] p,
[data-testid="stSidebar"] div[data-testid="stMultiSelect"]:has(input[aria-label="Arquivos usados na extração"]) [data-baseweb="tag"] div:not([role="button"]) {
    color: var(--sidebar-extraction-chip-text-color) !important;
    -webkit-text-fill-color: var(--sidebar-extraction-chip-text-color) !important;
    font-size: var(--sidebar-extraction-chip-font-size) !important;
    font-weight: var(--sidebar-extraction-chip-font-weight) !important;
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: clip !important;
    overflow-wrap: anywhere !important;
    word-break: break-word !important;
    line-height: 1.25rem !important;
    max-width: 100% !important;
}
[data-testid="stSidebar"] div[data-testid="stMultiSelect"]:has(input[aria-label="Arquivos usados na extração"]) [data-baseweb="tag"] button,
[data-testid="stSidebar"] div[data-testid="stMultiSelect"]:has(input[aria-label="Arquivos usados na extração"]) [data-baseweb="tag"] button *,
[data-testid="stSidebar"] div[data-testid="stMultiSelect"]:has(input[aria-label="Arquivos usados na extração"]) [data-baseweb="tag"] svg {
    color: var(--sidebar-extraction-chip-remove-icon-color) !important;
    fill: var(--sidebar-extraction-chip-remove-icon-color) !important;
    stroke: var(--sidebar-extraction-chip-remove-icon-color) !important;
    -webkit-text-fill-color: var(--sidebar-extraction-chip-remove-icon-color) !important;
}



/* ----------------------------------------------------------------
   MENU ESQUERDO / MULTISELECT "ARQUIVOS USADOS NA EXTRAÇÃO"
   OVERRIDE DE COMPATIBILIDADE STREAMLIT/BASEWEB
   ----------------------------------------------------------------
   Motivo:
   Algumas versões do Streamlit/BaseWeb renderizam o texto dos chips em
   elementos internos diferentes. Por isso, além do seletor específico por
   aria-label acima, este bloco mira TODOS os chips de multiselect dentro da
   sidebar. Na aplicação atual, o único multiselect da sidebar é
   "Arquivos usados na extração".

   Para alterar SOMENTE a cor do texto dos arquivos selecionados:
       --sidebar-extraction-chip-text-color

   Para alterar SOMENTE o fundo dos chips:
       --sidebar-extraction-chip-background-color

   Para alterar SOMENTE o ícone "x" de remoção:
       --sidebar-extraction-chip-remove-icon-color
   ---------------------------------------------------------------- */
[data-testid="stSidebar"] div[data-testid="stMultiSelect"] [data-baseweb="tag"] {
    background: var(--sidebar-extraction-chip-background-color) !important;
    border-radius: var(--sidebar-extraction-chip-border-radius) !important;
    color: var(--sidebar-extraction-chip-text-color) !important;
    max-width: 100% !important;
    height: auto !important;
    white-space: normal !important;
}
[data-testid="stSidebar"] div[data-testid="stMultiSelect"] [data-baseweb="tag"] *,
[data-testid="stSidebar"] div[data-testid="stMultiSelect"] [data-baseweb="tag"] span,
[data-testid="stSidebar"] div[data-testid="stMultiSelect"] [data-baseweb="tag"] p,
[data-testid="stSidebar"] div[data-testid="stMultiSelect"] [data-baseweb="tag"] div {
    color: var(--sidebar-extraction-chip-text-color) !important;
    -webkit-text-fill-color: var(--sidebar-extraction-chip-text-color) !important;
    font-size: var(--sidebar-extraction-chip-font-size) !important;
    font-weight: var(--sidebar-extraction-chip-font-weight) !important;
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: clip !important;
    overflow-wrap: anywhere !important;
    word-break: break-word !important;
    line-height: 1.25rem !important;
}
[data-testid="stSidebar"] div[data-testid="stMultiSelect"] [data-baseweb="tag"] button,
[data-testid="stSidebar"] div[data-testid="stMultiSelect"] [data-baseweb="tag"] button *,
[data-testid="stSidebar"] div[data-testid="stMultiSelect"] [data-baseweb="tag"] svg,
[data-testid="stSidebar"] div[data-testid="stMultiSelect"] [data-baseweb="tag"] svg * {
    color: var(--sidebar-extraction-chip-remove-icon-color) !important;
    fill: var(--sidebar-extraction-chip-remove-icon-color) !important;
    stroke: var(--sidebar-extraction-chip-remove-icon-color) !important;
    -webkit-text-fill-color: var(--sidebar-extraction-chip-remove-icon-color) !important;
}



/* ================================================================
   MENU ESQUERDO / MULTISELECT "ARQUIVOS USADOS NA EXTRAÇÃO"
   FIX DEFINITIVO - TEXTO DOS CHIPS DO MULTISELECT
   ---------------------------------------------------------------
   Por que este bloco existe?
   O Streamlit usa BaseWeb internamente, e o elemento raiz dos chips pode ser
   <span data-baseweb="tag"> em algumas versões e <div data-baseweb="tag">
   em outras. Por isso, aqui NÃO usamos "div[data-baseweb=tag]"; usamos
   apenas "[data-baseweb=tag]", que cobre as duas formas.

   Para alterar cada parte desse componente específico, edite SOMENTE:
       --sidebar-extraction-multiselect-background-color  -> fundo da caixa
       --sidebar-extraction-multiselect-border-color      -> contorno da caixa
       --sidebar-extraction-multiselect-border-radius     -> raio da caixa
       --sidebar-extraction-chip-background-color         -> fundo dos chips
       --sidebar-extraction-chip-text-color               -> texto dos chips
       --sidebar-extraction-chip-remove-icon-color        -> ícone X dos chips
       --sidebar-extraction-chip-font-size                -> tamanho do texto
       --sidebar-extraction-chip-font-weight              -> peso da fonte
   ================================================================ */
html body [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] {
    background: var(--sidebar-extraction-chip-background-color) !important;
    border-color: var(--sidebar-extraction-chip-background-color) !important;
    border-radius: var(--sidebar-extraction-chip-border-radius) !important;
    max-width: 100% !important;
    height: auto !important;
    min-height: 2rem !important;
    white-space: normal !important;
}
html body [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] span:not([role="button"]),
html body [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] div:not([role="button"]),
html body [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] p,
html body [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] [title] {
    color: var(--sidebar-extraction-chip-text-color) !important;
    -webkit-text-fill-color: var(--sidebar-extraction-chip-text-color) !important;
    font-size: var(--sidebar-extraction-chip-font-size) !important;
    font-weight: var(--sidebar-extraction-chip-font-weight) !important;
    line-height: 1.25rem !important;
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: clip !important;
    overflow-wrap: anywhere !important;
    word-break: break-word !important;
}
html body [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] [role="button"],
html body [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] [role="button"] *,
html body [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] button,
html body [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] button *,
html body [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] svg,
html body [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="tag"] svg * {
    color: var(--sidebar-extraction-chip-remove-icon-color) !important;
    fill: var(--sidebar-extraction-chip-remove-icon-color) !important;
    stroke: var(--sidebar-extraction-chip-remove-icon-color) !important;
    -webkit-text-fill-color: var(--sidebar-extraction-chip-remove-icon-color) !important;
}

/* ================================================================
   MENU ESQUERDO / SELECTBOX "DOCUMENTO PARA DOWNLOAD"
   Altere somente este elemento pelos tokens --sidebar-download-select-*.
   ================================================================ */
[data-testid="stSidebar"] div[data-testid="stSelectbox"]:has(input[aria-label="Documento para download"]) div[data-baseweb="select"] > div {
    background: var(--sidebar-download-select-background-color) !important;
    border: 1px solid var(--sidebar-download-select-border-color) !important;
    border-radius: var(--sidebar-download-select-border-radius) !important;
    box-shadow: none !important;
}
[data-testid="stSidebar"] div[data-testid="stSelectbox"]:has(input[aria-label="Documento para download"]) div[data-baseweb="select"] span,
[data-testid="stSidebar"] div[data-testid="stSelectbox"]:has(input[aria-label="Documento para download"]) div[data-baseweb="select"] input,
[data-testid="stSidebar"] div[data-testid="stSelectbox"]:has(input[aria-label="Documento para download"]) div[data-baseweb="select"] div {
    color: var(--sidebar-download-select-text-color) !important;
    -webkit-text-fill-color: var(--sidebar-download-select-text-color) !important;
    font-size: var(--sidebar-download-select-font-size) !important;
    font-weight: var(--sidebar-download-select-font-weight) !important;
}
[data-testid="stSidebar"] div[data-testid="stSelectbox"]:has(input[aria-label="Documento para download"]) div[data-baseweb="select"] svg {
    fill: var(--sidebar-download-select-arrow-color) !important;
    color: var(--sidebar-download-select-arrow-color) !important;
}

/* ================================================================
   MENU ESQUERDO E CONTEÚDO / CHECKBOXES
   Altere tokens --sidebar-checkbox-*.
   ================================================================ */
input[type="checkbox"] {
    accent-color: var(--sidebar-checkbox-checked-background-color) !important;
}
[data-testid="stCheckbox"] div[role="checkbox"] {
    background: var(--sidebar-checkbox-empty-background-color) !important;
    border-color: var(--sidebar-checkbox-empty-border-color) !important;
}
[data-testid="stCheckbox"] div[role="checkbox"][aria-checked="true"] {
    background: var(--sidebar-checkbox-checked-background-color) !important;
    border-color: var(--sidebar-checkbox-checked-border-color) !important;
}
[data-testid="stCheckbox"] div[role="checkbox"][aria-checked="true"] svg {
    color: var(--sidebar-checkbox-checkmark-color) !important;
    fill: var(--sidebar-checkbox-checkmark-color) !important;
}

/* ================================================================
   CONTEÚDO PRINCIPAL / SELECTBOXES
   Afeta: Índice de correção, Mês, tipos de juros etc.
   Altere tokens --main-input-*.
   ================================================================ */
[data-testid="stAppViewContainer"] div[data-baseweb="select"] > div {
    background: var(--main-input-background-color) !important;
    color: var(--main-input-text-color) !important;
    border: 1px solid var(--main-input-border-color) !important;
    border-radius: var(--main-input-border-radius) !important;
    box-shadow: none !important;
}

/* CONTEÚDO PRINCIPAL / INPUTS DE TEXTO */
[data-testid="stAppViewContainer"] div[data-baseweb="input"] > div,
[data-testid="stAppViewContainer"] .stTextInput input,
[data-testid="stAppViewContainer"] .stNumberInput input {
    background: var(--main-input-background-color) !important;
    color: var(--main-input-text-color) !important;
    border: 1px solid var(--main-input-border-color) !important;
    border-radius: var(--main-input-border-radius) !important;
    font-size: var(--main-input-font-size) !important;
    font-weight: var(--main-input-font-weight) !important;
    box-shadow: none !important;
}

/* CONTEÚDO PRINCIPAL / TEXTAREAS */
[data-testid="stAppViewContainer"] textarea,
[data-testid="stAppViewContainer"] .stTextArea textarea {
    background: var(--main-input-background-color) !important;
    color: var(--main-input-text-color) !important;
    border: 1px solid var(--main-input-border-color) !important;
    border-radius: var(--main-input-border-radius) !important;
    font-size: var(--main-input-font-size) !important;
    font-weight: var(--main-input-font-weight) !important;
    box-shadow: none !important;
}

/* CONTEÚDO PRINCIPAL / PLACEHOLDER */
input::placeholder, textarea::placeholder {
    color: var(--main-input-placeholder-text-color) !important;
}

/* ================================================================
   CONTEÚDO PRINCIPAL / BOTÕES PRIMÁRIOS
   Afeta: Calcular débito, Salvar alterações, Excluir selecionadas etc.
   Altere tokens --main-primary-button-*.
   ================================================================ */
.stButton > button,
[data-testid="stButton"] button,
.stDownloadButton > button,
[data-testid="stDownloadButton"] button,
div[data-testid="stFormSubmitButton"] button {
    background: var(--main-primary-button-background-color) !important;
    color: var(--main-primary-button-text-color) !important;
    border: 0 !important;
    border-radius: var(--main-primary-button-border-radius) !important;
    font-weight: var(--main-primary-button-font-weight) !important;
    box-shadow: none !important;
}
.stButton > button:hover,
[data-testid="stButton"] button:hover,
.stDownloadButton > button:hover,
[data-testid="stDownloadButton"] button:hover,
div[data-testid="stFormSubmitButton"] button:hover {
    background: var(--main-primary-button-background-hover-color) !important;
    color: var(--main-primary-button-text-color) !important;
}
.stButton > button *,
[data-testid="stButton"] button *,
.stDownloadButton > button *,
[data-testid="stDownloadButton"] button *,
div[data-testid="stFormSubmitButton"] button * {
    color: var(--main-primary-button-text-color) !important;
}

/* ================================================================
   CONTEÚDO PRINCIPAL / ABAS SUPERIORES
   Altere tokens --tabs-*.
   ================================================================ */
.stTabs [data-baseweb="tab-list"] {
    gap: 0.55rem !important;
    padding-bottom: 0.6rem !important;
}
.stTabs [data-baseweb="tab"] {
    background: var(--tabs-background-color) !important;
    border-radius: var(--tabs-border-radius) !important;
    min-height: 2.35rem !important;
    padding: 0 0.95rem !important;
    border: none !important;
}
.stTabs [data-baseweb="tab"] p,
.stTabs [data-baseweb="tab"] span,
.stTabs [data-baseweb="tab"] div {
    color: var(--tabs-text-color) !important;
    font-size: var(--tabs-font-size) !important;
    font-weight: var(--tabs-font-weight) !important;
}
.stTabs [aria-selected="true"] {
    background: var(--tabs-active-background-color) !important;
}
.stTabs [data-baseweb="tab-highlight"] {
    background: transparent !important;
}

/* ================================================================
   DASHBOARD / CARDS E MÉTRICAS
   Altere tokens --dashboard-*.
   ================================================================ */
[data-testid="stMetric"] {
    background: var(--dashboard-card-background-color) !important;
    border: 1px solid var(--dashboard-card-border-color) !important;
    border-radius: var(--dashboard-card-border-radius) !important;
    padding: 0.85rem 1rem !important;
    box-shadow: none !important;
}
div[data-testid="stExpander"] {
    background: var(--dashboard-card-background-color) !important;
    border: 1px solid var(--dashboard-card-border-color) !important;
    border-radius: var(--dashboard-card-border-radius) !important;
    box-shadow: none !important;
}
.surface-card, .metric-card, .chart-card {
    background: var(--dashboard-card-background-color) !important;
    border: 1px solid var(--dashboard-card-border-color) !important;
    border-radius: var(--dashboard-card-border-radius) !important;
    box-shadow: none !important;
}
[data-testid="stMetricLabel"] div,
[data-testid="stMetricLabel"] p {
    color: var(--dashboard-metric-label-text-color) !important;
}
[data-testid="stMetricValue"] div,
[data-testid="stMetricValue"] {
    color: var(--dashboard-metric-value-text-color) !important;
    font-weight: 800 !important;
}

/* ================================================================
   TABELAS E DATAFRAMES
   Altere tokens --table-*.
   ================================================================ */
[data-testid="stDataFrame"] {
    border: 1px solid var(--table-border-color) !important;
    border-radius: var(--table-border-radius) !important;
    overflow: hidden !important;
    background: var(--table-background-color) !important;
}
div[data-testid="stTable"] {
    border: 1px solid var(--table-border-color) !important;
    border-radius: var(--table-border-radius) !important;
    overflow: hidden !important;
    background: var(--table-background-color) !important;
}

/* ================================================================
   PDF / ABA CÁLCULO E DOCUMENTOS
   Altere tokens --pdf-*.
   ================================================================ */
iframe {
    background: var(--pdf-background-color) !important;
    border: 1px solid var(--pdf-border-color) !important;
    border-radius: var(--pdf-border-radius) !important;
}

/* DASHBOARD / ALERTA DE BAIXA ACURÁCIA */
.audit-low {
    color: var(--brand-red-color) !important;
    font-weight: 700 !important;
}

/* ================================================================
   ABA VALIDAÇÃO E DIVERGÊNCIAS / DIAGRAMA DO CICLO DE VIDA
   ---------------------------------------------------------------
   Elemento: diagrama abaixo do título "Validação e divergências".
   Altere os tokens --workflow-* em :root para controlar:
   fundo, borda, raio, espaçamento, tamanho dos cards, círculos,
   conectores, cores de etapa atual, concluída e pendente.
   ================================================================ */
.workflow-diagram {
    display: flex !important;
    align-items: center !important;
    justify-content: space-between !important;
    gap: var(--workflow-step-gap) !important;
    width: 100% !important;
    overflow-x: auto !important;
    padding: var(--workflow-diagram-padding) !important;
    margin: 0.25rem 0 1.15rem 0 !important;
    background: var(--workflow-diagram-background-color) !important;
    border: 1px solid var(--workflow-diagram-border-color) !important;
    border-radius: var(--workflow-diagram-border-radius) !important;
}
.workflow-step {
    display: flex !important;
    align-items: center !important;
    gap: 0.55rem !important;
    min-width: var(--workflow-step-min-width) !important;
    padding: var(--workflow-step-padding) !important;
    background: var(--workflow-step-background-color) !important;
    border: 1px solid var(--workflow-step-border-color) !important;
    border-radius: var(--workflow-step-border-radius) !important;
    flex: 1 1 var(--workflow-step-flex-basis) !important;
}
.workflow-step-circle {
    width: var(--workflow-step-circle-size) !important;
    height: var(--workflow-step-circle-size) !important;
    min-width: var(--workflow-step-circle-size) !important;
    border-radius: 999px !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    font-size: var(--workflow-step-circle-font-size) !important;
    font-weight: var(--workflow-step-circle-font-weight) !important;
}
.workflow-step-text {
    display: flex !important;
    flex-direction: column !important;
    gap: 0.08rem !important;
    line-height: 1.15 !important;
}
.workflow-step-label {
    font-size: var(--workflow-step-label-font-size) !important;
    font-weight: var(--workflow-step-label-font-weight) !important;
    white-space: nowrap !important;
}
.workflow-step-state {
    font-size: var(--workflow-step-state-font-size) !important;
    font-weight: var(--workflow-step-state-font-weight) !important;
    white-space: nowrap !important;
}
.workflow-step-description {
    margin-top: var(--workflow-step-description-margin-top) !important;
    font-size: var(--workflow-step-description-font-size) !important;
    font-weight: var(--workflow-step-description-font-weight) !important;
    line-height: 1.15 !important;
    white-space: normal !important;
}
.workflow-step-completed {
    background: var(--workflow-step-completed-background-color) !important;
    border-color: var(--workflow-step-completed-border-color) !important;
}
.workflow-step-completed .workflow-step-circle {
    background: var(--workflow-step-completed-circle-background-color) !important;
    color: var(--workflow-step-completed-circle-text-color) !important;
}
.workflow-step-completed .workflow-step-label {
    color: var(--workflow-step-completed-text-color) !important;
}
.workflow-step-completed .workflow-step-state {
    color: var(--workflow-step-completed-state-text-color) !important;
}
.workflow-step-completed .workflow-step-description {
    color: var(--workflow-step-completed-state-text-color) !important;
}
.workflow-step-current {
    background: var(--workflow-step-current-background-color) !important;
    border-color: var(--workflow-step-current-border-color) !important;
    box-shadow: 0 0 0 2px rgba(215, 25, 69, 0.10) !important;
}
.workflow-step-current .workflow-step-circle {
    background: var(--workflow-step-current-circle-background-color) !important;
    color: var(--workflow-step-current-circle-text-color) !important;
}
.workflow-step-current .workflow-step-label {
    color: var(--workflow-step-current-text-color) !important;
}
.workflow-step-current .workflow-step-state {
    color: var(--workflow-step-current-state-text-color) !important;
}
.workflow-step-current .workflow-step-description {
    color: var(--workflow-step-current-state-text-color) !important;
}
.workflow-step-pending {
    background: var(--workflow-step-background-color) !important;
    border-color: var(--workflow-step-pending-border-color) !important;
}
.workflow-step-pending .workflow-step-circle {
    background: var(--workflow-step-pending-circle-background-color) !important;
    color: var(--workflow-step-pending-circle-text-color) !important;
}
.workflow-step-pending .workflow-step-label {
    color: var(--workflow-step-pending-text-color) !important;
}
.workflow-step-pending .workflow-step-state {
    color: var(--workflow-step-pending-state-text-color) !important;
}
.workflow-step-pending .workflow-step-description {
    color: var(--workflow-step-pending-state-text-color) !important;
}
.workflow-connector {
    height: var(--workflow-connector-height) !important;
    min-width: var(--workflow-connector-min-width) !important;
    border-radius: 999px !important;
    flex: 1 1 var(--workflow-connector-flex-basis) !important;
}
.workflow-connector-completed {
    background: var(--workflow-connector-completed-color) !important;
}
.workflow-connector-pending {
    background: var(--workflow-connector-pending-color) !important;
}


@media (max-width: 900px) {
    .workflow-diagram {
        align-items: stretch !important;
    }
    .workflow-step {
        min-width: 170px !important;
        flex: 1 0 170px !important;
    }
    .workflow-connector {
        flex: 0 0 24px !important;
    }
}

/* ================================================================
   ABA LOG DE ALTERAÇÕES / CONTAINER COM ROLAGEM
   Altere tokens --log-container-*.
   ================================================================ */
.log-scroll-container {
    width: 100% !important;
    max-height: var(--log-container-max-height) !important;
    overflow: auto !important;
    background: var(--log-container-background-color) !important;
    border: 1px solid var(--log-container-border-color) !important;
    border-radius: var(--log-container-border-radius) !important;
    padding: 0.35rem !important;
}

/* ABA LOG DE ALTERAÇÕES / TABELA */
.log-scroll-table {
    border-collapse: collapse !important;
    width: max-content !important;
    min-width: 100% !important;
    table-layout: auto !important;
    font-size: var(--log-table-font-size) !important;
}

/* ABA LOG DE ALTERAÇÕES / CABEÇALHO DA TABELA */
.log-scroll-table th {
    position: sticky !important;
    top: 0 !important;
    z-index: 2 !important;
    background: var(--log-table-header-background-color) !important;
    color: var(--log-table-header-text-color) !important;
    border-bottom: 1px solid var(--log-container-border-color) !important;
    padding: 0.6rem 0.75rem !important;
    text-align: left !important;
    white-space: nowrap !important;
}

/* ABA LOG DE ALTERAÇÕES / LINHAS DA TABELA
   Mostra aproximadamente 10 linhas no container antes da rolagem.
   Ajuste --log-container-max-height e --log-table-row-min-height para controlar
   quantas linhas ficam visíveis na aba Log de alterações. */
.log-scroll-table tr {
    min-height: var(--log-table-row-min-height) !important;
}

/* ABA LOG DE ALTERAÇÕES / CÉLULAS DA TABELA */
.log-scroll-table td {
    color: var(--log-table-cell-text-color) !important;
    border-bottom: 1px solid var(--log-container-border-color) !important;
    padding: 0.55rem 0.75rem !important;
    vertical-align: top !important;
    white-space: pre-wrap !important;
    overflow-wrap: anywhere !important;
    min-width: 140px !important;
    max-width: var(--log-table-cell-max-width) !important;
}

/* ABA LOG DE ALTERAÇÕES / PRIMEIRAS COLUNAS FIXAS EM UMA LINHA */
.log-scroll-table td:nth-child(1),
.log-scroll-table td:nth-child(2),
.log-scroll-table td:nth-child(3),
.log-scroll-table td:nth-child(4) {
    white-space: nowrap !important;
    max-width: 260px !important;
}
</style>
"""


def apply_brand_style() -> None:
    """Aplica o CSS global da interface Streamlit.

    Entrada:
        Nenhuma.

    Saída:
        ``None``. Injeta os estilos declarados em ``APP_CSS``.

    Onde alterar estilos:
        Edite os tokens em ``:root`` e os blocos comentados dentro de
        ``APP_CSS``. Cada bloco indica exatamente qual aba ou elemento visual é
        afetado, como sidebar, uploader, selectboxes, multiselect, botões,
        Dashboard, PDF, tabelas e Log.
    """
    st.markdown(APP_CSS, unsafe_allow_html=True)

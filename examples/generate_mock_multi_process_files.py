"""Gera processos mockados com documentos separados por processo.

Execute na raiz do projeto com:
    python examples/generate_mock_multi_process_files.py
"""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
OUT_ROOT = ROOT / "examples" / "processos_mockados"
OUT_ROOT.mkdir(parents=True, exist_ok=True)

BRADESCO_RED = colors.HexColor("#D71945")
BRADESCO_DARK = colors.HexColor("#A10D2F")
GRAY = colors.HexColor("#5A626E")


def _styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="DocTitle", parent=styles["Title"], textColor=BRADESCO_DARK, fontSize=16, leading=20))
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], textColor=BRADESCO_RED, fontSize=12, leading=15))
    styles.add(ParagraphStyle(name="BodySmall", parent=styles["BodyText"], textColor=GRAY, fontSize=9.5, leading=13))
    return styles


def _build_pdf(processo_id: str, filename: str, story: list) -> None:
    out_dir = OUT_ROOT / processo_id
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / filename
    doc = SimpleDocTemplate(str(path), pagesize=A4, rightMargin=1.5 * cm, leftMargin=1.5 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
    doc.build(story)


def _header(title: str, processo_id: str) -> list:
    styles = _styles()
    return [
        Paragraph(title, styles["DocTitle"]),
        Paragraph(f"Processo ID {processo_id} | Documento fictício para teste de extração multi-processo", styles["BodySmall"]),
        Spacer(1, 0.35 * cm),
    ]


def _table(data: list[list[str]], widths: list[float]) -> Table:
    table = Table(data, colWidths=widths)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BRADESCO_RED),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#BBBBBB")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return table


def generate_process_123() -> dict:
    processo_id = "123"
    styles = _styles()
    # Petição inicial
    story = _header("Petição Inicial - Processo 123", processo_id)
    story += [
        Paragraph("Partes e pedido", styles["Section"]),
        Paragraph("Autor: João Exemplo. Réu: Instituição Financeira Exemplo S.A. O autor pede atualização de parcelas contratuais pagas indevidamente.", styles["BodySmall"]),
        Spacer(1, 0.2 * cm),
        Paragraph("Observação de extração", styles["Section"]),
        Paragraph("A petição traz o contexto do pedido; os valores finais das parcelas devem ser extraídos do arquivo de extratos.", styles["BodySmall"]),
    ]
    _build_pdf(processo_id, "123_01_peticao_inicial_mockada.pdf", story)

    # Extratos
    story = _header("Extratos de Pagamento - Processo 123", processo_id)
    data = [
        ["Item", "Descrição", "Vencimento", "Valor singelo"],
        ["1", "Parcela contratual vencida em janeiro de 2011", "01/01/2011", "R$ 740,00"],
        ["2", "Parcela contratual vencida em fevereiro de 2011", "01/02/2011", "R$ 740,00"],
    ]
    story += [Paragraph("Parcelas identificadas", styles["Section"]), _table(data, [1.2 * cm, 9.2 * cm, 3 * cm, 3 * cm])]
    _build_pdf(processo_id, "123_02_extratos_pagamento_mockado.pdf", story)

    # Sentença
    story = _header("Sentença - Processo 123", processo_id)
    story += [
        Paragraph("Critérios de cálculo", styles["Section"]),
        Paragraph("Determino correção pelo índice tjsp_inpc_ipca15_lei_14905. Não incidem juros compensatórios. Juros moratórios simples de 1% ao mês a partir do vencimento de cada parcela. Não há multa contratual e não aplicar art. 523 neste demonstrativo.", styles["BodySmall"]),
    ]
    _build_pdf(processo_id, "123_03_sentenca_mockada.pdf", story)

    payload = {
        "processo_id": processo_id,
        "parcelas": [
            {"item": 1, "descricao": "Parcela contratual vencida em janeiro de 2011", "data": "2011-01-01", "valor_singelo": "740.00", "source_file": "123_02_extratos_pagamento_mockado.pdf", "source_page": 1, "confidence": 0.98},
            {"item": 2, "descricao": "Parcela contratual vencida em fevereiro de 2011", "data": "2011-02-01", "valor_singelo": "740.00", "source_file": "123_02_extratos_pagamento_mockado.pdf", "source_page": 1, "confidence": 0.98},
        ],
        "params": {
            "mes_atualizacao": "Agosto", "ano_atualizacao": 2024, "indice": "tjsp_inpc_ipca15_lei_14905",
            "juros_compensatorios_taxa": "0", "juros_compensatorios_periodicidade": "mensal", "juros_compensatorios_pro_rata": False, "juros_compensatorios_tipo": "capitalizacao_simples", "juros_compensatorios_data_inicio": None,
            "juros_moratorios_taxa": "1", "juros_moratorios_periodicidade": "mensal", "juros_moratorios_pro_rata": False, "juros_moratorios_tipo": "capitalizacao_simples", "juros_moratorios_data_inicio": None, "juros_moratorios_sobre_compensatorios": False,
            "incidir_multa_sobre_juros_compensatorios": False, "incidir_multa_sobre_juros_moratorios": False, "incidir_multa_sobre_parcelas_a_vencer": False, "incidir_honorarios_sobre_multa": False,
            "multa_percentual": "0", "honorarios": "0", "honorarios_tipo": "percentual", "art_523": "nao_aplicar",
        },
        "document_roles": [
            {"filename": "123_01_peticao_inicial_mockada.pdf", "document_type": "peticao_inicial", "summary": "Contexto e pedido inicial.", "confidence": 0.98},
            {"filename": "123_02_extratos_pagamento_mockado.pdf", "document_type": "extratos_pagamento", "summary": "Fonte das parcelas, datas e valores.", "confidence": 0.99},
            {"filename": "123_03_sentenca_mockada.pdf", "document_type": "sentenca", "summary": "Critérios de correção, juros e art. 523.", "confidence": 0.96},
        ],
        "extraction_audit": [
            {"processo_id": processo_id, "field_path": "parcelas", "extracted_value": "2 parcelas de R$ 740,00", "source_file": "123_02_extratos_pagamento_mockado.pdf", "source_page": 1, "confidence": 0.98, "evidence": "Tabela de extratos com vencimentos e valores.", "status": "extraido"},
            {"processo_id": processo_id, "field_path": "params.indice", "extracted_value": "tjsp_inpc_ipca15_lei_14905", "source_file": "123_03_sentenca_mockada.pdf", "source_page": 1, "confidence": 0.95, "evidence": "Sentença define o índice de correção.", "status": "extraido"},
            {"processo_id": processo_id, "field_path": "params.juros_moratorios_taxa", "extracted_value": "1", "source_file": "123_03_sentenca_mockada.pdf", "source_page": 1, "confidence": 0.92, "evidence": "Sentença fixa juros simples de 1% ao mês.", "status": "extraido"},
        ],
    }
    (OUT_ROOT / processo_id / "processo_payload_esperado.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def generate_process_456() -> dict:
    processo_id = "456"
    styles = _styles()
    # Petição
    story = _header("Petição Inicial - Processo 456", processo_id)
    story += [
        Paragraph("Pedido", styles["Section"]),
        Paragraph("A parte autora pede atualização de uma condenação principal de R$ 1.250,00, vencida em 15/03/2019, conforme valor reconhecido posteriormente em sentença.", styles["BodySmall"]),
    ]
    _build_pdf(processo_id, "456_01_peticao_inicial_mockada.pdf", story)

    # Sentença
    story = _header("Sentença - Processo 456", processo_id)
    story += [
        Paragraph("Dispositivo", styles["Section"]),
        Paragraph("Condeno a ré ao pagamento de R$ 1.250,00, com vencimento-base em 15/03/2019. A correção monetária observará tjsp_inpc_ipca15_lei_14905. Fixo honorários em 10%. Multa contratual não incide.", styles["BodySmall"]),
    ]
    _build_pdf(processo_id, "456_02_sentenca_mockada.pdf", story)

    # Acórdão
    story = _header("Acórdão - Processo 456", processo_id)
    story += [
        Paragraph("Critérios recursais", styles["Section"]),
        Paragraph("O acórdão mantém a condenação e determina juros moratórios pela Taxa Legal/art. 406 do Código Civil: a partir de 30/08/2024; antes 12% ou 6% a.a., conforme regra selecionada no sistema. Art. 523 do CPC não aplicado neste demonstrativo.", styles["BodySmall"]),
    ]
    _build_pdf(processo_id, "456_03_acordao_mockado.pdf", story)

    payload = {
        "processo_id": processo_id,
        "parcelas": [
            {"item": 1, "descricao": "Condenação principal reconhecida em sentença", "data": "2019-03-15", "valor_singelo": "1250.00", "source_file": "456_02_sentenca_mockada.pdf", "source_page": 1, "confidence": 0.91},
        ],
        "params": {
            "mes_atualizacao": "Agosto", "ano_atualizacao": 2024, "indice": "tjsp_inpc_ipca15_lei_14905",
            "juros_compensatorios_taxa": "0", "juros_compensatorios_periodicidade": "mensal", "juros_compensatorios_pro_rata": False, "juros_compensatorios_tipo": "capitalizacao_simples", "juros_compensatorios_data_inicio": None,
            "juros_moratorios_taxa": "0", "juros_moratorios_periodicidade": "diaria", "juros_moratorios_pro_rata": True, "juros_moratorios_tipo": "taxa_legal_12_aa_6_aa", "juros_moratorios_data_inicio": "2019-03-15", "juros_moratorios_sobre_compensatorios": False,
            "incidir_multa_sobre_juros_compensatorios": False, "incidir_multa_sobre_juros_moratorios": False, "incidir_multa_sobre_parcelas_a_vencer": False, "incidir_honorarios_sobre_multa": False,
            "multa_percentual": "0", "honorarios": "10", "honorarios_tipo": "percentual", "art_523": "nao_aplicar",
        },
        "document_roles": [
            {"filename": "456_01_peticao_inicial_mockada.pdf", "document_type": "peticao_inicial", "summary": "Contexto do pedido e valor alegado.", "confidence": 0.95},
            {"filename": "456_02_sentenca_mockada.pdf", "document_type": "sentenca", "summary": "Fonte do valor principal, vencimento e honorários.", "confidence": 0.94},
            {"filename": "456_03_acordao_mockado.pdf", "document_type": "acordao", "summary": "Fonte final dos juros moratórios pela Taxa Legal/art. 406 CC.", "confidence": 0.96},
        ],
        "extraction_audit": [
            {"processo_id": processo_id, "field_path": "parcelas[0].valor_singelo", "extracted_value": "1250.00", "source_file": "456_02_sentenca_mockada.pdf", "source_page": 1, "confidence": 0.91, "evidence": "Sentença reconhece condenação principal de R$ 1.250,00.", "status": "extraido"},
            {"processo_id": processo_id, "field_path": "params.honorarios", "extracted_value": "10", "source_file": "456_02_sentenca_mockada.pdf", "source_page": 1, "confidence": 0.90, "evidence": "Sentença fixa honorários em 10%.", "status": "extraido"},
            {"processo_id": processo_id, "field_path": "params.juros_moratorios_tipo", "extracted_value": "taxa_legal_12_aa_6_aa", "source_file": "456_03_acordao_mockado.pdf", "source_page": 1, "confidence": 0.96, "evidence": "Acórdão determina Taxa Legal/art.406 CC a partir de 30/08/2024.", "status": "extraido"},
        ],
    }
    (OUT_ROOT / processo_id / "processo_payload_esperado.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def main() -> None:
    payloads = [generate_process_123(), generate_process_456()]
    lote = [{"processo_id": p["processo_id"], "parcelas": deepcopy(p["parcelas"]), "params": deepcopy(p["params"])} for p in payloads]
    (OUT_ROOT / "lote_processos_mockado.json").write_text(json.dumps(lote, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Processos mockados gerados em: {OUT_ROOT}")


if __name__ == "__main__":
    main()

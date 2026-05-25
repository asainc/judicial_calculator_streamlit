from streamlit_app.services.extraction_pipeline import classify_document, classify_documents, detect_simple_conflicts


def test_classify_known_document_names():
    assert classify_document("123_01_peticao_inicial_mockada.pdf")["document_type"] == "peticao_inicial"
    assert classify_document("123_02_extratos_pagamento_mockado.pdf")["document_type"] == "extratos_pagamento"
    assert classify_document("456_03_acordao_mockado.pdf")["document_type"] == "acordao"


def test_detect_simple_conflicts_marks_conflict():
    payload = {
        "extraction_audit": [
            {"field_path": "params.indice", "extracted_value": "A", "source_file": "sentenca.pdf"},
            {"field_path": "params.indice", "extracted_value": "B", "source_file": "acordao.pdf"},
        ]
    }
    conflicts = detect_simple_conflicts(payload)
    assert len(conflicts) == 1
    assert payload["extraction_audit"][1]["status"] == "conflito_resolvido"

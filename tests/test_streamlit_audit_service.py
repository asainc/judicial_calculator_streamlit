from streamlit_app.services.audit_service import compute_confidence_score, sync_manual_audit_rows, build_audit_dataframe


def test_manual_revisions_reduce_confidence_score():
    payload = {
        "processo_id": "123",
        "extraction_audit": [
            {
                "field_path": "params.indice",
                "extracted_value": "indice_antigo",
                "source_file": "sentenca.pdf",
                "source_page": 1,
                "confidence": 0.95,
                "evidence": "trecho do documento",
                "status": "extraido",
                "document_type": "sentenca",
            }
        ],
    }
    sync_manual_audit_rows(payload, [{"campo": "params.indice", "valor_anterior": "a", "valor_novo": "b"}], timestamp="2026-01-01T00:00:00")
    first = payload["extraction_audit"][0]["confidence"]
    sync_manual_audit_rows(payload, [{"campo": "params.indice", "valor_anterior": "b", "valor_novo": "c"}], timestamp="2026-01-01T00:01:00")
    second = payload["extraction_audit"][0]["confidence"]
    assert second < first
    assert payload["extraction_audit"][0]["manual_revision_count"] == 2


def test_audit_dataframe_has_score_columns():
    payload = {
        "processo_id": "456",
        "extraction_audit": [
            {"field_path": "parcelas", "source_file": "extrato.pdf", "source_page": 1, "confidence": 0.9, "evidence": "tabela", "status": "extraido"}
        ],
    }
    df = build_audit_dataframe(payload)
    assert "score_confianca_%" in df.columns
    assert df.loc[0, "processo_id"] == "456"


def test_audit_score_handles_nan_optional_fields():
    import pandas as pd

    row = {
        "field_path": "params.indice",
        "confidence": 0.9,
        "original_confidence": pd.NA,
        "manual_revision_count": float("nan"),
        "conflict_count": float("nan"),
        "evidence": float("nan"),
        "document_type": pd.NA,
    }
    score, reasons = compute_confidence_score(row)
    assert isinstance(score, float)
    assert 0.0 <= score <= 1.0
    assert "sem evidência textual" in reasons


def test_build_audit_dataframe_handles_nan_revision_count():
    import pandas as pd

    payload = {
        "processo_id": "789",
        "extraction_audit": [
            {
                "processo_id": "789",
                "field_path": "params.indice",
                "source_file": "sentenca.pdf",
                "source_page": 1,
                "confidence": 0.9,
                "original_confidence": pd.NA,
                "manual_revision_count": float("nan"),
                "conflict_count": float("nan"),
                "evidence": "trecho",
                "status": "extraido",
                "document_type": "sentenca",
            }
        ],
    }
    df = build_audit_dataframe(payload)
    assert len(df) == 1
    assert df.loc[0, "score_confianca_%"] >= 0

from streamlit_app.services.workflow import has_blocking_issues, set_workflow_status, validate_payload_for_calculation, workflow_label
from streamlit_app.services.batch_queue import build_queue, queue_to_dataframe
from streamlit_app.services.security import governance_event


def test_workflow_validation_blocks_empty_payload():
    payload = {"processo_id": "T1", "parcelas": [], "params": {}}
    issues = validate_payload_for_calculation(payload)
    assert has_blocking_issues(issues)
    assert workflow_label("pendente_revisao") == "Pendente de revisão"


def test_workflow_status_updates_payload():
    payload = {"processo_id": "T1"}
    set_workflow_status(payload, "revisado", reason="teste")
    assert payload["workflow_status"] == "revisado"
    assert payload["workflow_status_reason"] == "teste"


def test_batch_queue_builds_jobs():
    queue = build_queue([{"processo_id": "123", "parcelas": [], "params": {}}])
    assert queue[0].processo_id == "123"
    assert queue_to_dataframe(queue).iloc[0]["status"] == "pendente"


def test_governance_event_shape():
    event = governance_event("teste", processo_id="123", details={"x": 1})
    assert event["event_type"] == "teste"
    assert event["processo_id"] == "123"
    assert "timestamp" in event


def test_export_status_label_is_explicit():
    assert workflow_label("exportado") == "Exportado para Excel"


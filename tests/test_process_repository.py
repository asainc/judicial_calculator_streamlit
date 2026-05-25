import pandas as pd

from streamlit_app.repositories.process_repository import ProcessRepository


def test_repository_saves_payload_and_log(tmp_path):
    repo = ProcessRepository(tmp_path)
    payload = {"processo_id": "123", "parcelas": [], "params": {"indice": "x"}}
    repo.save_payload("123", payload)
    assert repo.load_payload("123")["params"]["indice"] == "x"
    repo.append_log("123", [{"processo_id": "123", "campo": "params.indice", "valor_anterior": "a", "valor_novo": "b"}])
    log = repo.read_log("123")
    assert len(log) == 1
    assert log.loc[0, "campo"] == "params.indice"
    paths = repo.save_calculation_summary("123", pd.DataFrame([{"campo": "total", "valor": 1}]), pd.DataFrame([{"item": 1}]))
    assert paths["resumo"].exists()
    assert paths["memoria"].exists()

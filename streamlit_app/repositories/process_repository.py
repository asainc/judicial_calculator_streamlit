"""Persistência local de processos para a aplicação Streamlit.

A persistência é propositalmente simples e baseada em arquivos JSON/CSV para
facilitar auditoria durante prototipação corporativa. Em produção, este módulo
pode ser substituído por PostgreSQL, Delta Lake ou armazenamento em nuvem sem
alterar o motor de cálculo.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
import uuid
from pathlib import Path
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class ProcessRepository:
    """Repositório de arquivos por processo.

    Entrada:
        ``root``: diretório base de persistência. Cada processo é salvo em
        ``root/<processo_id>/``.

    Saída:
        Instância com métodos de leitura/gravação de payload, logs e resultados.
    """

    root: Path

    def process_dir(self, processo_id: str) -> Path:
        """Retorna o diretório de persistência de um processo.

        Entrada:
            ``processo_id`` como string.

        Saída:
            ``Path`` do diretório. O diretório é criado quando necessário.
        """
        path = self.root / str(processo_id)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def payload_path(self, processo_id: str) -> Path:
        """Retorna o caminho do payload revisado do processo."""
        return self.process_dir(processo_id) / "payload_revisado.json"

    def save_payload(self, processo_id: str, payload: dict[str, Any]) -> Path:
        """Salva o payload revisado do processo.

        Entrada:
            ``processo_id``: ID do processo;
            ``payload``: dicionário com parcelas, parâmetros e auditoria.

        Saída:
            ``Path`` do arquivo salvo.
        """
        path = self.payload_path(processo_id)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        return path

    def load_payload(self, processo_id: str) -> dict[str, Any] | None:
        """Carrega o payload revisado salvo, quando existir.

        Entrada:
            ``processo_id``: ID do processo.

        Saída:
            ``dict`` com o payload, ou ``None`` se ainda não houver revisão salva.
        """
        path = self.payload_path(processo_id)
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def append_log(self, processo_id: str, rows: list[dict[str, Any]]) -> Path | None:
        """Acrescenta linhas ao log CSV de alterações.

        Entrada:
            ``processo_id``: ID do processo;
            ``rows``: lista de alterações com campo, valor anterior e valor novo.

        Saída:
            ``Path`` do CSV atualizado, ou ``None`` se não houver linhas.
        """
        if not rows:
            return None
        path = self.process_dir(processo_id) / "log_alteracoes.csv"
        df = pd.DataFrame(rows)
        if path.exists():
            previous = pd.read_csv(path, dtype=str).fillna("")
            df = pd.concat([previous, df.astype(str)], ignore_index=True)
        df.to_csv(path, index=False, encoding="utf-8")
        return path

    def read_log(self, processo_id: str) -> pd.DataFrame:
        """Lê o log de alterações de um processo.

        Entrada:
            ``processo_id``: ID do processo.

        Saída:
            ``DataFrame``; vazio quando não houver log salvo.
        """
        path = self.process_dir(processo_id) / "log_alteracoes.csv"
        if not path.exists():
            return pd.DataFrame()
        return pd.read_csv(path, dtype=str).fillna("")


    def versions_dir(self, processo_id: str) -> Path:
        """Retorna o diretório de versões do processo.

        Cada alteração relevante da interface pode gerar uma versão JSON do
        payload, preservando histórico de revisão e cálculo.
        """
        path = self.process_dir(processo_id) / "versions"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def list_versions(self, processo_id: str) -> pd.DataFrame:
        """Lista versões salvas do processo.

        Saída:
            ``DataFrame`` com versão, data, evento, usuário e caminho do JSON.
        """
        rows: list[dict[str, Any]] = []
        for path in sorted(self.versions_dir(processo_id).glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            rows.append(
                {
                    "version_id": data.get("version_id", path.stem),
                    "created_at": data.get("created_at", ""),
                    "event_type": data.get("event_type", ""),
                    "user": data.get("user", ""),
                    "reason": data.get("reason", ""),
                    "path": str(path),
                }
            )
        return pd.DataFrame(rows)

    def save_version(
        self,
        processo_id: str,
        payload: dict[str, Any],
        *,
        event_type: str,
        user: str,
        reason: str = "",
        diff: list[dict[str, Any]] | None = None,
        result_summary: list[dict[str, Any]] | None = None,
    ) -> Path:
        """Salva uma versão auditável do payload do processo.

        Entrada:
            ``processo_id``: ID do processo;
            ``payload``: payload completo no momento da versão;
            ``event_type``: origem da versão, como edição, revisão ou cálculo;
            ``user``: usuário responsável;
            ``reason``: justificativa opcional;
            ``diff``: alterações em relação à versão anterior;
            ``result_summary``: resumo do cálculo, quando aplicável.

        Saída:
            ``Path`` do arquivo JSON da versão.
        """
        created_at = datetime.now().isoformat(timespec="seconds")
        version_id = f"{created_at.replace(':', '').replace('-', '').replace('T', '_')}_{uuid.uuid4().hex[:8]}"
        data = {
            "version_id": version_id,
            "created_at": created_at,
            "processo_id": str(processo_id),
            "event_type": event_type,
            "user": user,
            "reason": reason,
            "diff": diff or [],
            "payload": payload,
            "result_summary": result_summary or [],
        }
        path = self.versions_dir(processo_id) / f"{version_id}.json"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        return path

    def append_governance_log(self, row: dict[str, Any]) -> Path:
        """Acrescenta evento de governança global da aplicação.

        Eventos típicos: acesso, cálculo, exportação, criação de versão e falhas.
        """
        path = self.root / "governance_log.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        df = pd.DataFrame([row])
        if path.exists():
            previous = pd.read_csv(path, dtype=str).fillna("")
            df = pd.concat([previous, df.astype(str)], ignore_index=True)
        df.to_csv(path, index=False, encoding="utf-8")
        return path

    def save_calculation_summary(self, processo_id: str, resumo: pd.DataFrame, memoria: pd.DataFrame) -> dict[str, Path]:
        """Salva resumo e memória de cálculo em CSV para auditoria.

        Entrada:
            ``processo_id``: ID do processo;
            ``resumo`` e ``memoria``: DataFrames retornados pelo motor.

        Saída:
            Dicionário com caminhos dos arquivos salvos.
        """
        base = self.process_dir(processo_id)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        resumo_path = base / f"resultado_resumo_{timestamp}.csv"
        memoria_path = base / f"resultado_memoria_{timestamp}.csv"
        resumo.to_csv(resumo_path, index=False, encoding="utf-8")
        memoria.to_csv(memoria_path, index=False, encoding="utf-8")
        return {"resumo": resumo_path, "memoria": memoria_path}

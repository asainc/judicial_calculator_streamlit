"""Exemplo mínimo de uso da biblioteca ``judicial_calc``.

Execute na raiz do projeto com:
    PYTHONPATH=src python examples/run_exemplo.py
"""
from __future__ import annotations

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from judicial_calc import calcular_debitos, salvar_resultado_excel


parcelas = [
    {"item": 1, "descricao": "Parcela contratual", "data": "2011-01-01", "valor_singelo": "740.00"},
    {"item": 2, "descricao": "Parcela contratual", "data": "2011-02-01", "valor_singelo": "740.00"},
]

params = {
    "mes_atualizacao": "Agosto",
    "ano_atualizacao": 2024,
    "indice": "tjsp_inpc_ipca15_lei_14905",
    "juros_compensatorios_taxa": "0",
    "juros_compensatorios_periodicidade": "mensal",
    "juros_compensatorios_pro_rata": False,
    "juros_compensatorios_tipo": "capitalizacao_simples",
    "juros_compensatorios_data_inicio": None,
    "juros_moratorios_taxa": "1",
    "juros_moratorios_periodicidade": "mensal",
    "juros_moratorios_pro_rata": False,
    "juros_moratorios_tipo": "capitalizacao_simples",
    "juros_moratorios_data_inicio": None,
    "juros_moratorios_sobre_compensatorios": False,
    "incidir_multa_sobre_juros_compensatorios": False,
    "incidir_multa_sobre_juros_moratorios": False,
    "incidir_multa_sobre_parcelas_a_vencer": False,
    "incidir_honorarios_sobre_multa": False,
    "multa_percentual": "0",
    "honorarios": "0",
    "honorarios_tipo": "percentual",
    "art_523": "nao_aplicar",
}

resultado = calcular_debitos(parcelas, **params)
print("\n=== Memória de cálculo ===")
print(resultado.memoria)
print("\n=== Resumo ===")
print(resultado.resumo)

output = PROJECT_ROOT / "output" / "exemplo.xlsx"
salvar_resultado_excel(resultado, output)
print(f"\nArquivo gerado: {output}")

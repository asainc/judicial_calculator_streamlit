from decimal import Decimal

from judicial_calc import calcular_debitos


def test_calculation_engine_smoke():
    parcelas = [{"item": 1, "descricao": "Teste", "data": "2011-01-01", "valor_singelo": "740.00"}]
    resultado = calcular_debitos(parcelas, mes_atualizacao="Agosto", ano_atualizacao=2024, indice="tjsp_inpc_ipca15_lei_14905")
    assert not resultado.resumo.empty
    assert not resultado.memoria.empty

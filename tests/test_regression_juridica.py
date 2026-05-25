from copy import deepcopy

import pytest

from judicial_calc import calcular_debitos


BASE_PARCELAS = [
    {"item": 1, "descricao": "Parcela teste", "data": "2011-01-01", "valor_singelo": "740.00"},
]

BASE_PARAMS = {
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


def _total_geral(resultado):
    row = resultado.resumo[resultado.resumo["campo"] == "total_geral"]
    assert not row.empty
    return float(row.iloc[0]["valor"])


@pytest.mark.parametrize(
    "changes",
    [
        {"juros_moratorios_taxa": "0", "multa_percentual": "0", "honorarios": "0", "art_523": "nao_aplicar"},
        {"juros_moratorios_taxa": "1", "juros_moratorios_tipo": "capitalizacao_simples"},
        {"juros_moratorios_taxa": "1", "juros_moratorios_tipo": "capitalizacao_composta"},
        {"multa_percentual": "10", "honorarios": "10", "honorarios_tipo": "percentual"},
        {"art_523": "aplicar_multa_honorarios"},
        {"juros_moratorios_tipo": "taxa_legal_12_aa_6_aa", "juros_moratorios_taxa": "0"},
    ],
)
def test_regression_scenarios_do_not_break(changes):
    params = deepcopy(BASE_PARAMS)
    params.update(changes)
    resultado = calcular_debitos(BASE_PARCELAS, **params)
    assert not resultado.memoria.empty
    assert _total_geral(resultado) >= 0

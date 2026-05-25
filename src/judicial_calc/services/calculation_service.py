"""Orquestração do cálculo de atualização de débitos judiciais.

Este módulo é a camada de serviço: recebe parcelas e parâmetros, carrega as
séries oficiais necessárias uma única vez e calcula cada linha da memória de
cálculo. A regra de negócio específica de juros fica nos módulos de ``interest``;
aqui ficam a preparação dos dados e a composição do resultado final.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_DOWN
from typing import Any

import pandas as pd

from judicial_calc.core.dates import competencia_data, parse_data, parse_mes_ano, somar_meses, ultimo_dia_mes
from judicial_calc.core.numbers import D, moeda
from judicial_calc.core.types import ResultadoCalculo
from judicial_calc.extraction.sgs import baixar_sgs
from judicial_calc.indices.registry import resolve_index_strategy
from judicial_calc.indices.sgs_percentage import INDICES_SGS, SGSPercentageCorrectionIndex
from judicial_calc.data_sources.local_excel import load_taxa_legal_mensal_percentual
from judicial_calc.interest.service import calcular_juros
from judicial_calc.interest.daily_rates import TIPOS_JUROS_MORATORIOS_DIARIOS
from judicial_calc.interest.taxa_legal import (
    COMPETENCIA_FIM_TAXA_LEGAL_STJ1368_SEM_DEDUCAO,
    DATA_FIM_STJ1368_SELIC_COM_DEDUCAO,
    DATA_FIM_STJ1368_SELIC_SEM_DEDUCAO,
    INDICE_SGS_DEDUCAO_TAXA_LEGAL,
    INDICES_STJ1368_SEM_DEDUCAO_CORRECAO,
    INICIO_SERIE_OFICIAL_TAXA_LEGAL,
    TIPOS_JUROS_MORATORIOS_CTN_LEI_14905,
    TIPOS_JUROS_MORATORIOS_STJ1368,
    TIPOS_TAXA_LEGAL_OFICIAL,
    baixar_tabela_ipca_deducao,
    baixar_tabela_selic_diaria,
    baixar_tabela_selic_mensal,
    gerar_tabela_taxa_legal,
    resolver_competencia_final_taxa_legal,
)

Tabela = pd.DataFrame | list[dict[str, Any]] | None

ART_523_NAO_APLICAR = "nao_aplicar"
ART_523_APLICAR_MULTA = "aplicar_multa"
ART_523_APLICAR_MULTA_HONORARIOS = "aplicar_multa_honorarios"
PERCENTUAL_ART_523 = Decimal("10")
ART_523_ALIASES = {
    "": ART_523_NAO_APLICAR,
    "nao_aplicar": ART_523_NAO_APLICAR,
    "não_aplicar": ART_523_NAO_APLICAR,
    "nao aplicar": ART_523_NAO_APLICAR,
    "não aplicar": ART_523_NAO_APLICAR,
    "aplicar_multa": ART_523_APLICAR_MULTA,
    "aplicar multa": ART_523_APLICAR_MULTA,
    "aplicar_multa_honorarios": ART_523_APLICAR_MULTA_HONORARIOS,
    "aplicar_multa_honorarios_10": ART_523_APLICAR_MULTA_HONORARIOS,
    "aplicar_multa_e_honorarios": ART_523_APLICAR_MULTA_HONORARIOS,
    "aplicar multa + honorarios": ART_523_APLICAR_MULTA_HONORARIOS,
    "aplicar multa + honorários": ART_523_APLICAR_MULTA_HONORARIOS,
}


def _moeda_art_523(valor: Decimal) -> Decimal:
    """Arredondamento usado pelo critério de referência no bloco do art. 523.

    O demonstrativo do critério de referência arredonda 17.764,175 para 17.764,17 nesse
    bloco específico, enquanto os demais valores monetários seguem o
    arredondamento comercial comum.
    """
    return D(valor).quantize(Decimal("0.01"), rounding=ROUND_HALF_DOWN)


def normalizar_art_523(valor: Any) -> str:
    """Normaliza o seletor do art. 523 do CPC para os nomes internos.

    Valores aceitos:
        * ``nao_aplicar``;
        * ``aplicar_multa``;
        * ``aplicar_multa_honorarios``.

    Alguns aliases com acento/espaço também são aceitos para facilitar a
    integração com telas ou formulários.
    """
    chave = str(valor or ART_523_NAO_APLICAR).strip().lower()
    if chave in ART_523_ALIASES:
        return ART_523_ALIASES[chave]
    aceitos = sorted({ART_523_NAO_APLICAR, ART_523_APLICAR_MULTA, ART_523_APLICAR_MULTA_HONORARIOS})
    raise ValueError(f"art_523 inválido: {valor!r}. Valores aceitos: {aceitos}")


@dataclass(frozen=True)
class CalculoParams:
    """Parâmetros normalizados usados internamente pelo serviço.

    A entrada pública continua sendo ``calcular_debitos(parcelas, **params)``.
    Esta classe apenas evita espalhar ``params.get(...)`` pelo código.
    """

    competencia_atualizacao: str
    indice: str
    deflacionar: bool
    juros_mora_sobre_compensatorios: bool
    competencia_final_taxa_legal: str | None
    tipo_juros_compensatorios: str
    tipo_juros_moratorios: str
    data_inicio_compensatorios: Any
    data_inicio_moratorios: Any
    incidir_multa_sobre_parcelas_a_vencer: bool
    art_523: str

    @classmethod
    def from_raw(cls, params: dict[str, Any]) -> "CalculoParams":
        """Cria parâmetros normalizados a partir do dicionário público.

        Entrada:
            ``params``: ``dict`` recebido por ``calcular_debitos``.

        Saída:
            ``CalculoParams`` com competência, flags e tipos de juros normalizados.
        """
        return cls(
            competencia_atualizacao=parse_mes_ano(params["mes_atualizacao"], params["ano_atualizacao"]),
            indice=str(params.get("indice", "sem_correcao")),
            deflacionar=bool(params.get("deflacionar_valor_nominal", False)),
            juros_mora_sobre_compensatorios=bool(params.get("juros_moratorios_sobre_compensatorios", False)),
            competencia_final_taxa_legal=params.get("competencia_final_taxa_legal"),
            tipo_juros_compensatorios=str(params.get("juros_compensatorios_tipo", "capitalizacao_simples")),
            tipo_juros_moratorios=str(params.get("juros_moratorios_tipo", "capitalizacao_simples")),
            data_inicio_compensatorios=params.get("juros_compensatorios_data_inicio"),
            data_inicio_moratorios=params.get("juros_moratorios_data_inicio"),
            incidir_multa_sobre_parcelas_a_vencer=bool(params.get("incidir_multa_sobre_parcelas_a_vencer", False)),
            art_523=normalizar_art_523(params.get("art_523", ART_523_NAO_APLICAR)),
        )

    @property
    def tipos_juros(self) -> set[str]:
        """Retorna os tipos de juros usados no cálculo.

        Entrada:
            Nenhuma; usa os atributos normalizados da instância.

        Saída:
            ``set[str]`` com tipo compensatório e moratório.
        """
        return {self.tipo_juros_compensatorios, self.tipo_juros_moratorios}

    @property
    def usa_stj1368(self) -> bool:
        """Indica se o cálculo precisa de séries do modo STJ 1368.

        Entrada:
            Nenhuma.

        Saída:
            ``bool`` usado para decidir pré-carga de Selic e dedução.
        """
        return bool((self.tipos_juros & TIPOS_JUROS_MORATORIOS_STJ1368) - TIPOS_JUROS_MORATORIOS_DIARIOS)

    @property
    def usa_taxa_legal(self) -> bool:
        """Indica se a Taxa Legal mensal será necessária.

        Entrada:
            Nenhuma.

        Saída:
            ``bool`` usado para pré-carregar a tabela mensal local/oficial.
        """
        tipos = TIPOS_TAXA_LEGAL_OFICIAL | TIPOS_JUROS_MORATORIOS_CTN_LEI_14905 | TIPOS_JUROS_MORATORIOS_STJ1368
        return bool((self.tipos_juros & tipos) - TIPOS_JUROS_MORATORIOS_DIARIOS)

    @property
    def stj1368_deduz_correcao(self) -> bool:
        """Indica se o modo STJ 1368 deduz inflação da Selic.

        Entrada:
            Nenhuma.

        Saída:
            ``bool``. Índices sem dedução configurada retornam ``False``.
        """
        return self.indice not in INDICES_STJ1368_SEM_DEDUCAO_CORRECAO


@dataclass
class TabelasCalculo:
    """Conjunto de tabelas pré-carregadas para evitar chamadas repetidas.

    Todas as tabelas são opcionais porque o usuário pode fornecê-las
    manualmente para uso offline ou testes. Quando ausentes, o serviço baixa
    apenas o intervalo necessário das APIs oficiais.
    """

    indices: Tabela = None
    taxa_legal: Tabela = None
    selic: Tabela = None
    selic_diaria: Tabela = None
    ipca_deducao: Tabela = None
    taxa_legal_diaria_selic_ipcae: Tabela = None
    taxa_legal_diaria_12_6: Tabela = None


# ---------------------------------------------------------------------------
# Correção monetária
# ---------------------------------------------------------------------------
def competencia_final_correcao(indice: str, competencia_atualizacao: str) -> str:
    """Retorna a competência final usada pelo índice de correção.

    Exemplo: para índices SGS mensais, atualização em ``2026-03`` usa a
    competência ``2026-02``.
    """
    return resolve_index_strategy(indice, tabela_indices_informada=True).final_competence(competencia_atualizacao)


def obter_fator_correcao(
    *,
    indice: str,
    data_parcela,
    competencia_atualizacao: str,
    tabela_indices: Tabela,
    deflacionar_valor_nominal: bool,
):
    """Obtém o fator de correção monetária de uma parcela.

    Entrada:
        ``data_parcela`` pode ser ``date`` ou texto aceito por ``parse_data``.
        ``tabela_indices`` pode ser omitida para índices oficiais SGS.

    Resultado:
        Decimal multiplicativo. Ex.: fator ``1.796392`` transforma
        ``10000`` em ``17963.92`` após arredondamento monetário.
    """
    strategy = resolve_index_strategy(indice, tabela_indices_informada=tabela_indices is not None)
    return strategy.factor(
        data_parcela=data_parcela,
        competencia_atualizacao=competencia_atualizacao,
        tabela_indices=tabela_indices,
        deflacionar_valor_nominal=deflacionar_valor_nominal,
    )


# ---------------------------------------------------------------------------
# Pré-carga de tabelas oficiais
# ---------------------------------------------------------------------------
def _datas_inicio_juros(df: pd.DataFrame, cfg: CalculoParams, tipos: set[str]) -> list:
    """Obtém as datas iniciais dos juros que usam determinado conjunto de tipos."""
    datas = []
    if cfg.tipo_juros_compensatorios in tipos:
        datas.append(parse_data(cfg.data_inicio_compensatorios) if cfg.data_inicio_compensatorios else min(df["_data_parcela"]))
    if cfg.tipo_juros_moratorios in tipos:
        datas.append(parse_data(cfg.data_inicio_moratorios) if cfg.data_inicio_moratorios else min(df["_data_parcela"]))
    return datas


def _precarregar_indices(df: pd.DataFrame, cfg: CalculoParams, tabelas: TabelasCalculo) -> None:
    """Pré-carrega somente os índices que ainda dependem de SGS.

    As chaves presentes em taxas_mensais.xlsx são carregadas sob demanda
    pelo próprio ``LocalExcelCorrectionIndex``.
    """
    if tabelas.indices is not None:
        return
    strategy = resolve_index_strategy(cfg.indice, tabela_indices_informada=False)
    if not isinstance(strategy, SGSPercentageCorrectionIndex):
        return
    inicio = min(competencia_data(d) for d in df["_data_parcela"])
    fim = competencia_final_correcao(cfg.indice, cfg.competencia_atualizacao)
    if fim >= inicio:
        meta = INDICES_SGS[cfg.indice]
        tabelas.indices = baixar_sgs(meta["codigo"], meta["nome"], inicio, fim)


def _precarregar_taxa_legal(df: pd.DataFrame, cfg: CalculoParams, tabelas: TabelasCalculo) -> None:
    """Carrega a Taxa Legal mensal a partir da planilha critério de referência anexada."""
    if tabelas.taxa_legal is not None or not cfg.usa_taxa_legal:
        return
    datas = _datas_inicio_juros(df, cfg, TIPOS_TAXA_LEGAL_OFICIAL | TIPOS_JUROS_MORATORIOS_CTN_LEI_14905 | TIPOS_JUROS_MORATORIOS_STJ1368)
    if not datas:
        return
    # Preferimos o arquivo anexado. A função converte a coluna mensal decimal
    # para percentual, que é o formato esperado pelas funções legadas.
    tabelas.taxa_legal = load_taxa_legal_mensal_percentual()


def _precarregar_selic(df: pd.DataFrame, cfg: CalculoParams, tabelas: TabelasCalculo) -> None:
    """Baixa Selic mensal ou diária para o modo STJ 1368.

    Para IGP-M, o critério de referência usa a Selic mensal SGS 4390. Para os índices com
    dedução de correção, usa a Selic diária SGS 11.
    """
    if not cfg.usa_stj1368:
        return
    datas = _datas_inicio_juros(df, cfg, TIPOS_JUROS_MORATORIOS_STJ1368)
    if not datas:
        return

    fim_usuario = resolver_competencia_final_taxa_legal(cfg.competencia_atualizacao, cfg.competencia_final_taxa_legal)
    if cfg.stj1368_deduz_correcao:
        if tabelas.selic_diaria is None:
            data_inicio = min(datas)
            data_fim = min(DATA_FIM_STJ1368_SELIC_COM_DEDUCAO, ultimo_dia_mes(fim_usuario))
            if data_fim >= data_inicio:
                tabelas.selic_diaria = baixar_tabela_selic_diaria(data_inicio, data_fim)
    else:
        if tabelas.selic is None:
            inicio = min(somar_meses(competencia_data(d), 1) for d in datas)
            fim = min(competencia_data(DATA_FIM_STJ1368_SELIC_SEM_DEDUCAO), fim_usuario)
            if fim >= inicio:
                tabelas.selic = baixar_tabela_selic_mensal(inicio, fim)


def _precarregar_ipca_deducao(df: pd.DataFrame, cfg: CalculoParams, tabelas: TabelasCalculo) -> None:
    """Baixa a série de correção deduzida no modo STJ 1368.

    A tabela do índice principal nunca é reutilizada aqui. A dedução do modo
    STJ 1368 deve vir da série definida em ``INDICE_SGS_DEDUCAO_TAXA_LEGAL``
    ou de ``tabela_ipca_deducao`` fornecida explicitamente pelo usuário.
    """
    if tabelas.ipca_deducao is not None or not cfg.usa_stj1368 or not cfg.stj1368_deduz_correcao:
        return
    datas = _datas_inicio_juros(df, cfg, TIPOS_JUROS_MORATORIOS_STJ1368)
    if not datas:
        return
    inicio = min(competencia_data(d) for d in datas)
    fim_usuario = resolver_competencia_final_taxa_legal(cfg.competencia_atualizacao, cfg.competencia_final_taxa_legal)
    fim = min(fim_usuario, "2024-07")
    codigo_sgs = INDICE_SGS_DEDUCAO_TAXA_LEGAL.get(cfg.indice)
    if codigo_sgs is not None and fim >= inicio:
        tabelas.ipca_deducao = baixar_tabela_ipca_deducao(inicio, fim, codigo_sgs=codigo_sgs)


def _precarregar_tabelas(df: pd.DataFrame, cfg: CalculoParams, params: dict[str, Any]) -> TabelasCalculo:
    """Centraliza a pré-carga das fontes externas.

    Ordem da pré-carga:
        1. índice principal;
        2. Taxa Legal;
        3. Selic;
        4. dedução de inflação do STJ 1368.
    """
    tabelas = TabelasCalculo(
        indices=params.get("tabela_indices"),
        taxa_legal=params.get("tabela_taxa_legal"),
        selic=params.get("tabela_selic"),
        selic_diaria=params.get("tabela_selic_diaria"),
        ipca_deducao=params.get("tabela_ipca_deducao"),
        taxa_legal_diaria_selic_ipcae=params.get("tabela_taxa_legal_diaria_selic_ipcae"),
        taxa_legal_diaria_12_6=params.get("tabela_taxa_legal_diaria_12_6"),
    )
    _precarregar_indices(df, cfg, tabelas)
    _precarregar_taxa_legal(df, cfg, tabelas)
    _precarregar_selic(df, cfg, tabelas)
    _precarregar_ipca_deducao(df, cfg, tabelas)
    return tabelas


# ---------------------------------------------------------------------------
# Cálculo linha a linha
# ---------------------------------------------------------------------------
def _parametros_stj1368(cfg: CalculoParams) -> dict[str, Any]:
    """Monta os ajustes de transição do modo critério de referência/STJ 1368."""
    sem_deducao = not cfg.stj1368_deduz_correcao
    return {
        "deduzir_correcao_pre_lei": not sem_deducao,
        "aplicar_taxa_legal_pos_lei": True,
        "data_fim_selic_stj1368": DATA_FIM_STJ1368_SELIC_SEM_DEDUCAO if sem_deducao else DATA_FIM_STJ1368_SELIC_COM_DEDUCAO,
        "competencia_final_taxa_legal_stj1368": COMPETENCIA_FIM_TAXA_LEGAL_STJ1368_SEM_DEDUCAO if sem_deducao else None,
        "usar_selic_mensal_sem_deducao": sem_deducao,
    }


def _calcular_juros_da_linha(
    *,
    params: dict[str, Any],
    cfg: CalculoParams,
    tabelas: TabelasCalculo,
    valor_base: Decimal,
    valor_nominal: Decimal,
    data_parcela,
    prefixo: str,
    valor_referencia_percentual_stj1368: Decimal | None = None,
    valor_incidencia_stj1368: Decimal | None = None,
) -> tuple[Decimal, Decimal, Decimal]:
    """Calcula juros compensatórios ou moratórios de uma linha.

    ``prefixo`` deve ser ``juros_compensatorios`` ou ``juros_moratorios``.
    """
    return calcular_juros(
        valor_base=valor_base,
        valor_nominal=valor_nominal,
        data_parcela=data_parcela,
        competencia_atualizacao=cfg.competencia_atualizacao,
        taxa=params.get(f"{prefixo}_taxa", "0"),
        periodicidade=params.get(f"{prefixo}_periodicidade", "mensal"),
        pro_rata=bool(params.get(f"{prefixo}_pro_rata", False)),
        tipo=params.get(f"{prefixo}_tipo", "capitalizacao_simples"),
        data_inicio=params.get(f"{prefixo}_data_inicio"),
        tabela_taxa_legal=tabelas.taxa_legal,
        tabela_selic=tabelas.selic,
        tabela_selic_diaria=tabelas.selic_diaria,
        tabela_ipca_deducao=tabelas.ipca_deducao,
        tabela_taxa_legal_diaria_selic_ipcae=tabelas.taxa_legal_diaria_selic_ipcae,
        tabela_taxa_legal_diaria_12_6=tabelas.taxa_legal_diaria_12_6,
        competencia_final_taxa_legal=cfg.competencia_final_taxa_legal,
        valor_referencia_percentual_stj1368=valor_referencia_percentual_stj1368,
        valor_incidencia_stj1368=valor_incidencia_stj1368,
        **_parametros_stj1368(cfg),
    )



@dataclass(frozen=True)
class MultaLinha:
    """Detalhamento da multa percentual informada pelo usuário.

    Importante:
        a multa do art. 523, §1º, do CPC NÃO é calculada aqui. No critério de referência,
        essa multa aparece depois do subtotal e depois dos honorários
        informados pelo usuário. Por isso, ela é calculada em uma etapa
        posterior, quando o resumo já conhece o valor dos honorários.

    Atributos:
        ``base_manual``: base da multa digitada no campo "percentual da
        multa (%)". Por padrão é o valor atualizado, podendo incluir juros
        conforme os checkboxes da tela.

        ``manual``: valor da multa percentual informada pelo usuário.

        ``total``: mantido para compatibilidade; neste ponto é igual a
        ``manual``.
    """

    base_manual: Decimal
    manual: Decimal
    total: Decimal


def _parcela_a_vencer(data_parcela, competencia_atualizacao: str) -> bool:
    """Indica se a parcela vence depois da competência de atualização.

    Entrada:
        ``data_parcela``: data original da parcela.
        ``competencia_atualizacao``: competência ``AAAA-MM``.

    Resultado:
        ``True`` quando a data da parcela é posterior ao último dia do mês de
        atualização. Esse critério controla a opção de tela "Incidir multa
        sobre parcelas a vencer".
    """
    return data_parcela > ultimo_dia_mes(competencia_atualizacao)


def _multa_pode_incidir(data_parcela, cfg: CalculoParams) -> bool:
    """Aplica a opção 'incidir multa sobre parcelas a vencer'."""
    return cfg.incidir_multa_sobre_parcelas_a_vencer or not _parcela_a_vencer(data_parcela, cfg.competencia_atualizacao)


def _base_multa_manual(
    *,
    valor_atualizado: Decimal,
    juros_comp: Decimal,
    juros_mora: Decimal,
    params: dict[str, Any],
) -> Decimal:
    """Calcula a base da multa percentual informada pelo usuário.

    Por padrão, a base é apenas o valor atualizado. As opções da tela permitem
    incluir juros compensatórios e/ou juros moratórios na mesma base.
    """
    base = valor_atualizado
    if params.get("incidir_multa_sobre_juros_compensatorios", False):
        base += juros_comp
    if params.get("incidir_multa_sobre_juros_moratorios", False):
        base += juros_mora
    return moeda(base)


def _calcular_multa_linha(
    *,
    data_parcela,
    valor_atualizado: Decimal,
    juros_comp: Decimal,
    juros_mora: Decimal,
    cfg: CalculoParams,
    params: dict[str, Any],
) -> MultaLinha:
    """Calcula somente a multa percentual comum de uma parcela.

    Entradas principais:
        ``valor_atualizado``, ``juros_comp`` e ``juros_mora`` já devem estar
        arredondados em moeda.

    Resultado:
        ``MultaLinha`` com a base e o valor da multa digitada no campo
        ``multa_percentual``. Quando a parcela está a vencer e a opção
        correspondente está desligada, o valor da multa fica zerado.

    Observação:
        a multa legal de 10% do art. 523 é calculada depois dos honorários
        informados, porque é assim que o critério de referência monta o resumo:

        débito atualizado -> honorários informados -> subtotal -> art. 523.
    """
    base_manual = _base_multa_manual(
        valor_atualizado=valor_atualizado,
        juros_comp=juros_comp,
        juros_mora=juros_mora,
        params=params,
    )

    if not _multa_pode_incidir(data_parcela, cfg):
        return MultaLinha(base_manual=base_manual, manual=Decimal("0.00"), total=Decimal("0.00"))

    multa_manual = moeda(base_manual * D(params.get("multa_percentual", "0")) / Decimal("100"))
    return MultaLinha(base_manual=base_manual, manual=multa_manual, total=multa_manual)


def _rateio_monetario(total: Decimal, pesos: list[Decimal]) -> list[Decimal]:
    """Distribui um valor monetário entre linhas preservando a soma exata.

    O critério de referência apresenta totais arredondados em centavos. Quando há mais de uma
    parcela, calcular 10% linha a linha pode gerar diferença de centavos em
    relação a calcular 10% sobre o subtotal. Esta função rateia o total usando
    os pesos informados e ajusta o último item não zerado pela diferença de
    arredondamento, garantindo que ``sum(resultado) == total``.
    """
    total = moeda(total)
    if not pesos:
        return []
    soma_pesos = sum((D(p) for p in pesos), Decimal("0"))
    if soma_pesos == 0 or total == 0:
        return [Decimal("0.00") for _ in pesos]

    valores = [moeda(total * D(p) / soma_pesos) for p in pesos]
    diferenca = moeda(total - sum(valores, Decimal("0.00")))
    if diferenca:
        for i in range(len(valores) - 1, -1, -1):
            if pesos[i] != 0:
                valores[i] = moeda(valores[i] + diferenca)
                break
    return valores


def _total_art_523(cfg: CalculoParams, base_art_523: Decimal) -> tuple[Decimal, Decimal]:
    """Calcula multa e honorários legais do art. 523 sobre a base final.

    Entrada:
        ``cfg.art_523`` controla a opção marcada na tela:

        * ``nao_aplicar``: não acrescenta nada;
        * ``aplicar_multa``: acrescenta multa legal de 10%;
        * ``aplicar_multa_honorarios``: acrescenta multa legal de 10% e
          honorários legais de 10%.

    Resultado:
        tupla ``(multa_art_523, honorarios_art_523)``.
    """
    if cfg.art_523 == ART_523_NAO_APLICAR:
        return Decimal("0.00"), Decimal("0.00")

    multa = _moeda_art_523(base_art_523 * PERCENTUAL_ART_523 / Decimal("100"))
    honorarios = Decimal("0.00")
    if cfg.art_523 == ART_523_APLICAR_MULTA_HONORARIOS:
        honorarios = _moeda_art_523(base_art_523 * PERCENTUAL_ART_523 / Decimal("100"))
    return multa, honorarios


def _aplicar_art_523_na_memoria(
    *,
    memoria: pd.DataFrame,
    cfg: CalculoParams,
    honorarios_informados: Decimal,
) -> pd.DataFrame:
    """Inclui na memória de cálculo os campos do art. 523.

    O critério de referência aplica o art. 523 depois dos honorários informados pelo usuário.
    Portanto, a base do art. 523 é:

        subtotal das parcelas + honorários informados

    Para a memória linha a linha, os honorários informados são rateados entre
    as parcelas proporcionalmente ao total da própria parcela. Depois, a multa
    e os honorários legais do art. 523 também são rateados para que a soma das
    linhas bata exatamente com o resumo.
    """
    memoria = memoria.copy()
    pesos_honorarios = [D(v) for v in memoria["total"]]
    memoria["honorarios_informados_linha"] = _rateio_monetario(honorarios_informados, pesos_honorarios)

    bases = []
    for _, row in memoria.iterrows():
        if bool(row.get("incide_art_523", True)):
            bases.append(moeda(D(row["total"]) + D(row["honorarios_informados_linha"])))
        else:
            bases.append(Decimal("0.00"))
    memoria["base_art_523"] = bases

    base_total_art_523 = moeda(sum(bases, Decimal("0.00")))
    multa_total_art_523, honorarios_total_art_523 = _total_art_523(cfg, base_total_art_523)

    memoria["multa_art_523"] = _rateio_monetario(multa_total_art_523, bases)
    memoria["honorarios_art_523"] = _rateio_monetario(honorarios_total_art_523, bases)
    memoria["total_art_523"] = [
        moeda(D(multa) + D(honorarios))
        for multa, honorarios in zip(memoria["multa_art_523"], memoria["honorarios_art_523"])
    ]
    memoria["total_com_honorarios_e_art_523"] = [
        moeda(D(total) + D(hon) + D(art))
        for total, hon, art in zip(memoria["total"], memoria["honorarios_informados_linha"], memoria["total_art_523"])
    ]
    return memoria


def _linha_memoria(row: dict[str, Any], cfg: CalculoParams, params: dict[str, Any], tabelas: TabelasCalculo) -> dict[str, Any]:
    """Calcula uma parcela e devolve uma linha da memória de cálculo."""
    data_parcela = row["_data_parcela"]
    valor_singelo = moeda(row["valor_singelo"])

    fator = obter_fator_correcao(
        indice=cfg.indice,
        data_parcela=data_parcela,
        competencia_atualizacao=cfg.competencia_atualizacao,
        tabela_indices=tabelas.indices,
        deflacionar_valor_nominal=cfg.deflacionar,
    )
    valor_atualizado = moeda(valor_singelo * fator)

    juros_comp, pct_comp, n_comp = _calcular_juros_da_linha(
        params=params,
        cfg=cfg,
        tabelas=tabelas,
        valor_base=valor_atualizado,
        valor_nominal=valor_singelo,
        data_parcela=data_parcela,
        prefixo="juros_compensatorios",
    )

    base_mora = valor_atualizado + juros_comp if cfg.juros_mora_sobre_compensatorios else valor_atualizado
    juros_mora, pct_mora, n_mora = _calcular_juros_da_linha(
        params=params,
        cfg=cfg,
        tabelas=tabelas,
        valor_base=base_mora,
        valor_nominal=valor_singelo,
        data_parcela=data_parcela,
        prefixo="juros_moratorios",
        valor_referencia_percentual_stj1368=valor_atualizado,
        valor_incidencia_stj1368=base_mora,
    )

    multa_detalhe = _calcular_multa_linha(
        data_parcela=data_parcela,
        valor_atualizado=valor_atualizado,
        juros_comp=juros_comp,
        juros_mora=juros_mora,
        cfg=cfg,
        params=params,
    )
    total = moeda(valor_atualizado + juros_comp + juros_mora + multa_detalhe.total)

    return {
        "item": int(row["item"]),
        "descricao": row.get("descricao", ""),
        "data": data_parcela.isoformat(),
        "valor_singelo": valor_singelo,
        "competencia_inicio_correcao": competencia_data(data_parcela),
        "competencia_final_correcao": competencia_final_correcao(cfg.indice, cfg.competencia_atualizacao),
        "fator_correcao": fator,
        "valor_atualizado": valor_atualizado,
        "base_juros_moratorios": base_mora,
        "n_juros_compensatorios": n_comp,
        "percentual_juros_compensatorios": pct_comp * Decimal("100"),
        "juros_compensatorios": juros_comp,
        "n_juros_moratorios": n_mora,
        "percentual_juros_moratorios": pct_mora * Decimal("100"),
        "juros_moratorios": juros_mora,
        "base_multa_manual": multa_detalhe.base_manual,
        "multa_manual": multa_detalhe.manual,
        "multa": multa_detalhe.total,
        "total": total,
        "incide_multa_manual": _multa_pode_incidir(data_parcela, cfg),
        # Campos preenchidos após o cálculo dos honorários informados.
        # O art. 523 é aplicado depois desses honorários, conforme o critério de referência.
        "incide_art_523": _multa_pode_incidir(data_parcela, cfg),
        "honorarios_informados_linha": Decimal("0.00"),
        "base_art_523": Decimal("0.00"),
        "multa_art_523": Decimal("0.00"),
        "honorarios_art_523": Decimal("0.00"),
        "total_art_523": Decimal("0.00"),
        "total_com_honorarios_e_art_523": total,
    }



@dataclass(frozen=True)
class HonorariosResumo:
    """Detalhamento dos honorários e acréscimos finais.

    ``manual`` representa os honorários informados pelo usuário na tela.
    ``multa_art_523`` e ``honorarios_art_523`` representam os acréscimos
    legais selecionados no bloco "Art. 523 §1º - CPC".
    """

    base_manual: Decimal
    manual: Decimal
    base_art_523: Decimal
    multa_art_523: Decimal
    honorarios_art_523: Decimal

    @property
    def total_honorarios(self) -> Decimal:
        """Honorários totais: informados + legais do art. 523."""
        return moeda(self.manual + self.honorarios_art_523)

    @property
    def total_art_523(self) -> Decimal:
        """Acréscimo total do art. 523: multa + honorários legais."""
        return moeda(self.multa_art_523 + self.honorarios_art_523)


def _calcular_honorarios_informados(
    *,
    total_atualizado: Decimal,
    total_comp: Decimal,
    total_mora: Decimal,
    total_multa: Decimal,
    params: dict[str, Any],
) -> tuple[Decimal, Decimal]:
    """Calcula apenas os honorários informados pelo usuário.

    Entradas:
        totais monetários já arredondados da memória de cálculo.

    Regras:
        * ``honorarios_tipo='percentual'``: aplica o percentual sobre a base;
        * ``honorarios_tipo='fixo'``: usa o valor informado diretamente;
        * ``incidir_honorarios_sobre_multa=True``: inclui a multa comum
          informada pelo usuário na base.

    Resultado:
        tupla ``(base_honorarios, honorarios_informados)``.
    """
    base_manual = total_atualizado + total_comp + total_mora
    if params.get("incidir_honorarios_sobre_multa", False):
        base_manual += total_multa
    base_manual = moeda(base_manual)

    honorarios = D(params.get("honorarios", "0"))
    if params.get("honorarios_tipo", "percentual") == "fixo":
        return base_manual, moeda(honorarios)
    return base_manual, moeda(base_manual * honorarios / Decimal("100"))


def _calcular_honorarios_resumo(
    *,
    total_atualizado: Decimal,
    total_comp: Decimal,
    total_mora: Decimal,
    total_multa: Decimal,
    memoria: pd.DataFrame,
    params: dict[str, Any],
) -> HonorariosResumo:
    """Consolida honorários informados e acréscimos do art. 523.

    A memória já deve conter os campos ``base_art_523``, ``multa_art_523`` e
    ``honorarios_art_523``. Eles são criados por
    ``_aplicar_art_523_na_memoria`` após o cálculo dos honorários informados.
    """
    base_manual, honorarios_manual = _calcular_honorarios_informados(
        total_atualizado=total_atualizado,
        total_comp=total_comp,
        total_mora=total_mora,
        total_multa=total_multa,
        params=params,
    )

    return HonorariosResumo(
        base_manual=base_manual,
        manual=honorarios_manual,
        base_art_523=moeda(memoria["base_art_523"].sum()),
        multa_art_523=moeda(memoria["multa_art_523"].sum()),
        honorarios_art_523=moeda(memoria["honorarios_art_523"].sum()),
    )


def _total_multa_resumo(memoria: pd.DataFrame, params: dict[str, Any]) -> Decimal:
    """Calcula o total de multa como o critério de referência exibe na linha de totais.

    O critério de referência mostra a multa linha a linha arredondada, mas a linha ``TOTAIS``
    é calculada sobre a soma das bases das parcelas. Em conjuntos com várias
    parcelas isso pode diferir em 1 centavo da soma das multas já arredondadas.
    """
    percentual = D(params.get("multa_percentual", "0"))
    if percentual == 0:
        return Decimal("0.00")

    if "incide_multa_manual" in memoria.columns:
        mask = memoria["incide_multa_manual"].astype(bool)
        base_total = sum((D(v) for v in memoria.loc[mask, "base_multa_manual"]), Decimal("0"))
        return moeda(base_total * percentual / Decimal("100"))

    return moeda(memoria["multa"].sum())


def _montar_resumo(memoria: pd.DataFrame, params: dict[str, Any], cfg: CalculoParams) -> pd.DataFrame:
    """Agrega os totais finais no mesmo encadeamento visual do critério de referência.

    Sequência de cálculo do resumo:
        1. soma as parcelas atualizadas, juros e multa comum;
        2. calcula o subtotal das parcelas;
        3. soma os honorários informados pelo usuário;
        4. aplica, se selecionado, multa/honorários do art. 523 sobre esse
           subtotal já acrescido dos honorários informados;
        5. calcula o total geral.
    """
    total_atualizado = moeda(memoria["valor_atualizado"].sum())
    total_comp = moeda(memoria["juros_compensatorios"].sum())
    total_mora = moeda(memoria["juros_moratorios"].sum())
    total_multa = _total_multa_resumo(memoria, params)
    subtotal = moeda(total_atualizado + total_comp + total_mora + total_multa)

    base_honorarios, honorarios_informados = _calcular_honorarios_informados(
        total_atualizado=total_atualizado,
        total_comp=total_comp,
        total_mora=total_mora,
        total_multa=total_multa,
        params=params,
    )
    subtotal_com_honorarios = moeda(subtotal + honorarios_informados)
    base_art_523 = subtotal_com_honorarios if cfg.art_523 != ART_523_NAO_APLICAR else Decimal("0.00")
    multa_art_523, honorarios_art_523 = _total_art_523(cfg, base_art_523)
    total_art_523 = moeda(multa_art_523 + honorarios_art_523)
    valor_honorarios = moeda(honorarios_informados + honorarios_art_523)
    total_geral = moeda(subtotal_com_honorarios + total_art_523)

    return pd.DataFrame([
        {"campo": "competencia_atualizacao", "valor": cfg.competencia_atualizacao},
        {"campo": "indice", "valor": cfg.indice},
        {"campo": "total_singelo", "valor": moeda(memoria["valor_singelo"].sum())},
        {"campo": "total_atualizado", "valor": total_atualizado},
        {"campo": "total_juros_compensatorios", "valor": total_comp},
        {"campo": "total_juros_moratorios", "valor": total_mora},
        {"campo": "total_multa", "valor": total_multa},
        {"campo": "subtotal", "valor": subtotal},
        {"campo": "base_honorarios", "valor": base_honorarios},
        {"campo": "honorarios_informados", "valor": honorarios_informados},
        {"campo": "subtotal_com_honorarios", "valor": subtotal_com_honorarios},
        {"campo": "base_art_523", "valor": base_art_523},
        {"campo": "multa_art_523", "valor": multa_art_523},
        {"campo": "honorarios_art_523", "valor": honorarios_art_523},
        {"campo": "total_art_523", "valor": total_art_523},
        {"campo": "honorarios", "valor": valor_honorarios},
        {"campo": "total_geral", "valor": total_geral},
    ])



# ---------------------------------------------------------------------------
# API principal
# ---------------------------------------------------------------------------
def calcular_debitos(parcelas: pd.DataFrame | list[dict[str, Any]], **params: Any) -> ResultadoCalculo:
    """Calcula a atualização completa de um conjunto de parcelas.

    Entrada:
        ``parcelas``: DataFrame ou lista de dicionários com, no mínimo,
        ``item``, ``data`` e ``valor_singelo``. A data pode estar em
        ``YYYY-MM-DD`` ou ``DD/MM/YYYY``.

        ``params``: parâmetros de índice, juros, multa e honorários. O exemplo
        do README mostra o conjunto completo usado para replicar o critério de referência.

    Resultado:
        ``ResultadoCalculo`` com:
        * ``memoria``: DataFrame detalhado por parcela;
        * ``resumo``: DataFrame com totais;
        * ``parametros``: parâmetros originais acrescidos da competência
          normalizada ``AAAA-MM``.
    """
    df = pd.DataFrame(parcelas).copy()
    faltantes = {"item", "data", "valor_singelo"} - set(df.columns)
    if faltantes:
        raise ValueError(f"Parcelas sem colunas obrigatórias: {sorted(faltantes)}")
    if "descricao" not in df.columns:
        df["descricao"] = ""
    df["_data_parcela"] = df["data"].apply(parse_data)

    cfg = CalculoParams.from_raw(params)
    tabelas = _precarregar_tabelas(df, cfg, params)

    memoria = pd.DataFrame([_linha_memoria(row, cfg, params, tabelas) for row in df.to_dict("records")])
    memoria = memoria.sort_values("item").reset_index(drop=True)

    # O art. 523 precisa ser calculado depois dos honorários informados,
    # porque o critério de referência aplica a multa/honorários legais sobre o subtotal já
    # acrescido desses honorários. Por isso, primeiro obtemos os honorários
    # comuns e só então enriquecemos a memória com os campos do art. 523.
    total_atualizado = moeda(memoria["valor_atualizado"].sum())
    total_comp = moeda(memoria["juros_compensatorios"].sum())
    total_mora = moeda(memoria["juros_moratorios"].sum())
    total_multa = _total_multa_resumo(memoria, params)
    _, honorarios_informados = _calcular_honorarios_informados(
        total_atualizado=total_atualizado,
        total_comp=total_comp,
        total_mora=total_mora,
        total_multa=total_multa,
        params=params,
    )
    memoria = _aplicar_art_523_na_memoria(
        memoria=memoria,
        cfg=cfg,
        honorarios_informados=honorarios_informados,
    )

    resumo = _montar_resumo(memoria, params, cfg)
    return ResultadoCalculo(memoria=memoria, resumo=resumo, parametros={**params, "competencia_atualizacao": cfg.competencia_atualizacao})

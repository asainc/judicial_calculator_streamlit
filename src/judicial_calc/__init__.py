from __future__ import annotations

from judicial_calc.core.types import ResultadoCalculo
from judicial_calc.data_sources.local_excel import available_indices, missing_indices
from judicial_calc.io.excel import salvar_resultado_excel
from judicial_calc.services.calculation_service import calcular_debitos
from judicial_calc.services.batch import calcular_debitos_em_lote

__all__ = [
    "ResultadoCalculo",
    "available_indices",
    "missing_indices",
    "calcular_debitos",
    "calcular_debitos_em_lote",
    "salvar_resultado_excel",
]

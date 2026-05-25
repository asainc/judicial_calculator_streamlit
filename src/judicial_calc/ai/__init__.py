"""Integrações de IA para leitura assistida de documentos judiciais."""
from __future__ import annotations

from judicial_calc.ai.document_extraction import (
    DEFAULT_DOCUMENT_ROLES,
    DEFAULT_EXTRACTION_AUDIT,
    DEFAULT_PARAMS,
    DEFAULT_PARCELAS,
    DocumentFile,
    build_extraction_schema,
    extract_calculation_input_from_files,
    extract_calculation_input_from_pdf,
    normalize_extracted_payload,
)

__all__ = [
    "DEFAULT_DOCUMENT_ROLES",
    "DEFAULT_EXTRACTION_AUDIT",
    "DEFAULT_PARAMS",
    "DEFAULT_PARCELAS",
    "DocumentFile",
    "build_extraction_schema",
    "extract_calculation_input_from_files",
    "extract_calculation_input_from_pdf",
    "normalize_extracted_payload",
]

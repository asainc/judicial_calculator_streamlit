"""Pequenos utilitários de formulário usados pela aplicação."""
from __future__ import annotations


def first_index(options: list[str], value: str) -> int:
    """Retorna índice de um valor em uma lista, ou zero quando ausente."""
    try:
        return options.index(value)
    except ValueError:
        return 0

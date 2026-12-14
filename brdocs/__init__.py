"""brdocs: decodificação e validação de documentos fiscais brasileiros."""

from .chave import (
    calcular_dv_chave,
    decodificar_chave,
    formatar_chave,
    montar_chave,
    normalizar_chave,
)
from .documentos import (
    calcular_dv_cnpj,
    cnpj_valido,
    cpf_valido,
    formatar_cnpj,
    validar_cnpj,
)
from .enriquecimento import EnriquecedorCNPJ

__version__ = "1.2.0"

__all__ = [
    "EnriquecedorCNPJ",
    "calcular_dv_chave",
    "calcular_dv_cnpj",
    "cnpj_valido",
    "cpf_valido",
    "decodificar_chave",
    "formatar_chave",
    "formatar_cnpj",
    "montar_chave",
    "normalizar_chave",
    "validar_cnpj",
]

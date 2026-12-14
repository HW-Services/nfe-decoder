"""Validação de CNPJ (numérico e alfanumérico) e CPF.

O CNPJ alfanumérico (IN RFB 2.229/2024) tem 12 posições alfanuméricas e
2 dígitos verificadores numéricos. O dígito é calculado pelo módulo 11,
usando para cada caractere o valor ASCII menos 48. Para CNPJs só com
números, o resultado é idêntico ao cálculo tradicional.
"""

from __future__ import annotations

import re

_CNPJ_RE = re.compile(r"^[0-9A-Z]{12}[0-9]{2}$")
_CPF_RE = re.compile(r"^[0-9]{11}$")

_PESOS_CNPJ_1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
_PESOS_CNPJ_2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]


def valor_caractere(c: str) -> int:
    """Valor de um caractere no módulo 11 dos DF-e: código ASCII menos 48."""
    return ord(c) - 48


def limpar(texto: str) -> str:
    """Remove pontuação e espaços e converte para maiúsculas."""
    return re.sub(r"[^0-9A-Za-z]", "", texto or "").upper()


def _dv_cnpj(base: str, pesos: list[int]) -> int:
    soma = sum(valor_caractere(c) * p for c, p in zip(base, pesos))
    resto = soma % 11
    return 0 if resto < 2 else 11 - resto


def calcular_dv_cnpj(base12: str) -> str:
    """Devolve os 2 dígitos verificadores para as 12 primeiras posições."""
    base12 = limpar(base12)
    if not re.fullmatch(r"[0-9A-Z]{12}", base12):
        raise ValueError("A base do CNPJ precisa ter 12 caracteres alfanuméricos")
    d1 = _dv_cnpj(base12, _PESOS_CNPJ_1)
    d2 = _dv_cnpj(base12 + str(d1), _PESOS_CNPJ_2)
    return f"{d1}{d2}"


def cnpj_valido(cnpj: str) -> bool:
    cnpj = limpar(cnpj)
    if not _CNPJ_RE.fullmatch(cnpj):
        return False
    if len(set(cnpj)) == 1:  # 00000000000000, 11111111111111...
        return False
    return calcular_dv_cnpj(cnpj[:12]) == cnpj[12:]


def cnpj_alfanumerico(cnpj: str) -> bool:
    return any(c.isalpha() for c in limpar(cnpj))


def formatar_cnpj(cnpj: str) -> str:
    c = limpar(cnpj)
    if len(c) != 14:
        return c
    return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}"


def cpf_valido(cpf: str) -> bool:
    cpf = limpar(cpf)
    if not _CPF_RE.fullmatch(cpf) or len(set(cpf)) == 1:
        return False
    for tamanho in (9, 10):
        soma = sum(int(cpf[i]) * (tamanho + 1 - i) for i in range(tamanho))
        dv = (soma * 10) % 11 % 10
        if dv != int(cpf[tamanho]):
            return False
    return True


def formatar_cpf(cpf: str) -> str:
    c = limpar(cpf)
    if len(c) != 11:
        return c
    return f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}"


def mascarar_cpf(cpf: str) -> str:
    """CPF é dado pessoal (LGPD): devolvemos só os dígitos do meio."""
    c = limpar(cpf)
    if len(c) != 11:
        return "***"
    return f"***.{c[3:6]}.{c[6:9]}-**"


def validar_cnpj(cnpj: str) -> dict:
    """Resultado detalhado, usado pela API e pelo actor."""
    c = limpar(cnpj)
    resultado = {
        "entrada": cnpj,
        "cnpj": c,
        "formatado": formatar_cnpj(c),
        "valido": False,
        "alfanumerico": cnpj_alfanumerico(c),
        "erro": None,
    }
    if not _CNPJ_RE.fullmatch(c):
        resultado["erro"] = (
            "Formato inválido: são 14 caracteres, os 12 primeiros letras ou números "
            "e os 2 últimos números"
        )
    elif len(set(c)) == 1:
        resultado["erro"] = "Sequência repetida não é um CNPJ válido"
    elif not cnpj_valido(c):
        resultado["erro"] = f"Dígito verificador incorreto (esperado {calcular_dv_cnpj(c[:12])})"
    else:
        resultado["valido"] = True
    return resultado

"""Decodificação e validação da chave de acesso de documentos fiscais eletrônicos.

Layout padrão (NF-e, NFC-e, CT-e, MDF-e, NF3e, NFCom, BP-e), 44 posições:

    posições  campo
    01-02     cUF     código IBGE da UF do emitente
    03-06     AAMM    ano e mês de emissão
    07-20     CNPJ    CNPJ do emitente (ou "000" + CPF)
    21-22     mod     modelo do documento
    23-25     serie   série
    26-34     nNF     número do documento
    35        tpEmis  tipo de emissão
    36-43     cNF     código numérico
    44        cDV     dígito verificador

O CF-e SAT (modelo 59) usa outro desenho depois do modelo:
número de série do SAT (9), número do cupom (6), código numérico (6), DV (1).

Desde a NT Conjunta 2025.001 as posições 07-18 podem conter letras
(CNPJ alfanumérico) e o DV da chave usa ASCII - 48 para cada caractere.
"""

from __future__ import annotations

import re
from datetime import date

from .documentos import (
    cnpj_alfanumerico,
    cnpj_valido,
    cpf_valido,
    formatar_cnpj,
    mascarar_cpf,
    valor_caractere,
)
from .tabelas import MODELOS, TIPOS_EMISSAO, UFS

# 6 números, 12 alfanuméricos (base do CNPJ), 26 números
CHAVE_RE = re.compile(r"[0-9]{6}[0-9A-Z]{12}[0-9]{26}")
_PREFIXOS = ("NFCOM", "MDFE", "NF3E", "GTVE", "NFE", "CTE", "CFE", "BPE")

ANO_INICIO_NFE = 2006


def calcular_dv_chave(chave43: str) -> int:
    """Módulo 11 com pesos de 2 a 9, da direita para a esquerda."""
    if len(chave43) != 43:
        raise ValueError("O cálculo do DV usa as 43 primeiras posições da chave")
    soma = 0
    peso = 2
    for c in reversed(chave43):
        soma += valor_caractere(c) * peso
        peso = 2 if peso == 9 else peso + 1
    resto = soma % 11
    return 0 if resto < 2 else 11 - resto


def normalizar_chave(texto: str) -> str | None:
    """Extrai a chave de 44 posições de textos comuns.

    Aceita a chave pura, com espaços ou pontos, com prefixo do XML
    (ex.: "NFe3519..."), ou dentro da URL do QR Code da NFC-e.
    """
    if not texto:
        return None
    bruto = texto.upper()
    for token in re.split(r"[|?&=/\s]+", bruto):
        t = re.sub(r"[.\-]", "", token)
        for prefixo in _PREFIXOS:
            if t.startswith(prefixo) and len(t) == 44 + len(prefixo):
                t = t[len(prefixo):]
                break
        if CHAVE_RE.fullmatch(t):
            return t
    # Chave digitada em blocos separados por espaço ou pontuação
    compacto = re.sub(r"[^0-9A-Z]", "", bruto)
    for prefixo in _PREFIXOS:
        if compacto.startswith(prefixo) and len(compacto) == 44 + len(prefixo):
            compacto = compacto[len(prefixo):]
            break
    if CHAVE_RE.fullmatch(compacto):
        return compacto
    return None


def formatar_chave(chave: str) -> str:
    return " ".join(chave[i:i + 4] for i in range(0, 44, 4))


def _emitente(campo: str) -> dict:
    """Identifica se o campo de 14 posições traz um CNPJ ou um CPF."""
    if cnpj_valido(campo):
        return {
            "tipo": "CNPJ",
            "documento": campo,
            "formatado": formatar_cnpj(campo),
            "documento_valido": True,
            "alfanumerico": cnpj_alfanumerico(campo),
        }
    if campo.startswith("000") and cpf_valido(campo[3:]):
        # Produtor rural e outros emitentes pessoa física. CPF é dado
        # pessoal, então não o devolvemos completo.
        return {
            "tipo": "CPF",
            "documento": None,
            "formatado": mascarar_cpf(campo[3:]),
            "documento_valido": True,
            "alfanumerico": False,
        }
    return {
        "tipo": "CNPJ",
        "documento": campo,
        "formatado": formatar_cnpj(campo),
        "documento_valido": False,
        "alfanumerico": cnpj_alfanumerico(campo),
    }


def decodificar_chave(entrada: str, hoje: date | None = None) -> dict:
    """Decodifica e valida uma chave de acesso.

    Sempre devolve um dicionário: `valida` diz se a chave passou nas
    checagens, `erros` lista o que a invalida e `avisos` lista pontos
    estranhos que não a invalidam.
    """
    hoje = hoje or date.today()
    chave = normalizar_chave(entrada)
    resultado: dict = {
        "entrada": entrada,
        "chave": chave,
        "valida": False,
        "erros": [],
        "avisos": [],
    }

    if chave is None:
        limpo = re.sub(r"[^0-9A-Za-z]", "", entrada or "")
        if len(limpo) != 44:
            resultado["erros"].append(
                f"A chave precisa ter 44 posições; a entrada tem {len(limpo)}"
            )
        else:
            resultado["erros"].append(
                "Formato inválido: só as posições 7 a 18 (base do CNPJ) podem ter letras"
            )
        return resultado

    erros: list[str] = resultado["erros"]
    avisos: list[str] = resultado["avisos"]

    c_uf, aamm, emit, mod = chave[0:2], chave[2:6], chave[6:20], chave[20:22]
    dv_informado = int(chave[43])
    dv_calculado = calcular_dv_chave(chave[:43])

    # UF
    if c_uf in UFS:
        sigla, nome = UFS[c_uf]
        uf = {"codigo": c_uf, "sigla": sigla, "nome": nome}
    else:
        uf = {"codigo": c_uf, "sigla": None, "nome": None}
        erros.append(f"Código de UF inexistente: {c_uf}")

    # Ano e mês
    ano, mes = 2000 + int(aamm[:2]), int(aamm[2:])
    emissao = {"ano": ano, "mes": mes, "ano_mes": f"{ano:04d}-{mes:02d}"}
    if not 1 <= mes <= 12:
        erros.append(f"Mês de emissão inválido: {mes:02d}")
        emissao["ano_mes"] = None
    else:
        if (ano, mes) > (hoje.year, hoje.month):
            erros.append(f"Mês de emissão no futuro: {emissao['ano_mes']}")
        if ano < ANO_INICIO_NFE:
            avisos.append(f"Emissão anterior a {ANO_INICIO_NFE}, quando os DF-e começaram")

    # Modelo
    if mod in MODELOS:
        sigla_mod, desc_mod = MODELOS[mod]
        modelo = {"codigo": mod, "sigla": sigla_mod, "descricao": desc_mod}
    else:
        modelo = {"codigo": mod, "sigla": None, "descricao": None}
        avisos.append(f"Modelo de documento desconhecido: {mod}")

    emitente = _emitente(emit)
    if not emitente["documento_valido"]:
        erros.append("O CNPJ do emitente tem dígito verificador incorreto")

    if dv_informado != dv_calculado:
        erros.append(
            f"Dígito verificador da chave incorreto: informado {dv_informado}, "
            f"esperado {dv_calculado}"
        )

    resultado.update(
        {
            "chave_formatada": formatar_chave(chave),
            "uf": uf,
            "emissao": emissao,
            "emitente": emitente,
            "modelo": modelo,
            "digito_verificador": {
                "informado": dv_informado,
                "calculado": dv_calculado,
                "correto": dv_informado == dv_calculado,
            },
        }
    )

    if mod == "59":
        resultado.update(
            {
                "serie": None,
                "numero": int(chave[31:37]),
                "numero_serie_sat": chave[22:31],
                "tipo_emissao": None,
                "codigo_numerico": chave[37:43],
            }
        )
    else:
        tp = chave[34]
        resultado.update(
            {
                "serie": int(chave[22:25]),
                "numero": int(chave[25:34]),
                "tipo_emissao": {"codigo": tp, "descricao": TIPOS_EMISSAO.get(tp)},
                "codigo_numerico": chave[35:43],
            }
        )
        if tp not in TIPOS_EMISSAO:
            avisos.append(f"Tipo de emissão desconhecido: {tp}")
        if int(chave[25:34]) == 0:
            erros.append("Número do documento igual a zero")

    resultado["valida"] = not erros
    return resultado


def montar_chave(
    c_uf: str,
    aamm: str,
    cnpj: str,
    modelo: str,
    serie: int,
    numero: int,
    tipo_emissao: str,
    codigo_numerico: str,
) -> str:
    """Monta uma chave com o DV correto. Útil para testes e para emissores."""
    base = (
        f"{c_uf:0>2}{aamm:0>4}{cnpj.upper():0>14}{modelo:0>2}"
        f"{serie:03d}{numero:09d}{tipo_emissao}{codigo_numerico:0>8}"
    )
    if len(base) != 43:
        raise ValueError("Campos com tamanho errado")
    return base + str(calcular_dv_chave(base))

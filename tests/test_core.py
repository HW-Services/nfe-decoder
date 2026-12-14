from datetime import date

import httpx
import pytest

from brdocs import (
    EnriquecedorCNPJ,
    calcular_dv_chave,
    calcular_dv_cnpj,
    cnpj_valido,
    cpf_valido,
    decodificar_chave,
    montar_chave,
    normalizar_chave,
    validar_cnpj,
)

HOJE = date(2026, 12, 14)
CHAVE_SP = montar_chave("35", "2611", "33000167000101", "55", 1, 123456, "1", "12345678")
CHAVE_ALFA = montar_chave("43", "2605", "12ABC34501DE35", "57", 2, 99, "1", "00000001")


# --- Exemplos oficiais -----------------------------------------------------

def test_dv_chave_exemplo_do_manual_da_nfe():
    # Exemplo do Manual de Orientação do Contribuinte: DV = 5
    assert calcular_dv_chave("5206043300991100250655012000000780026730161") == 5


def test_dv_cnpj_alfanumerico_exemplo_da_receita():
    # Exemplo da Receita Federal: 12.ABC.345/01DE-35
    assert calcular_dv_cnpj("12ABC34501DE") == "35"
    assert cnpj_valido("12.ABC.345/01DE-35")


# --- CNPJ e CPF -----------------------------------------------------------

@pytest.mark.parametrize("cnpj", ["33.000.167/0001-01", "00000000000191", "12ABC34501DE35"])
def test_cnpjs_validos(cnpj):
    assert cnpj_valido(cnpj)


@pytest.mark.parametrize("cnpj", ["33000167000102", "11111111111111", "123", "12ABC34501DE3A"])
def test_cnpjs_invalidos(cnpj):
    assert not cnpj_valido(cnpj)


def test_validar_cnpj_explica_o_erro():
    r = validar_cnpj("33000167000102")
    assert not r["valido"] and "esperado 01" in r["erro"]


def test_cpf():
    assert cpf_valido("529.982.247-25")
    assert not cpf_valido("529.982.247-24")
    assert not cpf_valido("00000000000")


# --- Normalização da entrada ---------------------------------------------

@pytest.mark.parametrize(
    "texto",
    [
        CHAVE_SP,
        "NFe" + CHAVE_SP,
        " ".join(CHAVE_SP[i:i + 4] for i in range(0, 44, 4)),
        f"https://www.nfce.fazenda.sp.gov.br/qrcode?p={CHAVE_SP}|2|1|1|ABCDEF",
        CHAVE_SP.lower(),
    ],
)
def test_normalizar_formatos_comuns(texto):
    assert normalizar_chave(texto) == CHAVE_SP


def test_letra_fora_da_base_do_cnpj_e_rejeitada():
    chave = CHAVE_SP[:30] + "A" + CHAVE_SP[31:]
    assert normalizar_chave(chave) is None


# --- Decodificação --------------------------------------------------------

def test_decodifica_nfe():
    r = decodificar_chave(CHAVE_SP, hoje=HOJE)
    assert r["valida"], r["erros"]
    assert r["uf"]["sigla"] == "SP"
    assert r["emissao"]["ano_mes"] == "2026-11"
    assert r["emitente"]["formatado"] == "33.000.167/0001-01"
    assert r["modelo"]["sigla"] == "NF-e"
    assert (r["serie"], r["numero"]) == (1, 123456)
    assert r["tipo_emissao"]["descricao"] == "Normal"
    assert r["codigo_numerico"] == "12345678"


def test_decodifica_chave_com_cnpj_alfanumerico():
    r = decodificar_chave(CHAVE_ALFA, hoje=HOJE)
    assert r["valida"], r["erros"]
    assert r["emitente"]["alfanumerico"] is True
    assert r["emitente"]["formatado"] == "12.ABC.345/01DE-35"
    assert r["modelo"]["sigla"] == "CT-e"
    assert r["uf"]["sigla"] == "RS"


def test_dv_errado():
    errada = CHAVE_SP[:-1] + str((int(CHAVE_SP[-1]) + 1) % 10)
    r = decodificar_chave(errada, hoje=HOJE)
    assert not r["valida"]
    assert any("Dígito verificador da chave" in e for e in r["erros"])


def test_uf_inexistente_e_mes_invalido():
    chave = montar_chave("99", "2613", "33000167000101", "55", 1, 1, "1", "1")
    r = decodificar_chave(chave, hoje=HOJE)
    assert not r["valida"]
    assert any("UF" in e for e in r["erros"])
    assert any("Mês" in e for e in r["erros"])


def test_mes_no_futuro():
    chave = montar_chave("35", "2701", "33000167000101", "55", 1, 1, "1", "1")
    r = decodificar_chave(chave, hoje=HOJE)
    assert any("futuro" in e for e in r["erros"])


def test_emitente_cpf_e_mascarado():
    chave = montar_chave("31", "2603", "00052998224725", "55", 1, 10, "1", "1")
    r = decodificar_chave(chave, hoje=HOJE)
    assert r["valida"], r["erros"]
    assert r["emitente"]["tipo"] == "CPF"
    assert r["emitente"]["documento"] is None
    assert "529" not in r["emitente"]["formatado"]


def test_cfe_sat_usa_layout_proprio():
    base = "35" "2610" "33000167000101" "59" "900001234" "000321" "123456"
    chave = base + str(calcular_dv_chave(base))
    r = decodificar_chave(chave, hoje=HOJE)
    assert r["valida"], r["erros"]
    assert r["numero_serie_sat"] == "900001234"
    assert r["numero"] == 321


def test_entrada_curta():
    r = decodificar_chave("123")
    assert not r["valida"] and "44 posições" in r["erros"][0]


# --- Enriquecimento -------------------------------------------------------

async def test_enriquecimento_resume_e_usa_cache():
    chamadas = []

    def responder(request: httpx.Request) -> httpx.Response:
        chamadas.append(request.url.path)
        if request.url.path.endswith("33000167000101"):
            return httpx.Response(200, json={
                "razao_social": "PETROLEO BRASILEIRO S A PETROBRAS",
                "descricao_situacao_cadastral": "ATIVA",
                "cnae_fiscal": 600001,
                "uf": "RJ",
                "qsa": [{"nome_socio": "NAO DEVE APARECER"}],
                "ddd_telefone_1": "2100000000",
            })
        return httpx.Response(404)

    cliente = httpx.AsyncClient(transport=httpx.MockTransport(responder))
    async with EnriquecedorCNPJ(cliente=cliente) as enr:
        ok = await enr.consultar("33000167000101")
        await enr.consultar("33000167000101")
        nao = await enr.consultar("00000000000191")
    await cliente.aclose()

    assert ok["status"] == "ok"
    assert ok["dados"]["razao_social"].startswith("PETROLEO")
    assert "qsa" not in ok["dados"] and "ddd_telefone_1" not in ok["dados"]
    assert nao["status"] == "nao_encontrado"
    # 1 consulta para o CNPJ achado (a repetição veio do cache) + 2 fontes para o não achado
    assert len(chamadas) == 3


async def test_usa_a_fonte_reserva_quando_a_brasilapi_bloqueia():
    def responder(request: httpx.Request) -> httpx.Response:
        if request.url.host == "brasilapi.com.br":
            return httpx.Response(403)
        return httpx.Response(200, json={"razao_social": "EMPRESA RESERVA", "uf": "SP"})

    cliente = httpx.AsyncClient(transport=httpx.MockTransport(responder))
    async with EnriquecedorCNPJ(cliente=cliente) as enr:
        r = await enr.consultar("33000167000101")
    await cliente.aclose()
    assert r["status"] == "ok"
    assert r["fonte"] == "minhareceita"
    assert r["dados"]["razao_social"] == "EMPRESA RESERVA"


async def test_erro_explica_o_que_falhou_em_cada_fonte():
    def responder(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403 if request.url.host == "brasilapi.com.br" else 503)

    cliente = httpx.AsyncClient(transport=httpx.MockTransport(responder))
    async with EnriquecedorCNPJ(cliente=cliente, tentativas=1) as enr:
        r = await enr.consultar("33000167000101")
    await cliente.aclose()
    assert r["status"] == "erro"
    assert "brasilapi: HTTP 403" in r["erro"] and "minhareceita: HTTP 503" in r["erro"]

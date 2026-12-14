import pytest
from fastapi.testclient import TestClient

from api.app import app
from brdocs import montar_chave

CHAVE = montar_chave("35", "2611", "33000167000101", "55", 1, 123456, "1", "12345678")


class EnriquecedorFalso:
    async def consultar(self, cnpj):
        return {"status": "ok", "dados": {"razao_social": f"EMPRESA {cnpj}"}}

    async def fechar(self):
        pass


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.delenv("RAPIDAPI_PROXY_SECRET", raising=False)
    with TestClient(app) as c:
        app.state.enriquecedor = EnriquecedorFalso()
        yield c


def test_decodificar(cliente):
    r = cliente.get("/v1/nfe", params={"chave": CHAVE})
    assert r.status_code == 200
    assert r.json()["valida"] is True
    assert "empresa" not in r.json()


def test_decodificar_com_empresa(cliente):
    r = cliente.get("/v1/nfe", params={"chave": CHAVE, "enriquecer": True})
    assert r.json()["empresa"]["razao_social"] == "EMPRESA 33000167000101"


def test_lote(cliente):
    r = cliente.post("/v1/nfe/lote", json={"chaves": [CHAVE, "123"]})
    corpo = r.json()
    assert (corpo["total"], corpo["validas"]) == (2, 1)


def test_lote_acima_do_limite(cliente):
    r = cliente.post("/v1/nfe/lote", json={"chaves": [CHAVE] * 101})
    assert r.status_code == 422


def test_cnpj(cliente):
    r = cliente.get("/v1/cnpj/validar", params={"cnpj": "12.ABC.345/01DE-35"})
    assert r.json()["valido"] is True
    r = cliente.get("/v1/cnpj", params={"cnpj": "33.000.167/0001-01"}).json()
    assert r["valido"] and r["empresa"]["razao_social"]


def test_segredo_da_rapidapi(monkeypatch):
    monkeypatch.setenv("RAPIDAPI_PROXY_SECRET", "segredo123")
    with TestClient(app) as c:
        assert c.get("/v1/nfe", params={"chave": CHAVE}).status_code == 403
        ok = c.get("/v1/nfe", params={"chave": CHAVE}, headers={"X-RapidAPI-Proxy-Secret": "segredo123"})
        assert ok.status_code == 200
        assert c.get("/health").status_code == 200

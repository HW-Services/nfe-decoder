"""Enriquecimento do CNPJ do emitente com dados públicos da BrasilAPI.

Devolvemos só dados cadastrais da empresa. Ficam de fora o quadro de
sócios, e-mail e telefone, que podem ser dados pessoais (no caso de MEI,
por exemplo), para manter o produto alinhado à LGPD.
"""

from __future__ import annotations

import asyncio

import httpx

BRASILAPI_URL = "https://brasilapi.com.br/api/cnpj/v1/{cnpj}"
USER_AGENT = "hw-brdocs/1.0 (+https://www.hwtechnology.com.br)"


def _resumir(dados: dict) -> dict:
    return {
        "razao_social": dados.get("razao_social"),
        "nome_fantasia": dados.get("nome_fantasia") or None,
        "situacao_cadastral": dados.get("descricao_situacao_cadastral"),
        "data_situacao_cadastral": dados.get("data_situacao_cadastral"),
        "data_inicio_atividade": dados.get("data_inicio_atividade"),
        "natureza_juridica": dados.get("natureza_juridica"),
        "porte": dados.get("porte"),
        "cnae_principal": {
            "codigo": dados.get("cnae_fiscal"),
            "descricao": dados.get("cnae_fiscal_descricao"),
        },
        "municipio": dados.get("municipio"),
        "uf": dados.get("uf"),
        "cep": dados.get("cep"),
        "opcao_simples": dados.get("opcao_pelo_simples"),
        "opcao_mei": dados.get("opcao_pelo_mei"),
    }


class EnriquecedorCNPJ:
    """Consulta a BrasilAPI com cache, limite de concorrência e novas tentativas."""

    def __init__(
        self,
        cliente: httpx.AsyncClient | None = None,
        concorrencia: int = 3,
        tentativas: int = 3,
        timeout: float = 15.0,
    ) -> None:
        self._cliente = cliente or httpx.AsyncClient(
            timeout=timeout, headers={"User-Agent": USER_AGENT}
        )
        self._proprio_cliente = cliente is None
        self._sem = asyncio.Semaphore(concorrencia)
        self._tentativas = tentativas
        self._cache: dict[str, dict] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def fechar(self) -> None:
        if self._proprio_cliente:
            await self._cliente.aclose()

    async def __aenter__(self) -> "EnriquecedorCNPJ":
        return self

    async def __aexit__(self, *exc) -> None:
        await self.fechar()

    async def consultar(self, cnpj: str) -> dict:
        """Sempre devolve {"status": ..., "dados": ...}.

        status: "ok", "nao_encontrado" ou "erro".
        """
        lock = self._locks.setdefault(cnpj, asyncio.Lock())
        async with lock:
            if cnpj in self._cache:
                return self._cache[cnpj]
            resultado = await self._buscar(cnpj)
            if resultado["status"] != "erro":
                self._cache[cnpj] = resultado
            return resultado

    async def _buscar(self, cnpj: str) -> dict:
        ultimo_erro = "sem resposta"
        for tentativa in range(self._tentativas):
            try:
                async with self._sem:
                    r = await self._cliente.get(BRASILAPI_URL.format(cnpj=cnpj))
                if r.status_code == 200:
                    return {"status": "ok", "dados": _resumir(r.json())}
                if r.status_code in (400, 404):
                    return {"status": "nao_encontrado", "dados": None}
                ultimo_erro = f"HTTP {r.status_code}"
            except (httpx.HTTPError, ValueError) as e:
                ultimo_erro = type(e).__name__
            await asyncio.sleep(1.5 * (2 ** tentativa))
        return {"status": "erro", "dados": None, "erro": ultimo_erro}

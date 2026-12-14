"""Enriquecimento do CNPJ do emitente com dados públicos da Receita Federal,
consultados na BrasilAPI e, se ela falhar, na Minha Receita.

Devolvemos só dados cadastrais da empresa. Ficam de fora o quadro de
sócios, e-mail e telefone, que podem ser dados pessoais (no caso de MEI,
por exemplo), para manter o produto alinhado à LGPD.
"""

from __future__ import annotations

import asyncio
import logging

import httpx

logger = logging.getLogger(__name__)

# As duas fontes devolvem os mesmos nomes de campo (dados abertos da Receita)
FONTES: list[tuple[str, str]] = [
    ("brasilapi", "https://brasilapi.com.br/api/cnpj/v1/{cnpj}"),
    ("minhareceita", "https://minhareceita.org/{cnpj}"),
]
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
        tentativas: int = 2,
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
        """Tenta cada fonte na ordem; a primeira que responder vence."""
        erros: list[str] = []
        nao_encontrado = False
        for nome, url in FONTES:
            resultado = await self._buscar_em(nome, url.format(cnpj=cnpj))
            if resultado["status"] == "ok":
                return resultado
            if resultado["status"] == "nao_encontrado":
                nao_encontrado = True
            else:
                erros.append(f"{nome}: {resultado['erro']}")
        if nao_encontrado and not erros:
            return {"status": "nao_encontrado", "dados": None}
        if nao_encontrado:
            # Uma fonte não achou e outra falhou: não dá para afirmar nada
            erros.append("CNPJ não encontrado em pelo menos uma fonte")
        logger.warning("Falha ao enriquecer CNPJ %s: %s", cnpj, "; ".join(erros))
        return {"status": "erro", "dados": None, "erro": "; ".join(erros)}

    async def _buscar_em(self, nome: str, url: str) -> dict:
        ultimo_erro = "sem resposta"
        for tentativa in range(self._tentativas):
            try:
                async with self._sem:
                    r = await self._cliente.get(url)
                if r.status_code == 200:
                    dados = r.json()
                    if dados.get("razao_social"):
                        return {"status": "ok", "dados": _resumir(dados), "fonte": nome}
                    ultimo_erro = "resposta sem razão social"
                elif r.status_code in (400, 404):
                    return {"status": "nao_encontrado", "dados": None}
                else:
                    ultimo_erro = f"HTTP {r.status_code}"
                    if r.status_code in (401, 403):
                        break  # bloqueio: tentar de novo não adianta
            except (httpx.HTTPError, ValueError) as e:
                ultimo_erro = type(e).__name__
            if tentativa < self._tentativas - 1:
                await asyncio.sleep(1.5 * (2 ** tentativa))
        return {"status": "erro", "dados": None, "erro": ultimo_erro}

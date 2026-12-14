"""API HTTP do decodificador, pronta para listar na RapidAPI.

A RapidAPI envia em toda requisição o cabeçalho X-RapidAPI-Proxy-Secret.
Com a variável RAPIDAPI_PROXY_SECRET definida, qualquer chamada sem esse
segredo é recusada: ninguém usa a API sem passar (e pagar) pela RapidAPI.
"""

from __future__ import annotations

import hmac
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from brdocs import EnriquecedorCNPJ, __version__, decodificar_chave, validar_cnpj

LIMITE_LOTE = 100
ROTAS_PUBLICAS = {"/health", "/docs", "/openapi.json", "/redoc"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.enriquecedor = EnriquecedorCNPJ(tentativas=2)
    yield
    await app.state.enriquecedor.fechar()


app = FastAPI(
    title="Brazil Fiscal Documents API",
    description=(
        "Decode and validate Brazilian electronic invoice access keys (NF-e, NFC-e, "
        "CT-e, MDF-e, CF-e SAT) and CNPJs, including the alphanumeric CNPJ, with "
        "optional public company data for the issuer."
    ),
    version=__version__,
    lifespan=lifespan,
)


@app.middleware("http")
async def exigir_segredo_rapidapi(request: Request, call_next):
    segredo = os.environ.get("RAPIDAPI_PROXY_SECRET")
    if segredo and request.url.path not in ROTAS_PUBLICAS:
        recebido = request.headers.get("X-RapidAPI-Proxy-Secret", "")
        if not hmac.compare_digest(recebido.encode(), segredo.encode()):
            return JSONResponse(status_code=403, content={"erro": "Acesso permitido só pela RapidAPI"})
    return await call_next(request)


async def _anexar_empresa(resultado: dict) -> dict:
    emitente = resultado.get("emitente") or {}
    if resultado.get("valida") and emitente.get("tipo") == "CNPJ":
        consulta = await app.state.enriquecedor.consultar(emitente["documento"])
        resultado["empresa"] = consulta["dados"]
        resultado["enriquecimento"] = consulta["status"]
    return resultado


@app.get("/health", include_in_schema=False)
async def health():
    return {"status": "ok", "versao": __version__}


@app.get("/v1/nfe", summary="Decode and validate one access key")
async def decodificar(
    chave: str = Query(..., description="44-character access key. Spaces, dots, the XML prefix and QR Code URLs are accepted."),
    enriquecer: bool = Query(False, description="Add public company data for the issuer CNPJ"),
):
    resultado = decodificar_chave(chave)
    if enriquecer:
        resultado = await _anexar_empresa(resultado)
    return resultado


class Lote(BaseModel):
    chaves: list[str] = Field(..., min_length=1, max_length=LIMITE_LOTE)
    enriquecer: bool = False


@app.post("/v1/nfe/lote", summary=f"Decode and validate up to {LIMITE_LOTE} access keys")
async def decodificar_lote(lote: Lote):
    resultados = [decodificar_chave(c) for c in lote.chaves]
    if lote.enriquecer:
        resultados = [await _anexar_empresa(r) for r in resultados]
    return {
        "total": len(resultados),
        "validas": sum(r["valida"] for r in resultados),
        "resultados": resultados,
    }


@app.get("/v1/cnpj/validar", summary="Validate a CNPJ (numeric or alphanumeric)")
async def cnpj_validar(cnpj: str = Query(..., description="CNPJ with or without punctuation")):
    return validar_cnpj(cnpj)


@app.get("/v1/cnpj", summary="Validate a CNPJ and return public company data")
async def cnpj_consultar(cnpj: str = Query(..., description="CNPJ with or without punctuation")):
    resultado = validar_cnpj(cnpj)
    if resultado["valido"]:
        consulta = await app.state.enriquecedor.consultar(resultado["cnpj"])
        resultado["empresa"] = consulta["dados"]
        resultado["enriquecimento"] = consulta["status"]
    return resultado

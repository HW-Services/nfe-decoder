"""Actor da Apify: decodifica e valida chaves de acesso de DF-e brasileiros.

Eventos cobrados (pay per event), configurados no Apify Console:
    apify-actor-start           sintético: início da execução
    apify-default-dataset-item  sintético: cada chave entregue no dataset
    cnpj-enriquecido            cada CNPJ distinto enriquecido com a BrasilAPI
"""

from __future__ import annotations

import asyncio

from apify import Actor

from brdocs import EnriquecedorCNPJ, decodificar_chave, normalizar_chave

EVENTO_CNPJ = "cnpj-enriquecido"
TAMANHO_LOTE = 50
LIMITE_ENTRADAS = 100_000


def coletar_entradas(entrada: dict) -> list[str]:
    """Junta a lista de chaves e o texto livre, sem repetir e na ordem."""
    itens: list[str] = [str(c) for c in entrada.get("chaves") or [] if str(c).strip()]
    texto = entrada.get("textoComChaves") or ""
    itens += [linha for linha in texto.splitlines() if linha.strip()]
    vistos: set[str] = set()
    unicos: list[str] = []
    for item in itens:
        texto_item = item.strip()
        # A mesma chave escrita de jeitos diferentes conta uma vez só
        identidade = normalizar_chave(texto_item) or texto_item
        if identidade not in vistos:
            vistos.add(identidade)
            unicos.append(texto_item)
    return unicos


def campos_planos(r: dict) -> dict:
    """Campos de primeiro nível para a tabela da Apify e para exportar em CSV/Excel."""
    uf = r.get("uf") or {}
    modelo = r.get("modelo") or {}
    emitente = r.get("emitente") or {}
    empresa = r.get("empresa") or {}
    return {
        "uf_sigla": uf.get("sigla"),
        "ano_mes_emissao": (r.get("emissao") or {}).get("ano_mes"),
        "modelo_sigla": modelo.get("sigla"),
        "emitente_documento": emitente.get("formatado"),
        "razao_social": empresa.get("razao_social"),
        "situacao_cadastral": empresa.get("situacao_cadastral"),
    }


async def main() -> None:
    async with Actor:
        entrada = await Actor.get_input() or {}
        entradas = coletar_entradas(entrada)
        enriquecer = bool(entrada.get("enriquecerCnpj", True))
        so_validas = bool(entrada.get("apenasValidas", False))

        if not entradas:
            await Actor.fail(status_message="Nenhuma chave informada. Preencha 'chaves' ou 'textoComChaves'.")
            return
        if len(entradas) > LIMITE_ENTRADAS:
            Actor.log.warning(f"Recebidas {len(entradas)} entradas; processando as primeiras {LIMITE_ENTRADAS}.")
            entradas = entradas[:LIMITE_ENTRADAS]

        Actor.log.info(f"Processando {len(entradas)} chave(s). Enriquecer CNPJ: {enriquecer}.")
        resumo = {"recebidas": len(entradas), "entregues": 0, "validas": 0, "invalidas": 0,
                  "cnpjs_enriquecidos": 0, "parou_no_limite_de_gasto": False}
        cnpjs_cobrados: set[str] = set()
        parar = False

        async with EnriquecedorCNPJ() as enriquecedor:
            for inicio in range(0, len(entradas), TAMANHO_LOTE):
                lote = [decodificar_chave(e) for e in entradas[inicio:inicio + TAMANHO_LOTE]]

                consultas: dict[str, dict] = {}
                if enriquecer:
                    cnpjs = {
                        r["emitente"]["documento"]
                        for r in lote
                        if r["valida"] and r["emitente"]["tipo"] == "CNPJ"
                    }
                    respostas = await asyncio.gather(*(enriquecedor.consultar(c) for c in cnpjs))
                    consultas = dict(zip(cnpjs, respostas))

                for r in lote:
                    if so_validas and not r["valida"]:
                        resumo["invalidas"] += 1
                        continue

                    cnpj = (r.get("emitente") or {}).get("documento")
                    if r["valida"] and cnpj in consultas:
                        consulta = consultas[cnpj]
                        if consulta["status"] == "ok" and cnpj not in cnpjs_cobrados:
                            cobranca = await Actor.charge(event_name=EVENTO_CNPJ)
                            # Sem preço por evento configurado (actor ainda não
                            # monetizado, ou rodado pelo dono) o SDK devolve
                            # charged_count == 0 sem limite atingido: os dados
                            # devem ser entregues. Só o limite de gasto os bloqueia.
                            if cobranca.charged_count > 0 or not cobranca.event_charge_limit_reached:
                                cnpjs_cobrados.add(cnpj)
                                resumo["cnpjs_enriquecidos"] += 1
                        if consulta["status"] == "ok" and cnpj in cnpjs_cobrados:
                            r["empresa"] = consulta["dados"]
                            r["enriquecimento"] = "ok"
                        elif consulta["status"] == "ok":
                            r["empresa"] = None
                            r["enriquecimento"] = "limite_de_gasto"
                        else:
                            r["empresa"] = None
                            r["enriquecimento"] = consulta["status"]
                            if consulta.get("erro"):
                                r["enriquecimento_erro"] = consulta["erro"]
                    elif enriquecer and "enriquecimento" not in r:
                        # Chave inválida ou emitente pessoa física: não há o que consultar
                        r["empresa"] = None
                        r["enriquecimento"] = (
                            "chave_invalida" if not r["valida"] else "nao_aplicavel"
                        )

                    r.update(campos_planos(r))

                    # Cada item do dataset é cobrado pelo evento sintético
                    # apify-default-dataset-item ("chave decodificada").
                    cobranca = await Actor.push_data(r)
                    resumo["entregues"] += 1
                    resumo["validas" if r["valida"] else "invalidas"] += 1
                    if cobranca is not None and cobranca.event_charge_limit_reached:
                        resumo["parou_no_limite_de_gasto"] = True
                        parar = True
                        break

                await Actor.set_status_message(
                    f"{min(inicio + TAMANHO_LOTE, len(entradas))}/{len(entradas)} chaves processadas"
                )
                if parar:
                    Actor.log.warning("Limite de gasto definido pelo usuário atingido; encerrando.")
                    break

        await Actor.set_value("OUTPUT", resumo)
        Actor.log.info(f"Resumo: {resumo}")

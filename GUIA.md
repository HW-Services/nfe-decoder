# Guia de publicação: decodificador de chave de NF-e

Este repositório tem um núcleo (`brdocs/`) e duas vitrines que o reaproveitam:

| Pasta | O que é | Onde vende |
| --- | --- | --- |
| `brdocs/` | Decodificação da chave, validação de CNPJ e CPF, enriquecimento via BrasilAPI | — |
| `.actor/` + `src/` | Actor para processar chaves em lote | Apify Store |
| `api/` | API REST para consultas pontuais | RapidAPI |
| `tests/` | 32 testes, incluindo os exemplos oficiais do manual da NF-e e da Receita | — |

`README.md` é a página do actor na Apify Store, em inglês para alcançar compradores de fora.

## 1. Rodar e testar no seu computador

```bash
python -m venv .venv
source .venv/bin/activate          # no Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest                             # deve mostrar 32 passed
```

Testar o actor localmente, simulando a cobrança:

```bash
mkdir -p storage/key_value_stores/default
echo '{"chaves":["35261133000167000101550010001234561123456788"]}' > storage/key_value_stores/default/INPUT.json
ACTOR_TEST_PAY_PER_EVENT=true ACTOR_USE_CHARGING_LOG_DATASET=true python -m src
```

O resultado fica em `storage/datasets/default/` e o que seria cobrado, em `storage/datasets/charging-log/`.

Testar a API localmente:

```bash
uvicorn api.app:app --reload
# abra http://localhost:8000/docs
```

## 2. Publicar no GitHub

```bash
git init && git add . && git commit -m "Decodificador de chave de NF-e v1.0"
git remote add origin https://github.com/HW-Services/nfe-decoder.git
git push -u origin main
```

O workflow em `.github/workflows/testes.yml` roda os testes a cada push.

## 3. Publicar na Apify Store

1. Crie a conta em apify.com e ative o plano de criador (Creator) para ter os créditos de teste.
2. Em **Actors → Develop new → Link Git repository**, conecte o repositório. A Apify lê `.actor/actor.json` e faz o build pelo `.actor/Dockerfile`.
3. Rode uma vez pelo Console com a chave de exemplo e confira o dataset.
4. Em **Publication**, preencha nome, categorias (sugestão: *Developer tools*, *Business*, *Automation*) e imagem.
5. Em **Monetization**, escolha **Pay per event** e configure:

| Evento | Título | Preço sugerido |
| --- | --- | --- |
| `apify-actor-start` | Actor start | US$ 0,001 |
| `apify-default-dataset-item` | Access key decoded | US$ 0,004 (US$ 4 por mil) |
| `cnpj-enriquecido` | CNPJ enriched with company data | US$ 0,002 |

O nome `cnpj-enriquecido` precisa ser idêntico ao do código (`src/main.py`). Deixe desligada a opção de cobrar uso de plataforma à parte: o actor é leve e o preço já cobre.

6. Agende um teste diário em **Schedules** com a chave de exemplo e ligue o aviso de falha por e-mail. A Apify marca como "em manutenção" o actor que falha nos testes automáticos dela.

## 4. Publicar a API e listar na RapidAPI

1. Hospede a API a partir do `api/Dockerfile` (Railway, Fly.io ou Render). Use um plano que não "durma" quando fica parado, porque a RapidAPI mostra o tempo de resposta e a disponibilidade para o cliente.
2. No painel de provedor da RapidAPI, crie a API, informe a URL base e importe a especificação de `https://SUA-URL/openapi.json`.
3. Copie o segredo do proxy (X-RapidAPI-Proxy-Secret) das configurações de segurança da API e coloque-o na variável de ambiente `RAPIDAPI_PROXY_SECRET` do servidor. A partir daí, só chamadas vindas da RapidAPI são aceitas.
4. Crie os planos: BASIC grátis com 100 requisições/mês, PRO US$ 9,99 com 10.000, ULTRA US$ 29,99 com 100.000 e MEGA US$ 99 com 1.000.000.

### Endpoints

| Método | Caminho | O que faz |
| --- | --- | --- |
| GET | `/v1/nfe?chave=...&enriquecer=false` | Decodifica e valida uma chave |
| POST | `/v1/nfe/lote` | Até 100 chaves por chamada: `{"chaves": [...], "enriquecer": false}` |
| GET | `/v1/cnpj/validar?cnpj=...` | Valida CNPJ numérico ou alfanumérico |
| GET | `/v1/cnpj?cnpj=...` | Valida e traz os dados públicos da empresa |
| GET | `/health` | Verificação de saúde (sem segredo) |

## O que este produto não faz

- Não consulta na SEFAZ se a nota foi autorizada ou cancelada; isso exige certificado digital.
- Não devolve sócios, telefone ou e-mail das empresas, nem o CPF completo de emitentes pessoa física (LGPD).

# Brazil NF-e Access Key Decoder & Validator

Decode and validate Brazilian electronic invoice **access keys** (*chave de acesso*, 44 characters) in bulk. Paste a column of keys from a spreadsheet and get back, for each one, the state, issue month, issuer CNPJ, document model, series, number and whether the check digit is correct. Optionally add public company data for the issuer.

Supports the **alphanumeric CNPJ**: keys whose issuer CNPJ contains letters are decoded and validated with the new ASCII − 48 check-digit rule (NT Conjunta 2025.001).

## What it does

- **Decodes** every field of the key: state (IBGE code, abbreviation, name), year and month of issue, issuer CNPJ (or masked CPF for individual issuers), model, series, number, emission type and numeric code.
- **Validates** the key and explains why it is invalid: wrong check digit, invalid issuer CNPJ, nonexistent state code, invalid or future month, number zero.
- **Supports** NF-e (55), NFC-e (65), CT-e (57), CT-e OS (67), MDF-e (58), CF-e SAT (59, with its own layout), NFCom (62), BP-e (63), GTV-e (64) and NF3e (66).
- **Accepts messy input**: spaces, dots, lower case, the XML `Id` prefix (`NFe3524...`) and NFC-e QR Code URLs.
- **Enriches** the issuer CNPJ (optional) with legal name, trade name, registry status, main activity (CNAE), legal nature, size, city and state, from public Brazilian registry data (BrasilAPI, with Minha Receita as fallback).

## Use cases

- Check supplier invoices before booking them in an ERP or accounts payable.
- Clean and audit invoice-key columns in logistics, freight and tax spreadsheets.
- Group invoices by issuer, state or month without downloading any XML.
- Handle keys from issuers with an alphanumeric CNPJ even if your own systems are not updated yet.

## Input

| Field | Type | Description |
| --- | --- | --- |
| `chaves` | array of strings | Access keys, one per item |
| `textoComChaves` | string | Optional. Keys pasted as text, one per line |
| `enriquecerCnpj` | boolean | Add public company data for each issuer CNPJ (default `true`) |
| `apenasValidas` | boolean | Skip invalid keys instead of returning them with errors (default `false`) |

```json
{
  "chaves": [
    "35261133000167000101550010001234561123456788",
    "NFe43260512ABC34501DE35570020000000991000000018"
  ],
  "enriquecerCnpj": true
}
```

Duplicate keys, even written in different formats, are processed and charged once.

## Output

One dataset item per key. Field names are in Portuguese, matching Brazilian fiscal terminology.

```json
{
  "chave": "35261133000167000101550010001234561123456788",
  "valida": true,
  "erros": [],
  "avisos": [],
  "chave_formatada": "3526 1133 0001 6700 0101 5500 1000 1234 5611 2345 6788",
  "uf": { "codigo": "35", "sigla": "SP", "nome": "São Paulo" },
  "emissao": { "ano": 2026, "mes": 11, "ano_mes": "2026-11" },
  "emitente": {
    "tipo": "CNPJ",
    "documento": "33000167000101",
    "formatado": "33.000.167/0001-01",
    "documento_valido": true,
    "alfanumerico": false
  },
  "modelo": { "codigo": "55", "sigla": "NF-e", "descricao": "Nota Fiscal Eletrônica" },
  "digito_verificador": { "informado": 8, "calculado": 8, "correto": true },
  "serie": 1,
  "numero": 123456,
  "tipo_emissao": { "codigo": "1", "descricao": "Normal" },
  "codigo_numerico": "12345678",
  "empresa": {
    "razao_social": "PETROLEO BRASILEIRO S A PETROBRAS",
    "situacao_cadastral": "ATIVA",
    "cnae_principal": { "codigo": 600001, "descricao": "..." },
    "municipio": "RIO DE JANEIRO",
    "uf": "RJ"
  },
  "enriquecimento": "ok"
}
```

**Field glossary:** `valida` valid · `erros` errors · `avisos` warnings · `uf` state · `emissao` issue date · `emitente` issuer · `modelo` model · `serie` series · `numero` number · `tipo_emissao` emission type · `codigo_numerico` numeric code · `empresa` company data · `razao_social` legal name · `situacao_cadastral` registry status.

A run summary (`recebidas`, `entregues`, `validas`, `invalidas`, `cnpjs_enriquecidos`) is saved to the key-value store as `OUTPUT`.

## Pricing

Pay per event. You only pay for keys delivered and for company lookups:

- **Key decoded**: one charge per key in the dataset, valid or not (the validation is the product). Use `apenasValidas` to skip invalid ones.
- **CNPJ enriched**: one charge per distinct issuer CNPJ successfully enriched. Repeated issuers in the same run are not charged again, and failed lookups are free.

The Actor respects your maximum cost per run and stops cleanly when it is reached.

## Privacy

The Actor only computes data contained in the key itself and reads public company registry data. It never returns partner lists (QSA), phone numbers or e-mails, and when the issuer is an individual (CPF), the CPF is masked.

## FAQ

**Does it check whether the invoice was authorized by SEFAZ?** No. It validates the key's structure and check digit, which catches typos and malformed keys. Authorization status requires a digital certificate and a SEFAZ query.

**Is there an API for one key at a time?** Yes, the same engine is available as a REST API on RapidAPI (search for "Brazil Fiscal Documents API").

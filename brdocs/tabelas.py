"""Tabelas oficiais usadas na chave de acesso dos documentos fiscais eletrônicos."""

# Código IBGE da UF -> (sigla, nome)
UFS: dict[str, tuple[str, str]] = {
    "11": ("RO", "Rondônia"),
    "12": ("AC", "Acre"),
    "13": ("AM", "Amazonas"),
    "14": ("RR", "Roraima"),
    "15": ("PA", "Pará"),
    "16": ("AP", "Amapá"),
    "17": ("TO", "Tocantins"),
    "21": ("MA", "Maranhão"),
    "22": ("PI", "Piauí"),
    "23": ("CE", "Ceará"),
    "24": ("RN", "Rio Grande do Norte"),
    "25": ("PB", "Paraíba"),
    "26": ("PE", "Pernambuco"),
    "27": ("AL", "Alagoas"),
    "28": ("SE", "Sergipe"),
    "29": ("BA", "Bahia"),
    "31": ("MG", "Minas Gerais"),
    "32": ("ES", "Espírito Santo"),
    "33": ("RJ", "Rio de Janeiro"),
    "35": ("SP", "São Paulo"),
    "41": ("PR", "Paraná"),
    "42": ("SC", "Santa Catarina"),
    "43": ("RS", "Rio Grande do Sul"),
    "50": ("MS", "Mato Grosso do Sul"),
    "51": ("MT", "Mato Grosso"),
    "52": ("GO", "Goiás"),
    "53": ("DF", "Distrito Federal"),
    "91": ("AN", "Ambiente Nacional"),
}

# Modelo do documento (posições 21-22 da chave)
MODELOS: dict[str, tuple[str, str]] = {
    "55": ("NF-e", "Nota Fiscal Eletrônica"),
    "65": ("NFC-e", "Nota Fiscal de Consumidor Eletrônica"),
    "57": ("CT-e", "Conhecimento de Transporte Eletrônico"),
    "67": ("CT-e OS", "Conhecimento de Transporte Eletrônico para Outros Serviços"),
    "58": ("MDF-e", "Manifesto Eletrônico de Documentos Fiscais"),
    "59": ("CF-e SAT", "Cupom Fiscal Eletrônico SAT"),
    "62": ("NFCom", "Nota Fiscal Fatura de Serviços de Comunicação Eletrônica"),
    "63": ("BP-e", "Bilhete de Passagem Eletrônico"),
    "64": ("GTV-e", "Guia de Transporte de Valores Eletrônica"),
    "66": ("NF3e", "Nota Fiscal de Energia Elétrica Eletrônica"),
}

# Tipo de emissão (posição 35) — o significado de alguns códigos varia por modelo
TIPOS_EMISSAO: dict[str, str] = {
    "1": "Normal",
    "2": "Contingência FS-IA",
    "3": "Contingência SCAN (desativada)",
    "4": "Contingência EPEC/DPEC",
    "5": "Contingência FS-DA",
    "6": "Contingência SVC-AN",
    "7": "Contingência SVC-RS",
    "8": "Contingência SVC-SP",
    "9": "Contingência off-line (NFC-e)",
}

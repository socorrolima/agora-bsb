# Agora BsB — Monitoramento Legislativo do DF

Painel: https://socorrolima.github.io/agora-bsb/frontend/

## Fontes
- CLDF: API oficial do PLE (proposicoes de saude, educacao, assistencia social, habitacao e seguranca)
- DODF: API interna do portal dodf.df.gov.br
- PDAD-A 2024 (IPEDF): perfil dos moradores de cada RA no mapa (`frontend/dados/ras_indicadores.json`)

## Indicadores por RA (PDAD)
A PDAD e periodica, entao o JSON e gerado a mao quando sai edicao nova: baixar `moradores.zip` e
`domicilios.zip` em https://pdad.ipe.df.gov.br/ (secao Microdados) e rodar
`python scrapers/pdad_indicadores.py moradores.zip domicilios.zip frontend/dados/ras_indicadores.json`.
Regras e limites no inicio do script (peso amostral, "nao sabe" fora, renda nao incluida).

## Coleta automatica
Coletores em conteiner no servidor de casa, dias uteis (DODF 6h, CLDF 8h, Brasilia), gravando num PostgreSQL local.
As 8h30 os dados sao exportados em JSON para o repositorio publico `socorrolima/agora-bsb-dados`, que o painel le.

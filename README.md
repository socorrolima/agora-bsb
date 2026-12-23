# Agora BsB — Monitoramento Legislativo do DF

Painel: https://socorrolima.github.io/agora-bsb/frontend/

## Fontes
- CLDF: API oficial do PLE (proposicoes de saude e educacao)
- DODF: API interna do portal dodf.df.gov.br

## Coleta automatica
Coletores em conteiner no servidor de casa, dias uteis (DODF 6h, CLDF 8h, Brasilia), gravando num PostgreSQL local.
As 8h30 os dados sao exportados em JSON para o repositorio publico `socorrolima/agora-bsb-dados`, que o painel le.

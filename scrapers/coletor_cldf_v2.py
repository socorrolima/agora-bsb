"""
Agora BsB - Coletor CLDF v2
API oficial do PLE: https://ple.cl.df.gov.br/pleservico/api/public

Temas confirmados em 29/07/2026:
  value=15 label='Educacao'
  value=24 label='Saude'

Expandido em 02/10/2026:
  value=2  label='Assistencia Social'
  value=18 label='Habitacao'
  value=25 label='Seguranca'
"""

import os
import re
import sys
import time
import logging
import unicodedata

sys.path.insert(0, os.path.dirname(__file__))
from comum import agora_utc, criar_sessao, setup_logging
from banco import conectar, registrar_coleta, upsert

from dotenv import load_dotenv
from datetime import datetime

load_dotenv()
setup_logging()
log = logging.getLogger("agora.cldf")

API_BASE = "https://ple.cl.df.gov.br/pleservico/api/public"

# Codigos confirmados pela API da CLDF
TEMAS_FIXOS = {
    15: "Educacao",
    24: "Saude",
    2:  "Assistencia Social",
    18: "Habitacao",
    25: "Seguranca",
}

PAGE_SIZE = 50
MAX_PAGINAS = 200
PAUSA_ENTRE_PAGINAS = 1.5


def normalizar_str(s):
    return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()


def normalizar_tema_local(nome_tema):
    nome = normalizar_str(nome_tema)
    if "saude" in nome:
        return "saude"
    if "educac" in nome:
        return "educacao"
    if "assistencia" in nome or "social" in nome:
        return "assistencia_social"
    if "habitac" in nome:
        return "habitacao"
    if "seguranc" in nome:
        return "seguranca"
    return "outro"


def buscar_proposicoes_por_tema(sessao, codigo_tema, nome_tema, ano):
    todas = []
    pagina = 0

    while pagina < MAX_PAGINAS:
        payload = {"tema": str(codigo_tema), "ano": str(ano)}
        params = {"page": pagina, "size": PAGE_SIZE, "sort": "dataLeitura,DESC"}

        try:
            resp = sessao.post(
                f"{API_BASE}/proposicao/filter",
                json=payload,
                params=params,
                timeout=45,
            )
            resp.raise_for_status()
            dados = resp.json()
        except Exception as e:
            log.error(f"Erro tema={nome_tema} ano={ano} pagina={pagina}: {e}")
            break

        items = dados.get("content", dados if isinstance(dados, list) else [])
        if not items:
            break

        for p in items:
            prop = normalizar_proposicao(p, nome_tema, ano)
            if prop:
                todas.append(prop)

        ultima = dados.get("last", len(items) < PAGE_SIZE)
        if ultima:
            break

        pagina += 1
        time.sleep(PAUSA_ENTRE_PAGINAS)

    log.info(f"Tema '{nome_tema}' ano {ano}: {len(todas)} proposicoes")
    return todas


def normalizar_proposicao(p, nome_tema, ano_consulta):
    """
    Campos da API do PLE (conferidos em 22/12/2026): o número vem em
    "siglaNumeroAno" ("PL 2557/2026"), o autor em "autoria", a fase em "etapa".
    "ano", "autores" e "situacaoProposicao" vêm nulos.
    """
    prop_id = p.get("id")
    sigla = (p.get("siglaNumeroAno") or "").strip()
    if not (prop_id or sigla):
        return None

    tipo = p.get("tipoProposicao") or ""
    if isinstance(tipo, dict):
        tipo = tipo.get("nome", tipo.get("descricao", ""))

    ano = p.get("ano")
    m = re.search(r"/(\d{4})$", sigla)
    if m:
        ano = int(m.group(1))
    if not ano:
        ano = ano_consulta

    autores = p.get("autores") or p.get("autoria") or []
    if isinstance(autores, list):
        nomes_autores = ", ".join(
            a.get("nome", str(a)) if isinstance(a, dict) else str(a)
            for a in autores
        )
    else:
        nomes_autores = str(autores)

    situacao = p.get("situacaoProposicao") or p.get("etapa") or ""
    if isinstance(situacao, dict):
        situacao = situacao.get("nome", situacao.get("descricao", ""))

    # Sem sigla (raro), a chave cai para o id do PLE, que também é único.
    chave = sigla or f"PLE-{prop_id}"

    return {
        "numero": chave,
        "ple_id": prop_id,
        "tipo": str(tipo)[:80],
        "ementa": str(p.get("ementa") or "")[:800],
        "autor": nomes_autores[:300],
        "temas": [normalizar_tema_local(nome_tema)],
        "tema_oficial": nome_tema,
        "status": str(situacao)[:120],
        "ano": ano,
        "link": f"https://ple.cl.df.gov.br/#/publico/proposicao/{prop_id}" if prop_id else None,
        "fonte": "CLDF",
        "coletado_em": agora_utc(),
    }


def deduplicar(proposicoes):
    por_chave = {}
    for p in proposicoes:
        chave = p["numero"]
        if chave in por_chave:
            for t in p["temas"]:
                if t not in por_chave[chave]["temas"]:
                    por_chave[chave]["temas"].append(t)
        else:
            por_chave[chave] = p
    return list(por_chave.values())


def salvar(conn, proposicoes):
    """Tudo numa transação: ou entra a coleta inteira, ou nada (e o erro vai para o log)."""
    salvos = upsert(conn, "proposicoes", proposicoes, ("numero", "fonte"))
    conn.commit()
    return salvos


def main():
    with conectar("cldf") as conn:
        coletar(conn)


def coletar(conn):
    sessao = criar_sessao()

    try:
        log.info(f"Iniciando coleta CLDF com temas: {TEMAS_FIXOS}")
        ano_atual = datetime.now().year
        anos = [ano_atual, ano_atual - 1]

        todas = []
        for codigo, nome in TEMAS_FIXOS.items():
            for ano in anos:
                todas.extend(buscar_proposicoes_por_tema(sessao, codigo, nome, ano))

        unicas = deduplicar(todas)
        salvos = salvar(conn, unicas)

        status = "ok" if salvos > 0 else "vazio"
        registrar_coleta(conn, "CLDF", status, salvos)
        log.info(f"Coleta CLDF finalizada: {salvos} registros salvos")

    except Exception as e:
        registrar_coleta(conn, "CLDF", "erro", 0, str(e))
        raise


if __name__ == "__main__":
    main()

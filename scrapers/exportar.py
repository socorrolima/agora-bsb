"""
Ágora BsB — exporta os dados públicos do PostgreSQL para arquivos JSON.

Roda com o papel agora_reader (só leitura). Gera, na pasta AGORA_EXPORT_DIR:
  proposicoes.json  proposições da CLDF (campos usados pelo site)
  dodf.json         publicações do DODF
  status.json       quando foi gerado, quantos registros e a última coleta de cada fonte

Formato pensado para o git: lista JSON com um registro por linha, chaves em ordem
fixa e registros em ordem fixa. Assim, de um dia para o outro, o diff mostra só o
que mudou. A escrita é atômica (arquivo temporário + rename).
"""

import json
import logging
import os
import sys
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(__file__))
from comum import agora_utc, setup_logging
from banco import conectar

setup_logging()
log = logging.getLogger("agora.exportar")

CONSULTAS = {
    "proposicoes.json": """
        SELECT numero, tipo, ementa, autor, temas, status, ano, link, tema_oficial
        FROM proposicoes
        ORDER BY ano DESC NULLS LAST, numero
    """,
    "dodf.json": """
        SELECT numero, tipo, descricao, secretaria, data_publicacao, link, temas
        FROM publicacoes_dodf
        ORDER BY data_publicacao DESC NULLS LAST, numero
    """,
}

ULTIMAS_COLETAS = """
    SELECT DISTINCT ON (fonte) fonte, status, registros, executado_em
    FROM coleta_log
    ORDER BY fonte, executado_em DESC
"""


def _valor(v):
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


def _linhas(cur, consulta):
    cur.execute(consulta)
    colunas = [c.name for c in cur.description]
    return [{c: _valor(v) for c, v in zip(colunas, linha)} for linha in cur.fetchall()]


def _gravar(pasta, nome, registros):
    """Um registro por linha; sem espaços desnecessários; acentos como texto."""
    corpo = ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in registros)
    texto = "[\n" + corpo + "\n]\n" if registros else "[]\n"
    destino = os.path.join(pasta, nome)
    tmp = destino + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(texto)
    os.replace(tmp, destino)
    return len(texto.encode("utf-8"))


def main():
    pasta = os.environ.get("AGORA_EXPORT_DIR")
    if not pasta:
        sys.exit("defina AGORA_EXPORT_DIR (pasta onde gravar os JSON)")
    os.makedirs(pasta, exist_ok=True)

    with conectar("exportar") as conn:
        with conn.cursor() as cur:
            contagens = {}
            for nome, consulta in CONSULTAS.items():
                registros = _linhas(cur, consulta)
                tamanho = _gravar(pasta, nome, registros)
                contagens[nome] = len(registros)
                log.info(f"{nome}: {len(registros)} registros, {tamanho / 1024:.0f} KiB")
            coletas = _linhas(cur, ULTIMAS_COLETAS)
        conn.rollback()

    if not contagens["proposicoes.json"]:
        # Banco vazio por engano não deve apagar o site: falha em vez de publicar.
        sys.exit("nenhuma proposição no banco; nada publicado")

    status = {
        "gerado_em": agora_utc(),
        "registros": contagens,
        "ultima_coleta": {c["fonte"]: c for c in coletas},
    }
    # status.json muda a cada execução (gerado_em). O publicador só cria commit quando
    # proposicoes.json ou dodf.json mudam; aí status.json vai junto.
    _gravar(pasta, "status.json", [status])
    log.info(f"exportação concluída em {pasta}")


if __name__ == "__main__":
    main()

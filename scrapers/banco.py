"""
Ágora BsB — acesso ao PostgreSQL (substitui o cliente do Supabase).

Conexão pelas variáveis padrão do libpq (PGHOST, PGPORT, PGDATABASE, PGUSER). A senha
vem de um arquivo (AGORA_DB_PASSWORD_FILE), nunca de variável com o valor nem do
código: o repositório é público.
"""

import logging
import os
from contextlib import contextmanager

import psycopg
from psycopg import sql

from comum import agora_utc

log = logging.getLogger("agora.banco")


def _ler_senha() -> str | None:
    caminho = os.environ.get("AGORA_DB_PASSWORD_FILE")
    if not caminho:
        return None  # libpq ainda pode usar PGPASSWORD/.pgpass numa execução local
    with open(caminho, encoding="utf-8") as f:
        return f.read().strip()


@contextmanager
def conectar(nome_coletor: str):
    """Conexão para um coletor. Quem chama faz commit; erro não tratado faz rollback."""
    senha = _ler_senha()
    extra = {"password": senha} if senha else {}
    conn = psycopg.connect(
        connect_timeout=15,
        application_name=f"agora-{nome_coletor}",
        **extra,
    )
    try:
        yield conn
    finally:
        conn.close()


def upsert(conn, tabela: str, linhas: list[dict], conflito: tuple[str, ...]) -> int:
    """
    INSERT ... ON CONFLICT (conflito) DO UPDATE com todas as outras colunas.
    Equivale ao upsert(on_conflict=...) do Supabase. Não faz commit.
    """
    if not linhas:
        return 0
    colunas = list(linhas[0].keys())
    for linha in linhas:
        if set(linha.keys()) != set(colunas):
            raise ValueError(f"linhas de {tabela} com colunas diferentes: {sorted(linha.keys())}")
    atualizar = [c for c in colunas if c not in conflito]
    consulta = sql.SQL(
        "INSERT INTO {tabela} ({colunas}) VALUES ({valores}) "
        "ON CONFLICT ({conflito}) DO UPDATE SET {atualizacoes}"
    ).format(
        tabela=sql.Identifier(tabela),
        colunas=sql.SQL(", ").join(map(sql.Identifier, colunas)),
        valores=sql.SQL(", ").join(sql.Placeholder() * len(colunas)),
        conflito=sql.SQL(", ").join(map(sql.Identifier, conflito)),
        atualizacoes=sql.SQL(", ").join(
            sql.SQL("{c} = EXCLUDED.{c}").format(c=sql.Identifier(c)) for c in atualizar
        ),
    )
    with conn.cursor() as cur:
        cur.executemany(consulta, [tuple(linha[c] for c in colunas) for linha in linhas])
    return len(linhas)


def registrar_coleta(conn, fonte: str, status: str, registros: int, detalhe: str = "") -> None:
    """
    Grava o resultado da execução em coleta_log, numa transação própria: depois de um
    erro, desfaz o que estava pendente e ainda assim registra o erro.
    """
    try:
        conn.rollback()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO coleta_log (fonte, status, registros, detalhe, executado_em) "
                "VALUES (%s, %s, %s, %s, %s)",
                (fonte, status, registros, (detalhe or "")[:500], agora_utc()),
            )
        conn.commit()
    except Exception as e:
        log.error(f"Falha ao registrar log de coleta: {e}")

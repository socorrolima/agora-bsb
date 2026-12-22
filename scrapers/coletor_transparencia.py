"""
Agora BsB - Coletor Transparencia GDF
Pausado - portal bloqueia IPs externos.
Usar coletar_emendas_local.py na maquina local.
"""
import os, sys, logging
sys.path.insert(0, os.path.dirname(__file__))
from comum import setup_logging
from banco import conectar, registrar_coleta
from dotenv import load_dotenv
load_dotenv()
setup_logging()
log = logging.getLogger("agora.transparencia")
def main():
    with conectar("transparencia") as conn:
        log.info("Coletor Transparencia pausado — usar coletar_emendas_local.py na maquina local")
        registrar_coleta(conn, "TRANSPARENCIA", "vazio", 0, "pausado")
if __name__ == "__main__":
    main()

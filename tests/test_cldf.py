import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scrapers"))
from coletor_cldf_v2 import deduplicar, normalizar_proposicao

# Recorte de um item real da API do PLE (22/12/2026): "ano", "autores" e
# "situacaoProposicao" vêm nulos; o número está em "siglaNumeroAno".
ITEM = {
    "id": 159870,
    "ano": None,
    "autores": None,
    "autoria": "Deputado Robério Negreiros",
    "siglaNumeroAno": "PL 2557/2026",
    "tipoProposicao": "Projeto de Lei",
    "ementa": "Estabelece diretrizes para a prevenção do câncer",
    "etapa": "Apresentação",
    "situacaoProposicao": None,
}


class TestNormalizarProposicao:
    def test_numero_vem_da_sigla(self):
        assert normalizar_proposicao(ITEM, "Saude", 2026)["numero"] == "PL 2557/2026"

    def test_ano_vem_da_sigla(self):
        assert normalizar_proposicao(ITEM, "Saude", 2025)["ano"] == 2026

    def test_ano_da_consulta_sem_sigla(self):
        item = {**ITEM, "siglaNumeroAno": None}
        prop = normalizar_proposicao(item, "Saude", 2025)
        assert prop["ano"] == 2025
        assert prop["numero"] == "PLE-159870"

    def test_status_vem_da_etapa(self):
        assert normalizar_proposicao(ITEM, "Saude", 2026)["status"] == "Apresentação"

    def test_autor_vem_da_autoria(self):
        assert normalizar_proposicao(ITEM, "Saude", 2026)["autor"] == "Deputado Robério Negreiros"

    def test_tema_local(self):
        assert normalizar_proposicao(ITEM, "Saude", 2026)["temas"] == ["saude"]

    def test_sem_id_nem_sigla(self):
        assert normalizar_proposicao({"ementa": "x"}, "Saude", 2026) is None

    def test_deduplicar_junta_temas(self):
        a = normalizar_proposicao(ITEM, "Saude", 2026)
        b = normalizar_proposicao(ITEM, "Educacao", 2026)
        unicas = deduplicar([a, b])
        assert len(unicas) == 1
        assert unicas[0]["temas"] == ["saude", "educacao"]

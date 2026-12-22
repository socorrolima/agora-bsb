import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scrapers"))
from exportar import _gravar


def test_um_registro_por_linha_e_json_valido(tmp_path):
    registros = [{"numero": "PL 1/2026", "ementa": "Saúde <b>"}, {"numero": "PL 2/2026", "ementa": "x"}]
    _gravar(str(tmp_path), "p.json", registros)
    texto = (tmp_path / "p.json").read_text(encoding="utf-8")
    assert json.loads(texto) == registros
    assert texto.splitlines()[1] == '{"numero":"PL 1/2026","ementa":"Saúde <b>"},'
    assert not (tmp_path / "p.json.tmp").exists()


def test_lista_vazia(tmp_path):
    _gravar(str(tmp_path), "v.json", [])
    assert json.loads((tmp_path / "v.json").read_text()) == []

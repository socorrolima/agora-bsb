import os
import sys
import zipfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scrapers"))
import pdad_indicadores as p

COLS_MOR = ["localidade", "peso_mor", "G05", "G02", "H04_1"]
COLS_DOM = ["localidade", "peso_dom", "D15", "B14", "B20"]


def _todas_as_ras(extra_mor=(), extra_dom=()):
    """Uma linha neutra por RA (para não faltar nenhuma) + as linhas do teste."""
    mor = [dict(zip(COLS_MOR, [c, "1", "1", "99999", "99999"])) for c in p.RAS] + list(extra_mor)
    dom = [dict(zip(COLS_DOM, [c, "1", "2", "1", "1"])) for c in p.RAS] + list(extra_dom)
    return mor, dom


def test_peso_e_exclusao_de_nao_sabe():
    # Samambaia (5312): além da linha neutra (peso 1, tem plano), duas pessoas sem
    # plano com peso 2,5 e uma que "não sabe" (fica fora do denominador).
    mor, dom = _todas_as_ras(extra_mor=[
        dict(zip(COLS_MOR, ["5312", "2,5", "2", "1", "1"])),
        dict(zip(COLS_MOR, ["5312", "2,5", "2", "2", "2"])),
        dict(zip(COLS_MOR, ["5312", "4", "88888", "88888", "88888"])),
    ])
    r = p.calcular(mor, dom)["ras"]["Samambaia"]
    assert r["populacao"] == 10  # 1 + 2,5 + 2,5 + 4: todo morador conta na população
    assert r["amostra_moradores"] == 4
    assert r["sem_plano_saude"] == round(100 * 5 / 6, 1)
    assert r["consulta_rede_publica"] == 50.0  # 99999 da linha neutra não conta
    assert r["escola_publica"] == 50.0


def test_area_rural_so_no_df_e_goias_fora():
    mor, dom = _todas_as_ras(extra_mor=[
        dict(zip(COLS_MOR, [p.AREA_RURAL, "10", "2", "99999", "99999"])),
        dict(zip(COLS_MOR, ["5241", "1000", "2", "99999", "99999"])),  # Águas Lindas (GO)
    ])
    d = p.calcular(mor, dom)
    assert d["df"]["populacao"] == len(p.RAS) + 10
    assert all(v["populacao"] == 1 for v in d["ras"].values())


def test_indicadores_de_domicilio():
    mor, dom = _todas_as_ras(extra_dom=[dict(zip(COLS_DOM, ["5325", "3", "1", "2", "2"]))])
    r = p.calcular(mor, dom)["ras"]["SCIA/Estrutural"]
    assert r["amostra_domicilios"] == 2
    assert r["beneficio_social"] == 75.0
    assert r["sem_esgoto"] == 75.0
    assert r["sem_policiamento"] == 75.0


def test_falta_ra_e_erro():
    mor, dom = _todas_as_ras()
    mor = [m for m in mor if m["localidade"] != "5335"]
    dom = [d for d in dom if d["localidade"] != "5335"]
    with pytest.raises(ValueError, match="5335"):
        p.calcular(mor, dom)


def test_le_csv_dentro_do_zip(tmp_path):
    mor, dom = _todas_as_ras()
    for nome, cols, linhas in (("moradores", COLS_MOR, mor), ("domicilios", COLS_DOM, dom)):
        texto = "﻿" + ";".join(cols) + "\n" + "".join(";".join(l[c] for c in cols) + "\n" for l in linhas)
        with zipfile.ZipFile(tmp_path / f"{nome}.zip", "w") as z:
            z.writestr(f"{nome}.csv", texto)
    g = p.gerar(str(tmp_path / "moradores.zip"), str(tmp_path / "domicilios.zip"))
    assert len(g["ras"]) == 35 and g["df"]["populacao"] == 35
    assert set(g["indicadores"]) == set(p.INDICADORES)
    assert len(g["arquivos"]["moradores.zip"]) == 64


def test_35_ras_com_nomes_do_mapa():
    ras_js = os.path.join(os.path.dirname(__file__), "..", "frontend", "ras.js")
    if not os.path.exists(ras_js):  # no build da imagem o frontend não é copiado
        pytest.skip("frontend/ras.js ausente")
    texto = open(ras_js, encoding="utf-8").read()
    assert len(p.RAS) == 35
    for nome in p.RAS.values():
        assert f"['{nome}'," in texto, nome

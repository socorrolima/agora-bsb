"""
Agora BsB - Indicadores por RA a partir dos microdados da PDAD-A 2024 (IPEDF)

Fonte: https://pdad.ipe.df.gov.br/ (seção "Microdados"): moradores.zip e
domicilios.zip, cada um com um CSV separado por ";". A PDAD é periódica: este
script roda à mão quando sai edição nova, e o JSON gerado vai para o site
(frontend/dados/ras_indicadores.json). Não roda no contêiner dos coletores.

    python scrapers/pdad_indicadores.py moradores.zip domicilios.zip \
        frontend/dados/ras_indicadores.json

Regras:
  - Todas as estimativas usam o peso amostral (peso_mor / peso_dom).
  - "Não sabe" (88888), "recusa" (77777) e "não se aplica" (99999) ficam fora do
    denominador de cada percentual.
  - Renda fica de fora: no arquivo público ~80% dos domicílios vêm com 99999 na
    renda (o relatório oficial tem renda para todos), então a mediana sairia de
    uma parte pequena e não aleatória da amostra.
  - A área rural (localidade 5336) não pertence a nenhuma RA: entra só no total
    do DF. Os municípios goianos (52xx) ficam de fora.
"""

import csv
import hashlib
import io
import json
import os
import sys
import zipfile

FONTE = "IPEDF/DIEPS/COEPS/PDAD-A 2024"
URL = "https://pdad.ipe.df.gov.br/"

# Código da localidade na PDAD -> nome da RA como em frontend/ras.js
RAS = {
    "5301": "Plano Piloto", "5302": "Gama", "5303": "Taguatinga",
    "5304": "Brazlândia", "5305": "Sobradinho", "5306": "Planaltina",
    "5307": "Paranoá", "5308": "Núcleo Bandeirante", "5309": "Ceilândia",
    "5310": "Guará", "5311": "Cruzeiro", "5312": "Samambaia",
    "5313": "Santa Maria", "5314": "São Sebastião", "5315": "Recanto das Emas",
    "5316": "Lago Sul", "5317": "Riacho Fundo", "5318": "Lago Norte",
    "5319": "Candangolândia", "5320": "Águas Claras", "5321": "Riacho Fundo II",
    "5322": "Sudoeste/Octogonal", "5323": "Varjão", "5324": "Park Way",
    "5325": "SCIA/Estrutural", "5326": "Sobradinho II", "5327": "Jardim Botânico",
    "5328": "Itapoã", "5329": "SIA", "5330": "Vicente Pires", "5331": "Fercal",
    "5332": "Sol Nascente/Pôr do Sol", "5333": "Arniqueira", "5334": "Arapoanga",
    "5335": "Água Quente",
}
AREA_RURAL = "5336"

# chave: (base, coluna, valores válidos, valores que contam como "sim", tema, rótulo, definição)
INDICADORES = {
    "sem_plano_saude": ("mor", "G05", {"1", "2"}, {"2"}, "saude",
                        "Sem plano de saúde",
                        "% dos moradores que não têm plano de saúde"),
    "consulta_rede_publica": ("mor", "G02", {"1", "2", "3"}, {"1", "3"}, "saude",
                              "Consultas na rede pública",
                              "% de quem fez consulta/prevenção nos últimos 12 meses e usou a rede pública"),
    "escola_publica": ("mor", "H04_1", {"1", "2"}, {"1"}, "educacao",
                       "Estudantes em escola pública",
                       "% de quem frequenta creche, escola ou faculdade e estuda na rede pública"),
    "beneficio_social": ("dom", "D15", {"1", "2"}, {"1"}, "assistencia_social",
                         "Domicílios com benefício social",
                         "% dos domicílios com algum morador que recebeu benefício social no último mês"),
    "sem_esgoto": ("dom", "B14", {"1", "2"}, {"2"}, "habitacao",
                   "Sem rede de esgoto",
                   "% dos domicílios sem acesso à rede geral de coleta de esgoto"),
    "sem_policiamento": ("dom", "B20", {"1", "2"}, {"2"}, "seguranca",
                         "Sem policiamento regular",
                         "% dos domicílios que dizem não haver policiamento regular por perto (percepção)"),
}


def _peso(valor: str) -> float:
    return float(valor.replace(",", "."))


def _linhas(caminho_zip: str, nome_csv: str):
    with zipfile.ZipFile(caminho_zip) as z:
        with z.open(nome_csv) as bruto:
            texto = io.TextIOWrapper(bruto, encoding="utf-8-sig", newline="")
            yield from csv.DictReader(texto, delimiter=";")


def _sha256(caminho: str) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def calcular(moradores, domicilios) -> dict:
    """Recebe iteráveis de linhas (dicts) e devolve {"ras": ..., "df": ...}."""
    grupos = {}  # código (ou "DF") -> acumuladores

    def acc(chave):
        return grupos.setdefault(chave, {"pop": 0.0, "n_mor": 0, "n_dom": 0,
                                         **{k: [0.0, 0.0] for k in INDICADORES}})

    for base, linhas in (("mor", moradores), ("dom", domicilios)):
        col_peso = "peso_mor" if base == "mor" else "peso_dom"
        for r in linhas:
            loc = r["localidade"]
            if loc not in RAS and loc != AREA_RURAL:
                continue
            w = _peso(r[col_peso])
            alvos = [acc("DF")] + ([acc(loc)] if loc in RAS else [])
            for a in alvos:
                if base == "mor":
                    a["pop"] += w
                    a["n_mor"] += 1
                else:
                    a["n_dom"] += 1
                for k, (b, col, validos, sim, *_resto) in INDICADORES.items():
                    if b == base and r[col] in validos:
                        a[k][1] += w
                        a[k][0] += w if r[col] in sim else 0.0

    def resumo(a):
        out = {"populacao": round(a["pop"]), "amostra_moradores": a["n_mor"],
               "amostra_domicilios": a["n_dom"]}
        for k in INDICADORES:
            num, den = a[k]
            out[k] = round(100 * num / den, 1) if den else None
        return out

    faltando = sorted(set(RAS) - set(grupos))
    if faltando:
        raise ValueError(f"RAs sem nenhuma linha nos microdados: {faltando}")
    return {"ras": {RAS[c]: resumo(grupos[c]) for c in sorted(RAS)},
            "df": resumo(grupos["DF"])}


def gerar(zip_moradores: str, zip_domicilios: str) -> dict:
    dados = calcular(_linhas(zip_moradores, "moradores.csv"),
                     _linhas(zip_domicilios, "domicilios.csv"))
    return {
        "fonte": FONTE,
        "url": URL,
        "arquivos": {os.path.basename(p): _sha256(p) for p in (zip_moradores, zip_domicilios)},
        "notas": [
            "Estimativas com o peso amostral da PDAD-A 2024; 'não sabe' e 'não se aplica' fora do denominador.",
            "População urbana de cada RA. A área rural do DF entra só no total do DF.",
            "Renda não incluída: no arquivo público ~80% dos domicílios não têm renda informada.",
        ],
        "indicadores": {k: {"rotulo": v[5], "tema": v[4], "definicao": v[6]}
                        for k, v in INDICADORES.items()},
        **dados,
    }


def main(argv):
    if len(argv) != 4:
        sys.exit(__doc__)
    resultado = gerar(argv[1], argv[2])
    tmp = argv[3] + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, argv[3])
    print(f"{len(resultado['ras'])} RAs, DF {resultado['df']['populacao']:,} pessoas -> {argv[3]}")


if __name__ == "__main__":
    main(sys.argv)

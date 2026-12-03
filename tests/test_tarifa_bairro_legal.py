# -*- coding: utf-8 -*-
"""Categorias que limitam ao mínimo (Bairro Legal 14 e Bairro Legal 5): mínimo de 15 m³ por economia e conta fixa por
economia no mês (R$ 14,00 e R$ 5,00), qualquer que seja o consumo. Padrão no regras.json e lido da planilha da pasta
(tabela Categoria | Minimo (m3 por economia) | Faixa ate | Tarifa Normal | Tarifa Progressiva | Limita ao minimo | Tarifa MÊS)."""
import os
import subprocess

import pandas as pd
import pytest

from faturamento.analises import calcula_minimo_matricula, classifica_minimo
from faturamento.config import CONSUMO_MINIMO_POR_CATEGORIA
from types import SimpleNamespace as Contexto
from faturamento.tarifa import define_tarifa, minimo_ligacao, processa_tarifa, valor_pela_media

RES = {"res": 3, "com": 0, "ind": 0, "pub": 0}


@pytest.fixture
def padrao():
    ctx = Contexto()
    return define_tarifa(ctx)


@pytest.mark.parametrize("cat,por_eco", [("BAIRRO LEGAL 14", 14.0), ("Bairro Legal 5", 5.0)])
def test_conta_fixa_por_economia_qualquer_consumo(padrao, cat, por_eco):
    for media in (0, 10, 45, 300):
        assert valor_pela_media(padrao, media, cat, RES) == pytest.approx(3 * por_eco)
    assert valor_pela_media(padrao, 300, cat, RES, esgoto=True) == pytest.approx(6 * por_eco)
    assert minimo_ligacao(padrao, cat, RES) == 45                         # 15 m³ × 3 economias


def test_outras_categorias_nao_mudam(padrao):
    assert valor_pela_media(padrao, 45, "RESIDENCIAL", RES) == pytest.approx(
        valor_pela_media({**padrao, "limitados": {}}, 45, "RESIDENCIAL", RES))


def test_minimo_entra_na_tabela_acima_abaixo():
    assert CONSUMO_MINIMO_POR_CATEGORIA["BAIRRO LEGAL 14"] == 15 and CONSUMO_MINIMO_POR_CATEGORIA["BAIRRO LEGAL 5"] == 15
    assert calcula_minimo_matricula({"Categoria": "BAIRRO LEGAL 14", "Qtd. Economia Residencial": 2}) == 30
    agua = pd.DataFrame({"Categoria": ["BAIRRO LEGAL 5", "BAIRRO LEGAL 5"], "Qtd. Economia Residencial": [1, 1],
                         "Consumo Faturado": [15, 20]})
    assert list(classifica_minimo(agua)["classe"]) == ["Abaixo", "Acima"]          # antes: "Fora: categoria sem mínimo"


def _planilha(caminho, com_bairro_na_tarifa=False):
    tarifas = [["RESIDENCIAL", 0, 15, 5.6941, 6.5231], ["RESIDENCIAL", 16, 99999999999, 14.3508, 14.3508]]
    if com_bairro_na_tarifa:
        tarifas.append(["BAIRRO LEGAL 14", 0, 15, 0.93333, 0.933333])
    minimo = pd.DataFrame([["RESIDENCIAL", 15, 15, "5,6941", "6,5231", "NÃO", ""],
                           ["BAIRRO LEGAL 14", 15, 15, "0,93333", "0,933333", "SIM", "R$  14,00"],
                           ["BAIRRO LEGAL 5", 15, 15, "0,33333", "0,333333", "SIM", "R$    5,00"]],
                          columns=["Categoria", "Minimo (m3 por economia)", "Faixa ate (m3)", "Tarifa Normal (R$/m3)",
                                   "Tarifa Progressiva (R$/m3)", "Limita ao minimo", "Tarifa MÊS (R$/m3)"])
    with pd.ExcelWriter(caminho, engine="openpyxl") as w:
        pd.DataFrame(tarifas, columns=["Categoria", "Limite Inicial", "Limite Final", "Tarifa Normal", "Tarifa Progressiva"]
                     ).to_excel(w, sheet_name="tblTarifas", index=False)
        minimo.to_excel(w, sheet_name="tblMinimo", index=False)


@pytest.mark.parametrize("com_bairro_na_tarifa", [False, True])
def test_planilha_com_a_tabela_enviada(tmp_path, com_bairro_na_tarifa):
    caminho = str(tmp_path / "Estrutura Tarifaria.xlsx")
    _planilha(caminho, com_bairro_na_tarifa)
    lida = processa_tarifa(caminho, "tblTarifas")
    assert lida["limitados"] == {"BAIRRO LEGAL 14": 14.0, "BAIRRO LEGAL 5": 5.0}
    assert lida["minimos"]["BAIRRO LEGAL 5"] == 15
    assert sum(f[0] == "BAIRRO LEGAL 14" for f in lida["faixas"]) == 1          # não duplica a faixa
    tab = define_tarifa(Contexto(), lida, "Estrutura Tarifaria.xlsx")
    assert valor_pela_media(tab, 80, "BAIRRO LEGAL 5", RES) == pytest.approx(15.0)
    define_tarifa(Contexto())                                            # volta ao padrão para os outros testes


def test_planilha_sem_bairro_legal_usa_o_padrao(tmp_path):
    caminho = str(tmp_path / "Estrutura Tarifaria.xlsx")
    with pd.ExcelWriter(caminho, engine="openpyxl") as w:
        pd.DataFrame([["RESIDENCIAL", 0, 15, 5.6941, 6.5231]],
                     columns=["Categoria", "Limite Inicial", "Limite Final", "Tarifa Normal", "Tarifa Progressiva"]
                     ).to_excel(w, sheet_name="tblTarifas", index=False)
    tab = define_tarifa(Contexto(), processa_tarifa(caminho, "tblTarifas"), "Estrutura Tarifaria.xlsx")
    assert valor_pela_media(tab, 30, "BAIRRO LEGAL 14", RES) == pytest.approx(42.0)
    define_tarifa(Contexto())


def test_tarifa_js_igual_ao_python(padrao):
    js = os.path.join(os.path.dirname(__file__), "..", "faturamento", "assets", "tarifa.js")
    import json
    codigo = (open(js, encoding="utf-8").read() + "\nconst tab = " + json.dumps(padrao) + ";\n"
              "console.log(JSON.stringify([Tarifa.valor(tab, 200, 'BAIRRO LEGAL 14', {res: 3}, false),"
              " Tarifa.valor(tab, 200, 'Bairro Legal 5', {res: 3}, true), Tarifa.minimo(tab, 'BAIRRO LEGAL 14', {res: 3}),"
              " Tarifa.valor(tab, 45, 'RESIDENCIAL', {res: 3}, false)]));")
    try:
        saida = subprocess.run(["node", "-e", codigo], capture_output=True, text=True, timeout=30)
    except FileNotFoundError:
        pytest.skip("node não instalado")
    v14, v5, m, res = json.loads(saida.stdout)
    assert v14 == pytest.approx(42.0) and v5 == pytest.approx(30.0) and m == 45
    assert res == pytest.approx(valor_pela_media(padrao, 45, "RESIDENCIAL", RES))

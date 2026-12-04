# -*- coding: utf-8 -*-
"""Superintendência LESTE selecionada: o relatório troca para a paleta ciano da Leste (html.sup-leste); TODAS e INTERIOR
continuam no azul-marinho."""
import os

RAIZ = os.path.join(os.path.dirname(__file__), "..", "faturamento", "assets")


def test_classe_ligada_ao_filtro_de_superintendencia():
    js = open(os.path.join(RAIZ, "relatorio.js"), encoding="utf-8").read()
    i = js.index("function definirFiltros(parcial)")
    assert "classList.toggle('sup-leste', ESTADO.sup === 'LESTE')" in js[i:i + 600]


def test_paleta_da_leste():
    css = open(os.path.join(RAIZ, "relatorio.css"), encoding="utf-8").read()
    bloco = css[css.index("html.sup-leste .header-exec"):]
    assert "linear-gradient(135deg, #0E7482 0%, #16A5B8 100%)" in bloco          # faixa do topo
    assert "html.sup-leste table, html.sup-leste .gar-resumo { --marinho:#16A5B8; --azul:#118A9B; }" in bloco
    assert "html.sup-leste tr.linha-total, html.sup-leste tr.linha-media, html.sup-leste .tabela-c3 tfoot { --marinho:#0E7482; }" in bloco
    assert "#FFC7CE" not in bloco and "#9C0006" not in bloco                    # negativo não muda

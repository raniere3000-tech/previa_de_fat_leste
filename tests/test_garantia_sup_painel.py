# -*- coding: utf-8 -*-
"""Aba Garantia no painel de uma SUP só (regras.json "sup_do_painel" = LESTE): o Top 1000 conta só as matrículas da Leste;
as de outra SUP (na base, coladas de planilha — Histórico — ou com a cópia guardada na O.S.) não aparecem na aba."""
import os

import pandas as pd
import pytest

from dados_sinteticos import gera_pasta
from faturamento import Sessao
from faturamento.config import REGRAS
from faturamento.garantia import monta_garantia


@pytest.fixture
def leste(tmp_path):
    antes = REGRAS.get("sup_do_painel")
    REGRAS["sup_do_painel"] = "LESTE"
    d = tmp_path / "dados"
    gera_pasta(str(d), n_ligacoes=120, n_grupos=4)
    f = pd.read_excel(d / "Fatura.xlsx", dtype=str)
    f["Nome da Localidade"] = f["Grupo"].map(lambda g: "Aperibe" if int(g) <= 2 else "Marica")     # 01-02 Interior, 03-04 Leste
    f.to_excel(d / "Fatura.xlsx", index=False)
    s = Sessao(str(d), progresso=lambda pct, desc: None)
    s.preparar()
    s.continuar()
    yield s
    REGRAS["sup_do_painel"] = antes


def test_ranking_so_com_a_sup_do_painel(leste):
    g, _ = monta_garantia(leste.ctx)
    assert {"LESTE", "INTERIOR"} <= set(g["sup"])
    assert g.loc[g["sup"] == "INTERIOR", "rank"].isna().all()                       # fora do Top 1000
    rank = g.loc[g["sup"] == "LESTE", "rank"].dropna()
    assert list(rank) == list(range(1, len(rank) + 1))                               # 1, 2, 3… só com a Leste


def test_sem_sup_do_painel_o_ranking_e_o_de_antes(tmp_path):
    d = tmp_path / "dados"
    gera_pasta(str(d), n_ligacoes=80, n_grupos=3)
    s = Sessao(str(d), progresso=lambda pct, desc: None)
    s.preparar()
    s.continuar()
    g, _ = monta_garantia(s.ctx)
    com = g["mVal"].notna()
    assert list(g.loc[com, "rank"]) == [float(i + 1) for i in g.index[com]]


def test_navegador_esconde_as_de_outra_sup():
    rel = open(os.path.join(os.path.dirname(__file__), "..", "faturamento", "assets", "relatorio.js"), encoding="utf-8").read()
    assert "GAR.supPainel = j.supPainel || ''" in rel and "function garDoPainel(lig, v)" in rel
    assert "if (!garSupDoPainel(d.sup)) return false;" in rel                        # Top 1000, aumentos e quedas, situação
    assert rel.count("&& garDoPainel(k.slice(k.lastIndexOf('|') + 1), v)") == 2      # O.S. abertas e encerradas
    assert "garDoPainel(k.slice(GAR.ref.length + 1), v)" in rel                      # Análise de Garantia e Resumo de Ganhos

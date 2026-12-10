# -*- coding: utf-8 -*-
"""Leste: as linhas RI da DRE abrem pelos projetos do RF mesmo sem o arquivo das atividades executadas (orçado de cada
projeto, realizado "-" e todo o realizado na Base). E as setas ▾/▸ copiadas com o texto do RF não atrapalham a leitura."""
import pandas as pd
import pytest

from dados_sinteticos import gera_pasta
from faturamento import Sessao, dre
from faturamento.leitura import processa_orcado
from faturamento.projetos import SEM_PROJETO, chave_projeto, linhas_dre, tem_projetos


@pytest.fixture(scope="module")
def sessao(tmp_path_factory):
    destino = tmp_path_factory.mktemp("so_orcado") / "dados"
    gera_pasta(str(destino), com_dre=True)                    # sem atividades e sem tabela de frentes
    s = Sessao(str(destino), progresso=lambda p, t: None)
    s.preparar()
    s.continuar()
    return s


def _rf(ctx, caminho):
    mm, aa = ctx.ref_atual.split("/")
    mes = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"][int(mm) - 1] + "/" + aa[2:]
    sup = ctx.orcado[next(iter(ctx.orcado))]["dados"]["Sup"].iloc[0]
    linhas = [("▸ Fat. Bruto de água - Indireto", 1000.0), ("▾ Projeto Rec. Ind. - Água", 1000.0),
              ("▾ [ C&R ] CORTE E RELIGAÇÃO", 600.0), ("Corte", 300.0), ("Religação", 200.0), ("Outros Água", 60.0), ("Base", 40.0),
              ("▾ [ FISC ] FISCALIZAÇÃO DE CORTADOS", 100.0), ("Notificação", 70.0), ("Religação", 20.0), ("Base", 10.0),
              ("▾ [ VCG ] VEM COM A GENTE", 50.0),
              ("▾ [ CV.A ] CRESCIMENTO VEGETATIVO ÁGUA", 250.0), ("Implantação", 230.0), ("Base", 20.0)]
    pd.DataFrame([{"Sup": sup, "Leste": r, mes: v, "jan/30": 1, "fev/30": 1} for r, v in linhas]).to_excel(
        caminho, sheet_name="Planilha1", index=False)
    return processa_orcado(str(caminho), "Planilha1")


def test_setas_do_rf_sao_ignoradas(tmp_path, sessao):
    longo = _rf(sessao.ctx, tmp_path / "RF10T26.xlsx")
    assert not longo["Rubrica"].str.contains("▾|▸").any()
    assert "[ C&R ] CORTE E RELIGAÇÃO | CORTE" in set(longo["Rubrica"])
    assert chave_projeto("▾ [ C&R ] CORTE E RELIGAÇÃO") == chave_projeto("Corte e Religação")


def test_dre_abre_pelo_orcado_sem_atividades(tmp_path, sessao):
    ctx = sessao.ctx
    assert not tem_projetos(ctx)
    ctx.orcado["RF10T26"] = {"arquivo": "RF10T26.xlsx", "tipo": "rf", "dados": _rf(ctx, tmp_path / "RF10T26.xlsx")}
    try:
        o = dre.orcado(ctx, "RF10T26", dre.TODAS, ctx.ref_atual)
        assert (o["ri_CORTE"], o["ri_RELIGAÇÃO"], o["ri_SANÇÃO"], o["ri_LNA"]) == (300.0, 220.0, 70.0, 280.0)
        real = dre.realizado(ctx, dre.TODAS, ctx.ref_atual)
        rel = linhas_dre(ctx, dre.TODAS, ctx.ref_atual, "RELIGAÇÃO", ["RF10T26"])
        orc = {p: v["RF10T26"] for p, v, _ in rel}
        assert orc["Corte e Religação"] == pytest.approx(200.0) and orc["Fiscalização de Cortados"] == pytest.approx(20.0)
        assert all(r is None for p, _, r in rel if p != SEM_PROJETO)          # sem atividades: realizado "-"
        assert rel[-1][0] == SEM_PROJETO and rel[-1][2] == pytest.approx(real["ri_RELIGAÇÃO"] or 0.0)
        lna = {p: v["RF10T26"] for p, v, _ in linhas_dre(ctx, dre.TODAS, ctx.ref_atual, "LNA", ["RF10T26"])}
        assert lna["Vem com a Gente"] == pytest.approx(50.0) and lna["Crescimento Vegetativo Água"] == pytest.approx(230.0)
        html = dre.tabela_dre(ctx, dre.TODAS, ctx.ref_atual)
        for k in ("ri_CORTE", "ri_RELIGAÇÃO", "ri_LNA", "ri_SANÇÃO"):
            assert f'data-acord="{k}"' in html
        assert html.count('class="dre-projeto" data-de="ri_RELIGAÇÃO"') == 3                  # 2 projetos + Base
    finally:
        del ctx.orcado["RF10T26"]

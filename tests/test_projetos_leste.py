# -*- coding: utf-8 -*-
"""Projetos do RF da Leste ("[ AMPA ] AMPLIAÇÃO DE COBERTURA DE ÁGUA"): reconhecidos pelo nome ou pelo código e ligados
à linha RI Ligações - Água (LNA), como Vem com a Gente e Crescimento Vegetativo Água."""
from faturamento.projetos import chave_projeto, classes_compativeis


def test_ampliacao_de_cobertura_de_agua_fatura_em_lna():
    k = chave_projeto("[ AMPA ] AMPLIAÇÃO DE COBERTURA DE ÁGUA")
    assert k == chave_projeto("AMPA") == chave_projeto("Ampliação de Cobertura de Água")
    compat = classes_compativeis()
    assert compat[k] == {"LNA"}
    for nome in ("[ VCG ] VEM COM A GENTE", "[ CV.A ] CRESCIMENTO VEGETATIVO ÁGUA"):
        assert compat[chave_projeto(nome)] == {"LNA"}
    assert compat[chave_projeto("[ FISC ] FISCALIZAÇÃO DE CORTADOS")] == {"CORTE", "SANÇÃO"}

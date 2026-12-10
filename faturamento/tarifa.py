# -*- coding: utf-8 -*-
"""Estrutura tarifária: faixas por categoria e mínimo por economia.

Padrão em regras.json ("estrutura_tarifaria"); uma planilha na pasta substitui o padrão — arquivo com "tarif" no nome
ou com a aba tblTarifas (colunas Categoria, Limite Inicial, Limite Final, Tarifa Normal, Tarifa Progressiva) e, se
houver, a aba tblMinimo (Categoria, Limite por economia). O cálculo do valor fica em assets/tarifa.js (relatório e
site); valor_pela_media() abaixo é a mesma regra em Python (testes e conferência).
"""
import copy
import os

import pandas as pd

from .config import CONSUMO_MINIMO_POR_CATEGORIA, MINIMO_POR_TIPO_ECONOMIA, REGRAS, chave_texto
from .formatacao import normaliza_texto

PADRAO = REGRAS.get("estrutura_tarifaria", {"faixas": [], "minimos": {}})
PADRAO_NOVA = REGRAS.get("estrutura_tarifaria_nova") or {}
_MINIMOS_ORIGINAIS = dict(CONSUMO_MINIMO_POR_CATEGORIA)
_POR_TIPO_ORIGINAIS = dict(MINIMO_POR_TIPO_ECONOMIA)


def _linha_cabecalho(df, exigidas):
    for i in range(min(len(df), 30)):
        chaves = {chave_texto(v) for v in df.iloc[i].tolist() if isinstance(v, str)}
        if exigidas <= chaves:
            return i
    return None


def _tabela(livro, aba, exigidas):
    bruto = livro.parse(aba, header=None)
    i = _linha_cabecalho(bruto, exigidas)
    if i is None:
        return None
    df = bruto.iloc[i + 1:].copy()
    df.columns = [chave_texto(v) for v in bruto.iloc[i].tolist()]
    return df


def abas_de_tarifa(nomes_abas, nome_arquivo=""):
    """Aba da estrutura tarifária num livro (tblTarifas / Estrutura Tarifária / Tarifas…) ou None."""
    for a in nomes_abas:
        if chave_texto(a) in ("TBLTARIFAS", "ESTRUTURATARIFARIA", "TARIFA", "TARIFAS"):
            return a
    if "TARIF" in chave_texto(os.path.basename(nome_arquivo)) and nomes_abas:
        return nomes_abas[0]
    return None


def processa_tarifa(caminho, aba):
    """{faixas, minimos} lidos da planilha (vazio se a aba não tiver as colunas esperadas)."""
    from .leitura import livro_excel
    livro = livro_excel(caminho)
    exig = {"CATEGORIA", "LIMITEINICIAL", "LIMITEFINAL", "TARIFANORMAL"}
    df = _tabela(livro, aba, exig)
    if df is None:                              # aba indicada sem a tabela: procura nas outras
        for a in livro.sheet_names:
            df = _tabela(livro, a, exig)
            if df is not None:
                break
    if df is None:                              # formato "Área A": Categoria, Minimo, Faixa ate, Tarifa Normal, Tarifa Progressiva
        for a in livro.sheet_names:
            bruto = livro.parse(a, header=None)
            lida = _formato_area(bruto)
            if lida and len(lida["faixas"]) > len({f[0] for f in lida["faixas"]}):   # Leste: mínimos com "Faixa até" não são Área A
                return {**lida, "nova": True}
    faixas = []
    if df is not None:
        prog = "TARIFAPROGRESSIVA" if "TARIFAPROGRESSIVA" in df.columns else "TARIFANORMAL"
        for _, r in df.iterrows():
            cat = r.get("CATEGORIA")
            if not isinstance(cat, str) or not cat.strip():
                continue
            nums = [pd.to_numeric(r.get(c), errors="coerce") for c in ("LIMITEINICIAL", "LIMITEFINAL", "TARIFANORMAL", prog)]
            if any(pd.isna(x) for x in nums):
                continue
            faixas.append([cat.strip().upper(), *(float(x) for x in nums)])
    minimos, limitados = {}, {}
    com_faixa = {_n(f[0]) for f in faixas}
    for a in livro.sheet_names:
        m = None
        for col_min in ("LIMITEPORECONOMIA", "MINIMOM3PORECONOMIA", "MINIMOPORECONOMIA", "MINIMO"):
            m = _tabela(livro, a, {"CATEGORIA", col_min})
            if m is not None:
                break
        if m is None:
            continue
        col = lambda *ini: next((c for c in m.columns if isinstance(c, str) and c.startswith(ini)), None)
        c_lim, c_mes, c_ate = col("LIMITAAOMINIMO"), col("TARIFAMES"), col("FAIXAATE")
        c_norm, c_prog = col("TARIFANORMAL"), col("TARIFAPROGRESSIVA")
        for _, r in m.iterrows():
            cat = r.get("CATEGORIA")
            v = _numero(r.get(col_min))
            if not isinstance(cat, str) or not cat.strip() or v is None:
                continue
            cat = cat.strip().upper()
            minimos[cat] = v
            # tabela de mínimos com a tarifa (ex.: Bairro Legal): categoria sem faixa na tblTarifas ganha a faixa daqui
            ate, normal = _numero(r.get(c_ate)) if c_ate else None, _numero(r.get(c_norm)) if c_norm else None
            if _n(cat) not in com_faixa and ate is not None and normal is not None:
                prog = _numero(r.get(c_prog)) if c_prog else None
                faixas.append([cat, 0.0, ate, normal, normal if prog is None else prog])
                com_faixa.add(_n(cat))
            if c_lim and chave_texto(r.get(c_lim)) in ("SIM", "S", "X", "1", "TRUE", "VERDADEIRO"):
                limitados[cat] = _numero(r.get(c_mes)) if c_mes else None
        break
    return {"faixas": faixas, "minimos": minimos, "limitados": limitados, "nova": eh_nova_pelo_nome(nome_arquivo=caminho)}


def eh_nova_pelo_nome(nome_arquivo):
    """Planilha da tarifa nova (reajuste): "nova", "Área"/"Area" ou "reajuste" no nome do arquivo."""
    n = chave_texto(os.path.splitext(os.path.basename(nome_arquivo))[0])
    return any(p in n for p in ("NOVA", "AREA", "REAJUSTE"))


def _col_que_comeca(cols, prefixo):
    return next((c for c in cols if c.startswith(prefixo)), None)


def _formato_area(bruto):
    """Tabela "Área A": uma linha por faixa (Categoria repetida ou só na 1ª), "Faixa ate (m3)" = fim da faixa (vazio = sem limite) e
    "Minimo (m3 por economia)" na 1ª linha da categoria. Devolve {faixas, minimos} ou None."""
    for i in range(min(len(bruto), 30)):
        chaves = [chave_texto(v) if isinstance(v, str) else "" for v in bruto.iloc[i].tolist()]
        c_cat = "CATEGORIA" if "CATEGORIA" in chaves else None
        c_fim, c_norm = _col_que_comeca(chaves, "FAIXAATE"), _col_que_comeca(chaves, "TARIFANORMAL")
        if not (c_cat and c_fim and c_norm):
            continue
        c_prog, c_min = _col_que_comeca(chaves, "TARIFAPROGRESSIVA"), _col_que_comeca(chaves, "MINIMO")
        pos = {c: chaves.index(c) for c in (c_cat, c_fim, c_norm, c_prog, c_min) if c}
        faixas, minimos, cat, ini = [], {}, None, 0
        for _, r in bruto.iloc[i + 1:].iterrows():
            v = r.iloc[pos[c_cat]]
            normal = pd.to_numeric(r.iloc[pos[c_norm]], errors="coerce")
            if pd.isna(normal):
                continue                                         # notas de rodapé
            if isinstance(v, str) and v.strip() and v.strip().upper() != cat:   # categoria nova (pode vir repetida nas faixas)
                cat, ini = v.strip().upper(), 0
                if c_min:
                    m = pd.to_numeric(r.iloc[pos[c_min]], errors="coerce")
                    if not pd.isna(m):
                        minimos[cat] = float(m)
            if cat is None:
                continue
            fim = pd.to_numeric(r.iloc[pos[c_fim]], errors="coerce")
            fim = 99999999999.0 if pd.isna(fim) else float(fim)
            prog = pd.to_numeric(r.iloc[pos[c_prog]], errors="coerce") if c_prog else normal
            faixas.append([cat, float(ini), fim, float(normal), float(normal if pd.isna(prog) else prog)])
            ini = fim + 1
        return {"faixas": faixas, "minimos": minimos} if faixas else None
    return None


def _numero(v):
    """Número da célula: aceita texto brasileiro ("R$  14,00", "0,93333"); None se vazio ou não for número."""
    if isinstance(v, str):
        s = v.replace("R$", "").replace("\xa0", "").strip()
        if "," in s:
            s = s.replace(".", "").replace(",", ".")
        v = s
    x = pd.to_numeric(v, errors="coerce")
    return None if pd.isna(x) else float(x)


_aplicada = {"sim": False}


def define_tarifa(ctx, lida=None, arquivo="", nova=None, arquivo_nova=""):
    """Tarifa da análise: a da planilha da pasta (quando tem faixas) ou a padrão. Com planilha, os mínimos dela valem
    para todo o painel (consumo mínimo, acima × abaixo do mínimo, etapa 2); sem planilha, vale o consumo mínimo do
    regras.json (e a tarifa usa esses mesmos mínimos)."""
    t = copy.deepcopy(PADRAO)
    t.pop("_comentario", None)
    t["fonte"] = "padrão (regras.json)"
    if _aplicada["sim"]:                     # análise anterior usou mínimos de uma planilha: volta ao regras.json
        CONSUMO_MINIMO_POR_CATEGORIA.clear(); CONSUMO_MINIMO_POR_CATEGORIA.update(_MINIMOS_ORIGINAIS)
        MINIMO_POR_TIPO_ECONOMIA.clear(); MINIMO_POR_TIPO_ECONOMIA.update(_POR_TIPO_ORIGINAIS)
        _aplicada["sim"] = False
    t["limitados"] = dict(t.get("limita_ao_minimo") or {})
    t.pop("limita_ao_minimo", None)
    t.pop("_comentario_limita_ao_minimo", None)
    if lida and lida.get("faixas"):
        # a planilha manda; categoria do padrão que ela não traz (ex.: Bairro Legal) continua com a faixa do padrão
        da_planilha = {_n(f[0]) for f in lida["faixas"]}
        t["faixas"] = list(lida["faixas"]) + [f for f in t["faixas"] if _n(f[0]) not in da_planilha]
        t["limitados"].update(lida.get("limitados") or {})
        t["fonte"] = arquivo or "planilha da pasta"
        if lida.get("minimos"):
            for cat, v in lida["minimos"].items():
                CONSUMO_MINIMO_POR_CATEGORIA[cat] = v
            if "PUBLICA" in lida["minimos"]:  # PUB. ESTADUAL segue a PÚBLICA, como na planilha
                CONSUMO_MINIMO_POR_CATEGORIA["PUB. ESTADUAL"] = lida["minimos"]["PUBLICA"]
            for coluna, categoria in REGRAS["categoria_por_tipo_de_economia"].items():
                if categoria in CONSUMO_MINIMO_POR_CATEGORIA:
                    MINIMO_POR_TIPO_ECONOMIA[coluna] = CONSUMO_MINIMO_POR_CATEGORIA[categoria]
            _aplicada["sim"] = True
    t["minimos"] = dict(CONSUMO_MINIMO_POR_CATEGORIA)      # a tarifa usa os mesmos mínimos do painel
    # tarifa nova (reajuste): a da planilha da pasta ou a do regras.json; vale a partir da vigência, rateada pelos dias de leitura
    n = nova if nova and nova.get("faixas") else PADRAO_NOVA
    if n.get("faixas") and PADRAO_NOVA.get("vigencia"):
        da_nova = {_n(f[0]) for f in n["faixas"]}              # categoria que a tarifa nova não traz (ex.: Bairro Legal) fica com a atual
        t["nova"] = {"faixas": list(n["faixas"]) + [f for f in t["faixas"] if _n(f[0]) not in da_nova],
                     "minimos": {**t["minimos"], **(n.get("minimos") or {})}, "limitados": dict(t["limitados"]),
                     "fonte": arquivo_nova if nova and nova.get("faixas") else "padrão (regras.json)"}
        t["vigencia"] = PADRAO_NOVA["vigencia"]
    ctx.tarifa = t
    return t


# ---------- rateio pelos dias de leitura (tarifa antiga × nova) ----------
def _data(v):
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    try:
        if isinstance(v, str) and "/" in v:              # cronograma: dd/mm/aaaa
            return pd.to_datetime(v.strip(), dayfirst=True).date()
        return pd.Timestamp(v).date()
    except (ValueError, TypeError):
        return None


def fracao_nova(leitura, dias, vigencia, ref=None):
    """Parte (0 a 1) dos dias de leitura que caem na tarifa nova: dias depois = leitura − vigência, dias antes =
    vigência − leitura anterior (leitura 02/12 com 29 dias, anterior 03/11 e vigência 01/12 → 28 antes e 1 depois = 1/29).
    Sem data de leitura: pela referência (mês antes da vigência = 0; depois = 1; o próprio mês da vigência = metade)."""
    vig = _data(vigencia)
    if vig is None:
        return 0.0
    lei = _data(leitura)
    try:
        dias = float(dias)
    except (TypeError, ValueError):
        dias = 0.0
    if lei is not None and dias > 0:
        depois = (lei - vig).days
        return max(0.0, min(1.0, depois / dias))
    if lei is not None:
        return 1.0 if lei >= vig else 0.0
    if ref:
        mm, aa = str(ref)[:2], str(ref)[3:]
        chave = (int(aa), int(mm)) if aa.isdigit() and mm.isdigit() else None
        if chave:
            return 0.0 if chave < (vig.year, vig.month) else 1.0 if chave > (vig.year, vig.month) else 0.5
    return 0.0


def periodos_de_leitura(ctx, ref):
    """{grupo: (data da leitura, qts. dias)} do cronograma no mês `ref` (chave = chave_grupo)."""
    crono = getattr(ctx, "cronograma_leitura", None)
    if crono is None or not len(crono) or "Qts. Dias" not in crono.columns:
        return {}
    c = crono[crono["Referencia Cronograma"] == ref].drop_duplicates("Grupo", keep="last")
    return {str(g): (d, q) for g, d, q in zip(c["Grupo"], c["Data da Leitura"], c["Qts. Dias"])}


def fracoes_do_mes(ctx, ref, grupos):
    """{grupo: {f, leitura, dias, antes, depois}} da tarifa nova para os grupos (nome como na base)."""
    t = getattr(ctx, "tarifa", None) or {}
    if not t.get("nova"):
        return {}
    from .leitura import chave_grupo
    per = periodos_de_leitura(ctx, ref)
    saida = {}
    for g in grupos:
        lei, dias = per.get(chave_grupo(g), (None, None))
        f = fracao_nova(lei, dias, t["vigencia"], ref)
        d = _data(lei)
        try:
            n = int(round(float(dias))) if dias is not None and not pd.isna(dias) else None
        except (TypeError, ValueError):
            n = None
        saida[str(g).strip()] = {"f": round(f, 6), "leitura": d.isoformat() if d else None, "dias": n,
                                 "depois": int(round(f * n)) if n else None, "antes": int(round((1 - f) * n)) if n else None}
    return saida


def tarifa_do_mes(ctx, ref, grupos):
    """Tarifa da análise para o navegador (tarifa.js), com a parte nova de cada grupo no mês `ref` (fracoes)."""
    t = dict(getattr(ctx, "tarifa", None) or {})
    if t.get("nova"):
        t["fracoes"] = fracoes_do_mes(ctx, ref, sorted({str(g).strip() for g in grupos if str(g).strip()}))
        t["ref"] = ref
    return t


def valor_no_periodo(tab, media, categoria, eco, esgoto=False, f=0.0):
    """Valor rateado pelos dias: consumo por dia × dias antes da vigência na tarifa antiga + o resto na nova, com as
    faixas e o mínimo proporcionais aos dias (o mesmo que valor antigo × parte antiga + valor novo × parte nova)."""
    antigo = valor_pela_media(tab, media, categoria, eco, esgoto) if f < 1 else 0.0
    novo = valor_pela_media(tab["nova"], media, categoria, eco, esgoto) if f > 0 and tab.get("nova") else antigo
    return antigo * (1 - f) + novo * f


def reajuste_do_grupo(tab, eco, volume):
    """Tarifa nova ÷ antiga para o consumo do grupo (economias por tipo somadas e volume total); 1 sem tarifa nova."""
    if not tab or not tab.get("nova") or not volume:
        return 1.0
    a = valor_pela_media(tab, volume, "RESIDENCIAL", eco)
    n = valor_pela_media(tab["nova"], volume, "RESIDENCIAL", eco)
    return n / a if a else 1.0


# ---------- mesma regra do assets/tarifa.js ----------
def _n(s):
    return normaliza_texto(s)


def _minimo_de(tab, cat):
    c = "PUBLICA" if _n(cat) == "PUB. ESTADUAL" else _n(cat)
    for k, v in tab["minimos"].items():
        if _n(k) == c:
            return float(v)
    return 0.0


_PADRAO_TIPOS = {"RESIDENCIAL", "SOCIAL", "COMERCIAL", "PEQ. COMERCIO", "INDUSTRIAL", "PUBLICA", "PUB. ESTADUAL"}


def _rotulos(categoria, tab=None):
    c = _n(categoria)
    if tab and c not in _PADRAO_TIPOS and any(_n(f[0]) == c for f in tab["faixas"]):
        return {k: c for k in ("res", "com", "ind", "pub")}      # categoria com tarifa própria (ex.: Bairro Legal)
    return {"res": c if c in ("RESIDENCIAL", "SOCIAL") else "RESIDENCIAL",
            "com": c if c in ("COMERCIAL", "PEQ. COMERCIO") else "COMERCIAL",
            "ind": "INDUSTRIAL",
            "pub": c if c in ("PUBLICA", "PUB. ESTADUAL") else "PUBLICA"}


def _valor_categoria(tab, cat, qty, total):
    if not qty or not total:
        return 0.0
    progressivo = total > _minimo_de(tab, cat) * qty
    soma = 0.0
    for c, ini, fim, normal, prog in tab["faixas"]:
        if _n(c) != _n(cat):
            continue
        lim_inf, lim_sup = max(ini - 1, 0) * qty, fim * qty
        vol = max((total if total < lim_sup else lim_sup) - lim_inf, 0)
        soma += vol * (prog if progressivo else normal)
    return soma


def _limite(tab, categoria):
    """(limita, R$ por economia no mês ou None) da categoria que limita ao mínimo."""
    c = _n(categoria)
    for k, v in (tab.get("limitados") or {}).items():
        if _n(k) == c:
            return True, (None if v is None else float(v))
    return False, None


def minimo_ligacao(tab, categoria, eco):
    r = _rotulos(categoria, tab)
    return sum(_minimo_de(tab, r[k]) * eco.get(k, 0) for k in ("res", "com", "ind", "pub") if eco.get(k, 0) > 0)


def valor_pela_media(tab, media, categoria, eco, esgoto=False):
    """Valor (R$) de `media` m³ para a ligação (categoria, economias {res, com, ind, pub}, com/sem esgoto)."""
    r = _rotulos(categoria, tab)
    q = {k: float(eco.get(k, 0) or 0) for k in ("res", "com", "ind", "pub")}
    total_eco = sum(q.values())
    limita, por_eco = _limite(tab, categoria)
    if limita:                                  # conta sempre a do mínimo: valor fixo por economia (ou mínimo × tarifa)
        v = (por_eco * total_eco if por_eco is not None
             else _valor_categoria(tab, categoria, total_eco, _minimo_de(tab, categoria) * total_eco))
        return v * (2 if esgoto else 1)
    mins = {k: _minimo_de(tab, r[k]) * q[k] for k in q}
    soma = sum(mins[k] for k in q if q[k] > 0)
    extra = ((media - soma) if media > soma else 0) / total_eco if total_eco else 0
    v = sum(_valor_categoria(tab, r[k], q[k], (mins[k] + extra * q[k]) if q[k] else 0) for k in q)
    return v * (2 if esgoto else 1)

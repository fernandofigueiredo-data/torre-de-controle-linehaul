"""Monta docs/apresentacao/torre-de-controle-linehaul.pptx: perguntas e respostas do projeto em 9 slides.

Os números saem do próprio .pbix, então slide e painel não divergem e não é preciso acesso ao banco.
As cores vêm de docs/design-system/tokens.json. Os gráficos são nativos do PowerPoint, editáveis.

    uv run --with pbix-mcp==0.9.153 --with python-pptx python docs/apresentacao/construir_apresentacao.py
"""
import json
import tempfile
from pathlib import Path

import pandas as pd
from pbix_mcp import server
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

RAIZ = Path(__file__).resolve().parents[2]
PBIX = RAIZ / "projetos" / "powerbi" / "torre-de-controle-linehaul.pbix"
SAIDA = Path(__file__).resolve().parent / "torre-de-controle-linehaul.pptx"
COR = {k: v["hex"][1:] for k, v in json.loads(
    (RAIZ / "docs" / "design-system" / "tokens.json").read_text(encoding="utf-8"))["cores"].items()}
BRANCO, FONTE = COR["superficie"], "Arial"
PASSOS = ["Contexto", "Dados", "Insight", "Implicações", "Ação"]
RODAPE = ("Torre de Controle Linehaul  |  Jan a set de 2025  |  Viagens simuladas sobre malha real. "
          "Projeto independente, sem vínculo com a Shopee")
ORIGEM = "Fonte: painel do projeto (schema mart, dbt no PostgreSQL), jan a set de 2025. "
META = 0.9


# ---------------------------------------------------------------- números

def ler_painel():
    server.pbix_open(str(PBIX), "deck")
    with tempfile.TemporaryDirectory() as pasta:
        t = {}
        for nome in ("fViagem", "fParada", "dRota", "dTransportadora"):
            arquivo = Path(pasta) / f"{nome}.csv"
            server.pbix_export_table_csv("deck", nome, str(arquivo))
            t[nome] = pd.read_csv(arquivo, encoding="utf-8-sig")
    server.pbix_close("deck", force=True)
    v = t["fViagem"].merge(t["dRota"][["rota_id", "Rota"]]).merge(t["dTransportadora"])
    return v, t["fParada"].merge(v[["Viagem", "Transportadora"]])


def numeros():
    v, p = ler_painel()
    atr = v[v.no_prazo == 0]
    rota, r = v.groupby("Rota"), pd.DataFrame()
    r["gross"], r["viagens"], r["atrasos"] = rota.no_prazo.mean(), rota.size(), atr.groupby("Rota").size()
    r["alem"] = (r.atrasos - (1 - META) * r.viagens).clip(lower=0)
    r["folga"] = rota.tt_oficial_min.max() - rota.transito_min.median()
    for m in (5, 10):
        r[f"mais{m}"] = (v.atraso_min <= m).groupby(v.Rota).mean()
    causas = atr.groupby(["Rota", "Causa provável"]).size().unstack(fill_value=0)
    t = v.groupby("Transportadora").agg(saida=("saiu_no_horario", "mean"), desvio=("fora_rota", "mean"), n=("Viagem", "size"))
    t["quebras"] = p[p["Tipo de parada"] == "Parada não prevista"].groupby("Transportadora").size() / t.n * 1000
    curtas = v.Rota.isin(["Franca", "Araraquara"]) & (v.atraso_min <= 10)
    return {"v": v, "r": r.sort_values("gross"), "causas": causas, "t": t.sort_values("saida"),
            "gross": v.no_prazo.mean(), "net": v.no_prazo_net.mean(), "n": len(v), "atrasos": len(atr),
            "atraso_medio": atr.atraso_min.mean(), "todas": atr["Causa provável"].value_counts(),
            "gross_novo_tt": ((v.no_prazo == 1) | curtas).mean()}


def br(x, casas=1):
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x, casas=1):
    return br(100 * x, casas) + "%"


# ---------------------------------------------------------------- primitivas

def rgb(h):
    return RGBColor.from_string(h)


def caixa(s, x, y, w, h, fundo=BRANCO, borda=COR["linha"], forma=MSO_SHAPE.ROUNDED_RECTANGLE):
    f = s.shapes.add_shape(forma, Inches(x), Inches(y), Inches(w), Inches(h))
    if forma == MSO_SHAPE.ROUNDED_RECTANGLE:
        f.adjustments[0] = 0.03 / min(w, h)   # canto de ~2 px, como no site
    f.fill.solid()
    f.fill.fore_color.rgb = rgb(fundo)
    if borda:
        f.line.color.rgb, f.line.width = rgb(borda), Pt(0.75)
    else:
        f.line.fill.background()
    f.shadow.inherit = False
    return f


def texto(s, x, y, w, h, partes, ancora=MSO_ANCHOR.TOP, alinhar=PP_ALIGN.LEFT, espaco=None):
    """partes: parágrafos (texto, tamanho, cor, negrito[, itálico[, espaço antes]])."""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap, tf.vertical_anchor = True, ancora
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, (t, tam, c, neg, *resto) in enumerate(partes):
        par = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        par.alignment = alinhar
        if len(resto) > 1:
            par.space_before = Pt(resto[1])
        run = par.add_run()
        run.text = t
        f = run.font
        f.name, f.size, f.bold, f.italic, f.color.rgb = FONTE, Pt(tam), neg, bool(resto and resto[0]), rgb(c)
        if espaco:
            f._element.set("spc", espaco)
    return tb


def rotulo(s, x, y, w, t, c=COR["foco"]):
    return texto(s, x, y, w, 0.3, [(t.upper(), 10, c, True)], espaco="200")


def bolinha(s, x, y, d, simbolo, fundo, c=BRANCO, tam=16, borda=None):
    b = caixa(s, x, y, d, d, fundo, borda, MSO_SHAPE.OVAL)
    tf = b.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = simbolo
    run.font.name, run.font.size, run.font.bold, run.font.color.rgb = FONTE, Pt(tam), True, rgb(c)


def trilha(s, atual, escuro):
    x0, y, passo = 8.55, 0.42, 0.87
    for i, nome in enumerate(PASSOS):
        x = x0 + i * passo
        if i < len(PASSOS) - 1:
            ln = s.shapes.add_connector(1, Inches(x + 0.4), Inches(y + 0.15), Inches(x + passo + 0.04), Inches(y + 0.15))
            ln.line.color.rgb, ln.line.width = rgb(COR["contexto"]), Pt(1)
            ln.shadow.inherit = False
        fundo = COR["foco"] if i < atual else COR["critico-texto"] if i == atual else BRANCO
        bolinha(s, x + 0.07, y, 0.3, str(i + 1), fundo, BRANCO if i <= atual else COR["texto-2"], 9,
                None if i <= atual else COR["contexto"])
        c = BRANCO if escuro else COR["texto"] if i == atual else COR["texto-2"]
        texto(s, x - 0.2, y + 0.36, 0.84, 0.2, [(nome, 8, c, i == atual)], alinhar=PP_ALIGN.CENTER)


def base(prs, titulo, conclusao, passo, nota, escuro=False):
    s = prs.slides.add_slide(prs.slide_layouts[5])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(COR["escuro"] if escuro else COR["fundo"])
    c, c2 = (BRANCO, COR["linha"]) if escuro else (COR["texto"], COR["texto-2"])
    caixa(s, 0.6, 0.46, 0.09, 0.5, COR["critico"], None, MSO_SHAPE.RECTANGLE)
    t = s.shapes.title                      # título de verdade: aparece no sumário e no leitor de tela
    t.left, t.top, t.width, t.height = Inches(0.85), Inches(0.42), Inches(7.4), Inches(0.6)
    tf = t.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.text = titulo
    tf.paragraphs[0].alignment = PP_ALIGN.LEFT
    f = tf.paragraphs[0].runs[0].font
    f.name, f.size, f.bold, f.color.rgb = FONTE, Pt(28), True, rgb(c)
    texto(s, 0.6, 1.22, 11.9, 0.45, [(conclusao, 15, c2, False, True)])
    trilha(s, passo, escuro)
    texto(s, 0.6, 7.0, 11.0, 0.25, [(RODAPE, 8, c2, False)])
    texto(s, 12.03, 6.98, 0.7, 0.3, [(str(len(prs.slides)), 9, c2, False)], alinhar=PP_ALIGN.RIGHT)
    s.notes_slide.notes_text_frame.text = nota
    return s


# ---------------------------------------------------------------- gráficos e cartões

def barras(s, caixa_, categorias, series, titulo, fmt, maximo, cores_ponto=None, cores_serie=None):
    """Barras horizontais. `series` é {nome: valores}; com uma série, `cores_ponto` pinta cada barra."""
    d = CategoryChartData()
    d.categories = categorias
    for nome, valores in series.items():
        d.add_series(nome, valores)
    ch = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, *[Inches(k) for k in caixa_], d).chart
    ch.font.name, ch.font.size, ch.font.color.rgb = FONTE, Pt(10), rgb(COR["texto-2"])
    ch.has_title = True
    ch.chart_title.text_frame.text = titulo
    f = ch.chart_title.text_frame.paragraphs[0].runs[0].font
    f.name, f.size, f.bold, f.color.rgb = FONTE, Pt(12), True, rgb(COR["texto"])
    ch.has_legend = len(series) > 1
    if ch.has_legend:
        ch.legend.position, ch.legend.include_in_layout = XL_LEGEND_POSITION.BOTTOM, False
        ch.legend.font.size = Pt(10)
    va, ca, pl = ch.value_axis, ch.category_axis, ch.plots[0]
    va.visible, va.has_major_gridlines, va.minimum_scale, va.maximum_scale = False, False, 0, maximo
    ca.reverse_order = True
    ca.format.line.color.rgb = rgb(COR["linha"])
    ca.tick_labels.font.size = Pt(10)
    pl.gap_width, pl.has_data_labels = (45 if len(series) == 1 else 60), True
    if len(series) > 1:
        pl.overlap = -5
    dl = pl.data_labels
    dl.number_format, dl.number_format_is_linked, dl.position = fmt, False, XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size, dl.font.color.rgb = Pt(10), rgb(COR["texto"])
    for i, serie in enumerate(pl.series):
        serie.format.fill.solid()
        serie.format.fill.fore_color.rgb = rgb((cores_serie or [COR["foco"]])[i])
        for j, c in enumerate(cores_ponto or []):
            serie.points[j].format.fill.solid()
            serie.points[j].format.fill.fore_color.rgb = rgb(c)


AREA = (0.75, 2.1, 7.95, 4.05)


def painel(s, nota):
    caixa(s, 0.6, 2.0, 8.25, 4.75)
    texto(s, 0.85, 6.25, 7.8, 0.45, [(ORIGEM + nota, 8, COR["texto-3"], False)])


def destaque(s, numero, descricao, c=COR["foco"], tam=40):
    caixa(s, 9.15, 2.0, 3.58, 2.45)
    rotulo(s, 9.4, 2.2, 3.1, "Destaque principal")
    texto(s, 9.4, 2.5, 3.1, 0.8, [(numero, tam, c, True)], MSO_ANCHOR.MIDDLE)
    texto(s, 9.4, 3.42, 3.1, 0.95, [(descricao, 12, COR["texto"], False)])


def suporte(s, pares):
    caixa(s, 9.15, 4.65, 3.58, 2.1)
    rotulo(s, 9.4, 4.83, 3.1, "Dado de suporte")
    partes = []
    for i, (num, desc) in enumerate(pares):
        partes += [(num, 16, COR["texto"], True, False, 7 if i else 0), (desc, 10.5, COR["texto-2"], False)]
    texto(s, 9.4, 5.13, 3.1, 1.55, partes)


def cor_da_faixa(g):
    return COR["foco"] if g >= 0.9 else COR["alerta"] if g >= 0.88 else COR["critico"]


# ---------------------------------------------------------------- slides

def capa(prs, n):
    s = prs.slides.add_slide(prs.slide_layouts[5])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(COR["escuro"])
    rotulo(s, 0.8, 1.45, 7, "Portfólio · Análise de dados e BI", "FF7337")
    t = s.shapes.title
    t.left, t.top, t.width, t.height = Inches(0.8), Inches(1.9), Inches(7.0), Inches(2.4)
    tf = t.text_frame
    tf.margin_left = 0
    tf.vertical_anchor = MSO_ANCHOR.BOTTOM
    tf.text = "Por que 4 de 14 rotas ficam fora da meta, e o que corrigir primeiro?"
    tf.paragraphs[0].alignment = PP_ALIGN.LEFT
    f = tf.paragraphs[0].runs[0].font
    f.name, f.size, f.bold, f.color.rgb = FONTE, Pt(34), True, rgb(BRANCO)
    texto(s, 0.8, 4.5, 6.9, 0.9, [(f"Torre de controle de linehaul: {br(n['n'], 0)} viagens de Cravinhos/SP para 14 hubs",
                                  16, COR["linha"], False)])
    texto(s, 0.8, 6.2, 8.5, 0.4, [("Fernando Figueiredo  |  Dados de jan a set de 2025, viagens simuladas  |  Projeto independente",
                                  11, COR["linha"], False)])
    # as 14 rotas do painel: altura é a distância até 75% de GROSS
    for i, g in enumerate(n["r"].gross):
        h = (g - 0.75) * 16
        caixa(s, 8.6 + i * 0.29, 5.6 - h, 0.21, h, cor_da_faixa(g), None, MSO_SHAPE.RECTANGLE)
    y = 5.6 - (META - 0.75) * 16
    ln = s.shapes.add_connector(1, Inches(8.5), Inches(y), Inches(12.7), Inches(y))
    ln.line.color.rgb, ln.line.width = rgb(BRANCO), Pt(1)
    texto(s, 8.6, y - 0.27, 2.0, 0.22, [("meta de 90%", 10, BRANCO, False)])
    texto(s, 8.6, 5.72, 4.1, 0.25, [("Viagens no prazo em cada rota. A escala começa em 75%.", 10, COR["linha"], False)])
    s.notes_slide.notes_text_frame.text = ("Cada barra é uma rota. Laranja está abaixo de 88%, amarelo entre 88% e 90%, azul na meta. "
                                           "As viagens são simuladas; estradas, acidentes, chuva e tráfego são reais.")


def contexto(prs, n):
    s = base(prs, "Contexto", "A média da malha está na meta e esconde quatro rotas fora dela", 0,
             "GROSS é a parcela de viagens que começaram a descarregar até o horário planejado. A meta é 90%.")
    caixa(s, 0.6, 2.05, 7.3, 4.6, COR["foco"], None)
    bolinha(s, 1.0, 2.45, 0.56, "?", BRANCO, COR["foco"])
    rotulo(s, 1.8, 2.62, 5.5, "Pergunta de negócio", BRANCO)
    texto(s, 1.0, 3.2, 6.5, 3.1, [
        ("Quais rotas estão abaixo da meta, e por quê? O tempo prometido é realista? Qual transportadora precisa de "
         "plano de ação? As respostas dizem onde agir primeiro.", 20, BRANCO, True)], MSO_ANCHOR.MIDDLE)
    caixa(s, 8.2, 2.05, 4.53, 2.2)
    rotulo(s, 8.5, 2.28, 4.0, "Por que isso importa")
    texto(s, 8.5, 2.6, 4.0, 0.7, [(br(n["atrasos"], 0), 36, COR["foco"], True)])
    texto(s, 8.5, 3.4, 4.0, 0.7, [(f"viagens atrasaram, em média {br(n['atraso_medio'], 0)} minutos. "
                                  "Caminhão atrasado pode segurar a entrega do dia no hub.", 12, COR["texto"], False)])
    caixa(s, 8.2, 4.45, 4.53, 2.2)
    rotulo(s, 8.5, 4.68, 4.0, "Base analisada")
    texto(s, 8.5, 5.02, 4.0, 0.5, [(f"{br(n['n'], 0)} viagens", 20, COR["texto"], True)])
    texto(s, 8.5, 5.5, 4.0, 1.0, [("14 rotas, 5 transportadoras, 9 meses. Viagens simuladas sobre estradas, acidentes, "
                                  "chuva e tráfego reais.", 12, COR["texto-2"], False)])


def q1(prs, n):
    r = n["r"]
    s = base(prs, "Q1 · Meta", "Quatro rotas ficam abaixo de 90%, e Franca pesa mais que as outras", 1,
             "Além da meta conta os atrasos que passam dos 10% tolerados. Junta gravidade e volume da rota.")
    painel(s, "Laranja: abaixo de 88%. Amarelo: de 88% a 90%. Azul: na meta.")
    barras(s, AREA, list(r.index), {"GROSS": list(r.gross)}, "Viagens no prazo por rota (GROSS), meta de 90%", "0.0%", 1.08,
           [cor_da_faixa(g) for g in r.gross])
    destaque(s, pct(r.gross["Franca"]), "das viagens de Franca chegam no prazo. É a pior das 14 rotas.", COR["critico"])
    suporte(s, [(f"{br(r.alem['Franca'], 0)} de {br(r.alem.sum(), 0)}", "atrasos além da meta nas rotas ruins vêm de Franca"),
                (f"{pct(n['gross'])} → {pct(n['net'])}", "malha sem contar acidente na via: pouco muda")])


def q2(prs, n):
    s = base(prs, "Q2 · Causas", "As rotas ruins atrasam por motivos diferentes: uma solução única não resolve", 1,
             "Causa provável é a maior parcela do atraso medida por horários e GPS, sem ler as causas que o simulador injetou. "
             "Na conferência, ela acertou 96,8% dos casos.")
    painel(s, "Causa provável: a maior parcela do atraso de cada viagem, medida por horários e GPS.")
    ruins = list(n["r"].index[:4])
    c = n["causas"].loc[ruins]
    linhas = []
    for rota in ruins:
        for causa, q in c.loc[rota].sort_values(ascending=False).head(2).items():
            linhas.append((f"{rota}: {causa[0].lower() + causa[1:]}", q / c.loc[rota].sum()))
    barras(s, AREA, [x[0] for x in linhas], {"Parte dos atrasos": [x[1] for x in linhas]},
           "As duas maiores causas em cada rota, em % dos atrasos da rota", "0%", 1.0,
           [COR["critico"], COR["contexto"]] * 4)
    rps = c.loc["Ribeirão Preto Sul"]
    destaque(s, pct(rps.max() / rps.sum(), 0), "dos atrasos de Ribeirão Preto Sul são fila para descarregar, e não estrada.", COR["critico"])
    ub = c.loc["Uberaba"]
    acid = n["todas"][[k for k in n["todas"].index if "cidente" in k]].sum() / n["atrasos"]
    suporte(s, [(pct(ub.max() / ub.sum(), 0), "dos atrasos de Uberaba são retenção fiscal na divisa"),
                (pct(acid, 0), "dos atrasos da malha vêm de acidente na via")])


def q3(prs, n):
    r = n["r"].iloc[:4]
    s = base(prs, "Q3 · Tempo prometido", "Dez minutos a mais de TT recuperam Franca e Araraquara, mas não Uberaba", 1,
             "TT é o tempo de trânsito prometido. A conta supõe a mesma operação com prazo maior: muda a régua, não a estrada. "
             "Ribeirão Preto Sul também subiria, mas lá o problema é a fila no hub.")
    painel(s, "Simulação: viagens com atraso de até 10 min passariam a contar como no prazo.")
    barras(s, AREA, list(r.index), {"Hoje": list(r.gross), "Com 10 min a mais de TT": list(r.mais10)},
           "Viagens no prazo, hoje e com TT 10 minutos maior", "0.0%", 1.1, cores_serie=[COR["contexto"], COR["foco"]])
    destaque(s, f"{pct(r.gross['Franca'], 0)} → {pct(r.mais10['Franca'], 0)}",
             "em Franca. Em Araraquara, de " f"{pct(r.gross['Araraquara'], 0)} para {pct(r.mais10['Araraquara'], 0)}.", tam=32)
    suporte(s, [(f"{br(r.folga['Franca'], 0)} min", "de folga em Franca: a viagem típica cabe no TT, mas qualquer imprevisto estoura"),
                (pct(r.mais10["Uberaba"]), "em Uberaba: segue abaixo da meta")])


def q4(prs, n):
    t = n["t"]
    s = base(prs, "Q4 · Transportadoras", "Expresso Planalto precisa do primeiro plano de ação: uma em cada quatro viagens sai tarde", 1,
             "O GROSS por transportadora não é comparação justa, porque cada uma roda rotas diferentes. A saída do CD depende menos da rota.")
    painel(s, "No horário: saída até 10 min depois do planejado.")
    barras(s, AREA, list(t.index), {"Saída no horário": list(t.saida)}, "Viagens que saem do CD no horário", "0.0%", 1.05,
           [COR["critico"]] + [COR["contexto"]] * 4)
    destaque(s, pct(t.saida.iloc[0]), f"das viagens da Expresso Planalto saem no horário. As outras quatro vão de "
             f"{pct(t.saida.iloc[1], 0)} a {pct(t.saida.iloc[-1], 0)}.", COR["critico"])
    suporte(s, [(f"{br(t.quebras['Via Paulista Cargas'], 0)} por mil viagens", "paradas não previstas na Via Paulista; as outras, até 5"),
                (pct(t.desvio["TransCerrado"]), "das viagens da TransCerrado saem da rota; nas outras, nenhuma")])


def insight(prs, n):
    r = n["r"]
    s = base(prs, "Insight principal", "O problema está em poucos pontos, e cada um tem dono", 2,
             "Franca e Araraquara juntas somam a maior parte dos atrasos além da meta. O ajuste do TT nas duas não depende de terceiros.")
    caixa(s, 0.6, 2.0, 12.13, 1.95, COR["escuro"], None)
    rotulo(s, 1.0, 2.22, 6, "Insight em uma frase", "FF7337")
    texto(s, 1.0, 2.55, 11.3, 1.25, [
        ("Quatro rotas ficam fora da meta. Em duas, o prazo tem pouca folga; nas outras duas, "
         "o caminhão fica parado no posto fiscal ou na fila do hub.", 20, BRANCO, True)], MSO_ANCHOR.MIDDLE)
    caixa(s, 0.6, 4.2, 6.6, 2.55)
    ruins = r[r.alem > 0]
    barras(s, (0.75, 4.28, 6.3, 2.4), list(ruins.index), {"Além da meta": [float(x) for x in ruins.alem]},
           "Atrasos além dos 10% tolerados", "0", float(ruins.alem.max()) * 1.15,
           [COR["critico"] if k in ("Franca", "Araraquara") else COR["contexto"] for k in ruins.index])
    caixa(s, 7.5, 4.2, 5.23, 2.55)
    rotulo(s, 7.8, 4.4, 4.6, "Evidência")
    parte = ruins.alem[["Franca", "Araraquara"]].sum() / ruins.alem.sum()
    texto(s, 7.8, 4.75, 1.8, 0.8, [(pct(parte, 0), 36, COR["critico"], True)], MSO_ANCHOR.MIDDLE)
    texto(s, 9.6, 4.75, 2.9, 0.8, [("dos atrasos além da meta estão em Franca e Araraquara", 12, COR["texto"], False)], MSO_ANCHOR.MIDDLE)
    texto(s, 7.8, 5.75, 4.65, 0.85, [(f"Com 10 min a mais de TT só nessas duas rotas, o GROSS da malha iria de "
                                     f"{pct(n['gross'])} para {pct(n['gross_novo_tt'])}.", 12, COR["texto-2"], False)])


def implicacoes(prs, n):
    fr = n["causas"].loc["Franca"]
    desvio = fr[[k for k in fr.index if "esvio" in k]].sum()
    s = base(prs, "Implicações", "O que esse resultado significa para a operação", 3,
             "O risco é declarar vitória com a régua nova. Por isso o acompanhamento precisa mostrar os dois números, antes e depois.")
    caixa(s, 0.6, 2.05, 5.95, 4.6)
    bolinha(s, 0.95, 2.4, 0.56, "i", COR["foco"])
    rotulo(s, 1.7, 2.57, 4.5, "Para a torre de controle")
    texto(s, 0.95, 3.2, 5.25, 3.2, [
        ("Cobrar todas as transportadoras do mesmo jeito não resolve. O ganho vem de quatro conversas: "
         "planejamento (TT), hub de Ribeirão Preto Sul (doca), fiscal (Uberaba) e Expresso Planalto (saída).",
         18, COR["texto"], True)], MSO_ANCHOR.MIDDLE)
    caixa(s, 6.78, 2.05, 5.95, 4.6, COR["critico-claro"], COR["critico"])
    bolinha(s, 7.13, 2.4, 0.56, "!", COR["critico-texto"])
    rotulo(s, 7.88, 2.57, 4.5, "Risco", COR["critico-texto"])
    texto(s, 7.13, 3.15, 5.25, 1.2, [(f"{desvio} de {fr.sum()}", 48, COR["texto"], True)], MSO_ANCHOR.MIDDLE)
    texto(s, 7.13, 4.5, 5.25, 1.9, [
        ("atrasos de Franca são desvio de rota. Aumentar o TT melhora o indicador, mas pode esconder esse problema. "
         "É preciso tratar o desvio com a TransCerrado ao mesmo tempo.", 14, COR["texto"], False)])


def proximos(prs, n):
    s = base(prs, "Próximos passos", "Na simulação, as ações 2 a 4 levam a malha de 90,9% a 94,1% sem mudar o prazo", 4,
             "Na simulação, as ações na operação levam a malha de 90,9% a 94,1%, sem mexer no prazo. Falta o teste numa operação real.", escuro=True)
    caixa(s, 0.6, 2.05, 7.3, 4.6, BRANCO, None)
    bolinha(s, 1.0, 2.35, 0.56, "✓", COR["foco"])
    rotulo(s, 1.8, 2.52, 5.5, "Ação recomendada")
    acoes = ["Rever o TT de Franca e Araraquara: 10 minutos a mais.",
             "Plano de saída com a Expresso Planalto: hoje 75% no horário, alvo de 87%.",
             "Escalonar as chegadas em Ribeirão Preto Sul, que tem uma doca só.",
             "Conferir documentos antes da saída para Uberaba e cobrar desvio da TransCerrado."]
    texto(s, 1.0, 3.1, 6.55, 3.4, [(f"{i + 1}. {a}", 15, COR["texto"], True, False, 10 if i else 0) for i, a in enumerate(acoes)],
          MSO_ANCHOR.MIDDLE)
    for y, titulo, corpo in ((2.05, "Responsabilidade", "Planejamento na ação 1; gestão de transportadoras na 2 e na 4; hub na 3."),
                             (4.45, "Prazo sugerido", "TT em 2 semanas; demais em 30 dias. Medir 30 dias antes e depois, com o TT antigo e o novo.")):
        caixa(s, 8.2, y, 4.53, 2.2, COR["foco"], None)
        rotulo(s, 8.5, y + 0.23, 4.0, titulo, BRANCO)
        texto(s, 8.5, y + 0.6, 4.0, 1.45, [(corpo, 14, BRANCO, False)])


def main():
    n = numeros()
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    prs.core_properties.title = "Torre de Controle Linehaul: resultados"
    prs.core_properties.author = "Fernando Figueiredo"
    for slide in (capa, contexto, q1, q2, q3, q4, insight, implicacoes, proximos):
        slide(prs, n)
    prs.save(SAIDA)
    print(f"salvo: {SAIDA.name} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()

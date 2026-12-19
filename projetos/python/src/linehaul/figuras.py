"""Figuras de calibração da semana 1 (PNG estático, modo claro).

    uv run python -m linehaul.figuras
"""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from linehaul import config

TINTA, TINTA_2, GRADE, EIXO = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
AZUL, LARANJA, AQUA = "#257de0", "#f47230", "#00b894"
BOM, ATENCAO, CRITICO = "#0aac23", "#fbb315", "#dc3c3d"
AVISO = "Dados simulados, calibrados com OSM/OSRM, ANTT, ARTESP, PRF e INMET (2025)"

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": EIXO, "axes.labelcolor": TINTA_2, "xtick.color": TINTA_2,
    "ytick.color": TINTA_2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlecolor": TINTA, "axes.titlelocation": "left",
})


def _carregar():
    s = config.SIMULADO
    v = pd.read_parquet(s / "viagens.parquet").merge(pd.read_parquet(s / "gabarito.parquet"), on="viagem_id")
    hubs = pd.read_parquet(s / "dim_hub.parquet").set_index("hub_id")
    v["hub_nome"] = v["hub_id"].map(hubs["nome"])
    return v, hubs


def _rodape(fig):
    fig.text(0.01, 0.01, AVISO, color=TINTA_2, fontsize=8, ha="left", va="bottom")


def gross_por_rota(v):
    g = v.groupby("hub_nome")["no_prazo"].mean().mul(100).sort_values()
    cores = [CRITICO if x < 88 else ATENCAO if x < 90 else BOM for x in g]
    faixas = ["crítica" if x < 88 else "ofensora" if x < 90 else "ok" for x in g]
    fig, ax = plt.subplots(figsize=(8, 5.6))
    ax.barh(g.index, g.values - 70, left=70, color=cores, height=0.62, edgecolor="white", linewidth=2)
    for y, (x, f) in enumerate(zip(g.values, faixas)):
        ax.text(x + 0.3, y, f"{x:.1f}%  {f}", va="center", fontsize=9, color=TINTA)
    for ref in (88, 90):
        ax.axvline(ref, color=TINTA_2, lw=1, ls=(0, (3, 3)))
        ax.text(ref, len(g) - 0.3, f"{ref}%", ha="center", color=TINTA_2, fontsize=8)
    ax.set_xlim(70, 102)
    ax.set_xlabel("GROSS 2025 (% de viagens que encostaram na doca até o horário planejado)")
    ax.xaxis.grid(True, color=GRADE, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_title(f"GROSS por rota a partir do CD Cravinhos · malha {v['no_prazo'].mean():.1%}")
    _rodape(fig)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(config.FIGURAS / "01_gross_por_rota.png", dpi=160)
    plt.close(fig)


def tempos_por_rota(v, hubs):
    rotas = pd.read_parquet(config.REFERENCIA / "rotas_osrm.parquet")
    osrm = rotas[rotas["variante"] == "principal"].set_index("hub_id")["min_osrm"]
    limpas = v[(v["variante"] == "principal") & (v[["incidente_via", "retencao_fiscal", "quebra_veiculo",
                                                       "desvio_rotograma"]].sum(axis=1) == 0)].copy()
    limpas["transito_min"] = (limpas["chegada_portaria"] - limpas["saida_real"]).dt.total_seconds() / 60
    q = limpas.groupby("hub_id")["transito_min"].quantile([0.1, 0.5, 0.9]).unstack()
    tt = v.groupby("hub_id")["tt_oficial_min"].first()
    ordem = osrm.sort_values().index
    y = np.arange(len(ordem))
    fig, ax = plt.subplots(figsize=(8.5, 5.8))
    ax.hlines(y, q.loc[ordem, 0.1], q.loc[ordem, 0.9], color=AZUL, lw=2, alpha=0.45)
    ax.scatter(osrm[ordem], y, s=40, color=TINTA_2, zorder=3, label="Carro, OSRM (real)", edgecolor="white", lw=1.5)
    ax.scatter(q.loc[ordem, 0.5], y, s=48, color=AZUL, zorder=3, label="Caminhão simulado: mediana e p10–p90",
               edgecolor="white", lw=1.5)
    ax.scatter(tt[ordem], y, marker="|", s=260, color=LARANJA, lw=2.5, zorder=4, label="TT oficial")
    for nome in ("Franca", "Araraquara"):
        i = list(hubs.loc[ordem, "nome"]).index(nome)
        ax.annotate("TT curto (injetado)", (tt[ordem].iloc[i], i), xytext=(12, -12), textcoords="offset points",
                    fontsize=8, color=TINTA, arrowprops={"arrowstyle": "-", "color": TINTA_2, "lw": 0.8})
    ax.set_yticks(y, hubs.loc[ordem, "nome"])
    ax.set_xlabel("minutos do CD até a portaria do hub (viagens sem parada)")
    ax.xaxis.grid(True, color=GRADE, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="lower right", fontsize=8.5)
    ax.set_title("Tempo de trânsito: estrada real, caminhão simulado, TT oficial")
    _rodape(fig)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(config.FIGURAS / "02_tempos_por_rota.png", dpi=160)
    plt.close(fig)


def sinais_reais(v):
    antt = pd.read_parquet(config.REFERENCIA / "antt_indice_comercial.parquet").set_index("data")["indice_comercial"]
    diario = v.groupby("data_operacao")["no_prazo"].mean().mul(100)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 5.6), sharex=True)
    a1.plot(antt.index, antt.values, color=TINTA_2, lw=1)
    a1.plot(antt.index, antt.rolling(7, center=True).mean(), color=AZUL, lw=2)
    a1.set_title("Real · veículos comerciais nas praças da BR-050 (ANTT), índice diário (1 = média)")
    a2.plot(diario.index, diario.values, color=TINTA_2, lw=1)
    a2.plot(diario.index, diario.rolling(7, center=True).mean(), color=AZUL, lw=2)
    a2.axhline(90, color=TINTA_2, lw=1, ls=(0, (3, 3)))
    camp = pd.to_datetime(config.carregar()["falhas"]["campanha"]["datas"])
    for d in camp:
        a2.axvline(d, color=LARANJA, lw=1, alpha=0.6)
    a2.text(camp[-3], a2.get_ylim()[0] + 1, " datas de campanha", color=TINTA, fontsize=8)
    a2.set_title("Simulado · GROSS diário da malha (%), linha azul = média de 7 dias")
    for a in (a1, a2):
        a.yaxis.grid(True, color=GRADE, lw=0.8)
        a.set_axisbelow(True)
    _rodape(fig)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(config.FIGURAS / "03_sinais_reais_e_gross.png", dpi=160)
    plt.close(fig)


def mapa(hubs):
    cfg = config.carregar()
    rotas = pd.read_parquet(config.REFERENCIA / "rotas_osrm.parquet")
    acid = pd.read_parquet(config.REFERENCIA / "acidentes_rota.parquet").drop_duplicates(["lat", "lon", "data_hora"])
    fig, ax = plt.subplots(figsize=(7.5, 8))
    ax.scatter(acid["lon"], acid["lat"], s=3, color=LARANJA, alpha=0.35, lw=0,
               label=f"Acidentes 2025 a até 400 m das rotas (ARTESP + PRF): {len(acid):,}".replace(",", "."))
    for r in rotas.itertuples():
        c = np.array(json.loads(r.geometria))
        ax.plot(c[:, 0], c[:, 1], color=AZUL if r.variante == "principal" else TINTA_2,
                lw=2 if r.variante == "principal" else 1, ls="-" if r.variante == "principal" else (0, (2, 2)))
    ax.plot([], [], color=AZUL, lw=2, label="Rotograma (OSRM)")
    ax.plot([], [], color=TINTA_2, lw=1, ls=(0, (2, 2)), label="Rota alternativa (desvio)")
    ax.scatter(hubs["lon"], hubs["lat"], s=60, color="white", edgecolor=TINTA, lw=1.5, zorder=4)
    a_esquerda = {"LM-SRT", "LM-JAB", "LM-ARQ"}
    for h in hubs.itertuples():
        esq = h.Index in a_esquerda
        ax.text(h.lon + (-0.06 if esq else 0.06), h.lat, h.nome, fontsize=8, color=TINTA, va="center",
                ha="right" if esq else "left")
    ax.scatter(cfg["cd"]["lon"], cfg["cd"]["lat"], s=140, marker="s", color=TINTA, zorder=5)
    ax.text(cfg["cd"]["lon"] + 0.08, cfg["cd"]["lat"] - 0.06, "CD Cravinhos", fontsize=9, fontweight="bold")
    ax.axhline(cfg["falhas"]["retencao_fiscal"]["divisa_lat"], color=TINTA_2, lw=0.8, ls=(0, (1, 3)))
    ax.text(-49.05, cfg["falhas"]["retencao_fiscal"]["divisa_lat"] + 0.04, "divisa SP-MG (aprox.)", fontsize=8, color=TINTA_2)
    ax.set_aspect(1 / np.cos(np.radians(-20.5)))
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    fig.legend(frameon=False, loc="upper right", bbox_to_anchor=(0.98, 0.86), fontsize=8)
    ax.set_title("Malha: CD Cravinhos e 14 hubs de last mile")
    fig.text(0.01, 0.01, "Base: OpenStreetMap via OSRM; acidentes ARTESP e PRF 2025. Pontos de hub genéricos.",
             color=TINTA_2, fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(config.FIGURAS / "04_mapa_malha.png", dpi=160)
    plt.close(fig)


def antes_e_depois():
    """Rotas fora da meta: hoje, com as ações na operação e com o TT maior (lê saidas/cenarios/)."""
    pasta = config.RAIZ / "saidas" / "cenarios"
    rotas = pd.read_csv(pasta / "rotas.csv").set_index("rota")
    acoes = pd.read_csv(pasta / "acoes.csv").set_index("cenario")
    linhas = rotas[rotas["antes"] < 90].copy()
    linhas.loc["Malha inteira"] = [acoes.loc["antes", "gross_tt_atual"], acoes.loc["todas", "gross_tt_atual"],
                                   acoes.loc["todas", "gross_tt_novo"]]
    linhas = linhas.iloc[::-1]
    fig, ax = plt.subplots(figsize=(8.4, 4.4))
    series = [("antes", "Hoje", "#757575", "#757575"), ("com_acoes", "Com as ações na operação", "#066BC8", "#066BC8"),
              ("com_acoes_e_tt_novo", "Ações e 10 min a mais de prazo", "white", "#066BC8")]
    for y, (rota, r) in enumerate(linhas.iterrows()):
        ax.plot([r.min(), r.max()], [y, y], color=EIXO, lw=2, zorder=1)
        vistos = set()
        for col, _, miolo, borda in series:
            if round(r[col], 1) in vistos:
                continue
            vistos.add(round(r[col], 1))
            ax.scatter(r[col], y, s=85, color=miolo, edgecolor=borda, linewidth=2, zorder=3)
            ax.text(r[col], y + 0.17, f"{r[col]:.1f}%".replace(".", ","), ha="center", va="bottom", fontsize=9, color=TINTA)
    for _, nome, miolo, borda in series:
        ax.scatter([], [], s=70, color=miolo, edgecolor=borda, linewidth=2, label=nome)
    ax.axvline(90, color=TINTA_2, lw=1, ls=(0, (3, 3)), zorder=0)
    ax.text(90, len(linhas) - 0.35, "meta 90%", ha="center", color=TINTA_2, fontsize=8)
    ax.set_yticks(range(len(linhas)), linhas.index)
    ax.set_ylim(-0.6, len(linhas) - 0.1)
    ax.set_xlim(82, 100)
    ax.set_xlabel("Viagens no prazo, janeiro a setembro de 2025 (%)")
    ax.xaxis.grid(True, color=GRADE, lw=0.8)
    ax.set_axisbelow(True)
    fig.suptitle("Franca e Araraquara só batem a meta com um prazo maior", x=0.01, ha="left", fontsize=12,
                 fontweight="bold", color=TINTA)
    fig.legend(loc="upper left", bbox_to_anchor=(0.005, 0.94), ncol=3, frameon=False, fontsize=9)
    fig.text(0.01, 0.01, "Cenários simulados com as mesmas viagens. Cada ação supõe que a meta dela foi atingida.",
             color=TINTA_2, fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 0.9))
    fig.savefig(config.FIGURAS / "05_antes_e_depois.png", dpi=160)
    plt.close(fig)


def main():
    config.garantir_pastas()
    v, hubs = _carregar()
    gross_por_rota(v)
    tempos_por_rota(v, hubs)
    sinais_reais(v)
    mapa(hubs)
    if (config.RAIZ / "saidas" / "cenarios" / "acoes.csv").exists():
        antes_e_depois()
    print("figuras em", config.FIGURAS)


if __name__ == "__main__":
    main()

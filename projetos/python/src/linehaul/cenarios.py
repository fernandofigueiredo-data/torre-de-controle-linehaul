"""Antes e depois das ações: as mesmas viagens, refeitas com cada ação aplicada.

    uv run python -m linehaul.cenarios

Trânsito, chuva, acidentes, quebras e tempo de descarga de cada viagem ficam iguais. Só muda o que a
ação muda, e o efeito segue adiante: sair antes altera a hora do trânsito, o acidente encontrado e a fila.

Saídas em saidas/cenarios/: acoes.csv, rotas.csv, sensibilidade.csv
"""
import numpy as np
import pandas as pd

from linehaul import config
from linehaul.simulacao import CAUSAS, Gerador

FIM_PAINEL = pd.Timestamp("2025-09-30")  # mesmo período do painel
META = 0.90
REPETICOES = 30

ACOES = {
    "saida": "Saída da Expresso Planalto no ritmo das outras",
    "descarga": "Ribeirão Preto Sul: 60 min entre caminhões, não 30",
    "documentos": "Uberaba: metade das retenções fiscais",
    "desvio": "TransCerrado: metade dos desvios de rota",
}
TRANSPORTADORA_SAIDA, TRANSPORTADORA_DESVIO = "LH-B", "LH-C"
HUB_DESCARGA, HUB_DOCUMENTOS = "LM-RPS", "LM-UBA"
INTERVALO_DESCARGA_MIN = 60
CORTE = 0.5  # hipótese: parcela das retenções e dos desvios que a ação evita
TT_EXTRA = {"LM-FRA": 10, "LM-ARQ": 10}


class Malha:
    """Um ano simulado que pode ser refeito com ou sem as ações."""

    def __init__(self, semente: int | None = None):
        self.g = Gerador(semente)
        self.plano = self.g.planejar()
        gab, paradas = self.g.executar(self.plano)
        self.gab = gab
        self.antes = self.g.montar(self.plano, gab)
        self.paradas = {k: list(p.itertuples(index=False)) for k, p in paradas.groupby("viagem_id")}
        # sorteio próprio: diz quais retenções e desvios a ação evita, sem mexer nos sorteios da base
        rng = np.random.default_rng([self.g.cfg["semente"] if semente is None else semente, 1])
        self.sorteio = dict(zip(self.plano["viagem_id"], rng.random(len(self.plano))))

    def _plano(self, acoes: set) -> pd.DataFrame:
        plano = self.plano.copy()
        if "descarga" in acoes:
            passo = self.g.cfg["escalonamento_min"]
            hub = plano["hub_id"] == HUB_DESCARGA
            ordem = plano[hub].groupby(["data_operacao", "onda"]).cumcount()
            extra = ordem * (INTERVALO_DESCARGA_MIN - passo)
            plano.loc[hub, "saida_planejada"] += pd.to_timedelta(extra, unit="min")
        return plano

    def depois(self, acoes=frozenset(), corte: float = CORTE) -> pd.DataFrame:
        g, acoes = self.g, set(acoes)
        if acoes - set(ACOES):
            raise ValueError(f"ação desconhecida: {acoes - set(ACOES)}")
        f = g.cfg["falhas"]["saida_atrasada"]
        plano = self._plano(acoes)
        base = self.gab.set_index("viagem_id")
        colunas = ["viagem_id", "hub_id", "manobra_min", "descarga_min"]
        linhas = []
        for v, b in zip(plano.itertuples(), base.loc[plano["viagem_id"]].itertuples()):
            r = g.rota[v.hub_id]
            c = dict.fromkeys(CAUSAS, 0.0)
            evita = self.sorteio[v.viagem_id] < corte

            saida = b.saida_atrasada
            if "saida" in acoes and v.transportadora_id == TRANSPORTADORA_SAIDA:
                saida -= b.saida_grave + b.saida_comum * (1 - f["media_min_padrao"] / f["media_min_perfil"])
            c["saida_atrasada"] = saida
            s_real = (v.saida_planejada - g.inicio).total_seconds() / 60 + saida

            paradas = [p for p in self.paradas.get(v.viagem_id, []) if p.tipo != "incidente_via"]
            variante = b.variante
            if "desvio" in acoes and v.transportadora_id == TRANSPORTADORA_DESVIO and evita:
                variante = "principal"
                paradas = [p for p in paradas if p.tipo != "parada_fora_rota"]
            if "documentos" in acoes and v.hub_id == HUB_DOCUMENTOS and evita:
                paradas = [p for p in paradas if p.tipo != "retencao_fiscal"]

            # o sorteio do trânsito é o mesmo; hora do dia e chuva são relidas para a nova saída
            meio = r["tt_base"] / 2
            s_antes = b.t_saida_real
            fator_antes = g._fator_previsivel(r["rota_id"], s_antes + meio, v.data_operacao)
            mult = b.mult if s_real == s_antes else (
                b.mult / fator_antes * g._fator_previsivel(r["rota_id"], s_real + meio, v.data_operacao))
            var = r["variantes"][variante]
            movimento = var["base"] * mult
            c["transito_chuva"] = r["tt_base"] * (mult - 1)
            c["desvio_rotograma"] = (var["base"] - r["tt_base"]) * mult
            for p in paradas:
                c["desvio_rotograma" if p.tipo == "parada_fora_rota" else p.tipo] += p.duracao_min
            c["incidente_via"] = sum(s[2] for s in g._paradas_acidente(r["rota_id"], variante, s_real, movimento))

            parado = sum(p.duracao_min for p in paradas) + c["incidente_via"]
            linhas.append({"viagem_id": v.viagem_id, "variante": variante, "t_saida_real": s_real,
                           "t_portaria": s_real + movimento + parado, "movimento_min": movimento, **c})
        gab = pd.DataFrame(linhas).drop(columns="fila_descarga").merge(self.gab[colunas], on="viagem_id")
        return g.montar(plano, g._rodar_fila(gab))


def no_periodo(v: pd.DataFrame) -> pd.DataFrame:
    return v[v["data_operacao"] <= FIM_PAINEL]


def no_prazo(v: pd.DataFrame, tt_novo: bool = False) -> pd.Series:
    """Viagem no prazo pela régua atual ou com o TT maior em Franca e Araraquara."""
    extra = v["hub_id"].map(TT_EXTRA).fillna(0) if tt_novo else 0
    return v["atraso_min"] <= extra


def cenarios() -> dict[str, set]:
    return {"antes": set(), **{a: {a} for a in ACOES}, "todas": set(ACOES)}


def medir(semente: int | None = None) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    malha = Malha(semente)
    viagens = {n: no_periodo(malha.depois(a)) for n, a in cenarios().items()}
    linhas = [{"cenario": n, "viagens": len(v), "atrasos": int((~no_prazo(v)).sum()),
               "gross_tt_atual": no_prazo(v).mean(), "gross_tt_novo": no_prazo(v, True).mean()}
              for n, v in viagens.items()]
    return pd.DataFrame(linhas).set_index("cenario"), viagens


def main():
    saida = config.RAIZ / "saidas" / "cenarios"
    saida.mkdir(parents=True, exist_ok=True)

    acoes, viagens = medir()
    print("Refazendo com outros sorteios:", REPETICOES)
    outras = [medir(1000 + i)[0] for i in range(REPETICOES)]
    ganhos = pd.DataFrame([o["gross_tt_atual"] - o.loc["antes", "gross_tt_atual"] for o in outras])
    acoes["ganho_pp"] = (acoes["gross_tt_atual"] - acoes.loc["antes", "gross_tt_atual"]) * 100
    acoes["ganho_pp_menor"] = ganhos.min().to_numpy() * 100
    acoes["ganho_pp_mediano"] = ganhos.median().to_numpy() * 100
    acoes["ganho_pp_maior"] = ganhos.max().to_numpy() * 100
    acoes.insert(0, "descricao", ["Sem ações", *ACOES.values(), "As quatro juntas"])

    nomes = {h["id"]: h["nome"] for h in config.carregar()["hubs"]}
    por_hub = lambda n, tt=False: no_prazo(viagens[n], tt).groupby(viagens[n]["hub_id"]).mean()
    rotas = pd.DataFrame({"antes": por_hub("antes"), "com_acoes": por_hub("todas"),
                          "com_acoes_e_tt_novo": por_hub("todas", True)}).sort_values("antes")
    rotas.insert(0, "rota", rotas.index.map(nomes))

    malha = Malha()
    linhas = []
    for corte in (0.25, 0.5, 0.75):
        v = no_periodo(malha.depois({"documentos", "desvio"}, corte))
        g = no_prazo(v).groupby(v["hub_id"]).mean()
        linhas.append({"parcela_evitada": corte, "gross_malha": no_prazo(v).mean(),
                       "gross_uberaba": g[HUB_DOCUMENTOS], "gross_franca": g["LM-FRA"]})
    sensibilidade = pd.DataFrame(linhas)

    percentuais = ["gross_tt_atual", "gross_tt_novo"]
    acoes[percentuais] = (acoes[percentuais] * 100)
    acoes.round(2).to_csv(saida / "acoes.csv")
    rotas.set_index("rota").mul(100).round(1).to_csv(saida / "rotas.csv")
    sensibilidade.mul(100).round(1).to_csv(saida / "sensibilidade.csv", index=False)

    b = viagens["todas"].query("transportadora_id == @TRANSPORTADORA_SAIDA")
    pontual = ((b["saida_real"] - b["saida_planejada"]) <= pd.Timedelta(minutes=10)).mean()
    print(acoes.round(2).to_string())
    print(rotas.set_index("rota").mul(100).round(1).to_string())
    print(sensibilidade.mul(100).round(1).to_string(index=False))
    print(f"Saída no horário da Expresso Planalto depois da ação: {pontual:.1%}")


if __name__ == "__main__":
    main()

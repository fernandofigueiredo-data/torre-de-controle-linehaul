"""Gerador de viagens de line haul com falhas injetadas e gabarito de causas.

    uv run python -m linehaul.simulacao

Saídas em saidas/simulado/:
  viagens.parquet       o que o TMS registra (é isso que o painel e as análises usam)
  gabarito.parquet      minutos de atraso por causa e causa principal (só para conferir a análise)
  paradas_reais.parquet onde e quanto tempo cada caminhão ficou parado (alimenta a telemetria)
  dim_*.parquet         hubs, rotas (com TT oficial) e transportadoras
"""
import json
import math
import string

import numpy as np
import pandas as pd

from linehaul import config, geo

CAUSAS = ["saida_atrasada", "tt_mal_calibrado", "transito_chuva", "desvio_rotograma",
          "incidente_via", "retencao_fiscal", "quebra_veiculo", "fila_descarga"]


def _teto(valor: float, passo: int) -> int:
    return int(math.ceil(valor / passo) * passo)


def _placas(rng, n: int) -> list[str]:
    letras = string.ascii_uppercase
    return ["".join(rng.choice(list(letras), 3)) + str(rng.integers(0, 10)) + rng.choice(list(letras))
            + f"{rng.integers(0, 100):02d}" for _ in range(n)]


class Gerador:
    def __init__(self, semente: int | None = None):
        self.cfg = config.carregar()
        self.rng = np.random.default_rng(self.cfg["semente"] if semente is None else semente)
        self.inicio = pd.Timestamp(self.cfg["periodo"]["inicio"])
        self.fim = pd.Timestamp(self.cfg["periodo"]["fim"])
        self._carregar_referencias()
        self._montar_dimensoes()

    # ---------- referências reais ----------

    def _carregar_referencias(self):
        ref = config.REFERENCIA
        self.rotas_osrm = pd.read_parquet(ref / "rotas_osrm.parquet")
        antt = pd.read_parquet(ref / "antt_indice_comercial.parquet").set_index("data")["indice_comercial"]
        self.indice_antt = antt.reindex(pd.date_range(self.inicio, self.fim), fill_value=1.0)
        chuva = pd.read_parquet(ref / "chuva_rota_horaria.parquet")
        horas = pd.date_range(self.inicio, self.fim + pd.Timedelta(days=2), freq="h")
        self.chuva = {rota: g.set_index("data_hora")["chuva_mm"].reindex(horas).fillna(0).to_numpy()
                      for rota, g in chuva.groupby("rota_id")}
        fer = pd.read_parquet(ref / "feriados.parquet")
        self.feriados_nacionais = set(fer.loc[fer["abrangencia"] == "nacional", "data"].dt.normalize())
        self.feriados = set(fer["data"].dt.normalize())
        acid = pd.read_parquet(ref / "acidentes_rota.parquet")
        faixas = self.cfg["falhas"]["incidente_via"]["bloqueio_min"]
        acid["bloqueio_min"] = [self.rng.uniform(*faixas[g]) for g in acid["gravidade"]]
        acid["t_min"] = (acid["data_hora"] - self.inicio).dt.total_seconds() / 60
        acid["acidente_id"] = np.arange(len(acid))
        self.acidentes = {k: g.sort_values("t_min") for k, g in acid.groupby(["rota_id", "variante"])}

    # ---------- dimensões ----------

    def _montar_dimensoes(self):
        cfg = self.cfg
        fc = cfg["fator_caminhao"]
        tt_curto = set(cfg["falhas"]["tt_mal_calibrado"]["rotas"])
        linhas_rota = []
        self.rota = {}
        for hub in cfg["hubs"]:
            rid = f"{cfg['cd']['id']}>{hub['id']}"
            var = self.rotas_osrm[self.rotas_osrm["rota_id"] == rid].set_index("variante")
            tt_base = var.loc["principal", "min_osrm"] * fc
            tt_padrao = _teto(tt_base * cfg["tt_folga"] + cfg["tt_margem_min"], 15)
            if hub["id"] in tt_curto:
                tc = cfg["falhas"]["tt_mal_calibrado"]
                tt_oficial = _teto(tt_base * tc["folga"] + tc["margem_min"], 5)
            else:
                tt_oficial = tt_padrao
            self.rota[hub["id"]] = {
                "rota_id": rid, "tt_base": tt_base, "tt_oficial": tt_oficial, "tt_padrao": tt_padrao,
                "variantes": {v: {"base": var.loc[v, "min_osrm"] * fc, "km": var.loc[v, "km"],
                                  "linha": geo.Polilinha(json.loads(var.loc[v, "geometria"]))}
                              for v in var.index},
            }
            linhas_rota.append({"rota_id": rid, "cd_id": cfg["cd"]["id"], "hub_id": hub["id"],
                                "km_rotograma": var.loc["principal", "km"], "tt_oficial_min": tt_oficial,
                                "geometria": var.loc["principal", "geometria"]})
        self.dim_rota = pd.DataFrame(linhas_rota)
        self.dim_hub = pd.DataFrame([{k: h[k] for k in ("id", "nome", "uf", "lat", "lon", "docas")}
                                     for h in cfg["hubs"]]).rename(columns={"id": "hub_id"})
        self.dim_transportadora = pd.DataFrame(cfg["transportadoras"]).rename(
            columns={"id": "transportadora_id"})[["transportadora_id", "nome"]]
        self.perfil = {t["id"]: t["perfil"] for t in cfg["transportadoras"]}
        # frota: placas fictícias; na transportadora de frota antiga, 3 placas quebram muito mais
        self.frota = {t["id"]: _placas(self.rng, 12) for t in cfg["transportadoras"]}
        self.placas_velhas = set(self.frota["LH-D"][:3])

    # ---------- plano de viagens ----------

    def _dias_campanha(self) -> set:
        camp = self.cfg["falhas"]["campanha"]
        return {pd.Timestamp(d) + pd.Timedelta(days=k) for d in camp["datas"] for k in camp["dias_efeito"]}

    def planejar(self) -> pd.DataFrame:
        cfg, rng = self.cfg, self.rng
        campanha = self._dias_campanha()
        linhas = []
        for dia in pd.date_range(self.inicio, self.fim):
            nacional = dia in self.feriados_nacionais
            for hub in cfg["hubs"]:
                carriers = list(hub["transportadoras"])
                pesos = np.array(list(hub["transportadoras"].values()), dtype=float)
                for onda, n in hub["viagens_por_onda"].items():
                    if nacional and onda != "A":
                        continue  # feriado nacional: só a onda da madrugada
                    if dia in campanha and rng.random() < cfg["falhas"]["campanha"]["viagens_extra_prob"]:
                        n += 1
                    h, m = map(int, cfg["ondas"][onda].split(":"))
                    for k in range(n):
                        transp = rng.choice(carriers, p=pesos / pesos.sum())
                        linhas.append({
                            "data_operacao": dia, "onda": onda, "hub_id": hub["id"],
                            "transportadora_id": transp, "placa": rng.choice(self.frota[transp]),
                            "saida_planejada": dia + pd.Timedelta(hours=h, minutes=m + k * cfg["escalonamento_min"]),
                            "campanha": dia in campanha,
                            "pos_feriado": (dia - pd.Timedelta(days=1)) in self.feriados,
                        })
        plano = pd.DataFrame(linhas).sort_values("saida_planejada").reset_index(drop=True)
        plano.insert(0, "viagem_id", [f"V{i:06d}" for i in range(1, len(plano) + 1)])
        return plano

    # ---------- execução de cada viagem ----------

    def _atraso_saida(self, v) -> tuple[float, float, float]:
        """Atraso total de saída e, dentro dele, a parte comum e a parte grave."""
        f = self.cfg["falhas"]["saida_atrasada"]
        perfil = self.perfil[v.transportadora_id] == "saida_atrasada"
        comum = atraso = self.rng.exponential(f["media_min_perfil"] if perfil else f["media_min_padrao"])
        grave = 0.0
        if perfil and self.rng.random() < f["prob_grave_perfil"]:
            grave = self.rng.uniform(*f["grave_min"])
            atraso += grave
        if v.campanha:
            atraso += self.rng.exponential(self.cfg["falhas"]["campanha"]["atraso_saida_extra_min"])
        if v.pos_feriado:
            atraso += self.rng.exponential(8)
        return atraso, comum, grave

    def _fator_previsivel(self, rota_id: str, t_meio: float, dia: pd.Timestamp) -> float:
        """Efeito da hora, do fluxo de caminhões e da chuva no tempo de viagem, sem sorteio."""
        cfg = self.cfg
        hora = int((t_meio // 60) % 24)
        transito = cfg["transito_hora"][str(hora)]
        antt = 1 + cfg["sensibilidade_antt"] * (self.indice_antt.get(dia, 1.0) - 1)
        mm = self.chuva[rota_id][min(int(t_meio // 60), len(self.chuva[rota_id]) - 1)]
        c = cfg["chuva"]
        chuva = c["forte_fator"] if mm >= c["forte_mm"] else c["leve_fator"] if mm >= c["leve_mm"] else 1.0
        return transito * antt * chuva

    def _multiplicador(self, rota_id: str, t_meio: float, dia: pd.Timestamp) -> float:
        return self._fator_previsivel(rota_id, t_meio, dia) * self.rng.lognormal(0, self.cfg["ruido_transito_dp"])

    def _paradas_acidente(self, rota_id: str, variante: str, s_real: float, movimento: float) -> list[tuple]:
        """Acidentes reais que ainda bloqueavam a via quando o caminhão passou."""
        a = self.acidentes.get((rota_id, variante))
        if a is None:
            return []
        t_passa = s_real + a["frac_rota"].to_numpy() * movimento
        inicio, bloqueio = a["t_min"].to_numpy(), a["bloqueio_min"].to_numpy()
        stops = []
        for idx in np.flatnonzero((inicio <= t_passa) & (t_passa <= inicio + bloqueio)):
            ac = a.iloc[idx]
            espera = 0.7 * (ac["t_min"] + ac["bloqueio_min"] - t_passa[idx])
            if espera >= 3:
                stops.append(("incidente_via", ac["frac_rota"], espera, 0.0, int(ac["acidente_id"])))
        return stops

    def executar(self, plano: pd.DataFrame):
        cfg, rng, f = self.cfg, self.rng, self.cfg["falhas"]
        t0 = self.inicio
        uf_hub = {h["id"]: h["uf"] for h in cfg["hubs"]}
        gab, paradas = [], []
        for v in plano.itertuples():
            r = self.rota[v.hub_id]
            perfil = self.perfil[v.transportadora_id]
            s_plan = (v.saida_planejada - t0).total_seconds() / 60
            c = dict.fromkeys(CAUSAS, 0.0)

            c["saida_atrasada"], saida_comum, saida_grave = self._atraso_saida(v)
            s_real = s_plan + c["saida_atrasada"]

            variante = "principal"
            desvio = perfil == "desvio_rotograma" and rng.random() < f["desvio_rotograma"]["prob_perfil"]
            if desvio and "alternativa" in r["variantes"]:
                variante = "alternativa"
            var = r["variantes"][variante]
            mult = self._multiplicador(r["rota_id"], s_real + r["tt_base"] / 2, v.data_operacao)
            c["transito_chuva"] = r["tt_base"] * (mult - 1)
            c["desvio_rotograma"] = (var["base"] - r["tt_base"]) * mult
            movimento = var["base"] * mult

            # paradas: (tipo, posição relativa na rota, duração, deslocamento fora da via em km)
            stops = []
            if desvio:
                dur = rng.uniform(*f["desvio_rotograma"]["parada_min"])
                c["desvio_rotograma"] += dur
                stops.append(("parada_fora_rota", rng.uniform(0.3, 0.8), dur, rng.uniform(1.0, 3.0)))
            for s in self._paradas_acidente(r["rota_id"], variante, s_real, movimento):
                c["incidente_via"] += s[2]
                stops.append(s)
            if uf_hub[v.hub_id] in f["retencao_fiscal"]["ufs"] and rng.random() < f["retencao_fiscal"]["prob"]:
                dur = rng.lognormal(math.log(f["retencao_fiscal"]["duracao_media_min"]) - 0.125, 0.5)
                c["retencao_fiscal"] = dur
                stops.append(("retencao_fiscal", self._frac_divisa(var["linha"]), dur, 0.0))
            p_quebra = f["quebra"]["prob_perfil"] if perfil == "frota_antiga" else f["quebra"]["prob_padrao"]
            if v.placa in self.placas_velhas:
                p_quebra *= 3
            if rng.random() < p_quebra:
                dur = rng.uniform(*f["quebra"]["duracao_min"])
                c["quebra_veiculo"] = dur
                stops.append(("quebra_veiculo", rng.uniform(0.1, 0.9), dur, 0.0))

            portaria = s_real + movimento + sum(s[2] for s in stops)
            gab.append({"viagem_id": v.viagem_id, "hub_id": v.hub_id, "variante": variante,
                        "t_saida_real": s_real, "t_portaria": portaria, "movimento_min": movimento, "mult": mult,
                        "saida_comum": saida_comum, "saida_grave": saida_grave, **c})
            for s in stops:
                paradas.append({"viagem_id": v.viagem_id, "tipo": s[0], "frac_rota": s[1], "duracao_min": s[2],
                                "fora_rota_km": s[3], "acidente_id": s[4] if len(s) > 4 else pd.NA})
        gab = pd.DataFrame(gab)
        gab = self._fila_descarga(gab)
        return gab, pd.DataFrame(paradas)

    @staticmethod
    def _frac_divisa(linha: geo.Polilinha) -> float:
        lat_divisa = config.carregar()["falhas"]["retencao_fiscal"]["divisa_lat"]
        i = int(np.argmin(np.abs(linha.lat - lat_divisa)))
        return float(linha.acum[i] / linha.comprimento_m)

    def _fila_descarga(self, gab: pd.DataFrame) -> pd.DataFrame:
        f = self.cfg["falhas"]["fila_descarga"]
        gab = gab.sort_values("t_portaria").reset_index(drop=True)
        gab["manobra_min"] = self.rng.uniform(3, 8, len(gab))
        media = gab["hub_id"].map(f.get("descarga_media_por_hub", {})).fillna(f["descarga_media_min"])
        gab["descarga_min"] = np.clip(self.rng.normal(media, f["descarga_dp_min"]), 15, None)
        return self._rodar_fila(gab)

    def _rodar_fila(self, gab: pd.DataFrame) -> pd.DataFrame:
        """Fila FIFO com N docas por hub: a chegada só é registrada quando a carreta encosta na doca."""
        docas = {h["id"]: h["docas"] for h in self.cfg["hubs"]}
        gab = gab.sort_values("t_portaria").reset_index(drop=True)
        inicio = np.zeros(len(gab))
        livre = {h: np.zeros(n) for h, n in docas.items()}
        for i, (hub, chegada, manobra, desc) in enumerate(
                gab[["hub_id", "t_portaria", "manobra_min", "descarga_min"]].itertuples(index=False)):
            d = int(np.argmin(livre[hub]))
            inicio[i] = max(chegada + manobra, livre[hub][d])
            livre[hub][d] = inicio[i] + desc
        gab["t_inicio_descarga"] = inicio
        gab["fila_descarga"] = inicio - gab["t_portaria"] - gab["manobra_min"]
        return gab

    # ---------- montagem final ----------

    def montar(self, plano: pd.DataFrame, gab: pd.DataFrame) -> pd.DataFrame:
        """Junta plano e execução e calcula horários, atraso e causa principal de cada viagem."""
        t0 = self.inicio
        para_ts = lambda m: t0 + pd.to_timedelta(m, unit="min")

        rota = {h: r for h, r in self.rota.items()}
        v = plano.merge(gab, on=["viagem_id", "hub_id"])
        v["rota_id"] = v["hub_id"].map(lambda h: rota[h]["rota_id"])
        v["tt_oficial_min"] = v["hub_id"].map(lambda h: rota[h]["tt_oficial"])
        v["chegada_planejada"] = v["saida_planejada"] + pd.to_timedelta(v["tt_oficial_min"], unit="min")
        v["saida_real"] = para_ts(v["t_saida_real"]).dt.round("1min")
        v["chegada_portaria"] = para_ts(v["t_portaria"]).dt.round("1min")
        v["inicio_descarga"] = para_ts(v["t_inicio_descarga"]).dt.round("1min")
        v["fim_descarga"] = para_ts(v["t_inicio_descarga"] + v["descarga_min"]).dt.round("1min")
        # TT mal calibrado = quanto o TT oficial ficou abaixo do que a regra padrão daria
        v["tt_mal_calibrado"] = v["hub_id"].map(lambda h: rota[h]["tt_padrao"] - rota[h]["tt_oficial"]).astype(float)
        v["folga_min"] = v["hub_id"].map(lambda h: rota[h]["tt_padrao"] - rota[h]["tt_base"])
        v["atraso_min"] = (v["inicio_descarga"] - v["chegada_planejada"]).dt.total_seconds() / 60
        v["no_prazo"] = v["atraso_min"] <= 0
        contrib = v[CAUSAS].clip(lower=0)
        v["causa_principal"] = np.where(v["no_prazo"], "no_prazo", contrib.idxmax(axis=1))
        v["placa"] = self._alocar_placas(v)
        return v

    def _alocar_placas(self, v: pd.DataFrame) -> pd.Series:
        """Troca a placa sorteada quando ela ainda está em outra viagem ou voltando ao CD.

        A volta dura o tempo base da rota (hipótese). Os horários não mudam: só a placa. A troca prefere um
        veículo do mesmo tipo (antigo ou não), porque a chance de quebra da viagem já foi sorteada por ele.
        """
        livre = {p: -np.inf for frota in self.frota.values() for p in frota}
        placas = {}
        for x in v.sort_values(["t_saida_real", "viagem_id"]).itertuples():
            placa = x.placa
            if livre[placa] > x.t_saida_real:
                antiga = placa in self.placas_velhas
                livres = [p for p in self.frota[x.transportadora_id] if livre[p] <= x.t_saida_real]
                if not livres:
                    raise ValueError(f"{x.transportadora_id} sem veículo livre para a viagem {x.viagem_id}")
                placa = min(livres, key=lambda p: ((p in self.placas_velhas) != antiga, livre[p]))
            volta = self.rota[x.hub_id]["tt_base"]
            livre[placa] = x.t_inicio_descarga + x.descarga_min + volta
            placas[x.Index] = placa
        return pd.Series(placas)

    def gerar(self):
        plano = self.planejar()
        gab, paradas = self.executar(plano)
        v = self.montar(plano, gab)
        viagens = v[["viagem_id", "data_operacao", "onda", "rota_id", "hub_id", "transportadora_id", "placa",
                     "saida_planejada", "saida_real", "chegada_planejada", "inicio_descarga", "fim_descarga",
                     "tt_oficial_min"]].sort_values("viagem_id").reset_index(drop=True)
        gabarito = v[["viagem_id", "variante", "chegada_portaria", "atraso_min", "no_prazo", "causa_principal",
                      "folga_min", "manobra_min", *CAUSAS, "campanha", "pos_feriado"]].sort_values("viagem_id")
        num = CAUSAS + ["folga_min", "manobra_min", "atraso_min"]
        gabarito[num] = gabarito[num].round(1)
        return viagens, gabarito.reset_index(drop=True), paradas, v

    def salvar(self):
        config.garantir_pastas()
        viagens, gabarito, paradas, completo = self.gerar()
        out = config.SIMULADO
        viagens.to_parquet(out / "viagens.parquet", index=False)
        gabarito.to_parquet(out / "gabarito.parquet", index=False)
        paradas.to_parquet(out / "paradas_reais.parquet", index=False)
        self.dim_rota.to_parquet(out / "dim_rota.parquet", index=False)
        self.dim_hub.to_parquet(out / "dim_hub.parquet", index=False)
        self.dim_transportadora.to_parquet(out / "dim_transportadora.parquet", index=False)
        return viagens, gabarito, paradas, completo


GABARITO_ROTAS = [
    # causa injetada, quem é afetado, sinal que a análise deveria encontrar
    ("saida_atrasada", "transportadora LH-B (SRT, JRD, MOC e parte de RPN)",
     "pontualidade de saída do CD bem abaixo das demais transportadoras"),
    ("tt_mal_calibrado", "rotas LM-FRA e LM-ARQ",
     "tempo real CD->portaria acima do TT oficial mesmo sem parada, fila ou saída atrasada; pior nas ondas B e C"),
    ("desvio_rotograma", "transportadora LH-C (BAT, FRA, BEB, BRT)",
     "km percorrido acima do rotograma (FRA, BRT) e paradas fora da via"),
    ("incidente_via", "todas, em datas e trechos de acidentes reais ARTESP/PRF",
     "paradas longas na via coincidindo com acidente registrado; candidatas a expurgo no NET"),
    ("retencao_fiscal", "rotas LM-UBA e LM-UDI (MG)",
     "parada de 20 a 120 min perto da divisa SP-MG em ~15% das viagens"),
    ("fila_descarga", "hub LM-RPS (1 doca, descarga lenta)",
     "caminhão parado no hub antes de iniciar a descarga; segunda viagem da onda sofre mais"),
    ("quebra_veiculo", "transportadora LH-D, concentrada em 3 placas",
     "paradas longas aleatórias na via, 3 placas respondendo pela maior parte"),
]


def main():
    from linehaul import telemetria
    g = Gerador()
    viagens, gabarito, paradas, completo = g.salvar()
    pd.DataFrame(GABARITO_ROTAS, columns=["causa", "afetados", "sinal_esperado"]).to_parquet(
        config.SIMULADO / "gabarito_rotas.parquet", index=False)
    tel = telemetria.gerar(g, completo, paradas)
    tel.to_parquet(config.SIMULADO / "telemetria.parquet", index=False)
    print(f"telemetria: {len(tel):,} pings")
    print(f"viagens: {len(viagens)} ({len(viagens) / viagens['data_operacao'].nunique():.1f}/dia)")
    print(f"GROSS da malha: {gabarito['no_prazo'].mean():.1%}")
    por_rota = (viagens.merge(gabarito, on="viagem_id").groupby("hub_id")
                .agg(viagens=("viagem_id", "size"), gross=("no_prazo", "mean"),
                     atraso_p90=("atraso_min", lambda s: s.quantile(0.9)))
                .sort_values("gross"))
    print(por_rota.round(3).to_string())
    print(gabarito.loc[~gabarito["no_prazo"], "causa_principal"].value_counts().to_frame().to_string())


if __name__ == "__main__":
    main()

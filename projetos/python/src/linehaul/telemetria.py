"""Pings de GPS de cada viagem, sobre a geometria real da rota percorrida.

O caminhão anda em ritmo constante entre paradas, fica parado nos pontos de parada
(acidente real, posto fiscal, quebra, parada fora da rota) e espera no hub até o fim da descarga.
Há ruído de GPS, pings perdidos e alguns trechos sem sinal, como num rastreador real.
"""
import numpy as np
import pandas as pd

from linehaul import geo

GRAU_LAT_M = 111_320


def pings_da_viagem(v, linha: geo.Polilinha, paradas: pd.DataFrame, cfg_tel: dict, rng) -> pd.DataFrame:
    passo = cfg_tel["intervalo_min"]
    t_ini, mov = v.t_saida_real, v.movimento_min
    t_fim = v.t_inicio_descarga + v.descarga_min

    # nós (tempo, posição relativa) da linha do tempo da viagem
    ts, fs, deslocamentos = [t_ini], [0.0], []
    t, f = t_ini, 0.0
    for p in paradas.sort_values("frac_rota").itertuples():
        t += (p.frac_rota - f) * mov
        f = p.frac_rota
        ts += [t, t + p.duracao_min]
        fs += [f, f]
        if p.fora_rota_km > 0:
            deslocamentos.append((t, t + p.duracao_min, rng.choice([-1, 1]) * p.fora_rota_km * 1000, f))
        t += p.duracao_min
    t += (1 - f) * mov
    ts += [t, t_fim]
    fs += [1.0, 1.0]

    tempos = np.arange(np.ceil(t_ini / passo) * passo, t_fim + 1e-9, passo)
    frac = np.interp(tempos, ts, fs)
    lat, lon = linha.ponto(frac)
    for a, b, metros, f_parada in deslocamentos:  # parada fora da rota: caminhão sai da via, na perpendicular
        (la0, la1), (lo0, lo1) = linha.ponto(np.clip([f_parada - 0.003, f_parada + 0.003], 0, 1))
        coslat = np.cos(np.radians(la0))
        dn, de = (la1 - la0) * GRAU_LAT_M, (lo1 - lo0) * GRAU_LAT_M * coslat
        norma = np.hypot(dn, de) or 1.0
        dentro = (tempos >= a) & (tempos <= b)
        lat = np.where(dentro, lat + metros * (-de / norma) / GRAU_LAT_M, lat)
        lon = np.where(dentro, lon + metros * (dn / norma) / (GRAU_LAT_M * coslat), lon)

    ruido = cfg_tel["ruido_gps_m"] / GRAU_LAT_M
    lat = lat + rng.normal(0, ruido, len(lat))
    lon = lon + rng.normal(0, ruido, len(lon)) / np.cos(np.radians(lat))
    dfrac = np.gradient(frac, tempos) if len(tempos) > 1 else np.zeros(1)
    vel = np.clip(dfrac * linha.comprimento_m / 1000 * 60 + rng.normal(0, 2, len(tempos)), 0, None)
    vel = np.where(dfrac == 0, 0, vel)

    manter = rng.random(len(tempos)) >= cfg_tel["prob_ping_perdido"]
    if rng.random() < 0.01 and len(tempos) > 12:  # trecho sem sinal de 20 a 40 min
        ini = rng.integers(2, len(tempos) - 8)
        manter[ini: ini + rng.integers(4, 9)] = False
    return pd.DataFrame({"viagem_id": v.viagem_id, "placa": v.placa, "t_min": tempos[manter],
                         "lat": lat[manter].round(6), "lon": lon[manter].round(6),
                         "velocidade_kmh": vel[manter].round(1)})


def gerar(gerador, completo: pd.DataFrame, paradas: pd.DataFrame) -> pd.DataFrame:
    cfg_tel = gerador.cfg["telemetria"]
    rng = np.random.default_rng(gerador.cfg["semente"] + 1)
    por_viagem = dict(tuple(paradas.groupby("viagem_id"))) if len(paradas) else {}
    vazio = paradas.iloc[0:0]
    partes = []
    for v in completo.itertuples():
        linha = gerador.rota[v.hub_id]["variantes"][v.variante]["linha"]
        partes.append(pings_da_viagem(v, linha, por_viagem.get(v.viagem_id, vazio), cfg_tel, rng))
    tel = pd.concat(partes, ignore_index=True)
    tel.insert(2, "data_hora", (gerador.inicio + pd.to_timedelta(tel.pop("t_min"), unit="min")).dt.round("1s"))
    return tel.sort_values(["placa", "data_hora"]).reset_index(drop=True)

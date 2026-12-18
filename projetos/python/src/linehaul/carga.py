"""Carga dos dados no PostgreSQL (Neon), schema `raw`.

A conexão vem de DB_URL (variável de ambiente ou .env na raiz). Nada aqui imprime a URL.

    uv run python -m linehaul.carga referencia          # dimensões e dados públicos (substitui tudo)
    uv run python -m linehaul.carga dias --ate 2025-09-30  # viagens e pings até a data
    uv run python -m linehaul.carga proximo-dia         # rotina diária: carrega o dia seguinte ao último
"""
import argparse
import io
import json
import os

import numpy as np
import pandas as pd
import psycopg
from dotenv import load_dotenv

from linehaul import config, geo

S, R = config.SIMULADO, config.REFERENCIA
TIPOS = {"object": "text", "str": "text", "string": "text", "float64": "double precision", "int64": "bigint",
         "Int64": "bigint", "bool": "boolean", "datetime64[us]": "timestamp", "datetime64[ms]": "timestamp",
         "datetime64[ns]": "timestamp"}


def conectar() -> psycopg.Connection:
    load_dotenv(config.RAIZ / ".env")
    url = os.environ.get("DB_URL")
    if not url:
        raise SystemExit("DB_URL não definida: crie o .env na raiz do projeto (veja .env.exemplo).")
    return psycopg.connect(url, autocommit=False)


def _ddl(nome: str, df: pd.DataFrame) -> str:
    cols = ", ".join(f'"{c}" {TIPOS[str(t)]}' for c, t in df.dtypes.items())
    return f"create table if not exists {nome} ({cols})"


def _copiar(cur, nome: str, df: pd.DataFrame) -> None:
    buf = io.StringIO()
    df.to_csv(buf, index=False, header=False, na_rep="\\N", date_format="%Y-%m-%d %H:%M:%S")
    cols = ", ".join(f'"{c}"' for c in df.columns)
    with cur.copy(f"copy {nome} ({cols}) from stdin with (format csv, null '\\N')") as cp:
        cp.write(buf.getvalue())


def substituir(cur, nome: str, df: pd.DataFrame) -> None:
    cur.execute(f"drop table if exists {nome} cascade")
    cur.execute(_ddl(nome, df))
    _copiar(cur, nome, df)


def pontos_do_rotograma(rotas: pd.DataFrame, passo_m: float = 250) -> pd.DataFrame:
    """Vértices da rota principal a cada ~250 m, para medir distância de uma parada até o rotograma em SQL."""
    partes = []
    for r in rotas.itertuples():
        linha = geo.Polilinha(json.loads(r.geometria))
        fr = np.linspace(0, 1, max(2, int(linha.comprimento_m / passo_m) + 1))
        lat, lon = linha.ponto(fr)
        partes.append(pd.DataFrame({"rota_id": r.rota_id, "seq": np.arange(len(fr)), "frac_rota": fr.round(4),
                                    "lat": lat.round(6), "lon": lon.round(6)}))
    return pd.concat(partes, ignore_index=True)


def postos_fiscais(rotas: pd.DataFrame, hubs: pd.DataFrame) -> pd.DataFrame:
    """Ponto onde cada rota interestadual cruza a divisa SP-MG (referência para retenção fiscal)."""
    f = config.carregar()["falhas"]["retencao_fiscal"]
    ufs = hubs.set_index("hub_id")["uf"]
    linhas = []
    for r in rotas[rotas["hub_id"].map(ufs).isin(f["ufs"])].itertuples():
        c = np.array(json.loads(r.geometria))
        i = int(np.argmin(np.abs(c[:, 1] - f["divisa_lat"])))
        linhas.append({"rota_id": r.rota_id, "nome": "Divisa SP-MG (aprox.)", "lat": c[i, 1], "lon": c[i, 0]})
    return pd.DataFrame(linhas)


def carregar_referencia(con) -> None:
    rota = pd.read_parquet(S / "dim_rota.parquet")
    acid = pd.read_parquet(R / "acidentes_rota.parquet")
    acid = (acid[acid["variante"] == "principal"].drop(columns=["variante"])
            .drop_duplicates(["data_hora", "lat", "lon", "rota_id"]).reset_index(drop=True))
    acid.insert(0, "acidente_id", np.arange(1, len(acid) + 1))
    tabelas = {
        "raw.hub": pd.read_parquet(S / "dim_hub.parquet"),
        "raw.rota": rota.drop(columns="geometria"),
        "raw.rota_ponto": pontos_do_rotograma(rota),
        "raw.posto_fiscal": postos_fiscais(rota, pd.read_parquet(S / "dim_hub.parquet")),
        "raw.transportadora": pd.read_parquet(S / "dim_transportadora.parquet"),
        "raw.feriado": pd.read_parquet(R / "feriados.parquet"),
        "raw.acidente": acid,
        "raw.antt_indice": pd.read_parquet(R / "antt_indice_comercial.parquet"),
        "raw.chuva_rota_hora": pd.read_parquet(R / "chuva_rota_horaria.parquet"),
        "gabarito.causa_rota": pd.read_parquet(S / "gabarito_rotas.parquet"),
    }
    with con.cursor() as cur:
        cur.execute("create schema if not exists raw; create schema if not exists gabarito")
        for nome, df in tabelas.items():
            substituir(cur, nome, df)
            print(f"{nome}: {len(df):,}")
    con.commit()


def _fatos(dias: pd.DatetimeIndex) -> dict[str, pd.DataFrame]:
    v = pd.read_parquet(S / "viagens.parquet")
    v = v[v["data_operacao"].isin(dias)]
    ids = set(v["viagem_id"])
    dia = v.set_index("viagem_id")["data_operacao"]
    tel = pd.read_parquet(S / "telemetria.parquet")
    tel = tel[tel["viagem_id"].isin(ids)]
    tel.insert(1, "data_operacao", tel["viagem_id"].map(dia))
    gab = pd.read_parquet(S / "gabarito.parquet")
    gab = gab[gab["viagem_id"].isin(ids)]
    gab.insert(1, "data_operacao", gab["viagem_id"].map(dia))
    par = pd.read_parquet(S / "paradas_reais.parquet")
    par = par[par["viagem_id"].isin(ids)]
    par.insert(1, "data_operacao", par["viagem_id"].map(dia))
    return {"raw.viagem": v, "raw.telemetria": tel, "gabarito.viagem": gab, "gabarito.parada": par}


def carregar_dias(con, dias: pd.DatetimeIndex) -> None:
    """Carga idempotente: apaga os dias e regrava. Rodar duas vezes dá o mesmo resultado."""
    if len(dias) == 0:
        print("nada a carregar")
        return
    fatos = _fatos(dias)
    ini, fim = dias.min().date(), dias.max().date()
    with con.cursor() as cur:
        cur.execute("create schema if not exists raw; create schema if not exists gabarito")
        cur.execute("create table if not exists raw.controle_carga (data_operacao date primary key, "
                    "viagens int, pings int, carregado_em timestamptz default now())")
        for nome, df in fatos.items():
            cur.execute(_ddl(nome, df))
            cur.execute(f"delete from {nome} where data_operacao between %s and %s", (ini, fim))
            _copiar(cur, nome, df)
        cont = (fatos["raw.viagem"].groupby("data_operacao").size().rename("viagens").to_frame()
                .join(fatos["raw.telemetria"].groupby("data_operacao").size().rename("pings")))
        cur.execute("delete from raw.controle_carga where data_operacao between %s and %s", (ini, fim))
        cur.executemany("insert into raw.controle_carga (data_operacao, viagens, pings) values (%s, %s, %s)",
                        [(d.date(), int(r.viagens), int(r.pings)) for d, r in cont.iterrows()])
    con.commit()
    print(f"{ini} a {fim}: {len(fatos['raw.viagem']):,} viagens, {len(fatos['raw.telemetria']):,} pings")


def ultimo_dia(con):
    with con.cursor() as cur:
        cur.execute("select to_regclass('raw.controle_carga')")
        if cur.fetchone()[0] is None:
            return None
        cur.execute("select max(data_operacao) from raw.controle_carga")
        return cur.fetchone()[0]


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("referencia")
    d = sub.add_parser("dias")
    d.add_argument("--de", default=config.carregar()["periodo"]["inicio"])
    d.add_argument("--ate", required=True)
    sub.add_parser("proximo-dia")
    a = ap.parse_args()
    fim_sim = pd.Timestamp(config.carregar()["periodo"]["fim"])
    with conectar() as con:
        if a.cmd == "referencia":
            carregar_referencia(con)
        elif a.cmd == "dias":
            carregar_dias(con, pd.date_range(a.de, a.ate))
        else:
            ult = ultimo_dia(con)
            prox = pd.Timestamp(config.carregar()["periodo"]["inicio"]) if ult is None else pd.Timestamp(ult) + pd.Timedelta(days=1)
            carregar_dias(con, pd.date_range(prox, prox) if prox <= fim_sim else pd.DatetimeIndex([]))


if __name__ == "__main__":
    main()

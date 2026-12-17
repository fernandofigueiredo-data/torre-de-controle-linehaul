"""Coleta e preparo dos dados públicos reais que calibram a simulação.

    uv run python -m linehaul.coleta baixar     # baixa para dados/brutos (não altera depois)
    uv run python -m linehaul.coleta processar  # gera saidas/referencia/*.parquet
"""
import hashlib
import io
import json
import sys
import zipfile
from datetime import date

import holidays
import numpy as np
import pandas as pd
import requests

from linehaul import config, geo

FONTES = {
    "antt_trafego_2025": {
        "url": "https://dados.antt.gov.br/dataset/5bf70ec3-b24e-4f73-99a0-78b200f5e915/resource/"
               "9c0e9658-8b8c-4f63-8045-a07dbbde2f1e/download/volume-trafego-praca-pedagio-2025_diario.csv",
        "arquivo": "antt/volume-trafego-praca-pedagio-2025_diario.csv",
        "licenca": "CC-BY (Portal de Dados Abertos da ANTT)",
    },
    "prf_acidentes_2025": {
        "url": "https://drive.usercontent.google.com/download?id=1-G3MdmHBt6CprDwcW99xxC4BZ2DU5ryR"
               "&export=download&confirm=t",
        "arquivo": "prf/datatran2025.zip",
        "licenca": "Dados abertos da PRF (gov.br/prf)",
    },
    "artesp_acidentes_2025": {
        "url": "https://dadosabertos.artesp.sp.gov.br/dataset/5e3af2a0-3b6a-4ee6-8556-b59b5d813ffc/"
               "resource/c9db7f71-2a17-4aac-a3d0-49883e61f776/download/acidentes_2025.csv",
        "arquivo": "artesp/acidentes_2025.csv",
        "licenca": "Domínio público (Portal de Dados Abertos da ARTESP)",
    },
    "inmet_2025": {
        "url": "https://portal.inmet.gov.br/uploads/dadoshistoricos/2025.zip",
        "arquivo": "inmet/2025.zip",
        "licenca": "Dados históricos do INMET",
    },
}
CABECALHO = {"User-Agent": "Mozilla/5.0 (Macintosh) linehaul-portfolio/0.1"}
# recorte geográfico da região da malha (interior norte de SP e Triângulo Mineiro)
LAT_MIN, LAT_MAX, LON_MIN, LON_MAX = -22.6, -18.4, -49.2, -46.6


def baixar() -> None:
    manifesto_path = config.BRUTOS / "MANIFESTO.json"
    manifesto = json.loads(manifesto_path.read_text()) if manifesto_path.exists() else {}
    for nome, fonte in FONTES.items():
        destino = config.BRUTOS / fonte["arquivo"]
        if destino.exists():
            print(f"[ok] {nome} já baixado")
            continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        print(f"[baixando] {nome}")
        sha = hashlib.sha256()
        with requests.get(fonte["url"], stream=True, timeout=600, headers=CABECALHO) as r:
            r.raise_for_status()
            esperado = r.headers.get("Content-Length")
            with open(destino, "wb") as f:
                for bloco in r.iter_content(1 << 20):
                    f.write(bloco)
                    sha.update(bloco)
        if esperado and destino.stat().st_size != int(esperado):
            destino.unlink()
            raise RuntimeError(f"{nome}: download incompleto, rode de novo")
        # respostas sem tamanho (chunked) podem chegar cortadas: confira o fim do arquivo
        manifesto[nome] = {**fonte, "baixado_em": date.today().isoformat(),
                           "bytes": destino.stat().st_size, "sha256": sha.hexdigest()}
        manifesto_path.write_text(json.dumps(manifesto, indent=2, ensure_ascii=False))


# ---------- ANTT: índice diário de veículos comerciais ----------

def processar_antt() -> pd.DataFrame:
    caminho = config.BRUTOS / FONTES["antt_trafego_2025"]["arquivo"]
    df = pd.read_csv(caminho, sep=";", decimal=",", encoding="latin1",
                     usecols=["concessionaria", "mes_ano", "praca", "tipo_de_veiculo", "volume_total"])
    df = df[df["tipo_de_veiculo"].str.strip().str.lower() == "comercial"]
    # praças da BR-050 no corredor da malha (divisa SP-MG e Uberaba)
    eco050 = df[(df["concessionaria"].str.strip() == "ECO050")
                & df["praca"].str.strip().isin(["DELTA", "UBERABA"])]
    diario = (eco050.assign(data=pd.to_datetime(eco050["mes_ano"], format="%d/%m/%Y"))
              .groupby("data", as_index=False)["volume_total"].sum())
    diario["indice_comercial"] = (diario["volume_total"] / diario["volume_total"].mean()).round(4)
    return diario.rename(columns={"volume_total": "veiculos_comerciais"})


# ---------- Acidentes: ARTESP (estaduais SP) + PRF (federais) ----------

def _gravidade_artesp(categoria: str) -> str:
    c = str(categoria).upper()
    if "FATA" in c:
        return "fatal"
    if "FERID" in c:
        return "feridos"
    return "ilesos"


def _gravidade_prf(classificacao: str) -> str:
    c = str(classificacao).lower()
    if "fata" in c:
        return "fatal"
    if "ferid" in c:
        return "feridos"
    return "ilesos"


def carregar_acidentes() -> pd.DataFrame:
    art = pd.read_csv(config.BRUTOS / FONTES["artesp_acidentes_2025"]["arquivo"], low_memory=False,
                      usecols=["DATA", "HORA", "RODOVIA", "KM", "LATITUDE", "LONGITUDE", "CATEGORIA"])
    art = pd.DataFrame({
        "fonte": "ARTESP",
        "data_hora": pd.to_datetime(art["DATA"] + " " + art["HORA"], errors="coerce"),
        "rodovia": art["RODOVIA"], "km": pd.to_numeric(art["KM"], errors="coerce"),
        "lat": pd.to_numeric(art["LATITUDE"], errors="coerce"),
        "lon": pd.to_numeric(art["LONGITUDE"], errors="coerce"),
        "gravidade": art["CATEGORIA"].map(_gravidade_artesp),
    })
    with zipfile.ZipFile(config.BRUTOS / FONTES["prf_acidentes_2025"]["arquivo"]) as z:
        nome = [n for n in z.namelist() if n.lower().endswith(".csv")][0]
        prf = pd.read_csv(io.BytesIO(z.read(nome)), sep=";", decimal=",", encoding="latin1",
                          usecols=["data_inversa", "horario", "br", "km", "latitude", "longitude",
                                   "classificacao_acidente"])
    prf = pd.DataFrame({
        "fonte": "PRF",
        "data_hora": pd.to_datetime(prf["data_inversa"] + " " + prf["horario"], errors="coerce"),
        "rodovia": "BR-" + prf["br"].astype(str), "km": pd.to_numeric(prf["km"], errors="coerce"),
        "lat": pd.to_numeric(prf["latitude"], errors="coerce"),
        "lon": pd.to_numeric(prf["longitude"], errors="coerce"),
        "gravidade": prf["classificacao_acidente"].map(_gravidade_prf),
    })
    todos = pd.concat([art, prf], ignore_index=True).dropna(subset=["data_hora", "lat", "lon"])
    na_regiao = todos["lat"].between(LAT_MIN, LAT_MAX) & todos["lon"].between(LON_MIN, LON_MAX)
    return todos[na_regiao].reset_index(drop=True)


def acidentes_por_rota(acidentes: pd.DataFrame, rotas: pd.DataFrame, raio_m: float) -> pd.DataFrame:
    partes = []
    for r in rotas.itertuples():
        linha = geo.Polilinha(json.loads(r.geometria))
        dist_m, frac = linha.projetar(acidentes["lat"].to_numpy(), acidentes["lon"].to_numpy())
        perto = dist_m <= raio_m
        sel = acidentes[perto].copy()
        sel["rota_id"], sel["variante"] = r.rota_id, r.variante
        sel["dist_rota_m"], sel["frac_rota"] = dist_m[perto].round(0), frac[perto].round(4)
        partes.append(sel)
    return pd.concat(partes, ignore_index=True)


# ---------- INMET: chuva horária ----------

def processar_inmet() -> pd.DataFrame:
    partes = []
    with zipfile.ZipFile(config.BRUTOS / FONTES["inmet_2025"]["arquivo"]) as z:
        for nome in z.namelist():
            if not nome.upper().endswith(".CSV") or ("_SP_" not in nome and "_MG_" not in nome):
                continue
            bruto = z.read(nome).decode("latin1")
            meta = dict(l.split(";")[:2] for l in bruto.splitlines()[:8] if ";" in l)
            lat = float(meta.get("LATITUDE:", "nan").replace(",", "."))
            lon = float(meta.get("LONGITUDE:", "nan").replace(",", "."))
            if not (LAT_MIN <= lat <= LAT_MAX and LON_MIN <= lon <= LON_MAX):
                continue
            df = pd.read_csv(io.StringIO(bruto), sep=";", decimal=",", skiprows=8, na_values=["-9999"])
            col_data = [c for c in df.columns if c.upper().startswith("DATA")][0]
            col_hora = [c for c in df.columns if c.upper().startswith("HORA")][0]
            col_chuva = [c for c in df.columns if c.upper().startswith("PRECIPITA")][0]
            utc = pd.to_datetime(df[col_data].astype(str) + " " + df[col_hora].astype(str).str[:4],
                                 format="mixed", errors="coerce")
            partes.append(pd.DataFrame({
                "estacao": meta.get("CODIGO (WMO):", nome).strip(),
                "estacao_nome": meta.get("ESTACAO:", "").strip(),
                "estacao_lat": lat, "estacao_lon": lon,
                "data_hora": utc - pd.Timedelta(hours=3),  # UTC -> horário de Brasília
                "chuva_mm": pd.to_numeric(df[col_chuva], errors="coerce"),
            }))
    return pd.concat(partes, ignore_index=True).dropna(subset=["data_hora"])


def chuva_por_rota(chuva: pd.DataFrame, rotas: pd.DataFrame, max_km: float = 100) -> pd.DataFrame:
    """Chuva horária por rota: estação mais próxima do meio da rota; hora vazia é preenchida pela próxima."""
    estacoes = chuva.groupby("estacao")[["estacao_lat", "estacao_lon"]].first()
    grade = chuva.pivot_table(index="data_hora", columns="estacao", values="chuva_mm", aggfunc="first")
    partes = []
    for r in rotas[rotas["variante"] == "principal"].itertuples():
        coords = np.array(json.loads(r.geometria))
        meio_lon, meio_lat = coords[len(coords) // 2]
        d_km = pd.Series(geo.haversine_m(meio_lat, meio_lon, estacoes["estacao_lat"].to_numpy(),
                                         estacoes["estacao_lon"].to_numpy()) / 1000, index=estacoes.index)
        ordem = d_km[d_km <= max_km].sort_values().index
        valor = pd.Series(np.nan, index=grade.index)
        usada = pd.Series(pd.NA, index=grade.index, dtype="string")
        for est in ordem:
            vazio = valor.isna() & grade[est].notna()
            valor[vazio], usada[vazio] = grade.loc[vazio, est], est
        partes.append(pd.DataFrame({"rota_id": r.rota_id, "data_hora": grade.index,
                                    "chuva_mm": valor.to_numpy(), "estacao": usada.to_numpy()}))
    return pd.concat(partes, ignore_index=True)


# ---------- Feriados ----------

def feriados(ano: int = 2025) -> pd.DataFrame:
    linhas = [{"data": d, "nome": n, "abrangencia": "nacional"}
              for d, n in holidays.country_holidays("BR", years=ano).items()]
    for uf in ("SP", "MG"):
        estaduais = holidays.country_holidays("BR", subdiv=uf, years=ano)
        nacionais = holidays.country_holidays("BR", years=ano)
        linhas += [{"data": d, "nome": n, "abrangencia": uf}
                   for d, n in estaduais.items() if d not in nacionais]
    df = pd.DataFrame(linhas)
    df["data"] = pd.to_datetime(df["data"])
    return df.sort_values("data").reset_index(drop=True)


def processar() -> None:
    cfg = config.carregar()
    rotas = pd.read_parquet(config.REFERENCIA / "rotas_osrm.parquet")

    antt = processar_antt()
    antt.to_parquet(config.REFERENCIA / "antt_indice_comercial.parquet", index=False)
    print(f"ANTT: {len(antt)} dias, índice min {antt['indice_comercial'].min()} max {antt['indice_comercial'].max()}")

    acidentes = carregar_acidentes()
    raio = cfg["falhas"]["incidente_via"]["raio_m"]
    por_rota = acidentes_por_rota(acidentes, rotas, raio)
    por_rota.to_parquet(config.REFERENCIA / "acidentes_rota.parquet", index=False)
    resumo = (por_rota.groupby(["rota_id", "variante", "fonte"]).size().unstack(fill_value=0))
    print(f"Acidentes na região: {len(acidentes)}; a até {raio} m de alguma rota: {len(por_rota)}")
    print(resumo.to_string())

    chuva = processar_inmet()
    chuva.to_parquet(config.REFERENCIA / "inmet_chuva_horaria.parquet", index=False)
    por_rota = chuva_por_rota(chuva, rotas)
    por_rota.to_parquet(config.REFERENCIA / "chuva_rota_horaria.parquet", index=False)
    print(f"INMET: {chuva['estacao'].nunique()} estações na região")
    cobertura = por_rota.groupby("rota_id").agg(horas_preenchidas=("chuva_mm", lambda x: round(x.notna().mean(), 3)),
                                                estacao_principal=("estacao", lambda x: x.mode().iat[0]))
    print(cobertura.to_string())

    fer = feriados()
    fer.to_parquet(config.REFERENCIA / "feriados.parquet", index=False)
    print(f"Feriados: {len(fer)}")


if __name__ == "__main__":
    {"baixar": baixar, "processar": processar}[sys.argv[1]]()

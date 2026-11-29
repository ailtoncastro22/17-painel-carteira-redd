"""Gera dados sintéticos de uma carteira de 6 projetos REDD+ para o painel de acompanhamento.

- data/projetos.csv            cadastro: padrão, metodologia, situação, área, estoque, datas
- data/projetos.geojson        limites aproximados dos projetos
- data/monitoramento.csv       por projeto e ano: desmatamento na linha de base × observado, reduções e descontos
- data/emissoes.csv            créditos emitidos por vintage após cada verificação
- data/transacoes.csv          vendas e aposentadorias de créditos (data, vintage, volume, preço, setor do comprador)
- data/alertas.csv             alertas mensais de desmatamento dentro dos projetos e a checagem de campo
- data/marcos.csv              cronograma: verificações, relatórios de monitoramento, renovação de linha de base etc.
- data/beneficios.csv          investimento anual em repartição de benefícios com as comunidades

Data de referência dos dados: 30/11/2026.
"""
from datetime import date, timedelta
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Polygon

RNG = np.random.default_rng(17)
BASE = Path(__file__).resolve().parents[1] / "data"
HOJE = date(2026, 11, 30)
ULTIMO_ANO = 2025  # último período de monitoramento fechado

PROJETOS = [
    # id, nome, UF, lat, lon, área ha, padrão, metodologia, situação, início, taxa linha de base %/ano, efetividade, estoque tCO2e/ha
    ("P01", "REDD+ Rio Tapiri", "PA", -3.75, -50.95, 85_000, "VCS (Verra)", "VM0048", "Registrado", 2019, 1.10, 0.82, 640),
    ("P02", "Floresta do Jauari", "AM", -2.85, -59.40, 120_000, "VCS (Verra)", "VM0015", "Registrado", 2017, 0.55, 0.78, 700),
    ("P03", "Serra do Cachimbo", "PA", -8.60, -55.20, 42_000, "Cercarbono", "M/LU-REDD+", "Registrado", 2020, 1.40, 0.85, 610),
    ("P04", "Vale do Guaporé", "RO", -11.80, -62.40, 60_000, "VCS (Verra)", "VM0048", "Em validação", 2023, 1.60, 0.80, 590),
    ("P05", "Alto Juruá", "AC", -8.90, -72.30, 95_000, "VCS (Verra)", "VM0015", "Registrado", 2018, 0.80, 0.74, 680),
    ("P06", "Nascentes do Xingu", "MT", -11.60, -53.90, 38_000, "Cercarbono", "M/LU-REDD+", "Em verificação", 2021, 1.30, 0.83, 520),
]
COLS = ["id", "nome", "uf", "lat", "lon", "area_ha", "padrao", "metodologia", "situacao", "inicio_creditos",
        "taxa_linha_base_pct", "efetividade_alvo", "estoque_tco2e_ha"]
VVB = ["Auditora Andes Certificação", "Verde Norte Auditores", "GeoCert Validação"]
SETORES = ["Aviação", "Energia", "Bancos", "Bens de consumo", "Tecnologia", "Mineração"]


def poligono(lat, lon, area_ha):
    """Polígono irregular com a área aproximada do projeto (graus, perto do Equador)."""
    raio_km = np.sqrt(area_ha / 100 / np.pi)
    ang = np.linspace(0, 2 * np.pi, 30, endpoint=False)
    r = raio_km * (1 + 0.16 * np.sin(3 * ang + RNG.uniform(0, 6)) + 0.08 * np.sin(7 * ang + RNG.uniform(0, 6)))
    return Polygon(zip(lon + r * np.cos(ang) / (111 * np.cos(np.radians(lat))), lat + r * np.sin(ang) / 111))


def main() -> None:
    BASE.mkdir(exist_ok=True)
    proj = pd.DataFrame(PROJETOS, columns=COLS)
    proj["vvb"] = [VVB[i % 3] for i in range(len(proj))]
    proj["renovacao_linha_base"] = proj["inicio_creditos"] + 6
    proj.to_csv(BASE / "projetos.csv", index=False)
    gpd.GeoDataFrame(proj[["id", "nome"]], geometry=[poligono(r.lat, r.lon, r.area_ha) for r in proj.itertuples()],
                     crs="EPSG:4326").to_file(BASE / "projetos.geojson")

    mon, emi, trans, alertas, marcos, benef = [], [], [], [], [], []
    for p in proj.itertuples():
        floresta = p.area_ha * 0.93
        # último ano verificado: verificação a cada 2 anos, com ~10 meses de atraso depois do período
        if p.situacao == "Em validação":
            ult_verif = None
        elif p.situacao == "Em verificação":
            ult_verif = ULTIMO_ANO - 2
        else:
            ult_verif = ULTIMO_ANO - 1 if (ULTIMO_ANO - p.inicio_creditos) % 2 == 0 else ULTIMO_ANO
        for ano in range(p.inicio_creditos, ULTIMO_ANO + 1):
            lb = floresta * p.taxa_linha_base_pct / 100 * RNG.uniform(0.9, 1.12)
            efet = p.efetividade_alvo + RNG.normal(0, 0.03)
            if p.id == "P05" and ano >= 2024:  # nova estrada no entorno: o desmatamento no projeto sobe
                efet -= 0.22 if ano == 2024 else 0.38
            obs = lb * (1 - np.clip(efet, 0.05, 0.97))
            floresta -= obs
            reducao = (lb - obs) * (p.estoque_tco2e_ha - 35)
            vaz, buf = reducao * 0.12, reducao * 0.88 * 0.15
            if ult_verif is not None and ano <= ult_verif:
                situ = "Verificado"
            elif p.situacao in ("Em verificação",) or (ult_verif is not None and ano <= ult_verif + 2 and p.situacao == "Registrado"):
                situ = "Em verificação" if ano <= ULTIMO_ANO - 1 and p.situacao == "Em verificação" else "A verificar"
            else:
                situ = "A verificar"
            mon.append({"projeto": p.id, "ano": ano, "linha_base_ha": round(lb, 1), "observado_ha": round(obs, 1),
                        "reducao_bruta_tco2e": round(reducao), "vazamento_tco2e": round(vaz), "buffer_tco2e": round(buf),
                        "reducao_liquida_tco2e": round(reducao - vaz - buf), "situacao": situ})
        m = pd.DataFrame([x for x in mon if x["projeto"] == p.id])
        # emissões: cada verificação emite os vintages do período verificado
        if ult_verif is not None:
            for v in m.loc[m["situacao"] == "Verificado"].itertuples():
                periodo_fim = v.ano if (v.ano - p.inicio_creditos) % 2 == 1 or v.ano == ult_verif else v.ano + 1
                data_emissao = date(min(periodo_fim + 1, 2026), int(RNG.integers(8, 12)), int(RNG.integers(1, 28)))
                emi.append({"projeto": p.id, "vintage": v.ano, "data_emissao": data_emissao.isoformat(),
                            "creditos": v.reducao_liquida_tco2e})
        # vendas e aposentadorias: parte do estoque emitido vai sendo vendida mês a mês
        for e in [x for x in emi if x["projeto"] == p.id]:
            restante = e["creditos"] * RNG.uniform(0.55, 0.92) * (0.5 if p.id == "P05" else 1)
            d = date.fromisoformat(e["data_emissao"])
            while restante > 500 and d < HOJE:
                d += timedelta(days=int(RNG.integers(25, 80)))
                if d >= HOJE:
                    break
                q = min(restante, RNG.uniform(0.06, 0.22) * e["creditos"])
                restante -= q
                ano_preco = d.year + (d.month - 1) / 12
                preco = (4.2 + 0.55 * (ano_preco - 2019)) * (1.15 if p.padrao.startswith("VCS") else 1.0) * RNG.uniform(0.85, 1.15)
                trans.append({"projeto": p.id, "data": d.isoformat(), "vintage": e["vintage"], "tipo": "Aposentadoria" if RNG.random() < 0.35 else "Venda",
                              "creditos": int(q), "preco_usd": round(preco, 2), "setor_comprador": RNG.choice(SETORES)})
        # alertas mensais dos últimos 24 meses (o pipeline do projeto 09 faria isso de verdade)
        for k in range(24):
            mes = (pd.Timestamp(HOJE.replace(day=1)) - pd.DateOffset(months=24 - k)).date()
            seca = mes.month in (7, 8, 9, 10)
            lam = p.area_ha / 30_000 * (2.4 if seca else 0.8) * (2.2 if p.id == "P05" and mes.year >= 2025 else 1)
            for _ in range(RNG.poisson(lam)):
                ha = float(np.round(RNG.lognormal(1.1, 0.8), 1))
                idade = 24 - k
                if idade <= 2:
                    st = "Pendente" if RNG.random() < 0.85 else "Confirmado"
                elif idade <= 4:
                    st = RNG.choice(["Pendente", "Confirmado", "Falso positivo"], p=[0.4, 0.4, 0.2])
                else:
                    st = RNG.choice(["Confirmado", "Falso positivo"], p=[0.7, 0.3])
                alertas.append({"projeto": p.id, "mes": mes.isoformat()[:7], "area_ha": ha, "situacao": st})
        # marcos do cronograma
        prox_verif = date(2027, int(RNG.integers(2, 10)), 15) if p.situacao == "Registrado" else None
        itens = [("Relatório de monitoramento 2026", date(2027, 3, 31)),
                 ("Consulta às comunidades (anual)", date(2026, int(RNG.integers(10, 13)), 10) if p.id != "P03" else date(2027, 5, 20)),
                 ("Renovação da linha de base", date(p.renovacao_linha_base, 6, 30))]
        if prox_verif:
            itens.append((f"Verificação {ULTIMO_ANO}–{ULTIMO_ANO + 1} ({p.vvb})", prox_verif))
        if p.situacao == "Em validação":
            itens.append(("Visita de validação em campo", date(2026, 11, 12)))
            itens.append(("Registro no padrão", date(2027, 4, 30)))
        if p.situacao == "Em verificação":
            itens.append(("Resposta às pendências da auditoria", date(2026, 12, 18)))
        for nome, d in itens:
            concl = d < HOJE and not (p.id in ("P04", "P05") and "Consulta" in nome or "Visita" in nome)
            marcos.append({"projeto": p.id, "marco": nome, "data": d.isoformat(), "concluido": bool(concl)})
        for ano in range(p.inicio_creditos, ULTIMO_ANO + 1):
            benef.append({"projeto": p.id, "ano": ano, "investido_brl": int(p.area_ha * RNG.uniform(1.5, 3.2) * (1 + 0.08 * (ano - p.inicio_creditos))),
                          "familias": int(p.area_ha / 900 * RNG.uniform(0.8, 1.2))})

    pd.DataFrame(mon).to_csv(BASE / "monitoramento.csv", index=False)
    pd.DataFrame(emi).to_csv(BASE / "emissoes.csv", index=False)
    pd.DataFrame(trans).sort_values("data").to_csv(BASE / "transacoes.csv", index=False)
    pd.DataFrame(alertas).to_csv(BASE / "alertas.csv", index=False)
    pd.DataFrame(marcos).to_csv(BASE / "marcos.csv", index=False)
    pd.DataFrame(benef).to_csv(BASE / "beneficios.csv", index=False)
    print(f"{len(proj)} projetos · {len(mon)} anos monitorados · {len(emi)} vintages emitidos · {len(trans)} transações · "
          f"{len(alertas)} alertas · {len(marcos)} marcos")


if __name__ == "__main__":
    main()

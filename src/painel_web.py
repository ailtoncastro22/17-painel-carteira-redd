"""Gera o painel de acompanhamento da carteira de projetos REDD+ (outputs/painel_carteira.html).

Um HTML autocontido que abre no navegador, para a gestão acompanhar a carteira toda ou um projeto:
- indicadores: área protegida, desmatamento evitado, créditos emitidos, estoque, receita e alertas pendentes
- mapa dos projetos, desmatamento observado × linha de base, reduções por safra (vintage) e situação da verificação,
  vendas e aposentadorias por trimestre, preço médio, alertas de desmatamento do mês e checagem de campo
- pontos de atenção gerados por regra, próximos marcos do cronograma e a tabela da carteira

Uso:  python src/painel_web.py   (depois de src/gerar_dados.py)
"""
import json
from pathlib import Path

import pandas as pd

from painel import gerar

RAIZ = Path(__file__).resolve().parents[1]
DATA, OUT = RAIZ / "data", RAIZ / "outputs"
HOJE = pd.Timestamp("2026-11-30")


def pontos_de_atencao(p, mon, alertas, marcos, estoque, vendas_12m):
    """Regras simples que a gestão da carteira usaria para priorizar o mês."""
    itens = []
    ult = mon[mon.projeto == p.id].sort_values("ano").iloc[-1]
    pct = 100 * ult.observado_ha / ult.linha_base_ha
    if pct > 40:
        itens.append(("crit", f"Desmatamento no projeto chegou a {pct:.0f}% da linha de base em {ult.ano}: rever vigilância e o risco de reversão"))
    pend = alertas[(alertas.projeto == p.id) & (alertas.situacao == "Pendente")]
    if len(pend) >= 5:
        itens.append(("warn", f"{len(pend)} alertas ({pend.area_ha.sum():.0f} ha) ainda sem checagem de campo"))
    atrasados = marcos[(marcos.projeto == p.id) & (~marcos.concluido) & (pd.to_datetime(marcos.data) < HOJE)]
    for m in atrasados.itertuples():
        itens.append(("serious", f"Marco atrasado: {m.marco} (previsto para {pd.Timestamp(m.data):%d/%m/%Y})"))
    if estoque > 0 and vendas_12m > 0 and estoque / vendas_12m > 1.5:
        itens.append(("warn", f"Estoque de {estoque:,.0f} créditos equivale a {12 * estoque / vendas_12m:.0f} meses de vendas".replace(",", ".")))
    if estoque > 0 and vendas_12m == 0:
        itens.append(("warn", "Créditos em estoque sem nenhuma venda nos últimos 12 meses"))
    renov = pd.Timestamp(f"{p.renovacao_linha_base}-06-30")
    if HOJE <= renov <= HOJE + pd.DateOffset(months=12):
        itens.append(("warn", f"Renovação da linha de base em {renov:%m/%Y}: começar a preparar os dados"))
    return itens


def main():
    proj = pd.read_csv(DATA / "projetos.csv")
    mon = pd.read_csv(DATA / "monitoramento.csv")
    emi = pd.read_csv(DATA / "emissoes.csv")
    tr = pd.read_csv(DATA / "transacoes.csv")
    al = pd.read_csv(DATA / "alertas.csv")
    mar = pd.read_csv(DATA / "marcos.csv")
    ben = pd.read_csv(DATA / "beneficios.csv")
    geo = json.loads((DATA / "projetos.geojson").read_text(encoding="utf-8"))

    tr["data"] = pd.to_datetime(tr["data"])
    tr["trimestre"] = tr["data"].dt.to_period("Q").astype(str).str.replace("Q", " T")
    tr["receita_usd"] = tr["creditos"] * tr["preco_usd"]
    ultimos12 = tr[tr["data"] >= HOJE - pd.DateOffset(months=12)]

    cadastro = []
    for p in proj.itertuples():
        emitidos = int(emi.loc[emi.projeto == p.id, "creditos"].sum())
        t = tr[tr.projeto == p.id]
        estoque = emitidos - int(t["creditos"].sum())
        v12 = int(ultimos12.loc[ultimos12.projeto == p.id, "creditos"].sum())
        prox = mar[(mar.projeto == p.id) & (~mar.concluido)].sort_values("data").head(1)
        cadastro.append({**{k: getattr(p, k) for k in ["id", "nome", "uf", "area_ha", "padrao", "metodologia", "situacao",
                                                        "inicio_creditos", "vvb", "renovacao_linha_base"]},
                         "emitidos": emitidos, "estoque": estoque, "vendas_12m": v12,
                         "proximo_marco": prox.marco.iloc[0] if len(prox) else "",
                         "proximo_data": prox.data.iloc[0] if len(prox) else "",
                         "atencao": pontos_de_atencao(p, mon, al, mar, estoque, v12)})

    dados = {
        "hoje": HOJE.strftime("%Y-%m-%d"),
        "projetos": cadastro,
        "geo": geo,
        "mon": mon.to_dict("records"),
        "emi": emi.to_dict("records"),
        "tr": tr.drop(columns="data").assign(data=tr["data"].dt.strftime("%Y-%m-%d")).to_dict("records"),
        "alertas": al.groupby(["projeto", "mes", "situacao"], as_index=False).agg(n=("area_ha", "size"), ha=("area_ha", "sum")).round(1).to_dict("records"),
        "marcos": mar.to_dict("records"),
        "beneficios": ben.to_dict("records"),
    }

    css = """
.duas{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:14px;margin-bottom:14px}
@media (max-width:980px){.duas{grid-template-columns:1fr}}
#mapa{height:430px}
.atencao{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px;max-height:430px;overflow:auto}
.atencao li{display:grid;grid-template-columns:auto 1fr;gap:4px 10px;align-items:start;padding:9px 11px;border:1px solid var(--line);border-left:4px solid var(--c);border-radius:8px;font-size:.86rem}
.atencao li b{font-weight:600} .atencao li small{grid-column:2;color:var(--text2);font:500 .72rem var(--f-mono)}
.atencao .ic{width:18px;height:18px;border-radius:50%;background:var(--c);color:#fff;font:700 .72rem/18px var(--f-mono);text-align:center}
.vazio{color:var(--text2);font-size:.9rem;padding:8px 0}
td.atraso{color:var(--crit);font-weight:600}
"""
    corpo = """
<div class="filtros">
  <label>Projeto<select id="f-proj"></select></label>
  <label>Padrão<select id="f-pad"></select></label>
  <label>Situação<select id="f-sit"></select></label>
  <span class="dica">Dados até <b id="hoje"></b>. Clique num projeto no mapa ou na tabela para filtrar.</span>
</div>
<section class="kpis" id="kpis"></section>
<div class="duas">
  <div class="cartao"><h2>Onde estão os projetos</h2><p class="nota">Cor pela situação no padrão de certificação</p><div id="mapa" class="mapa"></div>
    <div class="legenda" id="leg-sit"></div></div>
  <div class="cartao"><h2>O que pede atenção</h2><p class="nota">Gerado por regras: desmatamento acima do esperado, alertas sem checagem, marcos atrasados, estoque parado</p>
    <ul class="atencao" id="atencao"></ul></div>
</div>
<div class="grade">
  <div class="cartao"><h2>Desmatamento: linha de base × observado</h2><p class="nota">Hectares por ano dentro dos projetos. A distância entre as linhas é o desmatamento evitado.</p>
    <div class="area-grafico"><canvas id="g-desm"></canvas></div></div>
  <div class="cartao"><h2>Reduções líquidas por safra</h2><p class="nota">tCO₂e por ano de vintage, pela situação da verificação</p>
    <div class="area-grafico"><canvas id="g-vint"></canvas></div></div>
  <div class="cartao"><h2>Vendas e aposentadorias</h2><p class="nota">Créditos por trimestre. Passe o mouse para ver o preço médio.</p>
    <div class="area-grafico"><canvas id="g-vendas"></canvas></div></div>
  <div class="cartao"><h2>Preço médio de venda</h2><p class="nota">US$ por crédito, ponderado pelo volume do trimestre</p>
    <div class="area-grafico"><canvas id="g-preco"></canvas></div></div>
  <div class="cartao largo"><h2>Alertas de desmatamento nos projetos</h2><p class="nota">Hectares por mês, pela checagem de campo. Os meses de seca concentram os alertas.</p>
    <div class="area-grafico"><canvas id="g-alertas"></canvas></div></div>
  <div class="cartao largo"><h2>Carteira</h2><p class="nota">Clique numa linha para filtrar o painel pelo projeto. Clique no cabeçalho para ordenar.</p><div class="tabela-wrap" id="t-carteira"></div></div>
  <div class="cartao largo"><h2>Próximos marcos</h2><p class="nota">Cronograma de verificação, monitoramento e relacionamento com as comunidades</p><div class="tabela-wrap" id="t-marcos"></div></div>
</div>"""

    script = r"""
const HOJE = new Date(D.hoje + "T00:00:00");
const SIT = { "Registrado": "--s3", "Em verificação": "--s4", "Em validação": "--s1" };
const VINT = { "Verificado": "--s3", "Em verificação": "--s4", "A verificar": "--axis" };
const ALERTA = { "Confirmado": "--crit", "Pendente": "--warn", "Falso positivo": "--axis" };
const NIVEL = { crit: ["--crit", "!", "Crítico"], serious: ["--serious", "!", "Atrasado"], warn: ["--warn", "•", "Atenção"] };
const dataBR = (s) => s ? s.slice(8, 10) + "/" + s.slice(5, 7) + "/" + s.slice(0, 4) : "–";
const usd = (v) => "US$ " + compacto(v);
$("#hoje").textContent = dataBR(D.hoje);
opcoes("#f-proj", D.projetos.map((p) => `${p.id} · ${p.nome}`));
opcoes("#f-pad", [...new Set(D.projetos.map((p) => p.padrao))]);
opcoes("#f-sit", Object.keys(SIT));
$("#leg-sit").innerHTML = Object.entries(SIT).map(([k, v]) => `<span><i style="background:var(${v})"></i>${k}</span>`).join("");

const mapa = mapaBase("mapa", { worldCopyJump: true });
const camadas = {};
const poligonos = L.geoJSON(D.geo, { onEachFeature: (f, l) => { camadas[f.properties.id] = l;
  l.on("click", () => { const p = D.projetos.find((x) => x.id === f.properties.id); $("#f-proj").value = `${p.id} · ${p.nome}`; atualizar(); }); } }).addTo(mapa);
const marcadores = L.layerGroup().addTo(mapa);

function filtrados() {
  const fp = $("#f-proj").value.split(" · ")[0], pad = $("#f-pad").value, sit = $("#f-sit").value;
  return D.projetos.filter((p) => (!fp || p.id === fp) && (!pad || p.padrao === pad) && (!sit || p.situacao === sit));
}

function atualizar() {
  const ps = filtrados(), ids = new Set(ps.map((p) => p.id));
  const mon = D.mon.filter((m) => ids.has(m.projeto)), tr = D.tr.filter((t) => ids.has(t.projeto));
  const al = D.alertas.filter((a) => ids.has(a.projeto)), ben = D.beneficios.filter((b) => ids.has(b.projeto));
  const evitado = soma(mon, (m) => m.linha_base_ha - m.observado_ha);
  const pend = al.filter((a) => a.situacao === "Pendente");
  kpis("#kpis", [
    { rotulo: "Área protegida", valor: compacto(soma(ps, (p) => p.area_ha)) + " ha", nota: `${ps.length} projeto${ps.length === 1 ? "" : "s"}` },
    { rotulo: "Desmatamento evitado", valor: compacto(evitado) + " ha", nota: `${pct(100 * evitado / Math.max(soma(mon, (m) => m.linha_base_ha), 1), 0)} da linha de base` },
    { rotulo: "Créditos emitidos", valor: compacto(soma(ps, (p) => p.emitidos)), nota: "tCO₂e verificados" },
    { rotulo: "Em estoque", valor: compacto(soma(ps, (p) => p.estoque)), nota: "emitidos e ainda não vendidos" },
    { rotulo: "Receita acumulada", valor: usd(soma(tr, (t) => t.receita_usd)), nota: `${nf(soma(tr, (t) => t.creditos) / 1e6, 2)} mi créditos negociados` },
    { rotulo: "Alertas pendentes", valor: nf(soma(pend, (a) => a.n)), nota: `${nf(soma(pend, (a) => a.ha))} ha sem checagem de campo` },
  ]);

  // mapa
  poligonos.setStyle((f) => ids.has(f.properties.id)
    ? { color: cor(SIT[D.projetos.find((p) => p.id === f.properties.id).situacao]), weight: 2.5, fillOpacity: 0.35 }
    : { color: cor("--axis"), weight: 1, fillOpacity: 0.05 });
  marcadores.clearLayers();
  D.projetos.forEach((p) => {
    const l = camadas[p.id], c = l.getBounds().getCenter();
    L.marker(c, { icon: L.divIcon({ className: "", html: `<span style="display:inline-flex;align-items:center;gap:4px;font:600 11px var(--f-mono);color:var(--text);background:var(--surface);border:1.5px solid var(${SIT[p.situacao]});border-radius:4px;padding:1px 5px;white-space:nowrap;opacity:${ids.has(p.id) ? 1 : .4}"><i style="width:8px;height:8px;border-radius:50%;background:var(${SIT[p.situacao]})"></i>${p.id}</span>`, iconAnchor: [20, 9] }) })
      .bindTooltip(`<b>${esc(p.nome)}</b> (${p.uf})<br>${esc(p.padrao)} · ${esc(p.metodologia)}<br>${esc(p.situacao)} · ${nf(p.area_ha)} ha`).addTo(marcadores);
  });
  const alvo = L.featureGroup(ps.map((p) => camadas[p.id]));
  if (ps.length) mapa.fitBounds(alvo.getBounds().pad(ps.length === 1 ? 1.5 : 0.25), { maxZoom: 9 });

  // pontos de atenção
  const itens = ps.flatMap((p) => p.atencao.map(([n, t]) => ({ n, t, p })));
  const ordem = { crit: 0, serious: 1, warn: 2 };
  itens.sort((a, b) => ordem[a.n] - ordem[b.n]);
  $("#atencao").innerHTML = itens.length ? itens.map((i) => `<li style="--c:var(${NIVEL[i.n][0]})"><span class="ic" aria-hidden="true">${NIVEL[i.n][1]}</span>
    <span><b>${NIVEL[i.n][2]}</b> · ${esc(i.t)}</span><small>${esc(i.p.id)} · ${esc(i.p.nome)}</small></li>`).join("") : '<li class="vazio">Nada pendente para o filtro escolhido.</li>';

  // desmatamento linha de base × observado
  const anos = [...new Set(mon.map((m) => m.ano))].sort();
  const porAno = (f) => anos.map((a) => soma(mon.filter((m) => m.ano === a), f));
  grafico("g-desm", { type: "line", data: { labels: anos, datasets: [
    { label: "Linha de base (sem o projeto)", data: porAno((m) => m.linha_base_ha), borderColor: cor("--text2"), borderDash: [6, 4], pointRadius: 3 },
    { label: "Observado nos projetos", data: porAno((m) => m.observado_ha), borderColor: cor("--s2"), backgroundColor: cor("--s2"), pointRadius: 3 }] },
    options: { plugins: { tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${nf(c.raw)} ha` } } }, scales: { y: { beginAtZero: true, ...eixoNum }, x: { grid: { display: false } } } } });

  // reduções por vintage e situação
  grafico("g-vint", { type: "bar", data: { labels: anos, datasets: Object.entries(VINT).map(([s, v]) => ({
    label: s, data: anos.map((a) => soma(mon.filter((m) => m.ano === a && m.situacao === s), (m) => m.reducao_liquida_tco2e)),
    backgroundColor: cor(v), borderColor: cor("--surface"), borderWidth: { top: 2 } })) },
    options: { plugins: { tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${nf(c.raw)} tCO₂e` } } }, scales: { x: { stacked: true, grid: { display: false } }, y: { stacked: true, ...eixoNum } } } });

  // vendas e aposentadorias por trimestre
  const tris = [...new Set(D.tr.map((t) => t.trimestre))].sort();
  const porTri = (tipo) => tris.map((q) => soma(tr.filter((t) => t.trimestre === q && t.tipo === tipo), (t) => t.creditos));
  const precoTri = tris.map((q) => { const x = tr.filter((t) => t.trimestre === q); const c = soma(x, (t) => t.creditos); return c ? soma(x, (t) => t.receita_usd) / c : null; });
  grafico("g-vendas", { type: "bar", data: { labels: tris, datasets: [
    { label: "Venda", data: porTri("Venda"), backgroundColor: cor("--s1"), borderColor: cor("--surface"), borderWidth: { top: 2 } },
    { label: "Aposentadoria", data: porTri("Aposentadoria"), backgroundColor: cor("--s7"), borderColor: cor("--surface"), borderWidth: { top: 2 } }] },
    options: { plugins: { tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${nf(c.raw)} créditos`, footer: (c) => precoTri[c[0].dataIndex] ? `Preço médio: US$ ${nf(precoTri[c[0].dataIndex], 2)}` : "" } } },
      scales: { x: { stacked: true, grid: { display: false }, ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 10 } }, y: { stacked: true, ...eixoNum } } } });
  grafico("g-preco", { type: "line", data: { labels: tris, datasets: [{ label: "Preço médio", data: precoTri, borderColor: cor("--s1"), backgroundColor: cor("--s1"), pointRadius: 3, spanGaps: true }] },
    options: { plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => `US$ ${nf(c.raw, 2)} por crédito` } } },
      scales: { y: { ticks: { stepSize: 1, callback: (v) => "US$ " + nf(v, 0) } }, x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 10 } } } } });

  // alertas mensais
  const meses = [...new Set(D.alertas.map((a) => a.mes))].sort();
  const rotMes = (m) => ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"][+m.slice(5) - 1] + "/" + m.slice(2, 4);
  grafico("g-alertas", { type: "bar", data: { labels: meses.map(rotMes), datasets: Object.entries(ALERTA).map(([s, v]) => ({
    label: s, data: meses.map((m) => soma(al.filter((a) => a.mes === m && a.situacao === s), (a) => a.ha)),
    backgroundColor: cor(v), borderColor: cor("--surface"), borderWidth: { top: 2 } })) },
    options: { plugins: { tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${nf(c.raw, 1)} ha` } } }, scales: { x: { stacked: true, grid: { display: false } }, y: { stacked: true, ticks: { callback: (v) => nf(v) + " ha" } } } } });

  // tabela da carteira
  const linhas = ps.map((p) => { const m = mon.filter((x) => x.projeto === p.id); const lb = soma(m, (x) => x.linha_base_ha);
    return { ...p, efet: lb ? 100 * soma(m, (x) => x.linha_base_ha - x.observado_ha) / lb : null,
      pend: soma(al.filter((a) => a.projeto === p.id && a.situacao === "Pendente"), (a) => a.n), ben: soma(ben.filter((b) => b.projeto === p.id), (b) => b.investido_brl) }; });
  tabela("#t-carteira", [
    { chave: "id", rotulo: "ID" }, { chave: "nome", rotulo: "Projeto" }, { chave: "uf", rotulo: "UF" },
    { chave: "padrao", rotulo: "Padrão", fmt: (v, l) => `${v} · ${l.metodologia}` },
    { chave: "situacao", rotulo: "Situação", html: (l) => selo(l.situacao, SIT[l.situacao]) },
    { chave: "area_ha", rotulo: "Área (ha)", num: true, fmt: (v) => nf(v) },
    { chave: "efet", rotulo: "Desmat. evitado", num: true, fmt: (v) => v == null ? "–" : pct(v, 0) },
    { chave: "emitidos", rotulo: "Emitidos", num: true, fmt: (v) => nf(v) },
    { chave: "estoque", rotulo: "Estoque", num: true, fmt: (v) => nf(v) },
    { chave: "pend", rotulo: "Alertas pend.", num: true, fmt: (v) => nf(v) },
    { chave: "ben", rotulo: "Benefícios (R$)", num: true, fmt: (v) => compacto(v) },
    { chave: "proximo_data", rotulo: "Próximo marco", fmt: (v, l) => v ? `${dataBR(v)} · ${l.proximo_marco}` : "–" }],
    linhas, { aoClicar: (l) => { $("#f-proj").value = `${l.id} · ${l.nome}`; atualizar(); }, chaveLinha: (l) => l.id, selecionada: $("#f-proj").value.split(" · ")[0] });

  // marcos
  const mar = D.marcos.filter((m) => ids.has(m.projeto) && !m.concluido).map((m) => {
    const dias = Math.round((new Date(m.data + "T00:00:00") - HOJE) / 864e5); const p = D.projetos.find((x) => x.id === m.projeto);
    return { ...m, nome: p.nome, dias }; }).sort((a, b) => a.dias - b.dias);
  tabela("#t-marcos", [
    { chave: "data", rotulo: "Data", fmt: (v) => dataBR(v) },
    { chave: "dias", rotulo: "Prazo", num: true, html: (l) => l.dias < 0 ? `<span style="color:var(--crit);font-weight:600">${nf(-l.dias)} dias de atraso</span>` : `em ${nf(l.dias)} dias` },
    { chave: "marco", rotulo: "Marco" }, { chave: "nome", rotulo: "Projeto", fmt: (v, l) => `${l.projeto} · ${v}` }], mar);
}
$$("#f-proj, #f-pad, #f-sit").forEach((e) => e.addEventListener("change", atualizar));
atualizar();
"""
    destino = gerar(OUT / "painel_carteira.html", "Painel da carteira de projetos REDD+",
                    "Acompanhamento de 6 projetos de desmatamento evitado: resultado de campo, créditos, vendas, alertas e cronograma. "
                    "Filtre por projeto, padrão ou situação; tudo se recalcula.",
                    dados, corpo, script, libs=("chart", "leaflet"), repo="17-painel-carteira-redd", css_extra=css,
                    rodape="Projetos, auditoras, compradores e valores fictícios.")
    print(f"Painel salvo em {destino} ({destino.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()

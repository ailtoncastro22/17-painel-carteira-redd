# 📊 Painel da Carteira de Projetos REDD+

🇧🇷 Português · [🇺🇸 English](README.en.md)

Painel para quem gerencia uma carteira de projetos de carbono acompanhar, num só lugar, **se a floresta está de pé, quantos créditos saíram, quanto foi vendido e o que precisa de atenção neste mês**. Ele junta o resultado de campo (desmatamento observado × linha de base), o ciclo dos créditos (monitorado, em verificação, emitido, vendido, aposentado), os alertas de desmatamento com a checagem de campo e o cronograma de cada projeto.

![Painel](outputs/painel_previa.png)

## 🖥️ Demo interativa
**[Abrir o painel →](https://ailtoncastro22.github.io/demos/carteira_redd.html)**: filtre por projeto, padrão ou situação; clique num projeto no mapa ou na tabela. Indicadores, gráficos, pontos de atenção e marcos se recalculam na hora.

Para gerar localmente: `python src/painel_web.py` cria [`outputs/painel_carteira.html`](outputs/painel_carteira.html), um HTML autocontido que abre direto no navegador, sem servidor.

## 🎯 Desafio
Numa desenvolvedora de projetos de carbono, a informação de cada projeto fica espalhada: o monitoramento com o geoprocessamento, as emissões no registro do padrão (Verra, Cercarbono), as vendas com o comercial, o cronograma com a gestão de projetos e os alertas com a equipe de campo. Na reunião do mês, as perguntas são sempre as mesmas:
- **o projeto está funcionando?** O desmatamento dentro dele está abaixo da linha de base?
- **onde estão os créditos?** Quanto foi verificado, emitido, vendido e quanto está parado em estoque?
- **o que está atrasado ou fora do esperado?** Alertas sem checagem de campo, marcos vencidos, desmatamento subindo.

## ⚙️ Como funciona
```mermaid
flowchart LR
  A[Cadastro dos projetos] --> P[painel_web.py]
  B[Monitoramento anual<br/>linha de base × observado] --> P
  C[Emissões no registro<br/>e transações] --> P
  E[Alertas mensais<br/>e checagem de campo] --> P
  F[Cronograma<br/>e benefícios] --> P
  P --> R[Regras de atenção]
  P --> H[HTML autocontido<br/>filtros, mapa, gráficos, tabelas]
  R --> H
```

1. **Indicadores da carteira:** área protegida, desmatamento evitado (e quanto isso representa da linha de base), créditos emitidos, estoque, receita acumulada e alertas pendentes.
2. **Resultado de campo:** desmatamento observado nos projetos contra a linha de base, ano a ano.
3. **Ciclo dos créditos:** reduções líquidas por safra (vintage), separadas em *verificado*, *em verificação* e *a verificar*. Vendas e aposentadorias por trimestre, com o preço médio.
4. **Alertas de desmatamento** por mês, pela checagem de campo: confirmado, falso positivo e pendente. É a saída que o pipeline do [projeto 09](https://github.com/ailtoncastro22/09-monitoramento-alertas-desmatamento) alimentaria.
5. **Pontos de atenção por regra** (`pontos_de_atencao` em `src/painel_web.py`):

   | Nível | Regra |
   |---|---|
   | Crítico | Desmatamento no projeto acima de 40% da linha de base no último ano |
   | Atrasado | Marco do cronograma vencido e não concluído |
   | Atenção | 5 ou mais alertas sem checagem de campo · estoque maior que 18 meses de vendas · renovação da linha de base nos próximos 12 meses |

6. **Carteira e cronograma:** tabela com situação, desmatamento evitado, créditos, estoque, alertas pendentes, benefícios às comunidades e próximo marco. Os próximos marcos aparecem com o prazo em dias e os atrasos em destaque.

## 🔍 O que o exemplo mostra
Os dados de exemplo trazem as situações que uma carteira real costuma ter:
- um projeto (**P05 · Alto Juruá**) em que uma estrada nova no entorno fez o desmatamento subir para 63% da linha de base em 2025. O painel marca como crítico, e os créditos desse projeto vendem mais devagar;
- um projeto **em validação** com a visita de campo e a consulta às comunidades atrasadas;
- um projeto **em verificação** com pendências de auditoria a responder;
- a temporada seca (julho a outubro) concentrando os alertas, com os mais recentes ainda sem checagem de campo.

## 🗂️ Dados
| Arquivo | Conteúdo |
|---|---|
| `data/projetos.csv`, `data/projetos.geojson` | Cadastro (padrão, metodologia, situação, área, auditora, início dos créditos) e limites aproximados |
| `data/monitoramento.csv` | Por projeto e ano: linha de base × observado (ha), redução bruta, vazamento, buffer, redução líquida e situação da verificação |
| `data/emissoes.csv` | Créditos emitidos por safra (vintage) e data de emissão |
| `data/transacoes.csv` | Vendas e aposentadorias: data, safra, volume, preço e setor do comprador |
| `data/alertas.csv` | Alertas mensais de desmatamento e o resultado da checagem de campo |
| `data/marcos.csv`, `data/beneficios.csv` | Cronograma de cada projeto e investimento anual em repartição de benefícios |

> ⚠️ **Dados sintéticos** gerados por `src/gerar_dados.py`: projetos, auditoras, compradores e valores são fictícios. Numa carteira real, as mesmas tabelas viriam dos relatórios de monitoramento, do registro do padrão ([Verra Registry](https://registry.verra.org/), [Cercarbono/EcoRegistry](https://www.ecoregistry.io/)), do CRM comercial e do cronograma de projetos.

## ▶️ Como rodar
```bash
pip install -r requirements.txt
python src/gerar_dados.py
python src/painel_web.py
```

## 🛠️ Tecnologias
Python · pandas · GeoPandas · HTML/CSS/JavaScript · Chart.js · Leaflet · painel autocontido (sem servidor)

# logistics-intelligence

Predictive Logistics Intelligence: plataforma para investigar atrasos de embarques a partir do MBL, explicar o impacto com evidências e comparar rotas para os próximos embarques.

> **Status:** protótipo navegável (Fase 3). Todos os embarques, navios, eventos e indicadores são **MOCK DATA**. Nenhuma integração real está ativa.

## Conteúdo

| Caminho | O que é |
| --- | --- |
| `prototype/index.html` | Protótipo em página única: Home, Shipment Investigation, Delay Analysis, Port Intelligence, Predictive Routing, Scenario Simulator, Customer Performance e Integrações |
| `prototype/data/land-50m.json` | Contornos de terra (Natural Earth via pacote `world-atlas`), usados no mapa 2D. Sem ele, a página usa o contorno simplificado embutido |
| `CLAUDE.md` | Regras do projeto para o Claude Code |
| `MASTER_PROMPT.md` | Prompt mestre do produto |
| `.claude/skills/` | Skills do projeto: arquitetura, investigação de embarques, análise causal, rotas e spot, conectores de dados, experiência 3D, segurança |

## Como abrir o protótipo

A página carrega `fetch('data/land-50m.json')`, que não funciona abrindo o arquivo direto do disco. Sirva a pasta:

```bash
cd prototype
python3 -m http.server 8000
# abrir http://localhost:8000
```

É preciso estar conectado à internet: d3 e topojson vêm de `cdn.jsdelivr.net` e as fontes do Google Fonts.

## Princípios

- MBL é o identificador principal; HBL é secundário e depende de dados internos da empresa para o vínculo com o MBL.
- O MBL não é chave de AIS: MBL → tracking do armador → navio e IMO → AIS por IMO ou MMSI.
- Fato, fator contribuinte, hipótese e lacuna são sempre separados. Coincidência no tempo não é causa.
- A responsabilidade pelo atraso não é presumida.
- Credenciais ficam no backend, nunca no frontend.

## Próximos passos

1. Validar a narrativa com vendedores.
2. Primeiro adapter real de tracking (sugestão: Hapag-Lloyd ou CMA CGM, que têm portal self-service).
3. Trial de provedor AIS e de port calls (Kpler/MarineTraffic ou VesselFinder) com escopo em Santos.
4. Migrar o mapa 2D para MapLibre, conforme a arquitetura aprovada.

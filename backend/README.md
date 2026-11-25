# Backend · Predictive Logistics Intelligence

API em FastAPI com adapters isolados por fonte e um motor de risco de conexão no transbordo.
Nenhuma credencial vai para o frontend ou para o Git.

## Fontes integradas

| Fonte | O que entrega | Acesso | Status no código |
|---|---|---|---|
| IMF PortWatch | Escalas diárias por porto (AIS), desde 2019 | Público, sem chave, ArcGIS FeatureServer | Adapter pronto. Publica com defasagem de dias. Confirmar termos de uso comercial com o IMF |
| AISStream.io | Posição AIS ao vivo por WebSocket | Chave gratuita; só pelo servidor | Coletor pronto; gera eventos de entrada, fundeio, atracação e saída por geofence |
| DCSA Commercial Schedules | Rotas porta a porta, trechos, transbordos, cut-offs | Credencial por armador | Adapter genérico configurável por armador. Validar mapeamento no spec de cada armador |
| ANTAQ Estatístico Aquaviário | Tempos de espera e atracação nos portos brasileiros | Arquivos oficiais baixados pelo usuário (o site bloqueia download automático) | Leitor pronto, colunas localizadas pelo nome |
| Sea-Intelligence GLP | Pontualidade mensal por armador | Press release público | Valores inseridos com citação em `app/data/reference_metrics.json` |

Drewry (cancelamentos) e Alphaliner (capacidade) não têm API pública: entram como contexto manual, sem raspagem.

## Como o risco é calculado

`app/analytics/connection_risk.py`

1. Folga planejada no porto de transbordo = partida planejada do navio-mãe − chegada planejada do feeder − tempo mínimo de transferência.
2. **Com histórico próprio (n ≥ 10):** fração dos pares (atraso do feeder − atraso de partida do navio-mãe) que excede a folga. Os atrasos vêm de AIS observado contra o schedule capturado na primeira consulta.
3. **Sem histórico:** estimativa de baixa confiança pela pontualidade publicada do armador, com cauda exponencial explícita nas premissas.
4. Sinais de contexto (fila, cancelamentos) aparecem ao lado do número, mas só alteram a probabilidade depois de calibrados com o histórico da empresa.
5. Roll-over por overbooking não é visível em dados de navio: a limitação sai em toda resposta.

## Endpoints

- `GET /health/providers` · estado de cada fonte
- `GET /reference/metrics` · métricas publicadas com fonte e frescor
- `GET /ports/brazil` · portos de destino suportados
- `GET /ports/{portid}/activity?start=&end=` · PortWatch
- `POST /routing/search` · pick-up, porto de origem (UN/LOCODE) e porto brasileiro de destino → rotas por armador com risco de cada conexão
- `POST /risk/connection` · risco de uma conexão específica

## Rodar

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env   # preencher as chaves
uvicorn app.main:app --reload
python -m app.collectors.ais_collector --mmsi 636019825   # coletor AIS (processo separado)
pytest -q
```

## Antes da produção

- Validar a primeira chamada real de cada fonte (nomes de campo do PortWatch, spec DCSA de cada armador, cabeçalhos dos arquivos ANTAQ).
- Trocar os geofences circulares por polígonos oficiais de porto e fundeadouro.
- Migrar o SQLite para PostgreSQL/PostGIS; agendar coletas com retry e observabilidade.
- Calibrar o modelo com o histórico de transbordos da empresa.

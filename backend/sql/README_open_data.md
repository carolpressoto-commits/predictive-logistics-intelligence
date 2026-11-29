# Dados abertos: trânsito real por rota

Tabelas e visões no schema `dli` do Supabase (projeto Supabase de desenvolvimento):

| Objeto | O que é | Fonte |
|---|---|---|
| `ais_positions` | 1 amostra por navio de carga (tipo AIS 70 a 79, ≥150 m) por hora, nos 13 portos das rotas | AISStream (coleta de 10 min por hora) |
| `vessel_ids` | identidade dos navios (IMO, nome, tipo, comprimento) | AISStream |
| `port_visits` | visitas derivadas: primeira e última vez em que o navio foi visto na área do porto | derivado do AIS, resolução ~1 h |
| `lane_transits` | trânsito porto a porto de cada navio: saída aproximada → chegada aproximada | derivado do AIS |
| `lane_stats` | por rota: n, mediana, p80, mínimo, máximo | derivado do AIS |
| `port_activity` | escalas diárias (total e contêiner) por porto | IMF PortWatch, defasagem de alguns dias |

Limites declarados:
- Áreas de porto são círculos aproximados, não polígonos oficiais.
- Amostragem de 10 min por hora: datas de chegada e saída com erro de cerca de 1 h.
- Tipo AIS 70 a 79 inclui graneleiros; o filtro de 150 m reduz, mas não elimina.
- Um trânsito só aparece depois que o mesmo navio é visto nos dois portos: as primeiras rotas
  surgem em dias (Valência → Santos ~2,5 semanas; Ásia → Santos ~5 semanas).
- Termos de uso: PortWatch exige confirmação com o IMF antes de uso comercial com clientes.

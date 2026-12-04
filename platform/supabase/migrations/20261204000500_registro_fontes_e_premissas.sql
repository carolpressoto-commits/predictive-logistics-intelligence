-- Etapa 1, migração 5: registro de fontes (estado em 03/12/2026) e premissas do motor de rotas v1.
-- Nenhuma fonte entra como "confirmado". Mudar o status exige documento (constraint confirmado_exige_documento).

insert into ref.sources (id, name, owner, url, terms_url, license, modules, commercial_status, notes) values
 ('open_meteo','Open-Meteo','Open-Meteo','https://open-meteo.com','https://open-meteo.com/en/terms','CC BY 4.0 (plano gratuito)','{1,3}','pago_necessario','Plano gratuito só para uso não comercial; uso comercial exige assinatura. Retirar da demonstração.'),
 ('ptax','PTAX (Banco Central do Brasil)','BCB','https://dadosabertos.bcb.gov.br',null,'ODbL (a confirmar)','{2}','nao_confirmado','Parecer sobre atribuição e base derivada pendente.'),
 ('comexstat','Comex Stat','MDIC','https://comexstat.mdic.gov.br',null,'desconhecida','{1,2,3}','nao_confirmado','Termo de reuso não localizado; consulta formal pendente.'),
 ('antaq','Estatístico Aquaviário','ANTAQ','https://web3.antaq.gov.br/ea',null,'desconhecida','{3,4}','nao_confirmado','Verificar licença no portal de dados abertos.'),
 ('inmet','INMET','INMET','https://portal.inmet.gov.br',null,'desconhecida','{1}','nao_confirmado','Candidata a substituir o Open-Meteo; termos a verificar.'),
 ('noaa_awc','NOAA Aviation Weather Center (METAR/TAF)','NOAA','https://aviationweather.gov',null,'desconhecida','{1}','nao_confirmado','Candidata a substituir o Open-Meteo; política de dados a arquivar.'),
 ('gdacs','GDACS','ONU / Comissão Europeia','https://www.gdacs.org',null,'desconhecida','{1}','nao_confirmado','Termos a verificar.'),
 ('gdelt','GDELT','GDELT Project','https://www.gdeltproject.org',null,'desconhecida','{1}','nao_confirmado','Termos e atribuição a verificar.'),
 ('imf_portwatch','IMF PortWatch','FMI / Oxford','https://portwatch.imf.org',null,'desconhecida','{1,3,4}','nao_confirmado','Consulta escrita ao FMI pendente.'),
 ('aisstream','AISStream','AISStream','https://aisstream.io',null,'desconhecida','{1,4}','nao_confirmado','Novos cadastros suspensos em 03/12/2026; termos comerciais a verificar.'),
 ('wikipedia','Wikipedia (rotas aéreas publicadas)','Wikimedia','https://www.wikipedia.org','https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use','CC BY-SA','{3}','nao_confirmado','Publicado, não é schedule. Parecer sobre compartilhamento pendente.'),
 ('wikidata','Wikidata','Wikimedia','https://www.wikidata.org',null,'CC0 (a confirmar)','{3}','nao_confirmado',null),
 ('nominatim','Nominatim (OpenStreetMap)','OSM Foundation','https://nominatim.org','https://operations.osmfoundation.org/policies/nominatim/','ODbL (dados OSM)','{3}','nao_confirmado','Política restringe uso intensivo do servidor público.'),
 ('openfreemap','OpenFreeMap','OpenFreeMap','https://openfreemap.org',null,'desconhecida','{1,2,3,4,5}','nao_confirmado','Sem SLA.'),
 ('portal_unico_tec','Tratamento tributário / TEC','Portal Único Siscomex','https://portalunico.siscomex.gov.br',null,'desconhecida','{2}','nao_confirmado','Acesso programático e reuso a confirmar.'),
 ('curadoria','Curadoria própria (alertas e serviços)','Brazil Trade Intelligence',null,null,'própria','{1,3}','nao_confirmado','Cada item curado cita sua fonte original, que tem status próprio.');

-- Premissas do motor de rotas v1 (as mesmas do protótipo). Classe "premissa" em toda saída que as usar.
insert into ref.assumptions (key, version, value, unit, valid_from, rationale) values
 ('sea_speed',        1, 16,   'nós',        '2026-12-03','Velocidade comercial média adotada para porta-contêiner; não calibrada.'),
 ('port_call',        1, 1,    'dias',       '2026-12-03','Tempo adotado por escala intermediária.'),
 ('sea_transshipment',1, 3,    'dias',       '2026-12-03','Tempo adotado por transbordo marítimo.'),
 ('air_speed',        1, 800,  'km/h',       '2026-12-03','Velocidade de bloco adotada.'),
 ('air_handling',     1, 1,    'dias',       '2026-12-03','Manuseio adotado em origem e destino.'),
 ('air_connection',   1, 1,    'dias',       '2026-12-03','Tempo adotado por conexão aérea.'),
 ('road_factor',      1, 1.3,  'fator',      '2026-12-03','Distância rodoviária = linha reta x fator.'),
 ('road_daily',       1, 500,  'km/dia',     '2026-12-03','Produção rodoviária diária adotada.'),
 ('rail_factor',      1, 1.25, 'fator',      '2026-12-03','Distância ferroviária = linha reta x fator.'),
 ('rail_daily',       1, 700,  'km/dia',     '2026-12-03','Produção ferroviária diária adotada.'),
 ('rail_terminal',    1, 1.5,  'dias',       '2026-12-03','Tempo de terminal ferroviário adotado.');

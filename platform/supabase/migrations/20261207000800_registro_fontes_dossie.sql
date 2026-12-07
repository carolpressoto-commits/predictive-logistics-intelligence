-- Atualização SÓ DE DADOS do registro de fontes, conforme o dossiê "Fontes de dados: análise estratégica e
-- arquitetura multi-fonte" (verificação de 04 e 07/12/2026). Nenhuma alteração de estrutura.
-- Mapeamento da classificação do dossiê para o campo commercial_status:
--   Liberada / Liberada com restrições -> 'confirmado' (com data e documento; restrições nas notas)
--   Pendente de confirmação           -> 'nao_confirmado'
--   Não autorizada (exige plano pago) -> 'pago_necessario'
--   Não autorizada (vedada)           -> 'proibido'
-- A classificação exata fica no início das notas ("Classificação: ...").

-- Fontes já registradas ----------------------------------------------------------------------
update ref.sources set commercial_status = 'confirmado', confirmed_at = '2026-12-04',
  confirmation_doc = 'https://dadosabertos.bcb.gov.br/dataset/taxas-de-cambio-todos-os-boletins-diarios (licença ODbL exibida no conjunto; verificado em 2026-12-07)',
  license = 'ODbL (Open Data Commons)',
  notes = 'Classificação: Liberada com restrições. Uso comercial permitido; atribuição ao BCB; base derivada publicada deve manter ODbL (indicadores e gráficos são livres). Consultas JSON/CSV exigem filtros desde 26/03/2025.',
  updated_at = now() where id = 'ptax';

update ref.sources set commercial_status = 'confirmado', confirmed_at = '2026-12-07',
  confirmation_doc = 'https://gdeltproject.org/about (Terms of Use; verificado em 2026-12-07)',
  license = 'Uso irrestrito com citação e link',
  notes = 'Classificação: Liberada com restrições. Uso acadêmico, comercial e governamental sem taxa; redistribuição permitida; toda exibição cita GDELT Project com link. Notícia é sinal, não prova de impacto.',
  updated_at = now() where id = 'gdelt';

update ref.sources set commercial_status = 'confirmado', confirmed_at = '2026-12-04',
  confirmation_doc = 'https://www.weather.gov/disclaimer (aviso legal do NWS; verificado em 2026-12-04)',
  name = 'NOAA Aviation Weather Center: METAR e TAF de aeroportos dos EUA',
  license = 'Domínio público (dado gerado pelo NWS)',
  notes = 'Classificação: Liberada com restrições, SOMENTE para METAR/TAF gerados pelo NWS (aeroportos dos EUA). Sem endosso; marca NWS protegida; não apresentar derivado como oficial; indicar material NWS incorporado. Limite 100 req/min; API guarda 30 dias. METAR de outros países: ver noaa_awc_intl.',
  updated_at = now() where id = 'noaa_awc';

update ref.sources set
  notes = 'Classificação: Não autorizada sem plano pago. Gratuito só para uso não comercial (<10 mil chamadas/dia). Removido da demonstração em 07/12/2026.',
  updated_at = now() where id = 'open_meteo';

update ref.sources set
  notes = 'Classificação: Pendente de confirmação. Termos de dados do FMI permitem derivados, mas reuso comercial exige pedido de autorização; o FMI descreve o PortWatch como experimental. NÃO usar em funcionalidade comercial até autorização escrita (decisão 07/12/2026). Pedido ao FMI em preparação.',
  terms_url = 'https://www.imf.org/en/About/copyright-and-terms', updated_at = now() where id = 'imf_portwatch';

update ref.sources set
  notes = 'Classificação: Pendente de confirmação. Comex Stat gratuito e sem cadastro; dados abertos; licença de reuso não localizada. Consulta formal ao MDIC em preparação. Sem substituto equivalente para o Brasil.',
  url = 'https://comexstat.mdic.gov.br', updated_at = now() where id = 'comexstat';

update ref.sources set
  notes = 'Classificação: Pendente de confirmação. Estatístico Aquaviário mensal desde 2010, aberto no Plano de Dados Abertos; licença não localizada. Consulta formal à ANTAQ em preparação.',
  url = 'https://www.gov.br/antaq/pt-br/acesso-a-informacao/dados-abertos', updated_at = now() where id = 'antaq';

update ref.sources set
  notes = 'Classificação: Pendente de confirmação. Dados declarados públicos e gratuitos; sem licença nem termo de reuso comercial. Não usar até resposta escrita (decisão 07/12/2026). Consulta via Fala.BR redigida, não enviada.',
  updated_at = now() where id = 'inmet';

update ref.sources set
  notes = 'Classificação: Pendente de confirmação (indício favorável). Política de reuso da Comissão Europeia autoriza reuso com citação; termos específicos do GDACS (mar/2025) ainda não lidos por inteiro.',
  terms_url = 'https://www.gdacs.org/documents/2025/GDACS_Terms_of_use_Mar_25.pdf', updated_at = now() where id = 'gdacs';

update ref.sources set
  notes = 'Classificação: Pendente de confirmação. Novos cadastros suspensos em 03/12/2026; termos comerciais não verificados; cobertura terrestre voluntária.',
  updated_at = now() where id = 'aisstream';

-- Novas fontes ---------------------------------------------------------------------------------
insert into ref.sources (id, name, owner, url, terms_url, license, modules, commercial_status, confirmed_at, confirmation_doc, notes) values
 ('ecmwf_open_data', 'ECMWF IFS/AIFS Open Data (previsão em tempo real)', 'ECMWF',
  'https://www.ecmwf.int/en/forecasts/datasets/open-data', 'https://apps.ecmwf.int/datasets/licences/general',
  'CC BY 4.0 + ECMWF Terms of Use', '{1,3,5}', 'confirmado', '2026-12-07',
  'https://www.ecmwf.int/en/forecasts/datasets/open-data e https://www.ecmwf.int/node/29497 (CC BY 4.0, reuso comercial e redistribuição; verificado em 2026-12-07)',
  'Classificação: Liberada com restrições. Atribuição CC BY obrigatória, indicar modificação; Termos de Uso do ECMWF; entrega de volume muito alto pode ter taxa de serviço. Previsão de modelo, nunca observação.'),
 ('era5_cds', 'ERA5 (reanálise) via Copernicus Climate Data Store', 'Copernicus C3S / ECMWF',
  'https://cds.climate.copernicus.eu', 'https://ewds.climate.copernicus.eu/licences/cc-by',
  'CC BY 4.0 (desde 02/07/2025)', '{1,3}', 'confirmado', '2026-12-07',
  'https://ewds.climate.copernicus.eu/licences/cc-by e aviso ECMWF de 02/07/2025 (verificado em 2026-12-07)',
  'Classificação: Liberada com restrições. Citar produto e DOI e informar modificação. Exige conta gratuita no CDS (pendente de criação pela titular). Reanálise, não observação.'),
 ('nasa_power', 'NASA POWER (meteorologia e climatologia)', 'NASA LaRC',
  'https://power.larc.nasa.gov', 'https://www.earthdata.nasa.gov/learn/use-data/data-use-policy',
  'Sem restrições (política NASA Earth Science); CC BY 4.0 no registro AWS', '{1,3}', 'confirmado', '2026-12-07',
  'https://registry.opendata.aws/nasa-power/ e https://www.earthdata.nasa.gov/learn/use-data/data-use-policy (verificado em 2026-12-07)',
  'Classificação: Liberada. Citação solicitada; não sugerir endosso da NASA. Climatologia derivada de reanálise e satélite, não observação.'),
 ('noaa_gfs', 'NOAA/NCEP GFS (previsão global)', 'NOAA/NWS',
  'https://www.nco.ncep.noaa.gov/pmb/products/gfs/', 'https://www.weather.gov/disclaimer',
  'Domínio público (dado gerado pelo NWS)', '{1,3,5}', 'confirmado', '2026-12-04',
  'https://www.weather.gov/disclaimer (aviso legal do NWS; verificado em 2026-12-04)',
  'Classificação: Liberada com restrições. Sem endosso, marca NWS protegida, não apresentar derivado como oficial. NOMADS tem limite de requisições. Previsão de modelo, nunca observação.'),
 ('noaa_awc_intl', 'METAR/TAF de aeroportos fora dos EUA (via NOAA AWC)', 'Serviço meteorológico de cada país (no Brasil, DECEA)',
  'https://aviationweather.gov/data/api/', 'https://www.weather.gov/disclaimer', 'Licença do provedor original', '{1}',
  'nao_confirmado', null, null,
  'Classificação: Pendente de confirmação. O NWS só redistribui; conteúdo de terceiros fica sob licença do provedor original. Não coletado desde 07/12/2026.'),
 ('decea_redemet', 'REDEMET (METAR, SPECI, TAF de aeródromos brasileiros)', 'DECEA / COMAER',
  'https://www.redemet.aer.mil.br', null, 'Não localizada', '{1}', 'nao_confirmado', null, null,
  'Classificação: Pendente de confirmação. Não usar até resposta escrita (decisão 07/12/2026). Consulta via Fala.BR (COMAER) redigida, não enviada.'),
 ('meteostat', 'Meteostat', 'Meteostat', 'https://meteostat.net', 'https://meteostat.net/en/legal',
  'Contraditória: CC BY 4.0 (documentação) x CC BY-NC 4.0 (páginas legais)', '{1}', 'nao_confirmado', null, null,
  'Classificação: Pendente de confirmação. RETIRADO DO PLANEJAMENTO DE PRODUÇÃO (decisão 07/12/2026) enquanto houver divergência entre CC BY 4.0 e CC BY-NC 4.0.'),
 ('e_obs', 'E-OBS (grade de observações, Europa)', 'Copernicus / ECA&D',
  'https://cds.climate.copernicus.eu', 'https://ewds.climate.copernicus.eu/licences/licence-to-use-E-OBS-products',
  'Somente pesquisa e educação não comerciais', '{1}', 'proibido', null, null,
  'Classificação: Não autorizada. Licença restringe a projetos não comerciais.'),
 ('un_comtrade', 'UN Comtrade', 'Nações Unidas (UNSD)', 'https://comtradeplus.un.org', 'https://comtrade.un.org/licenseagreement.html',
  'Licença ONU; premium para empresa US$ 12.000/ano, uso interno', '{1,2,3}', 'pago_necessario', null, null,
  'Classificação: Não autorizada sem assinatura. Redistribuir dado transformado exige assinatura premium ativa; dado bruto exige taxa adicional. Só na fase de escala (regra de fontes pagas, 07/12/2026).'),
 ('wits_trains', 'WITS / UNCTAD TRAINS (tarifas)', 'Banco Mundial / UNCTAD', 'https://wits.worldbank.org',
  'https://wits.worldbank.org/WITS/wits/registration/TermsAndCondtions.aspx', 'Proibida distribuição com fim lucrativo', '{2}',
  'proibido', null, null, 'Classificação: Não autorizada para SaaS comercial.'),
 ('kpler_marinetraffic', 'Kpler / MarineTraffic (AIS e eventos)', 'Kpler', 'https://www.marinetraffic.com',
  'https://www.kpler.com/company/terms-of-use', 'Contrato comercial', '{1,4}', 'pago_necessario', null, null,
  'Classificação: Não autorizada sem contrato. Sem preço público para dados; contrato negociado. Só com piloto que justifique (regra 07/12/2026).'),
 ('vesselfinder', 'VesselFinder API (AIS por créditos)', 'VesselFinder', 'https://api.vesselfinder.com', null,
  'Contrato por créditos; termos de redistribuição não verificados', '{4}', 'pago_necessario', null, null,
  'Classificação: Pendente de confirmação (pago). 10 mil créditos por EUR 330, 50 mil por EUR 1.470 (preço publicado). Só com piloto.'),
 ('tracking_providers', 'Provedores de rastreamento de contêiner (Terminal49, Vizion, ShipsGo, project44, FourKites)', 'Vários',
  null, null, 'Contrato', '{4}', 'pago_necessario', null, null,
  'Classificação: Pendente de confirmação (pago). Terminal49 Starter US$ 50/mês publicado; demais sob consulta. Só com piloto (regra 07/12/2026).'),
 ('carrier_apis', 'APIs de armadores (Maersk, MSC e outros, padrão DCSA)', 'Armadores', 'https://developer.maersk.com',
  'https://terms.maersk.com/node/266', 'Termos de API de cada armador', '{4}', 'nao_confirmado', null, null,
  'Classificação: Pendente de confirmação. Maersk gratuita hoje com direito de cobrar no futuro; dados só de embarques do usuário ou autorizados. O padrão DCSA é estrutura de interoperabilidade, não fonte de dados nem autorização de acesso.'),
 ('ibge', 'IBGE (estatísticas e geografia)', 'IBGE', 'https://www.ibge.gov.br', 'https://biblioteca.ibge.gov.br/biblioteca-servicos.html',
  'Uso com citação em publicações; licença formal para SaaS não localizada', '{2,3}', 'nao_confirmado', null, null,
  'Classificação: Pendente de confirmação (indício favorável).')
on conflict (id) do nothing;

update ref.sources set notes = 'Classificação: Pendente de confirmação. Acesso programático e reuso não verificados.', updated_at = now()
 where id = 'portal_unico_tec';

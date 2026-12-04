-- Resultado da verificação de termos de 04/12/2026 (doc "Termos de uso: NOAA e INMET").
-- Nenhuma das duas vira "confirmado": NOAA só cobre dado gerado pelo NWS; INMET não publica licença.
update ref.sources set
  terms_url = 'https://www.weather.gov/disclaimer',
  license   = 'Domínio público (dado gerado pelo NWS); terceiros sob licença do provedor original',
  notes     = 'Verificado em 2026-12-04. Liberada com restrições para dado gerado pelo NWS (sem endosso, sem marca, '
              'não apresentar derivado como oficial, indicar material NWS incorporado). Pendente para METAR/TAF de '
              'aeroportos fora dos EUA (origem: serviço meteorológico de cada país; no Brasil, DECEA). '
              'Limite 100 req/min, 30 dias na API, sem CORS. Fonte: https://aviationweather.gov/data/api/',
  updated_at = now()
where id = 'noaa_awc';

update ref.sources set
  terms_url = 'https://portal.inmet.gov.br/sobre',
  license   = 'Não publicada',
  notes     = 'Verificado em 2026-12-04. Pendente de confirmação: INMET declara dados públicos e gratuitos, '
              'sem licença nem termo de reuso comercial. Ação: consulta escrita via Fala.BR. '
              'Tabela de Dados guarda 90 dias; séries anuais desde 2000.',
  updated_at = now()
where id = 'inmet';

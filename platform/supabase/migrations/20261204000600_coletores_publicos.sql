-- Etapa 1, migração 6: dados públicos coletados (AIS e IMF PortWatch) e papel de ingestão com privilégio mínimo.
-- Toda linha aponta para a execução de coleta (raw.ingestions) que a gravou: fonte e data de coleta rastreáveis.

create table core.vessel_ids (
  mmsi       text primary key,
  imo        text,
  name       text,
  ship_type  int,
  length_m   real,
  source_id  text not null default 'aisstream' references ref.sources,
  updated_at timestamptz not null default now()
);

create table core.ais_positions (
  mmsi         text not null,
  observed_at  timestamptz not null,
  lat          double precision not null,
  lon          double precision not null,
  sog_kn       real,
  cog_deg      real,
  nav_status   text,
  area         text,
  source_id    text not null default 'aisstream' references ref.sources,
  ingestion_id bigint not null references raw.ingestions,
  collected_at timestamptz not null default now(),
  primary key (mmsi, observed_at)
);
create index on core.ais_positions (area, observed_at);

create table core.port_activity (
  date                date not null,
  portid              text not null,
  portname            text,
  unlocode            text,
  portcalls           int,
  portcalls_container int,
  source_id           text not null default 'imf_portwatch' references ref.sources,
  source_url          text,
  ingestion_id        bigint not null references raw.ingestions,
  collected_at        timestamptz not null default now(),
  primary key (date, portid)
);

alter table core.vessel_ids    enable row level security;
alter table core.ais_positions enable row level security;
alter table core.port_activity enable row level security;

-- Leitura para usuários autenticados (dado público; uso comercial depende do registro de fontes).
grant select on core.vessel_ids, core.ais_positions, core.port_activity to authenticated;
create policy ler on core.vessel_ids    for select to authenticated using (true);
create policy ler on core.ais_positions for select to authenticated using (true);
create policy ler on core.port_activity for select to authenticated using (true);
grant all on core.vessel_ids, core.ais_positions, core.port_activity to service_role;

-- Papel de ingestão: só grava dado público e registra a própria execução. Sem acesso a dado de cliente.
-- A senha não fica em lugar nenhum: a automação gera uma nova a cada execução.
do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'bti_ingest') then
    create role bti_ingest login noinherit;
  end if;
end $$;

grant usage on schema raw, core, ref to bti_ingest;
grant select on ref.sources to bti_ingest;
grant select, insert, update on raw.ingestions to bti_ingest;
grant usage on sequence raw.ingestions_id_seq to bti_ingest;
grant select, insert, update on core.vessel_ids, core.ais_positions, core.port_activity to bti_ingest;

create policy ingest on ref.sources        for select to bti_ingest using (true);
create policy ingest on raw.ingestions     for all    to bti_ingest
  using (source_id in ('aisstream','imf_portwatch')) with check (source_id in ('aisstream','imf_portwatch'));
create policy ingest on core.vessel_ids    for all    to bti_ingest using (true) with check (true);
create policy ingest on core.ais_positions for all    to bti_ingest using (true) with check (true);
create policy ingest on core.port_activity for all    to bti_ingest using (true) with check (true);

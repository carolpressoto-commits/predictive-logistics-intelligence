-- Etapa 1, migração 3: coleta bruta, evidências, dados de cliente, estimativas, sinais e auditoria.

-- ---------------------------------------------------------------- raw (só coletores)
create table raw.ingestions (
  id          bigserial primary key,
  source_id   text not null references ref.sources,
  started_at  timestamptz not null default now(),
  finished_at timestamptz,
  status      text not null default 'running' check (status in ('running','ok','partial','failed')),
  rows        int,
  error       text,
  params      jsonb not null default '{}'
);

create table raw.payloads (
  id           bigserial primary key,
  ingestion_id bigint not null references raw.ingestions on delete cascade,
  url          text,
  fetched_at   timestamptz not null default now(),
  sha256       text not null,
  body         jsonb
);

-- ---------------------------------------------------------------- evidências
create table core.evidence (
  id            uuid primary key default gen_random_uuid(),
  org_id        uuid references app.organizations on delete cascade,  -- null = dado público
  class         ref.evidence_class not null,
  source_id     text references ref.sources,
  ingestion_id  bigint references raw.ingestions,
  source_url    text,
  published_at  timestamptz,
  observed_at   timestamptz,
  collected_at  timestamptz not null default now(),
  verified_at   timestamptz,
  method        text,
  limitations   text,
  created_by    uuid default auth.uid(),
  -- Dado oficial ou confirmado sempre diz de onde veio.
  constraint oficial_exige_fonte check (class not in ('oficial','confirmado') or source_id is not null),
  -- Dado público não pode ser de classe "cliente".
  constraint cliente_exige_org check (class <> 'cliente' or org_id is not null)
);
create index on core.evidence (org_id);

-- Garante que uma linha de cliente só aponte para evidência pública ou da mesma organização.
create function core.check_evidence_org() returns trigger
language plpgsql security definer set search_path = '' as $$
declare v_ev_org uuid; v_found boolean;
begin
  if new.evidence_id is null then return new; end if;
  select e.org_id, true into v_ev_org, v_found from core.evidence e where e.id = new.evidence_id;
  if not coalesce(v_found, false) then raise exception 'evidência inexistente'; end if;
  if v_ev_org is not null and v_ev_org <> new.org_id then
    raise exception 'evidência de outra organização';
  end if;
  return new;
end $$;

-- ---------------------------------------------------------------- dados do cliente
create table core.shipments (
  id          uuid primary key default gen_random_uuid(),
  org_id      uuid not null references app.organizations on delete cascade,
  reference   text not null,
  mode        text check (mode in ('aereo','maritimo','rodoviario','multimodal')),
  origin      text,
  destination text,
  departed_at timestamptz,
  arrived_at  timestamptz,
  evidence_id uuid references core.evidence deferrable initially deferred,
  created_by  uuid default auth.uid(),
  created_at  timestamptz not null default now(),
  unique (id, org_id)
);
create index on core.shipments (org_id);

create table core.shipment_events (
  id          uuid primary key default gen_random_uuid(),
  org_id      uuid not null,
  shipment_id uuid not null,
  code        text not null,
  occurred_at timestamptz,
  location    text,
  evidence_id uuid not null references core.evidence deferrable initially deferred,
  created_at  timestamptz not null default now(),
  foreign key (shipment_id, org_id) references core.shipments (id, org_id) on delete cascade
);
create index on core.shipment_events (org_id);

create trigger shipments_evidence_org before insert or update on core.shipments
  for each row execute function core.check_evidence_org();
create trigger events_evidence_org before insert or update on core.shipment_events
  for each row execute function core.check_evidence_org();

-- ---------------------------------------------------------------- estimativas de custo
create table pred.cost_estimates (
  id                  uuid primary key default gen_random_uuid(),
  org_id              uuid not null references app.organizations on delete cascade,
  created_by          uuid default auth.uid(),
  created_at          timestamptz not null default now(),
  engine_version      text not null,
  assumptions_version text not null,
  inputs              jsonb not null default '{}',
  currency            char(3) not null,
  -- Calculados pelo gatilho a partir dos componentes; nunca digitados.
  total               numeric,
  total_class         ref.evidence_class,
  completeness        text check (completeness in ('completo','incompleto')),
  missing             text[] not null default '{}',
  unique (id, org_id)
);
create index on pred.cost_estimates (org_id);

create table pred.cost_components (
  id          uuid primary key default gen_random_uuid(),
  estimate_id uuid not null,
  org_id      uuid not null,
  name        text not null,
  amount      numeric,
  currency    char(3) not null,
  basis       text not null,          -- fórmula ou regra aplicada
  class       ref.evidence_class not null,
  evidence_id uuid references core.evidence deferrable initially deferred,
  foreign key (estimate_id, org_id) references pred.cost_estimates (id, org_id) on delete cascade,
  -- Indisponível não tem valor; qualquer outra classe tem.
  constraint valor_coerente_com_classe check ((class = 'indisponivel') = (amount is null)),
  -- Oficial e confirmado precisam apontar para a evidência.
  constraint oficial_exige_evidencia check (class not in ('oficial','confirmado') or evidence_id is not null)
);
create index on pred.cost_components (org_id);

create trigger components_evidence_org before insert or update on pred.cost_components
  for each row execute function core.check_evidence_org();

-- Total herda a classe mais fraca e vira "incompleto" se faltar componente.
create function pred.refresh_estimate(p_estimate uuid) returns void
language plpgsql security definer set search_path = '' as $$
begin
  update pred.cost_estimates e set
    total        = s.total,
    total_class  = s.weakest,
    completeness = case when s.n_missing > 0 then 'incompleto' else 'completo' end,
    missing      = s.missing
  from (
    select
      sum(c.amount) filter (where c.class <> 'indisponivel')                         as total,
      (array_agg(c.class order by ref.evidence_rank(c.class) desc))[1]               as weakest,
      count(*) filter (where c.class = 'indisponivel')                               as n_missing,
      coalesce(array_agg(c.name order by c.name) filter (where c.class = 'indisponivel'), '{}') as missing
    from pred.cost_components c where c.estimate_id = p_estimate
  ) s
  where e.id = p_estimate;
end $$;

create function pred.components_changed() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if tg_op in ('UPDATE','DELETE') then perform pred.refresh_estimate(old.estimate_id); end if;
  if tg_op in ('INSERT','UPDATE') then perform pred.refresh_estimate(new.estimate_id); end if;
  return null;
end $$;

create trigger components_refresh after insert or update or delete on pred.cost_components
  for each row execute function pred.components_changed();

-- ---------------------------------------------------------------- sinais públicos de risco
create table intel.risk_signals (
  id           uuid primary key default gen_random_uuid(),
  gateway      text not null,
  kind         text not null,
  severity     smallint not null check (severity between 1 and 3),
  confidence   numeric not null check (confidence between 0 and 1),
  window_start timestamptz,
  window_end   timestamptz,
  summary      text not null,
  evidence_id  uuid not null references core.evidence deferrable initially deferred,
  created_at   timestamptz not null default now()
);

-- ---------------------------------------------------------------- pesquisas salvas
create table app.saved_searches (
  id           uuid primary key default gen_random_uuid(),
  org_id       uuid not null references app.organizations on delete cascade,
  user_id      uuid not null default auth.uid() references auth.users on delete cascade,
  client_label text,
  params       jsonb not null,
  created_at   timestamptz not null default now()
);
create index on app.saved_searches (org_id);

-- ---------------------------------------------------------------- auditoria (só inclusão)
create table audit.events (
  id         bigserial primary key,
  at         timestamptz not null default now(),
  org_id     uuid,
  actor      uuid,
  action     text not null,
  table_name text not null,
  row_id     text
);
create index on audit.events (org_id, at);

-- Registra quem fez o quê; não copia o conteúdo do dado do cliente.
create function audit.log_change() returns trigger
language plpgsql security definer set search_path = '' as $$
declare v_row jsonb := to_jsonb(coalesce(new, old));
begin
  insert into audit.events (org_id, actor, action, table_name, row_id)
  values (
    (v_row->>'org_id')::uuid,
    auth.uid(),
    lower(tg_op),
    tg_table_schema || '.' || tg_table_name,
    coalesce(v_row->>'id', v_row->>'user_id')
  );
  return null;
end $$;

create trigger audit_memberships     after insert or update or delete on app.memberships     for each row execute function audit.log_change();
create trigger audit_shipments       after insert or update or delete on core.shipments       for each row execute function audit.log_change();
create trigger audit_shipment_events after insert or update or delete on core.shipment_events for each row execute function audit.log_change();
create trigger audit_cost_estimates  after insert or update or delete on pred.cost_estimates  for each row execute function audit.log_change();
create trigger audit_saved_searches  after insert or update or delete on app.saved_searches   for each row execute function audit.log_change();

-- ---------------------------------------------------------------- agregados entre clientes
-- Só organizações com consentimento registrado, e só quando houver ao menos 5 delas.
create function intel.lane_benchmarks()
returns table (origin text, destination text, mode text, n_orgs bigint, n_shipments bigint, median_transit_days numeric)
language sql stable security definer set search_path = '' as $$
  select s.origin, s.destination, s.mode,
         count(distinct s.org_id), count(*),
         round((percentile_cont(0.5) within group (
           order by extract(epoch from (s.arrived_at - s.departed_at)) / 86400))::numeric, 1)
  from core.shipments s
  join app.organizations o on o.id = s.org_id and o.data_sharing_consent_at is not null
  where s.departed_at is not null and s.arrived_at is not null and auth.uid() is not null
  group by s.origin, s.destination, s.mode
  having count(distinct s.org_id) >= 5
$$;

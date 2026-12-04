-- Etapa 1, migração 1: esquemas, tipos, registro de fontes e premissas.
-- Ambiente: DEV. Nenhum dado de cliente real.

create schema if not exists ref;
create schema if not exists raw;
create schema if not exists core;
create schema if not exists intel;
create schema if not exists pred;
create schema if not exists app;
create schema if not exists audit;

-- Classes de evidência (especificação Etapa 0, seção "Classes de evidência no dado").
-- Ordem = da mais forte para a mais fraca; usada para herdar a classe de um total.
create type ref.evidence_class as enum (
  'confirmado','oficial','cliente','inferido','estimado','premissa','hipotetico','indisponivel'
);
create type ref.license_status as enum ('nao_confirmado','confirmado','pago_necessario','proibido');
create type ref.member_role as enum ('dono','admin','analista','leitor');

create function ref.evidence_rank(c ref.evidence_class) returns int
language sql immutable set search_path = '' as
$$ select array_position(enum_range(null::ref.evidence_class), c) $$;

-- Registro de fontes e licenças. Nenhuma fonte nasce liberada.
create table ref.sources (
  id                text primary key,
  name              text not null,
  owner             text,
  url               text,
  terms_url         text,
  license           text,
  modules           int[] not null default '{}',
  commercial_status ref.license_status not null default 'nao_confirmado',
  confirmed_at      date,
  confirmation_doc  text,
  notes             text,
  updated_at        timestamptz not null default now(),
  constraint confirmado_exige_documento check (
    commercial_status <> 'confirmado' or (confirmed_at is not null and confirmation_doc is not null)
  )
);

-- Premissas versionadas (16 nós, 1 dia por porto...). Nunca editadas: nova versão.
create table ref.assumptions (
  key        text not null,
  version    int  not null,
  value      numeric not null,
  unit       text not null,
  valid_from date not null,
  valid_to   date,
  rationale  text not null,
  source_id  text references ref.sources,
  primary key (key, version)
);

-- Fontes ainda não liberadas para uso comercial (prioridade 1).
create view ref.v_fontes_bloqueadas with (security_invoker = true) as
select id, name, commercial_status, notes
from ref.sources
where commercial_status <> 'confirmado';

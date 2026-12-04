-- Etapa 1, migração 2: organizações, membros, papéis e funções de acesso usadas pelo RLS.

create table app.organizations (
  id                       uuid primary key default gen_random_uuid(),
  name                     text not null,
  created_at               timestamptz not null default now(),
  -- Consentimento contratual para entrar em agregados entre clientes (camada proprietária).
  data_sharing_consent_at  timestamptz,
  data_sharing_consent_doc text,
  constraint consentimento_exige_documento check (
    data_sharing_consent_at is null or data_sharing_consent_doc is not null
  )
);

create table app.memberships (
  org_id     uuid not null references app.organizations on delete cascade,
  user_id    uuid not null references auth.users on delete cascade,
  role       ref.member_role not null,
  created_at timestamptz not null default now(),
  primary key (org_id, user_id)
);
create index on app.memberships (user_id);

-- Organização ativa escolhida pelo usuário; o hook de token copia para o claim org_id.
create table app.user_settings (
  user_id    uuid primary key references auth.users on delete cascade,
  active_org uuid references app.organizations on delete set null
);

-- ---------------------------------------------------------------------------
-- Funções de acesso. SECURITY DEFINER para ler memberships sem recursão de RLS.
-- O claim org_id sozinho nunca basta: o vínculo em app.memberships é sempre exigido.
-- ---------------------------------------------------------------------------
create function app.active_org() returns uuid
language sql stable set search_path = '' as
$$ select nullif(auth.jwt()->>'org_id', '')::uuid $$;

create function app.member_role(p_org uuid) returns ref.member_role
language sql stable security definer set search_path = '' as
$$ select m.role from app.memberships m where m.org_id = p_org and m.user_id = auth.uid() $$;

create function app.can_read(p_org uuid) returns boolean
language sql stable set search_path = '' as
$$ select p_org is not null and p_org = app.active_org() and app.member_role(p_org) is not null $$;

create function app.can_write(p_org uuid) returns boolean
language sql stable set search_path = '' as
$$ select app.can_read(p_org) and app.member_role(p_org) in ('dono','admin','analista') $$;

create function app.can_admin(p_org uuid) returns boolean
language sql stable set search_path = '' as
$$ select app.can_read(p_org) and app.member_role(p_org) in ('dono','admin') $$;

create function app.is_owner(p_org uuid) returns boolean
language sql stable set search_path = '' as
$$ select app.can_read(p_org) and app.member_role(p_org) = 'dono' $$;

-- Criação de organização: quem cria vira dono.
create function app.create_organization(p_name text) returns uuid
language plpgsql security definer set search_path = '' as $$
declare v_org uuid;
begin
  if auth.uid() is null then raise exception 'não autenticado'; end if;
  insert into app.organizations (name) values (p_name) returning id into v_org;
  insert into app.memberships (org_id, user_id, role) values (v_org, auth.uid(), 'dono');
  insert into app.user_settings (user_id, active_org) values (auth.uid(), v_org)
    on conflict (user_id) do update set active_org = excluded.active_org;
  return v_org;
end $$;

-- Hook "Custom Access Token" do Supabase Auth: põe a organização ativa no token.
-- Precisa ser ligado no painel (Authentication > Hooks). Só o supabase_auth_admin executa.
create function app.custom_access_token_hook(event jsonb) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare
  v_uid    uuid  := (event->>'user_id')::uuid;
  v_claims jsonb := coalesce(event->'claims', '{}'::jsonb);
  v_org    uuid;
begin
  select s.active_org into v_org
  from app.user_settings s
  join app.memberships m on m.org_id = s.active_org and m.user_id = s.user_id
  where s.user_id = v_uid;

  if v_org is null then
    select m.org_id into v_org from app.memberships m
    where m.user_id = v_uid order by m.created_at limit 1;
  end if;

  if v_org is null then
    v_claims := v_claims - 'org_id';
  else
    v_claims := jsonb_set(v_claims, '{org_id}', to_jsonb(v_org::text));
  end if;
  return jsonb_set(event, '{claims}', v_claims);
end $$;

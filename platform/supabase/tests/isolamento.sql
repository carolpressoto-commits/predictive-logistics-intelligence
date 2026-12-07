-- Testes de aceite do isolamento entre clientes e da rastreabilidade (Etapa 1).
-- Roda como postgres; simula cada usuário trocando o papel para "authenticated" e o token (claims).
-- Cria dados de teste com ids fixos e apaga tudo no fim. Resultado: uma linha por verificação.

-- ---------------------------------------------------------------- utilitários (só nesta sessão)
create or replace function pg_temp.as_user(p_uid uuid, p_org uuid) returns void language plpgsql as $$
begin
  perform set_config('request.jwt.claims',
    json_build_object('sub', p_uid, 'org_id', p_org, 'role', 'authenticated')::text, true);
  perform set_config('role', 'authenticated', true);
end $$;

create or replace function pg_temp.as_admin() returns void language plpgsql as $$
begin
  perform set_config('role', 'none', true);
  perform set_config('request.jwt.claims', '', true);
end $$;

-- Quantas linhas o usuário enxerga.
create or replace function pg_temp.n(p_uid uuid, p_org uuid, p_sql text) returns bigint language plpgsql as $$
declare v bigint;
begin
  perform pg_temp.as_user(p_uid, p_org);
  execute p_sql into v;
  perform pg_temp.as_admin();
  return v;
end $$;

-- Quantas linhas um comando afetou (update/delete), sem efeito permanente.
create or replace function pg_temp.affected(p_uid uuid, p_org uuid, p_sql text) returns bigint language plpgsql as $$
declare v bigint;
begin
  begin
    perform pg_temp.as_user(p_uid, p_org);
    execute p_sql;
    get diagnostics v = row_count;
    raise exception 'rollback' using errcode = 'P0001', detail = v::text;
  exception when sqlstate 'P0001' then
    get stacked diagnostics p_sql = pg_exception_detail;
    v := nullif(p_sql, '')::bigint;
  end;
  perform pg_temp.as_admin();
  return coalesce(v, -1);
end $$;

-- O comando é recusado? (true = recusado). Nada fica gravado.
create or replace function pg_temp.refused(p_uid uuid, p_org uuid, p_sql text) returns boolean language plpgsql as $$
begin
  begin
    perform pg_temp.as_user(p_uid, p_org);
    execute p_sql;
    raise exception 'aceito' using errcode = 'P0002';
  exception
    when sqlstate 'P0002' then perform pg_temp.as_admin(); return false;
    when others            then perform pg_temp.as_admin(); return true;
  end;
end $$;

create temp table if not exists _r (n serial, teste text, verificacao text, ok boolean);
truncate _r;

-- ---------------------------------------------------------------- dados de teste
do $$
declare
  oA uuid := 'aaaaaaaa-0000-0000-0000-00000000000a';
  oB uuid := 'aaaaaaaa-0000-0000-0000-00000000000b';
  i int;
begin
  insert into auth.users (id, email) values
    ('bbbbbbbb-0000-0000-0000-0000000000a1','dono.a@teste.example'),
    ('bbbbbbbb-0000-0000-0000-0000000000a2','admin.a@teste.example'),
    ('bbbbbbbb-0000-0000-0000-0000000000a3','analista.a@teste.example'),
    ('bbbbbbbb-0000-0000-0000-0000000000a4','leitor.a@teste.example'),
    ('bbbbbbbb-0000-0000-0000-0000000000b1','dono.b@teste.example'),
    ('bbbbbbbb-0000-0000-0000-000000000000','sem.org@teste.example');
  insert into app.organizations (id, name) values (oA, 'TESTE Org A'), (oB, 'TESTE Org B');
  insert into app.memberships (org_id, user_id, role) values
    (oA,'bbbbbbbb-0000-0000-0000-0000000000a1','dono'),
    (oA,'bbbbbbbb-0000-0000-0000-0000000000a2','admin'),
    (oA,'bbbbbbbb-0000-0000-0000-0000000000a3','analista'),
    (oA,'bbbbbbbb-0000-0000-0000-0000000000a4','leitor'),
    (oB,'bbbbbbbb-0000-0000-0000-0000000000b1','dono');

  insert into core.evidence (id, org_id, class, method) values
    ('cccccccc-0000-0000-0000-00000000000a', oA, 'cliente', 'teste'),
    ('cccccccc-0000-0000-0000-00000000000b', oB, 'cliente', 'teste');
  insert into core.evidence (id, org_id, class, source_id, source_url, method) values
    ('cccccccc-0000-0000-0000-000000000001', null, 'oficial', 'ptax', 'https://dadosabertos.bcb.gov.br', 'teste');

  insert into core.shipments (id, org_id, reference, mode, origin, destination, evidence_id) values
    ('dddddddd-0000-0000-0000-00000000000a', oA, 'TESTE-A-001', 'maritimo', 'DEHAM', 'BRSSZ', 'cccccccc-0000-0000-0000-00000000000a'),
    ('dddddddd-0000-0000-0000-00000000000b', oB, 'TESTE-B-001', 'maritimo', 'DEHAM', 'BRSSZ', 'cccccccc-0000-0000-0000-00000000000b');
  insert into core.shipment_events (org_id, shipment_id, code, evidence_id) values
    (oA, 'dddddddd-0000-0000-0000-00000000000a', 'ATD', 'cccccccc-0000-0000-0000-00000000000a'),
    (oB, 'dddddddd-0000-0000-0000-00000000000b', 'ATD', 'cccccccc-0000-0000-0000-00000000000b');
  insert into pred.cost_estimates (id, org_id, engine_version, assumptions_version, currency) values
    ('eeeeeeee-0000-0000-0000-00000000000b', oB, 'teste', 'v1', 'BRL');
  insert into app.saved_searches (org_id, user_id, params) values
    (oB, 'bbbbbbbb-0000-0000-0000-0000000000b1', '{"teste":true}');

  -- Organizações para o teste de agregados (6 com consentimento, 1 sem).
  for i in 1..7 loop
    insert into app.organizations (id, name, data_sharing_consent_at, data_sharing_consent_doc)
    values (('ffffffff-0000-0000-0000-00000000000' || i)::uuid, 'TESTE Agregado ' || i,
            case when i <= 6 then now() end, case when i <= 6 then 'contrato de teste' end);
  end loop;
end $$;

-- ---------------------------------------------------------------- testes
do $$
declare
  oA uuid := 'aaaaaaaa-0000-0000-0000-00000000000a';
  oB uuid := 'aaaaaaaa-0000-0000-0000-00000000000b';
  dA uuid := 'bbbbbbbb-0000-0000-0000-0000000000a1';
  adA uuid := 'bbbbbbbb-0000-0000-0000-0000000000a2';
  anA uuid := 'bbbbbbbb-0000-0000-0000-0000000000a3';
  lA uuid := 'bbbbbbbb-0000-0000-0000-0000000000a4';
  dB uuid := 'bbbbbbbb-0000-0000-0000-0000000000b1';
  sem uuid := 'bbbbbbbb-0000-0000-0000-000000000000';
  t text;
  v_est uuid;
  r record;
  ok boolean;
begin
  -- 1. Organização A não lê, não altera e não conta linhas da B.
  foreach t in array array['core.shipments','core.shipment_events','pred.cost_estimates',
                           'app.saved_searches','app.memberships','app.organizations']
  loop
    insert into _r (teste, verificacao, ok) values ('1 A não vê B', 'leitura em ' || t,
      pg_temp.n(dA, oA, format('select count(*) from %s where %s = %L', t,
        case when t = 'app.organizations' then 'id' else 'org_id' end, oB)) = 0);
  end loop;
  insert into _r (teste, verificacao, ok) values
    ('1 A não vê B', 'evidência da B', pg_temp.n(dA, oA,
      $q$select count(*) from core.evidence where org_id = 'aaaaaaaa-0000-0000-0000-00000000000b'$q$) = 0),
    ('1 A não vê B', 'auditoria da B', pg_temp.n(dA, oA,
      $q$select count(*) from audit.events where org_id = 'aaaaaaaa-0000-0000-0000-00000000000b'$q$) = 0),
    ('1 A não vê B', 'alterar embarque da B', pg_temp.affected(dA, oA,
      $q$update core.shipments set reference = 'x' where org_id = 'aaaaaaaa-0000-0000-0000-00000000000b'$q$) = 0),
    ('1 A não vê B', 'apagar embarque da B', pg_temp.affected(dA, oA,
      $q$delete from core.shipments where org_id = 'aaaaaaaa-0000-0000-0000-00000000000b'$q$) = 0),
    ('1 A não vê B', 'incluir embarque na B', pg_temp.refused(dA, oA,
      $q$insert into core.shipments (org_id, reference) values ('aaaaaaaa-0000-0000-0000-00000000000b','x')$q$)),
    ('1 A não vê B', 'usar evidência da B em embarque da A', pg_temp.refused(dA, oA,
      $q$insert into core.shipments (org_id, reference, evidence_id) values
        ('aaaaaaaa-0000-0000-0000-00000000000a','x','cccccccc-0000-0000-0000-00000000000b')$q$)),
    ('1 A não vê B', 'controle: A vê o próprio embarque', pg_temp.n(dA, oA,
      'select count(*) from core.shipments') = 1);

  -- 2. Usuário sem organização não lê dado de cliente (mas lê o público).
  foreach t in array array['core.shipments','core.shipment_events','pred.cost_estimates',
                           'app.saved_searches','app.memberships','app.organizations','audit.events']
  loop
    insert into _r (teste, verificacao, ok) values ('2 Sem organização', 'leitura em ' || t,
      pg_temp.n(sem, null, format('select count(*) from %s', t)) = 0);
  end loop;
  insert into _r (teste, verificacao, ok) values
    ('2 Sem organização', 'só evidência pública visível',
      pg_temp.n(sem, null, 'select count(*) from core.evidence where org_id is not null') = 0
      and pg_temp.n(sem, null, 'select count(*) from core.evidence where org_id is null') >= 1),
    ('2 Sem organização', 'lê o registro de fontes', pg_temp.n(sem, null, 'select count(*) from ref.sources') > 0),
    ('2 Sem organização', 'não lê dados brutos', pg_temp.refused(sem, null, 'select count(*) from raw.ingestions'));

  -- 3. Leitor não escreve; analista não gerencia membros; admin não mexe em dono.
  insert into _r (teste, verificacao, ok) values
    ('3 Papéis', 'leitor não inclui embarque', pg_temp.refused(lA, oA,
      $q$insert into core.shipments (org_id, reference) values ('aaaaaaaa-0000-0000-0000-00000000000a','x')$q$)),
    ('3 Papéis', 'leitor não altera embarque', pg_temp.affected(lA, oA,
      $q$update core.shipments set reference = 'x'$q$) = 0),
    ('3 Papéis', 'leitor lê embarque', pg_temp.n(lA, oA, 'select count(*) from core.shipments') = 1),
    ('3 Papéis', 'analista inclui embarque', not pg_temp.refused(anA, oA,
      $q$insert into core.shipments (org_id, reference) values ('aaaaaaaa-0000-0000-0000-00000000000a','x')$q$)),
    ('3 Papéis', 'analista não inclui membro', pg_temp.refused(anA, oA,
      $q$insert into app.memberships (org_id, user_id, role) values
        ('aaaaaaaa-0000-0000-0000-00000000000a','bbbbbbbb-0000-0000-0000-000000000000','leitor')$q$)),
    ('3 Papéis', 'analista não promove a si mesmo', pg_temp.affected(anA, oA,
      $q$update app.memberships set role = 'admin' where user_id = 'bbbbbbbb-0000-0000-0000-0000000000a3'$q$) = 0),
    ('3 Papéis', 'admin inclui leitor', not pg_temp.refused(adA, oA,
      $q$insert into app.memberships (org_id, user_id, role) values
        ('aaaaaaaa-0000-0000-0000-00000000000a','bbbbbbbb-0000-0000-0000-000000000000','leitor')$q$)),
    ('3 Papéis', 'admin não cria dono', pg_temp.refused(adA, oA,
      $q$insert into app.memberships (org_id, user_id, role) values
        ('aaaaaaaa-0000-0000-0000-00000000000a','bbbbbbbb-0000-0000-0000-000000000000','dono')$q$)),
    ('3 Papéis', 'admin não remove dono', pg_temp.affected(adA, oA,
      $q$delete from app.memberships where user_id = 'bbbbbbbb-0000-0000-0000-0000000000a1'$q$) = 0),
    ('3 Papéis', 'admin não se promove a dono', pg_temp.refused(adA, oA,
      $q$update app.memberships set role = 'dono' where user_id = 'bbbbbbbb-0000-0000-0000-0000000000a2'$q$)),
    ('3 Papéis', 'só dono lê auditoria', pg_temp.n(adA, oA, 'select count(*) from audit.events') = 0
      and pg_temp.n(dA, oA, 'select count(*) from audit.events') > 0);

  -- 4. Token com org_id de outra organização, sem vínculo, é recusado.
  insert into _r (teste, verificacao, ok) values
    ('4 Token adulterado', 'lê embarques da B', pg_temp.n(dA, oB, 'select count(*) from core.shipments') = 0),
    ('4 Token adulterado', 'lê organização B', pg_temp.n(dA, oB, 'select count(*) from app.organizations') = 0),
    ('4 Token adulterado', 'inclui embarque na B', pg_temp.refused(dA, oB,
      $q$insert into core.shipments (org_id, reference) values ('aaaaaaaa-0000-0000-0000-00000000000b','x')$q$)),
    ('4 Token adulterado', 'se inclui como membro da B', pg_temp.refused(dA, oB,
      $q$insert into app.memberships (org_id, user_id, role) values
        ('aaaaaaaa-0000-0000-0000-00000000000b','bbbbbbbb-0000-0000-0000-0000000000a1','dono')$q$)),
    ('4 Token adulterado', 'muda organização ativa para a B', pg_temp.refused(dA, oA,
      $q$insert into app.user_settings (user_id, active_org) values
        ('bbbbbbbb-0000-0000-0000-0000000000a1','aaaaaaaa-0000-0000-0000-00000000000b')$q$)),
    ('4 Token adulterado', 'token com org A não vê A fora da organização ativa', pg_temp.n(dB, oA,
      'select count(*) from core.shipments') = 0);

  -- 5. Nenhuma tabela sem RLS e nenhum acesso anônimo.
  for r in
    select n.nspname || '.' || c.relname as t, c.relrowsecurity as rls
    from pg_class c join pg_namespace n on n.oid = c.relnamespace
    where c.relkind in ('r','p') and n.nspname in ('ref','raw','core','intel','pred','app','audit')
  loop
    insert into _r (teste, verificacao, ok) values ('5 RLS no catálogo', r.t, r.rls);
  end loop;
  select not exists (
    select 1 from information_schema.role_table_grants
    where grantee in ('anon','public') and table_schema in ('ref','raw','core','intel','pred','app','audit')
  ) into ok;
  insert into _r (teste, verificacao, ok) values ('5 RLS no catálogo', 'nenhuma permissão para anon', ok);

  -- 6. Agregado entre clientes: mínimo de 5 organizações com consentimento.
  insert into core.shipments (org_id, reference, mode, origin, destination, departed_at, arrived_at)
  select ('ffffffff-0000-0000-0000-00000000000' || i)::uuid, 'TESTE-AG', 'maritimo', 'CNSHA', 'BRSSZ',
         timestamptz '2026-10-01', timestamptz '2026-10-01' + (30 + i) * interval '1 day'
  from generate_series(1, 4) i;
  -- 4 com consentimento + 1 sem: não pode aparecer.
  insert into core.shipments (org_id, reference, mode, origin, destination, departed_at, arrived_at)
  values ('ffffffff-0000-0000-0000-000000000007', 'TESTE-AG', 'maritimo', 'CNSHA', 'BRSSZ',
          timestamptz '2026-10-01', timestamptz '2026-11-01');
  insert into _r (teste, verificacao, ok) values ('6 Agregados', '4 consentidas + 1 sem consentimento: nada exibido',
    pg_temp.n(dA, oA, $q$select count(*) from intel.lane_benchmarks() where origin = 'CNSHA'$q$) = 0);
  insert into core.shipments (org_id, reference, mode, origin, destination, departed_at, arrived_at)
  values ('ffffffff-0000-0000-0000-000000000005', 'TESTE-AG', 'maritimo', 'CNSHA', 'BRSSZ',
          timestamptz '2026-10-01', timestamptz '2026-11-05');
  insert into _r (teste, verificacao, ok) values ('6 Agregados', '5 consentidas: exibe só o agregado',
    pg_temp.n(dA, oA, $q$select count(*) from intel.lane_benchmarks() where origin = 'CNSHA' and n_orgs = 5$q$) = 1);
  insert into _r (teste, verificacao, ok) values ('6 Agregados', 'usuário da A não lê embarques das outras',
    pg_temp.n(dA, oA, $q$select count(*) from core.shipments where reference = 'TESTE-AG'$q$) = 0);

  -- 7. Rastreabilidade: classe herdada, total incompleto, evidência oficial só pelo backend.
  v_est := gen_random_uuid();
  perform pg_temp.as_user(anA, oA);
  insert into pred.cost_estimates (id, org_id, engine_version, assumptions_version, currency)
    values (v_est, oA, 'teste', 'v1', 'BRL');
  insert into pred.cost_components (estimate_id, org_id, name, amount, currency, basis, class, evidence_id) values
    (v_est, oA, 'câmbio', 100, 'BRL', 'PTAX do dia', 'oficial', 'cccccccc-0000-0000-0000-000000000001'),
    (v_est, oA, 'frete',  200, 'BRL', 'informado pelo cliente', 'cliente', 'cccccccc-0000-0000-0000-00000000000a'),
    (v_est, oA, 'trânsito', 50, 'BRL', 'premissa sea_speed v1', 'premissa', null);
  perform pg_temp.as_admin();
  select total = 350 and total_class = 'premissa' and completeness = 'completo' into ok
    from pred.cost_estimates where id = v_est;
  insert into _r (teste, verificacao, ok) values ('7 Rastreabilidade', 'total herda a classe mais fraca (premissa)', ok);

  perform pg_temp.as_user(anA, oA);
  insert into pred.cost_components (estimate_id, org_id, name, amount, currency, basis, class) values
    (v_est, oA, 'ICMS', null, 'BRL', 'sem fonte', 'indisponivel');
  perform pg_temp.as_admin();
  select total = 350 and total_class = 'indisponivel' and completeness = 'incompleto' and missing = '{ICMS}' into ok
    from pred.cost_estimates where id = v_est;
  insert into _r (teste, verificacao, ok) values ('7 Rastreabilidade', 'componente indisponível torna o total incompleto e diz o que falta', ok);

  insert into _r (teste, verificacao, ok) values
    ('7 Rastreabilidade', 'usuário não grava evidência "oficial"', pg_temp.refused(anA, oA,
      $q$insert into core.evidence (org_id, class, source_id) values ('aaaaaaaa-0000-0000-0000-00000000000a','oficial','ptax')$q$)),
    ('7 Rastreabilidade', 'usuário não digita o total', pg_temp.refused(anA, oA,
      format('update pred.cost_estimates set total = 1 where id = %L', v_est))),
    ('7 Rastreabilidade', 'componente oficial sem evidência é recusado', pg_temp.refused(anA, oA,
      format($q$insert into pred.cost_components (estimate_id, org_id, name, amount, currency, basis, class)
              values (%L,'aaaaaaaa-0000-0000-0000-00000000000a','x',1,'BRL','x','oficial')$q$, v_est))),
    ('7 Rastreabilidade', 'indisponível com valor é recusado', pg_temp.refused(anA, oA,
      format($q$insert into pred.cost_components (estimate_id, org_id, name, amount, currency, basis, class)
              values (%L,'aaaaaaaa-0000-0000-0000-00000000000a','x',1,'BRL','x','indisponivel')$q$, v_est))),
    ('7 Rastreabilidade', 'usuário não altera o registro de fontes', pg_temp.refused(dA, oA,
      $q$update ref.sources set commercial_status = 'confirmado' where id = 'ptax'$q$)),
    ('7 Rastreabilidade', 'toda fonte confirmada tem data e documento de evidência',
      (select count(*) = 0 from ref.sources where commercial_status = 'confirmado'
         and (confirmed_at is null or coalesce(confirmation_doc,'') = ''))),
    ('7 Rastreabilidade', 'fontes pendentes do dossiê seguem não confirmadas',
      (select count(*) = 0 from ref.sources where id in ('inmet','decea_redemet','meteostat','imf_portwatch','comexstat','antaq','noaa_awc_intl')
         and commercial_status = 'confirmado'));
  begin
    update ref.sources set commercial_status = 'confirmado' where id = 'inmet';
    ok := false;
  exception when check_violation then ok := true;
  end;
  insert into _r (teste, verificacao, ok) values ('7 Rastreabilidade', 'banco recusa "confirmado" sem documento', ok);
end $$;

-- ---------------------------------------------------------------- limpeza
do $$
begin
  perform pg_temp.as_admin();
  delete from app.organizations where id::text like 'aaaaaaaa-%' or id::text like 'ffffffff-%';
  delete from core.evidence where id::text like 'cccccccc-%';
  delete from auth.users where id::text like 'bbbbbbbb-%';
  delete from audit.events where org_id::text like 'aaaaaaaa-%' or org_id::text like 'ffffffff-%' or actor::text like 'bbbbbbbb-%';
end $$;

select teste, verificacao, case when ok then 'PASSOU' else 'FALHOU' end as resultado from _r order by n;

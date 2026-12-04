-- Etapa 1, migração 4: RLS em todas as tabelas e permissões mínimas por papel.
-- Regra: tabela sem RLS é falha de teste (teste 5).

-- ---------------------------------------------------------------- liga RLS em tudo
do $$
declare r record;
begin
  for r in
    select n.nspname, c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace
    where c.relkind = 'r' and n.nspname in ('ref','raw','core','intel','pred','app','audit')
  loop
    execute format('alter table %I.%I enable row level security', r.nspname, r.relname);
  end loop;
end $$;

-- ---------------------------------------------------------------- permissões de esquema
revoke all on schema ref, raw, core, intel, pred, app, audit from public;
grant usage on schema ref, core, intel, pred, app, audit to authenticated;
grant usage on schema ref, raw, core, intel, pred, app, audit to service_role;
grant all on all tables    in schema ref, raw, core, intel, pred, app, audit to service_role;
grant all on all sequences in schema ref, raw, core, intel, pred, app, audit to service_role;
-- anon: nenhum acesso. raw: nenhum acesso para usuários.

-- Funções: ninguém executa por padrão; libera só o necessário.
revoke execute on all functions in schema ref, core, intel, pred, app, audit from public;
grant execute on function ref.evidence_rank(ref.evidence_class) to authenticated, service_role;
grant execute on function app.active_org(), app.member_role(uuid), app.can_read(uuid), app.can_write(uuid),
                          app.can_admin(uuid), app.is_owner(uuid) to authenticated, service_role;
grant execute on function app.create_organization(text) to authenticated;
grant execute on function intel.lane_benchmarks() to authenticated;

-- ---------------------------------------------------------------- ref: leitura para autenticados
grant select on ref.sources, ref.assumptions, ref.v_fontes_bloqueadas to authenticated;
create policy ler_fontes     on ref.sources     for select to authenticated using (true);
create policy ler_premissas  on ref.assumptions for select to authenticated using (true);

-- ---------------------------------------------------------------- organizações e membros
grant select, update (name) on app.organizations to authenticated;
create policy org_ler      on app.organizations for select to authenticated using (app.can_read(id));
create policy org_alterar  on app.organizations for update to authenticated
  using (app.is_owner(id)) with check (app.is_owner(id));

grant select, insert, update, delete on app.memberships to authenticated;
create policy membros_ler on app.memberships for select to authenticated using (app.can_read(org_id));
-- Admin gerencia membros, mas só o dono cria, altera ou remove um dono.
create policy membros_incluir on app.memberships for insert to authenticated
  with check (app.can_admin(org_id) and (role <> 'dono' or app.is_owner(org_id)));
create policy membros_alterar on app.memberships for update to authenticated
  using      (app.can_admin(org_id) and (role <> 'dono' or app.is_owner(org_id)))
  with check (app.can_admin(org_id) and (role <> 'dono' or app.is_owner(org_id)));
create policy membros_remover on app.memberships for delete to authenticated
  using (app.can_admin(org_id) and (role <> 'dono' or app.is_owner(org_id)));

grant select, insert, update on app.user_settings to authenticated;
create policy prefs_ler on app.user_settings for select to authenticated using (user_id = auth.uid());
create policy prefs_incluir on app.user_settings for insert to authenticated
  with check (user_id = auth.uid() and (active_org is null or app.member_role(active_org) is not null));
create policy prefs_alterar on app.user_settings for update to authenticated
  using (user_id = auth.uid())
  with check (user_id = auth.uid() and (active_org is null or app.member_role(active_org) is not null));

-- ---------------------------------------------------------------- evidências
-- Usuário lê o público e o da própria organização; só registra evidência de cliente ou hipótese.
grant select, insert on core.evidence to authenticated;
create policy evid_ler on core.evidence for select to authenticated
  using (org_id is null or app.can_read(org_id));
create policy evid_incluir on core.evidence for insert to authenticated
  with check (org_id is not null and app.can_write(org_id) and class in ('cliente','hipotetico')
              and ingestion_id is null);

-- ---------------------------------------------------------------- dados do cliente
grant select, insert, update, delete on core.shipments, core.shipment_events,
                                        pred.cost_estimates, pred.cost_components to authenticated;
do $$
declare t text;
begin
  foreach t in array array['core.shipments','core.shipment_events','pred.cost_estimates','pred.cost_components']
  loop
    execute format('create policy ler on %s for select to authenticated using (app.can_read(org_id))', t);
    execute format('create policy incluir on %s for insert to authenticated with check (app.can_write(org_id))', t);
    execute format('create policy alterar on %s for update to authenticated using (app.can_write(org_id)) with check (app.can_write(org_id))', t);
    execute format('create policy remover on %s for delete to authenticated using (app.can_write(org_id))', t);
  end loop;
end $$;
-- Totais das estimativas são calculados, nunca digitados.
revoke update on pred.cost_estimates from authenticated;
grant update (inputs, engine_version, assumptions_version) on pred.cost_estimates to authenticated;

-- ---------------------------------------------------------------- sinais públicos
grant select on intel.risk_signals to authenticated;
create policy sinais_ler on intel.risk_signals for select to authenticated using (true);

-- ---------------------------------------------------------------- pesquisas salvas
grant select, insert, delete on app.saved_searches to authenticated;
create policy pesq_ler on app.saved_searches for select to authenticated using (app.can_read(org_id));
create policy pesq_incluir on app.saved_searches for insert to authenticated
  with check (app.can_read(org_id) and user_id = auth.uid());
create policy pesq_remover on app.saved_searches for delete to authenticated
  using (app.can_read(org_id) and (user_id = auth.uid() or app.can_admin(org_id)));

-- ---------------------------------------------------------------- auditoria
grant select on audit.events to authenticated;
create policy audit_ler on audit.events for select to authenticated using (app.is_owner(org_id));

-- ---------------------------------------------------------------- hook de token (só no Supabase)
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'supabase_auth_admin') then
    grant usage on schema app to supabase_auth_admin;
    grant execute on function app.custom_access_token_hook(jsonb) to supabase_auth_admin;
  end if;
end $$;

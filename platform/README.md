# Plataforma: Etapa 1 (fundação de dados)

Banco, papéis, isolamento entre clientes e rastreabilidade, conforme a especificação da Etapa 0.
Ambiente: **DEV**. Nada aqui contém dado real de cliente nem credenciais.

## Conteúdo

| Arquivo | O que faz |
| --- | --- |
| `supabase/migrations/…0100_fundacao.sql` | Esquemas `ref raw core intel pred app audit`, classes de evidência, registro de fontes, premissas versionadas |
| `…0200_organizacoes_e_papeis.sql` | Organizações, membros, papéis (dono, admin, analista, leitor), funções de acesso, hook de token |
| `…0300_dados_e_evidencias.sql` | Coleta bruta, evidências, embarques e eventos, estimativas de custo com classe herdada, sinais de risco, auditoria, agregados com mínimo de 5 organizações |
| `…0400_rls_e_permissoes.sql` | RLS em todas as tabelas e permissões mínimas |
| `…0500_registro_fontes_e_premissas.sql` | 16 fontes, nenhuma liberada; 11 premissas do motor de rotas v1 |
| `supabase/tests/isolamento.sql` | 68 verificações: os 6 testes de isolamento da especificação e os de rastreabilidade |
| `local/` | Só para teste local: imitação mínima do Supabase e o script que roda tudo |

## Regras que o banco garante

- O claim `org_id` do token nunca basta: o vínculo em `app.memberships` é sempre exigido.
- Usuário só registra evidência de classe `cliente` ou `hipotetico`; `oficial` e `confirmado` vêm só do backend, com fonte.
- O total de uma estimativa é calculado: herda a classe mais fraca dos componentes e fica `incompleto`, com a lista do que falta, se algum componente é `indisponivel`.
- Fonte só vira `confirmado` com data e documento de confirmação.
- Agregados entre clientes só com consentimento registrado e ao menos 5 organizações.
- Auditoria registra quem fez o quê, sem copiar o conteúdo do dado.

## Rodar os testes localmente

```bash
PGHOST=/tmp PGPORT=5433 PGUSER=postgres ./local/rodar_testes.sh
```

## Passos manuais no projeto DEV do Supabase

1. Expor os esquemas `ref, core, intel, pred, app` na API (Settings > API > Exposed schemas). `raw` e `audit` não.
2. Ligar o hook `app.custom_access_token_hook` em Authentication > Hooks > Custom Access Token.
3. Rodar `supabase/tests/isolamento.sql` no SQL editor e conferir 0 falhas antes de qualquer avanço.

#!/usr/bin/env bash
# Roda supabase/tests/isolamento.sql no projeto pela API de gestão do Supabase.
# Falha (exit 1) se qualquer verificação falhar. Não imprime credenciais.
set -euo pipefail
: "${SUPABASE_ACCESS_TOKEN:?}" "${SUPABASE_PROJECT_REF:?}"
cd "$(dirname "$0")"
body=$(jq -Rs '{query: .}' tests/isolamento.sql)
resp=$(curl -sS -X POST "https://api.supabase.com/v1/projects/${SUPABASE_PROJECT_REF}/database/query" \
  -H "Authorization: Bearer ${SUPABASE_ACCESS_TOKEN}" -H "Content-Type: application/json" -d "$body")
if ! echo "$resp" | jq -e 'type == "array"' >/dev/null; then
  echo "Erro ao rodar os testes:"; echo "$resp" | jq . 2>/dev/null || echo "$resp"; exit 1
fi
echo "$resp" | jq -r '.[] | "\(.resultado)\t\(.teste)\t\(.verificacao)"'
total=$(echo "$resp" | jq 'length'); falhas=$(echo "$resp" | jq '[.[] | select(.resultado != "PASSOU")] | length')
echo; echo "$total verificações, $falhas falhas"
[ "$total" -gt 0 ] && [ "$falhas" -eq 0 ]

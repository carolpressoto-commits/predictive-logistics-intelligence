#!/usr/bin/env bash
# Prepara a conexão dos coletores ao projeto DEV sem senha guardada:
# localiza o projeto bti-dev-01 e gera uma senha nova para o papel bti_ingest a cada execução.
# Exporta SUPABASE_PROJECT_REF, SUPABASE_INGEST_ROLE e SUPABASE_INGEST_PASSWORD para os passos seguintes.
set -euo pipefail
: "${SUPABASE_ACCESS_TOKEN:?falta o secret SUPABASE_ACCESS_TOKEN}"
api=https://api.supabase.com/v1
ref="${SUPABASE_PROJECT_REF:-}"
if [ -z "$ref" ]; then
  ref=$(curl -sS "$api/projects" -H "Authorization: Bearer $SUPABASE_ACCESS_TOKEN" \
        | jq -r '[.[] | select(.name == "bti-dev-01")][0].ref // empty')
fi
[ -n "$ref" ] || { echo "Projeto bti-dev-01 não encontrado"; exit 1; }
pw=$(openssl rand -hex 24)
echo "::add-mask::$pw"
body=$(jq -n --arg q "alter role bti_ingest password '$pw'" '{query: $q}')
curl -sSf -X POST "$api/projects/$ref/database/query" -H "Authorization: Bearer $SUPABASE_ACCESS_TOKEN" \
  -H "Content-Type: application/json" -d "$body" > /dev/null
{ echo "SUPABASE_PROJECT_REF=$ref"; echo "SUPABASE_INGEST_ROLE=bti_ingest"; echo "SUPABASE_INGEST_PASSWORD=$pw"; } >> "$GITHUB_ENV"
echo "Credencial de ingestão renovada para o projeto $ref."

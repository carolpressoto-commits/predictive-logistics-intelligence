#!/usr/bin/env bash
# Recria um banco local limpo, aplica as migrações e roda os testes de isolamento.
# Uso: PGHOST=/tmp PGPORT=5433 PGUSER=postgres ./local/rodar_testes.sh
set -euo pipefail
cd "$(dirname "$0")/.."
P="psql -v ON_ERROR_STOP=1 -q"
$P -d postgres -c "drop database if exists bti_teste" -c "create database bti_teste"
$P -d bti_teste -f local/00_supabase_shim.sql
for f in supabase/migrations/*.sql; do $P -d bti_teste -f "$f"; done
out=$($P -d bti_teste -At -F '|' -f supabase/tests/isolamento.sql)
echo "$out" | tr '|' '\t'
total=$(echo "$out" | wc -l); falhas=$(echo "$out" | grep -c '|FALHOU$' || true)
echo; echo "$total verificações, $falhas falhas"
[ "$falhas" -eq 0 ]

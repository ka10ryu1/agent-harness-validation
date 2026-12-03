#!/usr/bin/env bash
# scripts/external_check_test2.sh <run-name> <adapter.py> "<lib source files relative to work>"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; W="$ROOT/runs/$1/work"; T="$ROOT/tasks/test2"
mkdir -p "$W/.ext" && cp "$2" "$W/.ext/adapter.py" && cp "$T"/{mutate.py,hidden_invoices.csv,hidden_expected.json,hidden_invoices_int.csv,hidden_expected_int.json,external_check.sh} "$W/.ext/"
FH_EXEC=/bin/bash "$ROOT/scripts/fh-sandbox.sh" "$W" -c "ADAPTER_FUNC=${ADAPTER_FUNC:-aggregate_csv} EXT_SRC='$3' bash /work/.ext/external_check.sh" 2>&1 | tee "$ROOT/runs/$1/external_check.txt"
rm -rf "$W/.ext"

#!/usr/bin/env bash
# Ubuntu/Debian VM setup: Python environment, DuckDB Spatial, both project databases.
# Optional: bash generator/setup_vm.sh --full  (also run benchmarks and build PDF)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 not found. Install it first: sudo apt install python3 python3-venv python3-pip" >&2
  exit 1
fi
if ! python3 -m venv --help >/dev/null 2>&1; then
  echo "venv module missing. Install it first: sudo apt install python3-venv" >&2
  exit 1
fi

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r generator/requirements.txt

python - <<'PY'
import duckdb
con = duckdb.connect()
con.execute("INSTALL spatial")
con.execute("LOAD spatial")
print(f"DuckDB {duckdb.__version__}; Spatial extension loaded")
con.close()
PY

# If GIGACHAT_AUTH_KEY is unset, generation uses deterministic offline templates.
python generator/generate.py --xml data/source_dataset.xml --seed 20251214 --total 50000
python generator/make_municipalities.py
cp data/municipalities.csv data/tables/municipality.csv
python generator/load_db.py build

echo "Database setup complete. Files: db/wh40k_geo.duckdb and db/wh40k_nogeo.duckdb"

if [[ "${1:-}" == "--full" ]]; then
  python generator/run_benchmarks.py
  python generator/run_forced_index.py
  python generator/run_index_ablation.py
  export MPLCONFIGDIR="${MPLCONFIGDIR:-/tmp/mpl}"
  python generator/plots.py
  python generator/make_report.py
fi

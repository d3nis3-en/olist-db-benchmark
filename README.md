# olist-db-benchmark
Comparative benchmark of MongoDB, TiDB, and PostgreSQL on Olist dataset

# Olist DBMS Benchmark (MongoDB, TiDB, PostgreSQL)

Comparative benchmarking scripts, CSV outputs, summary tables, and execution screenshots evaluating **MongoDB**, **TiDB (Unistore)**, and **PostgreSQL** on the Olist e-commerce dataset across scales up to 99,441 rows (`INSERT` and `Q1`–`Q4` operations, 5 repeats).

## Repository Structure
| File / Folder | Description |
| :--- | :--- |
| `benchmark_olist.py` | Benchmark runner for bulk insertion and query latency (`--db`, `--repeats`, `--output`)|
| `plot_results.py` | Generates comparison charts from benchmark CSV results |
| `mongodb_olist_results.csv` | Raw MongoDB benchmark observations |
| `tidb_olist_results.csv` | Raw TiDB benchmark observations |
| `postgres_olist_results.csv` | Raw PostgreSQL benchmark observations |
| `all_olist_results.csv` | Combined raw observations across all three databases |
| `insertion_time_summary.csv` | Summary of bulk insertion times by dataset size |
| `query_latency_medians.csv` | Median query latency (`Q1`–`Q4`) summary by dataset size |
| `screenshots/` | Terminal commands, outputs, and execution captures  |

## Environment & Setup
- **OS / Shell:** Windows PowerShell 5.1 with Docker containers
- **Dataset:** Olist order-level CSV (`olist_order_level.csv`, not included in repo unless noted by rubric)
- **Databases:**
  - **MongoDB (`mongo:7.0`)** on `localhost:27017` (`olist-mongodb`)
  - **TiDB (`pingcap/tidb:latest`, `--store=unistore`)** on port `4000` (`olist-tidb`)
  - **PostgreSQL (`postgres:16`)** on port `5432` (`olist-postgres`, DB: `olist_bench`)

## How to Run
```powershell
Set-Location "$env:USERPROFILE\Downloads\DatabaseAssignment"

# MongoDB
$env:MONGO_URI = "mongodb://localhost:27017"
python .\benchmark_olist.py --csv .\olist_order_level.csv --db mongo --repeats 5 --output .\mongodb_olist_results.csv

# TiDB
docker run -d --name olist-tidb -p 4000:4000 -v olist_tidb_data:/tmp/tidb pingcap/tidb:latest --store=unistore --path=/tmp/tidb
python .\benchmark_olist.py --csv .\olist_order_level.csv --db tidb --repeats 5 --output .\tidb_olist_results.csv

# PostgreSQL
docker run -d --name olist-postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=olist_bench -p 5432:5432 -v olist_postgres_data:/var/lib/postgresql/data postgres:16
python .\benchmark_olist.py --csv .\olist_order_level.csv --db postgres --repeats 5 --output .\postgres_olist_results.csv

# Plots
python .\plot_results.py --csv

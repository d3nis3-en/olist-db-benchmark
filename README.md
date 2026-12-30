# Olist DBMS Benchmark (MongoDB, TiDB, PostgreSQL)

Comparative benchmarking scripts, CSV outputs, summary tables, and execution screenshots evaluating MongoDB, TiDB (Unistore), and PostgreSQL on the Olist e-commerce dataset across scales up to 99,441 rows (INSERT and Q1-Q4 operations, 5 repeats).

## Repository Structure
| File / Folder | Description |
| :--- | :--- |
| benchmark_olist.py | Benchmark runner for bulk insertion and query latency (--db, --repeats, --output) |
| plot_results.py | Generates comparison charts from benchmark CSV results |
| mongodb_olist_results.csv | Raw MongoDB benchmark observations |
| tidb_olist_results.csv | Raw TiDB benchmark observations |
| postgres_olist_results.csv | Raw PostgreSQL benchmark observations |
| all_olist_results.csv | Combined raw observations across all three databases |
| insertion_time_summary.csv | Summary of bulk insertion times by dataset size |
| query_latency_medians.csv | Median latency (Q1-Q4) summary by dataset size |
| screenshots/ | Terminal commands, outputs, and execution captures |

## Environment & Setup
- OS / Shell: Windows PowerShell 5.1 with Docker containers
- Dataset: Olist order-level CSV (olist_order_level.csv, not included in repo unless noted by rubric)
- Databases:
  - MongoDB (mongo:7.0) on localhost:27017 (olist-mongodb)
  - TiDB (pingcap/tidb:latest, --store=unistore) on port 4000 (olist-tidb)
  - PostgreSQL (postgres:16) on port 5432 (olist-postgres, DB: olist_bench)

## How to Run (PowerShell)

# 0. Setup & Script Adjustment
docker ps

$path = "$env:USERPROFILE\Downloads\DatabaseAssignment\benchmark_olist.py"
Copy-Item $path "$path.backup"
(Get-Content $path) | Where-Object { $_ -notmatch 'col\.create_index' } | Set-Content $path
Select-String -Path $path -Pattern 'create_index'
python "$env:USERPROFILE\Downloads\DatabaseAssignment\benchmark_olist.py" --help

Set-Location "$env:USERPROFILE\Downloads\DatabaseAssignment"

# 1. MongoDB
$env:MONGO_URI = "mongodb://localhost:27017"
python .\benchmark_olist.py --csv .\olist_order_level.csv --db mongo --repeats 5 --output .\mongodb_olist_results.csv
Import-Csv .\mongodb_olist_results.csv | Format-Table

# 2. TiDB
docker run -d --name olist-tidb -p 4000:4000 -v olist_tidb_data:/tmp/tidb pingcap/tidb:latest --store=unistore --path=/tmp/tidb
# Note: this CLI check failed in the container (exec: "mysql": executable file not found in $PATH)
docker exec -it olist-tidb mysql -h 127.0.0.1 -P 4000 -u root -e "CREATE DATABASE IF NOT EXISTS olist_bench;"
python .\benchmark_olist.py --csv .\olist_order_level.csv --db tidb --repeats 5 --output .\tidb_olist_results.csv

Import-Csv .\tidb_olist_results.csv |
Group-Object dataset_size,operation |
ForEach-Object {
    $values = $_.Group | ForEach-Object { [double]$_.elapsed_ms }
    [pscustomobject]@{
        Dataset      = $_.Group[0].dataset_size
        Operation    = $_.Group[0].operation
        Repetitions  = $_.Count
        Average_ms   = [math]::Round(($values | Measure-Object -Average).Average, 3)
    }
} |
Sort-Object { [int]$_.Dataset }, Operation |
Format-Table -AutoSize

# 3. PostgreSQL
docker run -d --name olist-postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=olist_bench -p 5432:5432 -v olist_postgres_data:/var/lib/postgresql/data postgres:16
python .\benchmark_olist.py --csv .\olist_order_level.csv --db postgres --repeats 5 --output .\postgres_olist_results.csv

Import-Csv .\postgres_olist_results.csv |
Group-Object dataset_size,operation |
ForEach-Object {
    $values = $_.Group | ForEach-Object { [double]$_.elapsed_ms }
    [pscustomobject]@{
        Dataset      = $_.Group[0].dataset_size
        Operation    = $_.Group[0].operation
        Repetitions  = $_.Count
        Average_ms   = [math]::Round(($values | Measure-Object -Average).Average, 3)
    }
} |
Sort-Object { [int]$_.Dataset }, Operation |
Format-Table -AutoSize

# 4. Generate Comparison Graph
python .\plot_results.py --csv .\all_olist_results.csv

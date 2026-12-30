"""
Olist workload benchmark for MongoDB, TiDB and PostgreSQL.
This complements (does not replace) standard YCSB workloads.
Dependencies:
  pip install pandas pymongo psycopg2-binary pymysql
Environment variables:
  MONGO_URI=mongodb://localhost:27017
  PG_DSN=host=localhost port=5432 dbname=olist_bench user=postgres password=...
  TIDB_HOST=127.0.0.1 TIDB_PORT=4000 TIDB_USER=root TIDB_PASSWORD= TIDB_DATABASE=olist_bench
Usage:
  python benchmark_olist.py --csv olist_order_level.csv --db all --repeats 5
"""
import argparse, csv, os, time, statistics, json
from decimal import Decimal
import pandas as pd

SIZES = [10000, 30000, 50000, 99441]
FIELDS = [
    "order_id","customer_id","order_status","order_purchase_timestamp",
    "order_approved_at","order_delivered_carrier_date","order_delivered_customer_date",
    "order_estimated_delivery_date","customer_unique_id","customer_city","customer_state",
    "item_count","item_total","freight_total","average_item_price","maximum_item_price",
    "payment_total","payment_count","maximum_installments","review_score","review_count"
]
NUMERIC = {"item_count","item_total","freight_total","average_item_price","maximum_item_price",
           "payment_total","payment_count","maximum_installments","review_score","review_count"}

def clean(v):
    if pd.isna(v): return None
    if hasattr(v, "item"): v = v.item()
    return v

def expected(df):
    d = df[df.order_status == "delivered"]
    return {
        "Q1_delivered_count": int(len(d)),
        "Q2_delivered_payment_total": round(float(d.payment_total.sum(skipna=True)), 2),
        "Q3_delivered_average_review": round(float(d.review_score.mean(skipna=True)), 6),
        "Q4_delivered_payment_ge_500": int((d.payment_total >= 500).sum())
    }

def mongo_queries(col):
    return [
        lambda: col.count_documents({"order_status":"delivered"}),
        lambda: list(col.aggregate([
            {"$match":{"order_status":"delivered"}},
            {"$group":{"_id":None,"value":{"$sum":"$payment_total"}}}
        ])),
        lambda: list(col.aggregate([
            {"$match":{"order_status":"delivered","review_score":{"$ne":None}}},
            {"$group":{"_id":None,"value":{"$avg":"$review_score"}}}
        ])),
        lambda: col.count_documents({"order_status":"delivered","payment_total":{"$gte":500}})
    ]

def mongo_values(col):
    q = mongo_queries(col)
    a,b,c,d = [fn() for fn in q]
    return {
        "Q1_delivered_count": int(a),
        "Q2_delivered_payment_total": round(float(b[0]["value"] if b else 0),2),
        "Q3_delivered_average_review": round(float(c[0]["value"] if c else 0),6),
        "Q4_delivered_payment_ge_500": int(d)
    }

SQL_Q = [
    "SELECT COUNT(*) FROM olist_orders WHERE order_status='delivered'",
    "SELECT SUM(payment_total) FROM olist_orders WHERE order_status='delivered'",
    "SELECT AVG(review_score) FROM olist_orders WHERE order_status='delivered'",
    "SELECT COUNT(*) FROM olist_orders WHERE order_status='delivered' AND payment_total >= 500"
]
def sql_values(cur):
    vals=[]
    for q in SQL_Q:
        cur.execute(q); vals.append(cur.fetchone()[0])
    return {
        "Q1_delivered_count": int(vals[0] or 0),
        "Q2_delivered_payment_total": round(float(vals[1] or 0),2),
        "Q3_delivered_average_review": round(float(vals[2] or 0),6),
        "Q4_delivered_payment_ge_500": int(vals[3] or 0)
    }

def run_mongo(df, size, repeats, rows_out):
    from pymongo import MongoClient
    client=MongoClient(os.getenv("MONGO_URI","mongodb://localhost:27017"))
    col=client["olist_bench"]["orders"]
    col.drop()
    subset=df.iloc[:size]
    docs=[]
    for row in subset[FIELDS].to_dict("records"):
        doc={k:clean(v) for k,v in row.items()}
        doc["_id"]=doc.pop("order_id")
        docs.append(doc)
    t=time.perf_counter()
    for i in range(0,len(docs),1000):
        col.insert_many(docs[i:i+1000], ordered=False)
    insert_s=time.perf_counter()-t
    col.create_index("order_status")
    col.create_index([("order_status",1),("payment_total",1)])
    expected_result=expected(subset)
    actual=mongo_values(col)
    record_count=col.count_documents({})
    if record_count != size or actual != expected_result:
        raise AssertionError(f"MongoDB validation failed: count={record_count}, actual={actual}, expected={expected_result}")
    funcs=mongo_queries(col)
    for qi,fn in enumerate(funcs,1):
        fn() # warm-up
        for rep in range(1,repeats+1):
            t=time.perf_counter(); fn(); ms=(time.perf_counter()-t)*1000
            rows_out.append(["MongoDB",size,f"Q{qi}",rep,ms])
    rows_out.append(["MongoDB",size,"INSERT",1,insert_s*1000])
    client.close()

def run_sql(engine, name, df, size, repeats, rows_out, driver):
    subset=df.iloc[:size]
    if driver=="pg":
        cur=engine.cursor()
        cur.execute("DROP TABLE IF EXISTS olist_orders")
        cur.execute("""CREATE TABLE olist_orders (
          order_id VARCHAR(40) PRIMARY KEY, customer_id VARCHAR(40), order_status VARCHAR(30),
          order_purchase_timestamp VARCHAR(30), order_approved_at VARCHAR(30),
          order_delivered_carrier_date VARCHAR(30), order_delivered_customer_date VARCHAR(30),
          order_estimated_delivery_date VARCHAR(30), customer_unique_id VARCHAR(40),
          customer_city VARCHAR(100), customer_state VARCHAR(10), item_count INTEGER,
          item_total NUMERIC(14,2), freight_total NUMERIC(14,2), average_item_price NUMERIC(14,2),
          maximum_item_price NUMERIC(14,2), payment_total NUMERIC(14,2), payment_count INTEGER,
          maximum_installments INTEGER, review_score NUMERIC(5,3), review_count INTEGER)""")
        engine.commit()
    else:
        cur=engine.cursor()
        cur.execute("DROP TABLE IF EXISTS olist_orders")
        cur.execute("""CREATE TABLE olist_orders (
          order_id VARCHAR(40) PRIMARY KEY, customer_id VARCHAR(40), order_status VARCHAR(30),
          order_purchase_timestamp VARCHAR(30), order_approved_at VARCHAR(30),
          order_delivered_carrier_date VARCHAR(30), order_delivered_customer_date VARCHAR(30),
          order_estimated_delivery_date VARCHAR(30), customer_unique_id VARCHAR(40),
          customer_city VARCHAR(100), customer_state VARCHAR(10), item_count INT,
          item_total DECIMAL(14,2), freight_total DECIMAL(14,2), average_item_price DECIMAL(14,2),
          maximum_item_price DECIMAL(14,2), payment_total DECIMAL(14,2), payment_count INT,
          maximum_installments INT, review_score DECIMAL(5,3), review_count INT)""")
    placeholders=",".join(["%s"]*len(FIELDS))
    insert_sql=f"INSERT INTO olist_orders ({','.join(FIELDS)}) VALUES ({placeholders})"
    records=[]
    for row in subset[FIELDS].itertuples(index=False,name=None):
        records.append(tuple(clean(v) for v in row))
    t=time.perf_counter()
    batch=1000
    for i in range(0,len(records),batch):
        cur.executemany(insert_sql,records[i:i+batch])
    engine.commit()
    insert_s=time.perf_counter()-t
    cur.execute("SELECT COUNT(*) FROM olist_orders")
    count=int(cur.fetchone()[0])
    actual=sql_values(cur)
    expected_result=expected(subset)
    if count != size or actual != expected_result:
        raise AssertionError(f"{name} validation failed: count={count}, actual={actual}, expected={expected_result}")
    for qi,q in enumerate(SQL_Q,1):
        cur.execute(q); cur.fetchone() # warm-up
        for rep in range(1,repeats+1):
            t=time.perf_counter(); cur.execute(q); cur.fetchone()
            ms=(time.perf_counter()-t)*1000
            rows_out.append([name,size,f"Q{qi}",rep,ms])
    rows_out.append([name,size,"INSERT",1,insert_s*1000])
    cur.close(); engine.close()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--csv",required=True)
    ap.add_argument("--db",choices=["all","mongo","postgres","tidb"],default="all")
    ap.add_argument("--repeats",type=int,default=5)
    ap.add_argument("--output",default="olist_benchmark_raw.csv")
    args=ap.parse_args()
    df=pd.read_csv(args.csv)
    rows=[]
    for size in SIZES:
        if size>len(df): continue
        if args.db in ("all","mongo"): run_mongo(df,size,args.repeats,rows)
        if args.db in ("all","postgres"):
            import psycopg2
            conn=psycopg2.connect(os.getenv("PG_DSN","host=localhost port=5432 dbname=olist_bench user=postgres password=postgres"))
            run_sql(conn,"PostgreSQL",df,size,args.repeats,rows,"pg")
        if args.db in ("all","tidb"):
            import pymysql
            conn=pymysql.connect(host=os.getenv("TIDB_HOST","127.0.0.1"),
                port=int(os.getenv("TIDB_PORT","4000")),user=os.getenv("TIDB_USER","root"),
                password=os.getenv("TIDB_PASSWORD",""),database=os.getenv("TIDB_DATABASE","olist_bench"),
                autocommit=False)
            run_sql(conn,"TiDB",df,size,args.repeats,rows,"tidb")
    with open(args.output,"w",newline="",encoding="utf-8") as f:
        w=csv.writer(f); w.writerow(["DBMS","dataset_size","operation","repeat","elapsed_ms"]); w.writerows(rows)
    print(f"Saved {len(rows)} observations to {args.output}")

if __name__=="__main__":
    main()

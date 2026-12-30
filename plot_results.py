"""
Summarise benchmark_olist.py output and create report-ready performance graphs.
Usage: python plot_results.py --csv olist_benchmark_raw.csv
Dependencies: pandas matplotlib
"""
import argparse
import pandas as pd
import matplotlib.pyplot as plt

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--csv",required=True)
    args=ap.parse_args()
    df=pd.read_csv(args.csv)
    q=df[df.operation.str.startswith("Q")].groupby(["DBMS","dataset_size","operation"])["elapsed_ms"].median().reset_index()
    ins=df[df.operation=="INSERT"].groupby(["DBMS","dataset_size"])["elapsed_ms"].median().reset_index()
    q.to_csv("query_latency_medians.csv",index=False)
    ins.to_csv("insertion_time_summary.csv",index=False)

    for op in sorted(q.operation.unique()):
        fig,ax=plt.subplots(figsize=(7.5,4.5))
        for db in sorted(q.DBMS.unique()):
            d=q[(q.operation==op)&(q.DBMS==db)].sort_values("dataset_size")
            ax.plot(d.dataset_size,d.elapsed_ms,marker="o",label=db)
        ax.set_title(f"{op}: Median Query Latency by Dataset Size")
        ax.set_xlabel("Dataset size (orders)")
        ax.set_ylabel("Median client-observed latency (ms)")
        ax.legend()
        ax.grid(True,alpha=.3)
        fig.tight_layout()
        fig.savefig(f"{op.lower()}_latency.png",dpi=300)
        plt.close(fig)

    fig,ax=plt.subplots(figsize=(7.5,4.5))
    for db in sorted(ins.DBMS.unique()):
        d=ins[ins.DBMS==db].sort_values("dataset_size")
        ax.plot(d.dataset_size,d.elapsed_ms,marker="o",label=db)
    ax.set_title("Median Data Insertion Time by Dataset Size")
    ax.set_xlabel("Dataset size (orders)")
    ax.set_ylabel("Insertion time (ms)")
    ax.legend()
    ax.grid(True,alpha=.3)
    fig.tight_layout()
    fig.savefig("insertion_time.png",dpi=300)
    plt.close(fig)
    print("Created query_latency_medians.csv, insertion_time_summary.csv and PNG graphs.")

if __name__=="__main__": main()

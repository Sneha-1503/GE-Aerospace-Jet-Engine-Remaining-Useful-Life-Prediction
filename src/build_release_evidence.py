"""Render the reconciliation and actual source history evidence."""
from pathlib import Path
import subprocess
import pandas as pd
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"docs/evidence"

def table_chart(headers,rows,title,note,path,height):
    fig,ax=plt.subplots(figsize=(12,height),layout="constrained")
    fig.patch.set_facecolor("#f4f7fa")
    ax.axis("off")
    ax.set_title(title,loc="left",fontweight="bold",fontsize=18,color="#112741",pad=18)
    table=ax.table(cellText=rows,colLabels=headers,cellLoc="left",colLoc="left",bbox=[0,.13,1,.80])
    table.auto_set_font_size(False);table.set_fontsize(10)
    for (y,x),cell in table.get_celld().items():
        cell.set_facecolor("#173653" if y==0 else "#ffffff" if y%2==0 else "#edf4f7")
        cell.set_edgecolor("#d1ddeb")
        cell.set_text_props(color="#ffffff" if y==0 else "#173653",weight="bold" if y==0 else "normal")
    ax.text(0,.033,note,fontsize=10,color="#4d647d")
    fig.savefig(path,dpi=150)
    plt.close(fig)

check=pd.read_csv(OUT/"w4_kpi_reconciliation.csv").query("threshold == 30")
rows=[]
for r in check.itertuples():
    rows.append([r.subset,f"{r.engines} / {r.sql_engines}",f"{r.flagged} / {r.sql_flagged}",
                 f"{r.mean_rul:.2f} / {r.sql_mean_rul:.2f}",f"{r.raw_rmse:.2f} / {r.sql_raw_rmse:.2f}"])
table_chart(["Subset","Monitored","Below 30","Mean RUL","Raw RMSE"],rows,
            "Dashboard KPI reconciliation at the default threshold",
            "Each cell compares the embedded/dashboard source with SQLite. RUL and RMSE are in flight cycles.",
            OUT/"w4_kpi_reconciliation.png",3.6)
if (ROOT/".git").exists():
    lines=subprocess.check_output(["git","log","--max-count=16","--format=%h%x09%s"],cwd=ROOT,text=True).splitlines()
    history=[line.split("\t",1) for line in lines]
    table_chart(["Commit","Integration change"],history,"Local release source history",
                "Captured from git log during final assembly. These commits do not represent four elapsed calendar weeks.",
                OUT/"w4_commits.png",8.6)

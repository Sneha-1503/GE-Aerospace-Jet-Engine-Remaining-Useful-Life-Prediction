"""Check embedded model tables, relationships, report bindings and four KPI calculations."""
import base64
import csv
import io
import json
from pathlib import Path
import zlib

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
pbi = ROOT / "dashboard/PowerBI"
report = pbi / "Fleet Health.Report/definition"
model = json.loads((pbi/"Fleet Health.SemanticModel/model.bim").read_text(encoding="utf-8"))["model"]
tables, definitions = {}, {}
for table in model["tables"]:
    name = table["name"]
    lines = table["partitions"][0]["source"]["expression"]
    start = lines.index("    Encoded = Text.Combine({") + 1
    finish = lines.index("    }),")
    packed = "".join(json.loads(x.strip().removesuffix(",")) for x in lines[start:finish])
    data = zlib.decompress(base64.b64decode(packed), wbits=-15).decode("utf-8")
    raw = list(csv.DictReader(io.StringIO(data)))
    tables[name] = raw
    cols = {c["name"] for c in table["columns"]}
    assert len(raw) > 0 and cols == set(raw[0])
    definitions[name] = {"Column": cols, "Measure": {m["name"] for m in table.get("measures",[])}}

for relation in model["relationships"]:
    left = {r[relation["fromColumn"]] for r in tables[relation["fromTable"]]}
    right_rows = [r[relation["toColumn"]] for r in tables[relation["toTable"]]]
    assert len(right_rows) == len(set(right_rows)) and left <= set(right_rows)

def check_binding(node):
    if isinstance(node,list):
        for item in node:
            check_binding(item)
    elif isinstance(node,dict):
        for key,value in node.items():
            if key in ("Column","Measure") and "Property" in value:
                entity = value["Expression"]["SourceRef"].get("Entity")
                if entity:
                    assert value["Property"] in definitions[entity][key],(entity,value["Property"])
            check_binding(value)

pages = json.loads((report/"pages/pages.json").read_text())["pageOrder"]
assert len(pages) == 3
for page in pages:
    for file in (report/"pages"/page).rglob("*.json"):
        check_binding(json.loads(file.read_text(encoding="utf-8")))
assert len(tables["Fleet"]) == 200
assert len(tables["History"]) == 29_692
assert len({r["Engine ID"] for r in tables["Fleet"]}) == 200

comparisons = pd.read_csv(ROOT/"docs/evidence/w4_kpi_reconciliation.csv")
fleet = pd.DataFrame(tables["Fleet"])
for name in ("Predicted RUL","Raw Error Squared","Capped Error Squared"):
    fleet[name] = pd.to_numeric(fleet[name])
for row in comparisons.itertuples():
    data = fleet if row.subset == "All" else fleet[fleet.Subset.eq(row.subset)]
    observed = [len(data),data["Predicted RUL"].lt(row.threshold).sum(),data["Predicted RUL"].mean(),
                np.sqrt(data["Capped Error Squared"].mean()),np.sqrt(data["Raw Error Squared"].mean())]
    np.testing.assert_allclose(observed,[row.engines,row.flagged,row.mean_rul,row.rmse,row.raw_rmse],rtol=1e-7)
print("Native model data, field bindings, relationships and all 12 KPI scenarios verified.")

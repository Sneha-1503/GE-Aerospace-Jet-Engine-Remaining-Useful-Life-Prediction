"""Create the offline browser preview from the reconciled dashboard snapshot."""
from pathlib import Path
root = Path(__file__).resolve().parents[1]
template = (root/"dashboard/preview_template.html").read_text(encoding="utf-8")
data = (root/"data/dashboard/dashboard_snapshot.json").read_text(encoding="utf-8")
(root/"dashboard/fleet_health_preview.html").write_text(template.replace("__SNAPSHOT__",data.replace("</","<\\/")),encoding="utf-8")

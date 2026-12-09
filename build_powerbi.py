"""Build the native Power BI Project (PBIP, PBIR report and TMSL semantic model)."""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import zlib
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
ITEM = SCHEMA + "item/report/"
DEF = ITEM + "definition/"
NAVY, MUTED, BG, ACCENT = "#122640", "#526780", "#EDF2F7", "#087F83"
PAGE_NAMES = ["Fleet Overview", "Degradation Analysis", "Priority Maintenance Queue"]


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def schema(path, **values):
    return {"$schema": path + "/schema.json", **values}


def model_table(name, frame, keys=(), sort_columns=None, measures=None):
    types = [("Int64.Type", "int64") if pd.api.types.is_integer_dtype(dtype)
             else ("type number", "double") if pd.api.types.is_numeric_dtype(dtype)
             else ("type text", "string") for dtype in frame.dtypes]
    cols = [{"name": col, "dataType": kind, "sourceColumn": col, "summarizeBy": "none"}
            for col, (_, kind) in zip(frame.columns, types, strict=True)]
    for column in cols:
        if column["name"] in keys:
            column["isKey"] = True
        if column["name"] in (sort_columns or {}):
            column["sortByColumn"] = sort_columns[column["name"]]
        if column["name"].endswith((" Order", " Squared")):
            column["isHidden"] = True
        if column["name"] in ("Predicted RUL", "Lower Band", "Upper Band", "S4 Change", "S11 Change", "S12 Change"):
            column["formatString"] = "0.00"
    # Embed compressed CSV in portable Power Query sources to avoid machine-specific paths.
    compression = zlib.compressobj(9, wbits=-15)
    csv = frame.to_csv(index=False, lineterminator="\n").encode("utf-8")
    payload = b64encode(compression.compress(csv) + compression.flush()).decode("ascii")
    chunks = [payload[i:i + 12000] for i in range(0, len(payload), 12000)]
    cast = ", ".join(f'{{"{col}", {m}}}' for col,(m,_) in zip(frame.columns, types, strict=True))
    expression = ["let", "    Encoded = Text.Combine({",
                  *["        " + json.dumps(chunk) + ("," if i < len(chunks)-1 else "") for i,chunk in enumerate(chunks)],
                  "    }),", '    Data = Binary.Decompress(Binary.FromText(Encoded, BinaryEncoding.Base64), Compression.Deflate),',
                  f'    Csv = Csv.Document(Data, [Delimiter=",", Columns={len(cols)}, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
                  '    Headers = Table.PromoteHeaders(Csv, [PromoteAllScalars=true]),',
                  f'    Typed = Table.TransformColumnTypes(Headers, {{{cast}}}, "en-US")',
                  "in", "    Typed"]
    tab = {"name": name, "columns": cols,
           "partitions": [{"name": name, "mode": "import", "source":{"type":"m","expression":expression}}]}
    if measures:
        tab["measures"] = [{"name": m, "expression": expression, "formatString": fmt}
                           for m, (expression,fmt) in measures.items()]
    return tab


def relation(source, column, target, dest):
    return {"name": f"{source}_{column}_{target}".replace(" ",""), "fromTable": source,
            "fromColumn": column, "toTable": target, "toColumn": dest, "crossFilteringBehavior": "oneDirection"}


def build_model(output, data):
    fleet = data["fleet"][["engine_id","subset","last_cycle","predicted_rul","rul_lower","rul_upper",
        "health_state_pred","health_order","priority","rul_bin","rul_bin_order",
        "model_error_sq","raw_error_sq","s4_trend","s11_trend","s12_trend"]].copy()
    state = pd.DataFrame({"Health State": ["Critical","Warning","Healthy"], "Health Order": [1,2,3]})
    fleet.columns = ["Engine ID","Subset","Last Cycle","Predicted RUL","Lower Band","Upper Band","Health State",
                     "Health Order","Priority","RUL Band","RUL Band Order","Capped Error Squared","Raw Error Squared",
                     "S4 Change","S11 Change","S12 Change"]
    hist = data["history"].copy()
    hist.columns = ["Engine ID","Cycle","Predicted RUL","S4","S11","S12"]
    cohort = data["cohorts"].copy()
    cohort.columns = ["Subset","Condition","Cycle Bin","Sensor","Mean Z","Engines"]
    imp = data["importance"][["subset","feature_label","mean_rmse_increase","component"]].copy()
    imp.columns = ["Subset","Feature","RMSE Increase","Component"]
    imp["Feature"] = imp["Feature"] + " / " + imp["Subset"]
    choices = list(range(5, 101, 5))
    count = ("DISTINCTCOUNT(Fleet[Engine ID])","0")
    measures = {
      "Engines monitored": count,
      "Threshold cycles": ("SELECTEDVALUE(Threshold[Cycles], 30)","0"),
      "Below threshold": ("VAR Limit = [Threshold cycles] RETURN COALESCE(CALCULATE(DISTINCTCOUNT(Fleet[Engine ID]), KEEPFILTERS(Fleet[Predicted RUL] < Limit)), 0)","0"),
      "Average RUL": ("AVERAGE(Fleet[Predicted RUL])","0.00"),
      "Model RMSE": ("SQRT(AVERAGE(Fleet[Raw Error Squared]))","0.00"),
      "Capped RMSE": ("SQRT(AVERAGE(Fleet[Capped Error Squared]))","0.00"),
      "Detail engine": ('SELECTEDVALUE(Fleet[Engine ID], "Select an engine from the queue")',""),
    }
    # A drillthrough of an above-threshold engine still shows the detail chart.
    measures["Queue visible"] = ('IF(SELECTEDVALUE(QueueMode[View], "Below threshold") = "Full fleet" || MIN(Fleet[Predicted RUL]) < [Threshold cycles], 1, 0)',"0")
    hist_measures = {k: (f"IF(HASONEVALUE(Fleet[Engine ID]), AVERAGE(History[{c}]))", "0.00")
                     for k,c in [("Engine RUL", "Predicted RUL"),("S4 z-score","S4"),("S11 z-score","S11"),("S12 z-score","S12")]}
    hist_measures["Engine RUL"] = ("IF(HASONEVALUE(Fleet[Engine ID]), AVERAGE(History[Predicted RUL]))","0.00")
    # Measures and columns here have unique names within each table.
    cohort_mean = ('VAR Signal = SELECTEDVALUE(SensorChoice[Sensor Label], "S11 • HPC static pressure") RETURN CALCULATE(DIVIDE(SUMX(Cohorts, Cohorts[Mean Z] * Cohorts[Engines]), SUM(Cohorts[Engines])), SensorChoice[Sensor Label] = Signal)',"0.00")
    tabs = [
      model_table("Fleet", fleet, keys=("Engine ID",), sort_columns={"RUL Band":"RUL Band Order"}, measures=measures),
      model_table("History", hist, measures=hist_measures),
      model_table("Cohorts", cohort, measures={"Mean sensor z-score":cohort_mean}),
      model_table("Importance", imp, measures={"Importance score":("AVERAGE(Importance[RMSE Increase])","0.00")}),
      model_table("Subsets", pd.DataFrame({"Subset":["FD001","FD003"]}), keys=("Subset",)),
      model_table("Health", state, keys=("Health State",), sort_columns={"Health State":"Health Order"}),
      model_table("Threshold", pd.DataFrame({"Cycles":choices, "Limit":[f"{v} cycles" for v in choices]}), sort_columns={"Limit":"Cycles"}),
      model_table("QueueMode", pd.DataFrame({"View":["Below threshold","Full fleet"]})),
      model_table("SensorChoice", pd.DataFrame({"Sensor Label":cohort.Sensor.drop_duplicates().tolist()}), keys=("Sensor Label",)),
    ]
    relationships = [relation("History","Engine ID","Fleet","Engine ID"),relation("Fleet","Subset","Subsets","Subset"),
                     relation("Fleet","Health State","Health","Health State"),
                     relation("Cohorts","Subset","Subsets","Subset"),relation("Importance","Subset","Subsets","Subset"),
                     relation("Cohorts","Sensor","SensorChoice","Sensor Label")]
    output.mkdir(parents=True, exist_ok=True)
    save(output/"definition.pbism", schema(SCHEMA+"item/semanticModel/definitionProperties/1.0.0",version="1.0",settings={}))
    save(output/"model.bim", {"name":"CMAPSS Fleet","compatibilityLevel":1600,
      "model":{"culture":"en-US","defaultPowerBIDataSourceVersion":"powerBI_V3",
          "sourceQueryCulture":"en-US","dataAccessOptions":{"legacyRedirects":True,"returnErrorValuesAsNull":True},
          "tables":tabs,"relationships":relationships}})


def identity(name):
    return sha256(name.encode()).hexdigest()[:20]


def field(table, column, kind="Column"):
    return {kind: {"Expression":{"SourceRef":{"Entity":table}}, "Property":column}}


def measure(table, column):
    return (table,column,"Measure")


def literal(value):
    return {"expr":{"Literal":{"Value":value}}}


def color(value):
    return {"solid":{"color":literal(f"'{value}'")}}


class Page:
    def __init__(self, output, title, subtitle):
        self.title = title
        self.name = identity(title)
        self.root = output/"pages"/self.name
        self.items = {}
        self.meta = schema(DEF+"page/2.0.0",name=self.name,displayName=title,displayOption="FitToPage",
            width=1440,height=810,objects={"background":[{"properties":{"color":color(BG),"transparency":literal("0D")}}]})
        self.text("heading", 24,15,1388,83, [(title,26,NAVY),(subtitle,11,MUTED)])
        self.text("source", 24,776,1388,28, [
            ("NASA PCoE C-MAPSS · Saxena, Goebel, Simon and Eklund (2008)   /   Week 3 model week3-v1   /   Simulation prototype",9,MUTED)])

    def add(self, name, visual_type, box, title=None, roles=None, sort=None, objects=None, filter_config=None):
        visual_id = identity(self.title + name)
        x,y,w,h = box
        i = len(self.items)
        visual = {"visualType":visual_type,"drillFilterOtherVisuals":True}
        if roles:
            def projection(ref):
                table, col, *kind = ref
                return {"field":field(table,col,*kind),"queryRef":f"{table}.{col}","nativeQueryRef":col,"active":True}
            query = {"queryState":{role:{"projections":[projection(ref) for ref in refs]} for role,refs in roles.items()}}
            if sort:
                ref,direction=sort
                query["sortDefinition"]={"sort":[{"field":field(*ref),"direction":direction}],"isDefaultSort":True}
            visual["query"]=query
        if objects:
            visual["objects"]=objects
        container = {"title":[{"properties":{"show":literal("true" if title else "false")}}]}
        if title:
            container["title"][0]["properties"].update({"text":literal("'"+title.replace("'","''")+"'"),
                                                       "fontSize":literal("13D"),"fontColor":color(NAVY)})
        if visual_type != "textbox":
            container["background"]=[{"properties":{"show":literal("true"),"color":color("#FFFFFF"),"transparency":literal("0D")}}]
        visual["visualContainerObjects"]=container
        result=schema(DEF+"visualContainer/2.7.0",name=visual_id,position={
            "x":x,"y":y,"z":i,"height":h,"width":w,"tabOrder":i},visual=visual)
        if filter_config:
            result["filterConfig"]=filter_config
        self.items[name]=result
        return visual_id

    def text(self,name,x,y,w,h,paragraphs):
        runs=[{"textRuns":[{"value":value,"textStyle":{"fontFamily":"Segoe UI","fontSize":f"{size}pt","color":ink}}]}
              for value,size,ink in paragraphs]
        self.add(name,"textbox",(x,y,w,h),objects={"general":[{"properties":{"paragraphs":runs}}]})

    def slicer(self,name,box,title,ref,single=False):
        objects={"data":[{"properties":{"mode":literal("'Dropdown'")}}],
                 "selection":[{"properties":{"singleSelect":literal("true" if single else "false")}}]}
        return self.add(name,"slicer",box,title,{"Values":[ref]},objects=objects)

    def chart(self,name,kind,box,title,x,y,series=None,direction="Ascending",sort_by_y=False):
        roles={"Category":[x],"Y":y}
        if series:
            roles["Series"]=[series]
        objects={"legend":[{"properties":{"show":literal("true")}}]} if series or len(y)>1 else None
        return self.add(name,kind,box,title,roles,(y[0] if sort_by_y else x,direction),objects=objects)

    def table(self,name,box,title,refs,config=None):
        return self.add(name,"tableEx",box,title,{"Values":refs},(refs[0],"Ascending"),filter_config=config)

    def finish(self):
        save(self.root/"page.json",self.meta)
        for item in self.items.values():
            save(self.root/"visuals"/item["name"]/"visual.json",item)


def report(output):
    d=output/"definition"
    save(output/"definition.pbir",schema(ITEM+"definitionProperties/2.0.0",version="4.0",
                                         datasetReference={"byPath":{"path":"../Fleet Health.SemanticModel"}}))
    save(d/"version.json",schema(DEF+"versionMetadata/1.0.0",version="2.0.0"))
    save(d/"report.json",schema(DEF+"report/3.0.0",themeCollection={},
        settings={"useStylableVisualContainerHeader":True,"useEnhancedTooltips":True}))
    one=Page(d,PAGE_NAMES[0],"Official FD001 and FD003 test engines at their last observed cycle. Model RMSE uses raw NASA RUL.")
    subset=("Subsets","Subset")
    engine=("Fleet","Engine ID")
    health=("Health","Health State")
    threshold=("Threshold","Limit")
    count=measure("Fleet","Engines monitored")
    score=measure("Importance","Importance score")
    for i,(key,title,ref,single) in enumerate([("subset","Subset",subset,False),("health","Predicted health at 30 / 75",health,False),
                                                ("limit","Critical threshold (default 30)",threshold,True)]):
        one.slicer(key,(24+i*284,110,268,68),title,ref,single)
    for i,(m,title) in enumerate([("Engines monitored","Fleet engines monitored"),("Below threshold","Engines below selected threshold"),
                                  ("Average RUL","Mean predicted RUL (cycles)"),("Model RMSE","Official RMSE vs raw RUL (cycles)")]):
        one.add("kpi"+str(i),"card",(24+i*352,192,336,104),title,{"Values":[measure("Fleet",m)]})
    one.chart("state","columnChart",(24,314,688,237),"Predicted health by subset",subset,[count],health)
    one.chart("bins","columnChart",(728,314,688,237),"Predicted RUL distribution (cycles)",("Fleet","RUL Band"),[count])
    one.table("lookup",(24,568,1392,195),"Engine lookup · Right-click an engine to drill through to the queue",
              [("Fleet","Priority"),engine,("Fleet","Subset"),("Fleet","Predicted RUL"),("Fleet","Health State")])

    two=Page(d,PAGE_NAMES[1],"Healthy >75 actual RUL, near failure <30. Training cohorts are averaged by engine in 25-cycle bins.")
    sensor=two.slicer("sensor",(24,108,389,68),"Sensor selector",("SensorChoice","Sensor Label"),True)
    two.slicer("subset",(428,108,260,68),"Subset",subset,False)
    two.add("cap","card",(1055,105,361,74),"Capped endpoint RMSE (cycles)",{"Values":[measure("Fleet","Capped RMSE")]})
    # The DAX series uses S11 when the selection is cleared.
    two.chart("cohort","lineChart",(24,195,815,538),"Mean smoothed sensor z-score by flight cycle",
              ("Cohorts","Cycle Bin"),[measure("Cohorts","Mean sensor z-score")],("Cohorts","Condition"))
    two.chart("importance","barChart",(856,195,560,538),"Held-out permutation importance (RMSE increase)",
              ("Importance","Feature"),[score],direction="Descending",sort_by_y=True)
    two.text("method",24,740,1370,26,[("Cycle bins with fewer than five engines per subset and cohort are omitted.",9,MUTED)])

    three=Page(d,PAGE_NAMES[2],"Ranked by lowest predicted RUL. Select a row or engine to inspect its flight-cycle history.")
    s=three.slicer("subset",(24,110,190,68),"Subset",subset)
    a=three.slicer("limit",(230,110,250,68),"Critical threshold (default 30)",threshold,True)
    b=three.slicer("scope",(496,110,200,68),"Queue view",("QueueMode","View"),True)
    selector=three.slicer("engine",(712,110,355,68),"Engine detail selector",engine,True)
    three.add("count","card",(1085,110,331,68),"Engines below selected threshold",{"Values":[measure("Fleet","Below threshold")]})
    engine_expr=field(*engine)
    three.meta["filterConfig"]={"filters":[{"name":"EngineDrillthrough","field":engine_expr,"type":"Categorical","howCreated":"Drillthrough"}]}
    three.meta["pageBinding"]={"name":"EngineDetails","type":"Drillthrough","parameters":[
                 {"name":"Engine","boundFilter":"EngineDrillthrough","fieldExpr":engine_expr}],"acceptsFilterContext":"None"}
    advanced_filter={"filters":[{"name":identity("Queue visible"),"type":"Advanced",
        "field":field("Fleet","Queue visible","Measure"),"filter":{"Version":2,
        "From":[{"Name":"f","Entity":"Fleet","Type":0}],"Where":[{"Condition":{"Comparison":{"ComparisonKind":0,
            "Left":{"Measure":{"Expression":{"SourceRef":{"Source":"f"}},"Property":"Queue visible"}},
            "Right":{"Literal":{"Value":"1L"}}}}}]}}]}
    queue=three.table("queue",(24,200,784,470),"Priority queue · Bands reflect historical validation residuals",
        [("Fleet","Priority"),engine,("Fleet","Predicted RUL"),("Fleet","Health State"),
         ("Fleet","Lower Band"),("Fleet","Upper Band"),("Fleet","S4 Change"),("Fleet","S11 Change")],advanced_filter)
    three.add("detail","card",(824,200,592,68),"Selected engine",{"Values":[measure("Fleet","Detail engine")]})
    h1=three.chart("rul","lineChart",(824,282,592,203),"Predicted RUL through observed flights (cycles)",
                   ("History","Cycle"),[measure("History","Engine RUL")])
    h2=three.chart("signals","lineChart",(824,500,592,215),"Smoothed sensor z-scores through observed flights",
                  ("History","Cycle"),[measure("History",name) for name in ("S4 z-score","S11 z-score","S12 z-score")])
    three.text("notes",24,683,784,78,[("Sensor change is the latest smoothed z-score minus the earliest of the last 10 observed readings. Health labels retain fixed 30 / 75 cutoffs. The queue uses the selected threshold.",10,MUTED)])
    three.add("back","actionButton",(1292,24,124,48),"Back")
    three.items["back"]["visual"]["visualContainerObjects"]["visualLink"] = [
        {"properties":{"show":literal("true"),"type":literal("'Back'")}}]
    three.meta["visualInteractions"]=[{"source":queue,"target":h,"type":"DataFilter"} for h in (h1,h2)]
    for page in (one,two,three):
        page.finish()
    save(d/"pages/pages.json",schema(DEF+"pagesMetadata/1.0.0",pageOrder=[one.name,two.name,three.name],activePageName=one.name))


def main(root=ROOT):
    folder=root/"dashboard/PowerBI"
    folder.mkdir(parents=True,exist_ok=True)
    frames={name:pd.read_csv(root/"data/dashboard"/f"{name}.csv") for name in ("fleet","history","cohorts","importance")}
    build_model(folder/"Fleet Health.SemanticModel",frames)
    report(folder/"Fleet Health.Report")
    save(folder/"Fleet Health.pbip",schema(SCHEMA+"pbip/pbipProperties/1.0.0",version="1.0",
        artifacts=[{"report":{"path":"Fleet Health.Report"}}],settings={"enableAutoRecovery":True}))


if __name__ == "__main__":
    main()

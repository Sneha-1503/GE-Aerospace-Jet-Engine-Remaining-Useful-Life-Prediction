"""Render the twelve-slide final presentation as a presentation-sized PDF."""
from pathlib import Path
from math import sqrt
from PIL import Image
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT=Path(__file__).resolve().parents[1]
for name,file in (("Sans","LiberationSans-Regular.ttf"),("Bold","LiberationSans-Bold.ttf")):
    pdfmetrics.registerFont(TTFont(name,f"/usr/share/fonts/truetype/liberation/{file}"))
W,H=960,540
NAVY="#112741"; INK="#162d48"; MUTED="#4d647d"; TEAL="#087b80"; ORANGE="#ab482d"; BG="#f4f7fa"; LINE="#cddce7"; WHITE="#ffffff"
c=canvas.Canvas(str(ROOT/"docs/final_presentation.pdf"),pagesize=(W,H),pageCompression=1)
c.setTitle("Forecasting Remaining Useful Life in Simulated Turbofan Engines")
c.setAuthor("C-MAPSS internship project")


def rect(x,y,w,h,fill):
    c.setFillColor(colors.HexColor(fill)); c.rect(x,H-y-h,w,h,fill=1,stroke=0)


def text(x,y,content,pt=18,ink=INK,font="Sans"):
    c.setFont(font,pt); c.setFillColor(colors.HexColor(ink)); c.drawString(x,H-y-pt,content)


def wrap(t,width,pt,font):
    lines=[]; line=""
    for word in t.split():
        nxt=(line+" "+word).strip()
        if pdfmetrics.stringWidth(nxt,font,pt)>width and line:
            lines.append(line); line=word
        else: line=nxt
    return lines+[line]


def para(x,y,w,content,pt=17,ink=MUTED,font="Sans",lead=None):
    lead=lead or pt*1.34
    for i,line in enumerate(wrap(content,w,pt,font)):
        text(x,y+i*lead,line,pt,ink,font)
    return y+len(wrap(content,w,pt,font))*lead


def photo(name,x,y,w,h):
    p=ROOT/name
    with Image.open(p) as image:
        iw,ih=image.size
    scale=min(w/iw,h/ih)
    dx,dy=iw*scale,ih*scale
    c.drawImage(ImageReader(str(p)),x+(w-dx)*.5,H-y-dy,dx,dy,mask="auto")


def layout(number,title,subtitle,section="C-MAPSS PROJECT"):
    rect(0,0,W,H,BG);rect(0,0,9,H,TEAL)
    text(43,24,section,10,TEAL,"Bold")
    assert pdfmetrics.stringWidth(title,"Bold",32)<875,title
    text(43,50,title,32,INK,"Bold")
    if subtitle: para(44,96,873,subtitle,15)
    rect(43,505,874,1,LINE)
    text(44,513,"NASA PCoE C-MAPSS / Saxena, Goebel, Simon and Eklund (2008)",10,MUTED)
    text(867,513,f"{number:02d} / 12",10,MUTED,"Bold")


def finish():
    c.showPage()


def feature(x,y,w,title,body):
    text(x,y,title,20,INK,"Bold")
    return para(x,y+33,w,body,17)


def table(x,y,widths,headers,rows):
    xx=x
    for w,header in zip(widths,headers):
        rect(xx,y,w,43,NAVY);text(xx+11,y+11,header,13,WHITE,"Bold");xx+=w
    yy=y+43
    for i,values in enumerate(rows):
        xx=x
        for w,v in zip(widths,values):
            rect(xx,yy,w,44,"#e8f1f5" if i%2==0 else WHITE);text(xx+11,yy+10,str(v),17,INK,"Bold" if i%2 else "Sans");xx+=w
        yy+=44


rect(0,0,W,H,NAVY)
rect(58,84,8,274,"#2eb6b5")
text(92,84,"DATA ANALYTICS INTERNSHIP",13,"#92cbd5","Bold")
text(92,133,"Forecasting remaining",53,WHITE,"Bold")
text(92,196,"useful life",53,WHITE,"Bold")
para(94,279,610,"A simulated turbofan fleet benchmark and an interactive maintenance queue",24,"#c0d1e1")
text(94,408,"NASA C-MAPSS  /  FD001 and FD003  /  Project release v1.0",15,"#9fc3d4")
text(94,445,"9 December 2026",13,"#c4d4e2")
finish()

layout(2,"Boosted trees cut test error by 26–33%",
       "Both fitted models met the minimum acceptance benchmarks on the official engine endpoints.")
for x,n,lab in [(46,"11.22","FD001 RMSE, cycles"),(321,"10.76","FD003 RMSE, cycles"),(596,"44","Engines flagged at 30 cycles")]:
    text(x,176,n,53,TEAL,"Bold"); text(x,251,lab,18,INK,"Bold")
para(45,320,823,"The queue ranks simulated test engines at their latest observation. Its threshold can be changed to review how inspection volume would shift.",21)
finish()

layout(3,"Four subsets support the workflow",
       "All data are simulated. The modeling and dashboard use the two single-condition subsets.")
table(44,145,[202,177,180,314],["Subset","Train engines","Test engines","Use in this project"],
      [("FD001","100","100","Model, evaluate, visualize"),("FD002","260","259","Clean and store"),("FD003","100","100","Model, evaluate, visualize"),("FD004","249","248","Clean and store")])
para(45,386,870,"The downloaded FD004 files contain 249 train / 248 test engines. They take precedence over the swapped counts in the bundled documentation.",16)
finish()

layout(4,"Features use only observations available so far",
       "Trailing averages preserve cycle order and avoid borrowing observations from the future.")
feature(45,165,385,"Clean and label","Screen flatline channels, smooth within each engine, calculate last failure cycle minus current cycle, then cap the training target at 125.")
feature(498,165,385,"Transform and store","Normalize FD002 and FD004 by operating condition for the data layer. Generate past-only rolling, lag, and sensor-drift features in SQLite and Python.")
feature(45,342,850,"Why the window matters","A 10-cycle trailing average reduced median cycle-to-cycle variation by about 91% in the Week 1 comparison, with less lag than the 20-cycle option.")
finish()

layout(5,"Validation keeps engines separate",
       "Hold out entire engines throughout development and reserve NASA test labels for final scoring.")
steps=[("80","Development engines","Five engine-grouped folds"),("20","Holdout engines","Select at partial-history endpoints"),("100","Official test engines","Score the last observed cycle")]
for i,(n,name,d) in enumerate(steps):
    x=45+i*296
    text(x,171,n,52,TEAL,"Bold");text(x,244,name,20,INK,"Bold");para(x,280,272,d,16)
para(45,380,850,"Counts apply per subset. After model selection, refit the champion with all 100 official training engines, then score the separate test set.",19)
finish()

layout(6,"Boosted trees beat the Ridge baseline",
       "Official endpoint comparison against capped RUL. Error units are flight cycles.")
table(44,143,[112,241,134,132,103,151],["Subset","Candidate","RMSE","MAE","R²","NASA score"],
      [("FD001","Ridge","15.22","12.59","0.856","347.2"),("FD001","Hist. gradient boosting","11.22","8.14","0.922","186.8"),
       ("FD003","Ridge","16.03","13.22","0.833","459.0"),("FD003","Hist. gradient boosting","10.76","7.48","0.925","208.9")])
para(45,389,863,"Improvements were 26.2% and 32.9%. FD001 met the 20% minimum and fell short of the 30% stretch target.",17)
finish()

layout(7,"Pressure change leads the feature ranking",
       "Permutation importance measured on held-out training engines.")
photo("docs/evidence/w3_importance.png",40,137,615,339)
feature(668,171,245,"S11 / Ps30","The change in HPC outlet static pressure from the early-life baseline is the strongest signal in both subsets.")
feature(668,321,245,"S4 / T50","LPT outlet temperature change adds signal alongside observed flight cycle.")
finish()

layout(8,"Near-failure errors are about three cycles",
       "Champion estimates are compared against capped NASA RUL, one official endpoint per engine.")
photo("docs/evidence/w3_pred_vs_actual.png",40,137,550,347)
feature(620,161,294,"Actual RUL below 30","FD001 MAE was 2.89 cycles across 25 engines. FD003 MAE was 3.00 cycles across 20.")
feature(620,324,294,"Late estimates","Across each full test subset, 5% and 6% of engines were overestimated by more than 20 cycles.")
finish()

layout(9,"Fleet overview shows current exposure",
       "Read the four reconciled KPIs, then filter by subset, predicted health or threshold.")
photo("dashboard/screenshots/w4_page1.png",44,134,623,358)
feature(703,166,210,"200 monitored","44 simulated test engines fall below the default 30-cycle review threshold.")
feature(703,311,210,"75.30 mean RUL","The raw-reference RMSE is 12.50 cycles. The capped-reference RMSE is 10.99.")
finish()

layout(10,"Sensor traces show how degradation evolves",
        "The browser preview shows the same training cohort data and held-out importance used in Power BI.")
photo("dashboard/screenshots/w4_page2.png",45,139,675,335)
feature(741,163,174,"Compare by sensor","Choose S4, S11 or S12 to compare healthy and near-failure training cycles.")
para(741,320,175,"Each point represents an engine-weighted 25-cycle bin.",16)
finish()

layout(11,"Review the lowest-RUL engines first",
        "Adjust the queue threshold, then select an engine to inspect its history.")
photo("dashboard/screenshots/w4_queue_filtered.png",42,136,680,342)
feature(747,162,165,"Review a subset","This view shows FD003 below 20 cycles, with a selected engine’s RUL and sensor traces.")
para(747,346,165,"Bands reflect past validation errors and have no calibrated engine-specific coverage.",15)
finish()

layout(12,"Keep the decision within simulation scope",
        "The prototype demonstrates fleet screening and reproducible model evaluation.")
feature(44,165,383,"Limitations","Only two simulated subsets were modeled. The 125-cycle cap compresses early-life differences. The test errors do not establish real-fleet reliability.")
feature(492,165,389,"Next validation","Measure calibration and late-error trade-offs on independently sourced operating regimes before considering deployment.")
para(45,397,865,"Review question: how much does the inspection workload change when the threshold moves from 30 to 20 cycles?",20,TEAL,"Bold")
finish()
c.save()

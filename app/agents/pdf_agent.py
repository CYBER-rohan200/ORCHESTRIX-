"""Performance reports use only the selected student's dated records."""
from datetime import date
from io import BytesIO
from pathlib import Path
from statistics import mean
from uuid import uuid4

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import simpleSplit

from app.services.hub_data import load, summarize, percent, warnings

INK, BLUE, GREEN, ORANGE, MUTED, PALE = "#152947","#3848BD","#087769","#B04A28","#506681","#EFF3FA"


def report(student):
    out = BytesIO()
    c = canvas.Canvas(out, pagesize=A4)
    w,h = A4
    c.setTitle("ORCHESTRIX | Student performance")
    s = summarize(student)
    days, results = s["days"], s["results"]
    ordered = sorted(s["subjects"].items(),key=lambda pair:-pair[1])

    def box(x,y,width,height,color=PALE,radius=6):
        c.setFillColor(HexColor(color))
        c.roundRect(x,h-y-height,width,height,radius,fill=1,stroke=0)

    def text(x,y,value,size=10,color=INK,bold=False,width=None):
        font = "Helvetica-Bold" if bold else "Helvetica"
        c.setFont(font,size)
        c.setFillColor(HexColor(color))
        value = str(value).replace("\n"," ")
        if width and c.stringWidth(value,font,size)>width:
            while value and c.stringWidth(value+"...",font,size)>width:
                value = value[:-1]
            value += "..."
        c.drawString(x,h-y,value)

    def note(y,body):
        for i,line in enumerate(simpleSplit(body,"Helvetica",11,499)[:4]):
            text(46,y+15*i,line,11,MUTED)

    def header(title):
        box(0,0,w,106,INK,0)
        text(44,32,"ORCHESTRIX    /    ACADEMIC REVIEW",10,"#A4DEDD",True)
        text(440,32,date.today().isoformat(),10,"#FFFFFF")
        text(44,65,title,22,"#FFFFFF",True)
        text(44,87,student["name"]+"    /    ID "+str(student["id"])+"    /    School "+str(student["school_id"] or "—"),11,"#C8D6ED",False,510)

    def footer():
        box(44,789,507,1,"#D9E2EE",0)
        text(44,809,"Private student record    /    All recorded dates    /    ORCHESTRIX AI",9,MUTED)
        text(495,809,"Page "+str(c.getPageNumber()),9,MUTED,True)
        c.showPage()

    def bars(items,y):
        for i,(name,value) in enumerate(items):
            top = y+i*27
            text(46,top+10,name,10,INK,True,150)
            box(203,top,276,11)
            if value:
                box(203,top,276*min(100,max(0,value))/100,11,BLUE if value>=40 else ORANGE,2)
            text(493,top+10,percent(value),10,INK,True)

    header("Performance overview")
    for i,(label,value,count) in enumerate([
        ("AVERAGE MARK",percent(s["marks"]),f"{len(results)} assessments"),
        ("ATTENDANCE",percent(s["attendance"]),f"{len(days)} recorded days"),
        ("SUBJECTS",len(ordered),"With graded work")]):
        x=44+173*i
        box(x,127,161,86)
        text(x+12,148,label,9,MUTED,True)
        text(x+12,177,value,19,BLUE,True)
        text(x+12,198,count,10,MUTED)
    text(45,248,"Subject averages",16,INK,True)
    text(45,267,"Each bar shows the mean score out of 100. Each assessment has equal weight.",10,MUTED)
    if not ordered:
        note(304,"No graded assessments yet. Add marks to establish a baseline.")
    bars(ordered[:7],290)
    if len(ordered)>7:
        text(46,494,"Remaining subjects continue after the attendance review.",10,MUTED)
    text(45,531,"What the scores show",16,INK,True)
    if len(ordered)>1 and ordered[0][1]!=ordered[-1][1]:
        best,low=ordered[0],ordered[-1]
        note(556,f"{best[0][:35]} leads at {percent(best[1])}. {low[0][:35]} averages {percent(low[1])}, a gap of {best[1]-low[1]:.1f} percentage points. Compare the tasks before assuming they were equally difficult.")
    elif ordered:
        note(556,"There is no measurable gap between subjects in this sample. Review individual mistakes before setting a priority.")
    else:
        note(556,"Missing results are excluded. They are not counted as zero.")
    box(44,621,507,140,"#E8F6F2")
    text(57,647,"Next study session",14,GREEN,True)
    target=ordered[-1][0][:32] if ordered else "a current subject"
    for i,step in enumerate([f"Choose one recent exercise in {target}. Identify the first difficult step.",
                            "Work through two similar problems without notes, then check each answer.",
                            "Repeat one problem in seven days and compare accuracy with today's work."]):
        text(58,675+i*29,str(i+1)+".   "+step,10,INK,False,480)
    footer()

    header("Attendance and recent work")
    text(45,144,"Attendance breakdown",16,INK,True)
    x=45
    box(x,165,505,20)
    for i,(k,color) in enumerate([("present",GREEN),("late",BLUE),("absent",ORANGE)]):
        length=505*s[k]/max(1,len(days))
        if length:
            box(x,165,length,20,color,0)
        x+=length
        text(45+i*166,208,k.title()+"   "+str(s[k]),11,color,True)
    note(236,(f"From {days[0]['date']} to {days[-1]['date']}, the student attended {s['present']+s['late']} of {len(days)} recorded days ({percent(s['attendance'])}). Late arrivals count as attended. Unrecorded dates are excluded." if days else "There are no attendance records. Attendance cannot be assessed yet."))
    text(45,306,"Recent assessments",16,INK,True)
    text(45,326,"Latest six grades, newest first. Different subjects may test different skills.",10,MUTED)
    bars([((r["submission_date"] or "")[:10]+"   "+(r["subject"] or "Other"),r["marks"]) for r in results[-6:][::-1]],348)
    if not results:
        note(361,"No assessments to display.")
    text(45,539,"Change over time",16,INK,True)
    n=min(10,len(days)//2)
    if n:
        rate=lambda group:100*sum(d["status"] in ("PRESENT","LATE") for d in group)/len(group)
        a,b=rate(days[-2*n:-n]),rate(days[-n:])
        note(564,f"Attendance was {a:.1f}% in the preceding {n} recorded days and {b:.1f}% in the latest {n}. That is a change of {b-a:+.1f} percentage points. Short windows can vary substantially.")
    else:
        note(564,"At least two attendance dates are needed to compare periods.")
    text(45,638,"Follow-up",16,INK,True)
    issues=warnings(s)
    note(663," ".join(issues) or ("Neither review threshold was crossed." if days and results else "More data is needed for a full review."))
    note(709,("Discuss missed sessions and arrange catch-up work with the teacher." if s["attendance"] is not None and s["attendance"]<75 else "Check progress again after the next assessment.")+" The app flags attendance below 75% or average marks below 40%. These are review prompts, not predictions.")
    footer()
    for start in range(7,len(ordered),21):
        header("Subject averages continued")
        bars(ordered[start:start+21],153)
        footer()
    c.save()
    return out.getvalue()


def generate_pdf(student_id:int):
    path=Path("pdfs") / ("report-"+uuid4().hex+".pdf")
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(report(load(student_id)[student_id]))
    return path.as_posix()


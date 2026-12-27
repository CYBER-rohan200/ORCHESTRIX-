import re
from functools import lru_cache
from io import BytesIO

@lru_cache(maxsize=1)
def examples():
    from sklearn.feature_extraction.text import TfidfVectorizer
    phrases={
        'attendance':['days in class','days away from school','how often did they come to school','how many classes attended','attendance percentage','absences','classes skipped','presence record'],
        'marks':['exam performance','marksheet','test scores','grades by subject','academic results','how much did he score','subject wise breakdown','how did she score'],
        'summary':['progress report','performance overview','report card','student profile','full details','summary','academic review','how is the student doing'],
        'study':['study plan','how can they improve','needs practice','what to work on','weak areas','recommendations']
    }
    pairs=[(k,s) for k,v in phrases.items() for s in v]
    vec=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5))
    return pairs,vec,vec.fit_transform([s for _,s in pairs])

def intent(text):
    q=text.casefold()
    pdf=bool(re.search(r'\bp[\s.]*d[\s.]*f\b|report card|downloadable|as (?:a )?(?:file|document)|attach(?:ment)?\b',q))
    if re.search(r'\b(?:no|without|not a|do not send|don.t send)\s+(?:a )?pdf|text only|plain text',q):
        pdf=False
    att=bool(re.search(r'attend|attand|absen|present|days off|late\b|missed',q))
    marks=bool(re.search(r'mark|score|grade|exam|subject|result|test\b',q))
    if (att and marks) or re.search(r'summary|overall|report card|full report|progress report',q):
        topic='summary'
    elif att or marks:
        topic='attendance' if att else 'marks'
    else:
        topic='summary' if pdf else ''
        try:
            pairs,vec,matrix=examples()
            scores=(matrix@vec.transform([q]).T).toarray().ravel()
            if scores.max()>.45:
                topic=pairs[scores.argmax()][0]
        except ImportError:
            pass
    return pdf,topic

def document(title,lines):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.utils import simpleSplit
    buf=BytesIO()
    pdf=Canvas(buf,pagesize=(595,842))
    pdf.setTitle('ORCHESTRIX | '+title)
    def header():
        pdf.setFillColorRGB(.04,.09,.19)
        pdf.rect(0,720,595,122,fill=1,stroke=0)
        pdf.setFillColorRGB(.52,.91,1)
        pdf.setFont('Helvetica-Bold',12)
        pdf.drawString(36,798,'ORCHESTRIX    /    PRIVATE STUDENT RECORD')
        pdf.setFillColorRGB(1,1,1)
        pdf.setFont('Helvetica-Bold',21)
        pdf.drawString(36,750,title)
        pdf.setFillColorRGB(.11,.19,.33)
        pdf.setFont('Helvetica',12)
        return 680
    y=header()
    for line in lines:
        for part in simpleSplit(line,'Helvetica',12,515):
            if y<54:
                pdf.showPage()
                y=header()
            pdf.drawString(36,y,part)
            y-=21
        y-=7
    pdf.save()
    return buf.getvalue()

def student_reply(student,question,answer):
    pdf,topic=intent(question)
    text=answer(student,question+' '+topic)
    if not pdf:
        return text
    from app.agents.pdf_agent import report
    dated=re.search(r'today|yesterday|this month|this week|last week|last \d+ days',question,re.I)
    if topic=='summary' and not dated:
        return report(student)
    return document(topic.title()+' report',text.splitlines())

def deliver(reply,client,number,recipient,approved):
    args={'from_':number,'to':recipient}
    if isinstance(reply,bytes):
        from whatsapp_service import publish_pdf
        args['media_url']=[publish_pdf(reply)]
    else:
        args['body']=reply
    if approved()!=recipient:
        return None
    return client.messages.create(**args)


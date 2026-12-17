"""Draw a monochrome, vector schematic for the worked example."""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import Color, black, white

out = Path(__file__).with_name('worked_example.pdf')
c = canvas.Canvas(str(out), pagesize=(346, 176))
c.setTitle('Worked example: monitoring availability')
c.setLineWidth(.7)
light = Color(.95,.95,.95)

def box(x,y,w,h,lines,fill=white,dashed=False):
    c.setFillColor(fill); c.setStrokeColor(black)
    if dashed: c.setDash(3,2)
    c.rect(x,y,w,h,stroke=1,fill=1); c.setDash()
    c.setFillColor(black)
    for i,(text,font,size) in enumerate(lines):
        c.setFont(font,size); c.drawCentredString(x+w/2, y+h/2+(len(lines)-1)*5-i*10-3,text)

def line(*points):
    p=c.beginPath();p.moveTo(*points[0])
    for xy in points[1:]:p.lineTo(*xy)
    c.drawPath(p)

# Connections represent hasRoute / requiresAsset, not packet flows.
line((173,151),(173,143),(87,143),(87,135));line((173,143),(259,143),(259,135))
line((87,113),(87,103),(57,103),(57,94));line((87,103),(150,103),(150,94))
line((259,113),(259,103),(289,103),(289,94));line((259,103),(196,103),(196,94))
box(102,151,142,19,[('Remote monitoring (OR)','Helvetica-Bold',9)],light)
box(32,113,110,22,[('Route 1 (AND): blocked','Helvetica',8.5)])
box(204,113,110,22,[('Route 2 (AND): unresolved','Helvetica',8.5)])
box(8,62,98,32,[('Primary sensor','Helvetica',9),('Removed (0)','Helvetica-Bold',8.5)],light)
box(124,62,98,32,[('Shared gateway','Helvetica',9),('Available (1)','Helvetica-Bold',8.5)])
box(240,62,98,32,[('Backup sensor','Helvetica',9),('Unknown (?)','Helvetica-Bold',8.5)],white,True)
# Trace integrated as separate panel, no color dependency.
c.setStrokeColor(black); c.setFillColor(light); c.rect(8,5,330,48,fill=1,stroke=1)
c.setFillColor(black);c.setFont('Helvetica-Bold',9);c.drawString(16,41,'Evidence trace: UNDETERMINED')
c.setFont('Helvetica',8.5); c.drawString(16,29,'Lower and upper outcomes: 0 and 1 (backup sensor = 0 or 1).')
c.drawString(16,17,'Evidence request: establish backup sensor availability.')
c.showPage();c.save()

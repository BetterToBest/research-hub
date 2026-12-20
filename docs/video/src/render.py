import json, math, re, sys, subprocess
from PIL import Image, ImageDraw, ImageFont
W,H,S=1280,720,2   # output size, supersample
FPS=24
BG1=(20,24,40); BG2=(34,30,52)
INK=(240,234,222); MUTE=(160,156,170)
GOLD=(226,176,92); TEAL=(88,196,190); ROSE=(226,120,120); BLUE=(120,150,235); GREEN=(130,200,140); VIOLET=(170,130,220)
F="/usr/share/fonts/truetype/dejavu/"
def font(sz,b=False): return ImageFont.truetype(F+("DejaVuSans-Bold.ttf" if b else "DejaVuSans.ttf"),int(sz*S))
sc=json.load(open('scenes.json'))
def words(t): return len(t.split())
import os
TIM=json.load(open('timing.json')) if os.path.exists('timing.json') else None
LEAD,GAP,TAIL=0.7,0.45,1.3
def sdur(s,i=None):
    if TIM and i is not None: return LEAD+sum(x['dur'] for x in TIM[i])+GAP*(len(TIM[i])-1)+TAIL
    return max(4,round(words(s['narration'])/2.33))+1.5
durs=[sdur(s,i) for i,s in enumerate(sc)]
starts=[0]
for d in durs: starts.append(starts[-1]+d)
TOTAL=starts[-1]
def ease(x): x=min(1,max(0,x)); return x*x*(3-2*x)
def seg(t,a,b): return ease((t-a)/(b-a))
def mix(c1,c2,k): return tuple(int(c1[i]+(c2[i]-c1[i])*k) for i in range(3))
def sentences(n): return [x.strip() for x in re.split(r'(?<=[.:?!])\s+|\n+',n) if x.strip()]
def caps(i):
    if TIM:
        t=starts[i]+LEAD; out=[]
        for x in TIM[i]: out.append((t,t+x['dur'],x['text'])); t+=x['dur']+GAP
        return out
    ss=sentences(sc[i]['narration']); tot=sum(len(x) for x in ss); t=starts[i]+0.4; avail=durs[i]-1.0; out=[]
    for x in ss:
        d=avail*len(x)/tot; out.append((t,t+d,x)); t+=d
    return out
CAPS=[c for i in range(len(sc)) for c in caps(i)]
_bg=None
def bg():
    global _bg
    if _bg is None:
        im=Image.new('RGB',(W*S,H*S)); d=ImageDraw.Draw(im)
        for y in range(0,H*S,4): d.rectangle([0,y,W*S,y+4],fill=mix(BG1,BG2,y/(H*S)))
        _bg=im
    return _bg.copy()
def P(x,y): return (x*S,y*S)
def circ(d,x,y,r,fill=None,outline=None,w=2):
    d.ellipse([ (x-r)*S,(y-r)*S,(x+r)*S,(y+r)*S ],fill=fill,outline=outline,width=int(w*S))
def rect(d,x,y,w,h,fill=None,outline=None,wd=2,r=8):
    d.rounded_rectangle([x*S,y*S,(x+w)*S,(y+h)*S],radius=r*S,fill=fill,outline=outline,width=int(wd*S))
def text(d,x,y,s,sz,col=INK,b=False,anchor='mm',alpha=1.0,bgc=None):
    c=mix(bgc or (28,27,46),col,alpha) if alpha<1 else col
    d.text((x*S,y*S),s,font=font(sz,b),fill=c,anchor=anchor)
def gear(d,cx,cy,r,teeth,rot,col):
    pts=[]
    for k in range(teeth*4):
        a=rot+k*2*math.pi/(teeth*4); rr=r*1.18 if k%4 in (0,1) else r
        pts.append(((cx+rr*math.cos(a))*S,(cy+rr*math.sin(a))*S))
    d.polygon(pts,fill=col); circ(d,cx,cy,r*0.45,fill=(28,27,46))
def arrow(d,x1,y1,x2,y2,col,w=3,p=1.0):
    x2=x1+(x2-x1)*p; y2=y1+(y2-y1)*p
    d.line([P(x1,y1),P(x2,y2)],fill=col,width=int(w*S))
    if p>0.95:
        a=math.atan2(y2-y1,x2-x1)
        d.polygon([P(x2,y2),P(x2-12*math.cos(a-0.4),y2-12*math.sin(a-0.4)),P(x2-12*math.cos(a+0.4),y2-12*math.sin(a+0.4))],fill=col)
LAYERS=[("Economy","CCO",GOLD),("Assets","PTF",TEAL),("Housing","PTH",GREEN),("Space","SZH",BLUE),("Democracy","CIP",VIOLET)]
def building(d,t,x0=640,w=520,top=150,base=500,labels=True,pulse=-1):
    # floor
    rect(d,x0-w/2-30,base,w+60,50,fill=(70,66,86),r=6)
    text(d,x0,base+25,"Guaranteed basics",22,INK,True)
    n=len(LAYERS); lh=(base-top)/n-8
    for i,(nm,ab,c) in enumerate(LAYERS):
        k=seg(t,0.15+i*0.14,0.3+i*0.14)
        if k<=0: continue
        y=base-(i+1)*(lh+8)+ (1-k)*40
        rect(d,x0-w/2,y,w,lh,fill=mix((28,27,46),mix(c,(255,255,255),0.35 if i==pulse else 0),0.85*k),r=8)
        if labels: text(d,x0,y+lh/2,f"{nm}  ({ab})",22,(20,20,30),True,alpha=k,bgc=c)
    return base,top,lh
def sc_gears(d,t):
    xs=[360,640,920]; names=["Enough to\nlive on","Work that\nmeans something","A fair say"]; cols=[ROSE,GOLD,BLUE]
    join=seg(t,0.72,0.92)
    for i,x in enumerate(xs):
        off=(i-1)*(1-join)*110
        cx=640+(x-640)*(0.62+0.38*(1-join))+off*0; cy=330+(1-join)*(-30 if i!=1 else 30)
        r=70
        rot=(t*(1.0 if i%2==0 else -1.0))*(0.6+0.4*join)*(1 if i!=1 else -1)
        cxm=640+(i-1)*(r*2.36) if join>0 else cx
        cxx=cx+(cxm-cx)*join
        gear(d,cxx,cy+0,r,12,rot+(0 if i!=1 else math.pi/12),mix(MUTE,cols[i],0.4+0.6*join))
        text(d,cxx,cy+130,names[i].split("\n")[0],20,INK,True)
        if "\n" in names[i]: text(d,cxx,cy+156,names[i].split("\n")[1],20,INK,True)
    text(d,640,95,"Separate problems..." if join<0.5 else "...or parts of one design?",34,GOLD if join>=0.5 else INK,True)
def sc_building(d,t):
    building(d,t); k=seg(t,0.0,0.15); text(d,640,95,"Guarantee the basics. Reward contribution.",32,INK,True,alpha=k)
    text(d,640,125,"A research proposal in five layers",20,MUTE,False,alpha=k)
    if t>0.2:
        arrow(d,1010,540,1010,200,GOLD,4,seg(t,0.2,0.7)); text(d,1075,370,"contribution",20,GOLD,True)
def sc_coins(d,t):
    for i,(x,lab) in enumerate([(220,"Home"),(640,"Grocer"),(1060,"Café")]):
        rect(d,x-80,360,160,110,fill=(50,48,74),outline=MUTE,r=6); d.polygon([P(x-95,360),P(x,300),P(x+95,360)],fill=(80,70,100))
        text(d,x,425,lab,22,INK,True)
    rect(d,500,170,280,90,fill=(40,38,62),outline=GOLD,wd=3); text(d,640,200,"Conversion gate",20,GOLD,True); text(d,640,232,"better work, better rate",16,MUTE)
    path=[(220,400),(640,400),(640,262),(900,215),(1060,380)]; seglen=[0.35,0.2,0.2,0.25]
    for k in range(7):
        p=(t*0.9+k/7)%1.0; acc=0
        for j,L in enumerate(seglen):
            if p<=acc+L or j==3:
                q=min(1,(p-acc)/L); (x1,y1),(x2,y2)=path[j],path[j+1]
                x=x1+(x2-x1)*q; y=y1+(y2-y1)*q-(25*math.sin(q*math.pi) if j in (0,3) else 0)
                gold=j>=2 and (j>2 or q>0.0)
                if j==2 and q<0.5: gold=False
                circ(d,x,y,17 if gold else 13,fill=GOLD if gold else TEAL)
                break
            acc+=L
    text(d,640,95,"Basic Units: for essentials, opt-in, expire monthly",30,INK,True,alpha=seg(t,0.02,0.15))
    circ(d,80,520,11,fill=TEAL); text(d,100,520,"Basic Units",22,TEAL,True,anchor='lm')
    circ(d,80,555,11,fill=GOLD); text(d,100,555,"Ordinary money",22,GOLD,True,anchor='lm')
    text(d,1000,520,"Survival is secure.",24,INK,True,alpha=seg(t,0.8,0.92)); text(d,1000,555,"Earning is unlimited.",24,GOLD,True,alpha=seg(t,0.88,1.0))
def sc_neighbourhood(d,t):
    cols,rows=6,3
    for r in range(rows):
        for c in range(cols):
            x=190+c*150; y=190+r*140; ident=(r,c)
            special=(ident==(1,1),ident==(1,4))
            col=(50,48,74)
            hl=seg(t,0.2,0.5)
            if special[0] or special[1]: col=mix(col,TEAL,hl)
            rect(d,x,y,120,100,fill=col,outline=MUTE,wd=1,r=6)
            if ident==(1,1): text(d,x+60,y+50,"Public Trust\nGrocer".split("\n")[0],17,(10,30,30) if hl>0.5 else INK,True); text(d,x+60,y+72,"Grocer",17,(10,30,30) if hl>0.5 else INK,True)
            elif ident==(1,4): text(d,x+60,y+50,"Public Trust",17,(10,30,30) if hl>0.5 else INK,True); text(d,x+60,y+72,"Housing",17,(10,30,30) if hl>0.5 else INK,True)
            elif (r+c)%3==0: text(d,x+60,y+50,"private",16,MUTE)
    g=seg(t,0.5,1.0)
    for k in range(4):
        x=190+4*150+14+k*26; h=6+g*34*(0.6+0.4*((k*37)%5)/4)
        d.line([P(x,330),P(x,330-h)],fill=GREEN,width=int(4*S)); circ(d,x,330-h,6+g*3,fill=GREEN)
    text(d,640,95,"Community-owned. Open alongside private business.",30,INK,True)
    text(d,640,640,"Residents build equity over time",24,GREEN,True,alpha=g)
def sc_zones(d,t):
    z=[(120,150,300,200,GOLD,"Family"),(430,150,260,200,GREEN,"Artists"),(700,150,260,200,BLUE,"Wellness"),(970,150,190,200,ROSE,"Mixed use"),(120,360,300,200,VIOLET,"Makers"),(430,360,530,200,TEAL,"Quiet homes")]
    zoom=1-0.25*seg(t,0.0,0.6)
    cx,cy=640,360
    for i,(x,y,w,h,c,nm) in enumerate(z):
        k=seg(t,0.05+i*0.1,0.25+i*0.1)
        X=cx+(x-cx)*zoom; Y=cy+(y-cy)*zoom; Wd=w*zoom; Hd=h*zoom
        rect(d,X,Y,Wd,Hd,fill=mix((28,27,46),c,0.7*k),r=10)
        text(d,X+Wd/2,Y+Hd/2,nm,24,(18,18,28),True,alpha=k,bgc=c)
    p=seg(t,0.6,0.95)
    for (a,b) in [((270,350),(270,360)),((690,250),(700,250)),((960,250),(970,250)),((560,350),(560,360))]:
        d.line([P(cx+(a[0]-cx)*zoom,cy+(a[1]-cy)*zoom),P(cx+(b[0]-cx)*zoom,cy+(b[1]-cy)*zoom)],fill=INK,width=int(5*S))
    text(d,640,90,"Different ways of living, planned together",30,INK,True)
    text(d,640,650,"Local choice at the centre",24,GOLD,True,alpha=p)
def sc_ledger(d,t):
    rect(d,320,150,640,420,fill=(60,70,100),outline=(150,180,230),wd=3,r=14)
    rows=["Budget: public gardens","Vote: new market hours","Decision: housing repairs","Report: how funds were used","Question from a citizen"]
    for i,r in enumerate(rows):
        k=seg(t,0.1+i*0.12,0.25+i*0.12)
        y=185+i*70
        rect(d,350,y,580,54,fill=mix((60,70,100),(230,235,245),0.15+0.15*k),r=6)
        text(d,370,y+27,r,22,INK,True,anchor='lm',alpha=k)
        if k>0.9: circ(d,900,y+27,14,outline=GREEN,w=3); d.line([P(892,y+27),P(898,y+34),P(910,y+19)],fill=GREEN,width=int(4*S))
    mx=400+int(400*(0.5+0.5*math.sin(t*5))); my=185+int(280*seg(t,0.3,0.9))
    circ(d,mx+60,my+30,26,outline=GOLD,w=4); d.line([P(mx+80,my+50),P(mx+110,my+80)],fill=GOLD,width=int(5*S))
    text(d,640,95,"Run in the open",32,INK,True)
    text(d,640,650,"A research proposal, not a live voting system",26,GOLD,True,alpha=seg(t,0.6,0.8))
def sc_fit(d,t):
    pulse=int((t*4)%5)
    base,top,lh=building(d,1.0,x0=420,w=440,top=150,pulse=pulse if t>0.1 else -1)
    q=seg(t,0.55,0.8)
    text(d,420,top-25,"Currency funds  ·  zones shape  ·  portal governs",20,MUTE,alpha=seg(t,0.05,0.2))
    gear(d,880,330,50,12,t*3,mix(MUTE,GOLD,q)); gear(d,880+50*2.36,330,50,12,-t*3+math.pi/12,mix(MUTE,BLUE,q)); gear(d,880+50*4.72,330,50,12,t*3,mix(MUTE,ROSE,q))
    text(d,640,90,"Each layer supports the others",32,INK,True)
    text(d,1000,450,"Economics, society and politics",22,GOLD,True,alpha=q); text(d,1000,482,"pulling together",22,GOLD,True,alpha=q)
def sc_end(d,t):
    text(d,640,200,"Better To Best Research Hub",44,GOLD,True,alpha=seg(t,0.05,0.2))
    text(d,640,280,"bettertobest.github.io/research-hub",30,INK,True,alpha=seg(t,0.15,0.3))
    text(d,640,340,"Open access  ·  CC BY 4.0",24,MUTE,alpha=seg(t,0.25,0.4))
    for i,l in enumerate(["Concepts: Duke Johnson, Better To Best.","Script, animation and production: Claude, an AI model made by Anthropic.","These are research proposals; they have not yet been reviewed by an independent economist."]):
        text(d,640,470+i*34,l,20,MUTE,alpha=seg(t,0.4+i*0.1,0.55+i*0.1))
FN={'gears':sc_gears,'building':sc_building,'coins':sc_coins,'neighbourhood':sc_neighbourhood,'zones':sc_zones,'ledger':sc_ledger,'fit':sc_fit,'end':sc_end}
def wrap(s,maxc=62):
    ws=s.split(); lines=[]; cur=""
    for w in ws:
        if len(cur)+len(w)+1>maxc: lines.append(cur); cur=w
        else: cur=(cur+" "+w).strip()
    lines.append(cur); return lines
def frame(fi):
    T=fi/FPS
    i=max(j for j in range(len(sc)) if starts[j]<=T) if T<TOTAL else len(sc)-1
    t=(T-starts[i])/durs[i]
    im=bg(); d=ImageDraw.Draw(im)
    FN[sc[i]['screen']](d,t)
    fade=min(1,t*20)*min(1,(1-t)*20)
    # lower third title
    text(d,40,40,f"{i+1}/{len(sc)}  {sc[i]['title']}",18,MUTE,anchor='lm',alpha=min(1,t*8))
    for (a,b,s) in (CAPS if not os.environ.get('NOCAP') else []):
        if a<=T<b:
            ls=wrap(s); h=len(ls)*34+20
            d.rectangle([0,(H-h-24)*S,W*S,(H-24+10)*S],fill=(10,10,18))
            for k,l in enumerate(ls): text(d,640,H-h-24+22+k*34+4,l,27,INK,False)
    im=im.resize((W,H),Image.LANCZOS)
    if fade<1: im=Image.blend(Image.new('RGB',(W,H),(0,0,0)),im,fade)
    return im
if __name__=="__main__":
    a,b=int(sys.argv[1]),int(sys.argv[2]); out=sys.argv[3]
    import os; os.makedirs(out,exist_ok=True)
    for fi in range(a,b): frame(fi).save(f"{out}/f{fi:06d}.png",compress_level=1)

import json, math, re, sys, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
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
GT=0.0
GLOWS=[]
def glow(x,y,r,col,a=1.0): GLOWS.append((x,y,r,col,a))
_vig=None
def vignette():
    global _vig
    if _vig is None:
        import numpy as np
        yy,xx=np.mgrid[0:H,0:W]; dd=np.sqrt(((xx-W/2)/(W/2))**2+((yy-H/2)/(H/2))**2)
        _vig=np.clip(1.15-0.38*dd**1.6,0.6,1.0)[...,None]
    return _vig
def finish(im):
    import numpy as np
    g=Image.new('RGB',(W//4,H//4),(0,0,0)); gd=ImageDraw.Draw(g)
    for (x,y,r,col,a) in GLOWS:
        c=tuple(int(v*min(1,a)) for v in col); gd.ellipse([(x-r)/4,(y-r)/4,(x+r)/4,(y+r)/4],fill=c)
    g=g.filter(ImageFilter.GaussianBlur(max(2,6))).resize((W,H),Image.BILINEAR)
    g=g.point(lambda v:int(v*0.6))
    im=ImageChops.add(im,g)
    arr=np.asarray(im).astype('float32')*vignette()
    return Image.fromarray(arr.clip(0,255).astype('uint8'))
def bokeh():
    for k in range(18):
        x=(k*173+GT*(6+k%5))%(W+200)-100; y=(k*97%H)+30*math.sin(GT*0.4+k)
        glow(x,y,26+(k%4)*10,(40,44,80) if k%2 else (70,50,70),0.5)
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
def rect(d,x,y,w,h,fill=None,outline=None,wd=2,r=8,shadow=True):
    if fill is not None and shadow and w>40: d.rounded_rectangle([x*S,(y+5)*S,(x+w)*S,(y+h+5)*S],radius=r*S,fill=(12,12,22))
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

def ic_house(d,x,y,z,col):
    d.polygon([P(x-z,y),P(x,y-z*0.9),P(x+z,y)],fill=col); d.rectangle([(x-z*0.7)*S,y*S,(x+z*0.7)*S,(y+z*0.8)*S],fill=col); d.rectangle([(x-z*0.18)*S,(y+z*0.3)*S,(x+z*0.18)*S,(y+z*0.8)*S],fill=(28,27,46))
def ic_person(d,x,y,z,col):
    circ(d,x,y-z*0.55,z*0.32,fill=col); d.pieslice([(x-z*0.6)*S,(y-z*0.15)*S,(x+z*0.6)*S,(y+z*1.1)*S],180,360,fill=col)
def ic_brief(d,x,y,z,col):
    rect(d,x-z*0.8,y-z*0.4,z*1.6,z*1.0,fill=col,r=4,shadow=False); d.arc([(x-z*0.35)*S,(y-z*0.8)*S,(x+z*0.35)*S,(y-z*0.2)*S],180,360,fill=col,width=int(3*S))
def ic_ballot(d,x,y,z,col):
    rect(d,x-z*0.8,y-z*0.1,z*1.6,z*0.9,fill=col,r=3,shadow=False); d.rectangle([(x-z*0.35)*S,(y-z*0.55)*S,(x+z*0.35)*S,(y-z*0.05)*S],fill=mix(col,(255,255,255),0.5))
def ic_shop(d,x,y,z,col):
    d.rectangle([(x-z*0.8)*S,(y-z*0.1)*S,(x+z*0.8)*S,(y+z*0.8)*S],fill=col); 
    for k in range(4): d.pieslice([(x-z*0.8+k*z*0.4)*S,(y-z*0.5)*S,(x-z*0.4+k*z*0.4)*S,(y+z*0.3)*S],180,360,fill=mix(col,(255,255,255),0.45 if k%2 else 0))
def ic_tree(d,x,y,z,col):
    d.rectangle([(x-z*0.1)*S,y*S,(x+z*0.1)*S,(y+z*0.7)*S],fill=(120,90,60)); circ(d,x,y-z*0.1,z*0.55,fill=col); circ(d,x-z*0.3,y+z*0.15,z*0.35,fill=col); circ(d,x+z*0.3,y+z*0.15,z*0.35,fill=col)
def ic_leaf(d,x,y,z,col):
    d.ellipse([(x-z*0.6)*S,(y-z*0.35)*S,(x+z*0.6)*S,(y+z*0.35)*S],fill=col); d.line([P(x-z*0.6,y+z*0.35),P(x+z*0.5,y-z*0.3)],fill=(28,27,46),width=int(2*S))
def ic_palette(d,x,y,z,col):
    circ(d,x,y,z*0.7,fill=col)
    for k,c in enumerate([ROSE,GOLD,BLUE,GREEN]): circ(d,x+z*0.35*math.cos(k*1.6+0.3),y+z*0.35*math.sin(k*1.6+0.3),z*0.14,fill=c)
def ic_cog(d,x,y,z,col): gear(d,x,y,z*0.55,8,GT*1.5,col)
def badge(d,x,y,r,col,fn):
    glow(x,y,r*1.6,col,0.35); circ(d,x,y,r,fill=(34,32,58),outline=col,w=3); fn(d,x,y+r*0.05,r*0.55,col)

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
    names=["Enough to\nlive on","Work that\nmeans something","A fair say"]; cols=[ROSE,GOLD,BLUE]; fns=[ic_house,ic_brief,ic_ballot]
    join=seg(t,0.72,0.92); r=70
    for i in range(3):
        x0=640+(i-1)*300; xm=640+(i-1)*r*2.36
        cx=x0+(xm-x0)*join; cy=360+(1-join)*(-25 if i!=1 else 25)
        rot=t*8*(1 if i%2==0 else -1)*(0.6+0.4*join)+(0 if i!=1 else math.pi/12)
        col=mix(MUTE,cols[i],0.45+0.55*join)
        glow(cx,cy,r*1.9,cols[i],0.25+0.5*join)
        gear(d,cx,cy,r,12,rot,col)
        badge(d,cx,cy-r-70,34,cols[i],fns[i])
        ls=names[i].split("\n")
        for q,l in enumerate(ls): text(d,cx,cy+r+48+q*26,l,20,INK,True)
    p=seg(t,0.88,1.0)
    if 0<p<1:
        for k in range(2): circ(d,640,360,90+330*(p+k*0.2),outline=mix(GOLD,(28,27,46),min(1,p+k*0.2)),w=3)
    for k in range(14):
        a=GT*0.5+k*2*math.pi/14; rr=205+10*math.sin(GT+k); circ(d,640+rr*math.cos(a)*1.6,360+rr*math.sin(a)*0.55,3.5,fill=mix(GOLD,(28,27,46),0.3)); 
    text(d,640,95,"Separate problems..." if join<0.5 else "...or parts of one design?",34,GOLD if join>=0.5 else INK,True)
def sc_building(d,t):
    x0,w=640,520; base,top=500,150
    glow(x0,330,260,(60,50,100),0.6)
    building(d,t)
    # orbiting dots around the stack
    for i,(nm,ab,c) in enumerate(LAYERS):
        a=GT*0.9+i*2*math.pi/5; k=seg(t,0.15+i*0.14,0.3+i*0.14)
        ox=x0+360*math.cos(a); oy=330+70*math.sin(a); z=0.6+0.4*math.sin(a)
        glow(ox,oy,24,c,0.7*k); circ(d,ox,oy,9*z+3,fill=c)
    k=seg(t,0.0,0.15); text(d,640,95,"Guarantee the basics. Reward contribution.",32,INK,True,alpha=k)
    text(d,640,128,"A research proposal in five layers",20,MUTE,False,alpha=k)
    if t>0.2:
        p=seg(t,0.2,0.7); arrow(d,1090,500,1090,200,GOLD,4,p); text(d,1090,170,"contribution",20,GOLD,True)
        for q in range(6):
            yy=500-300*((GT*0.35+q/6)%1)*p; glow(1090+10*math.sin(q+GT),yy,16,GOLD,0.8*p)
    text(d,190,520,"basics",20,TEAL,True,alpha=seg(t,0.1,0.25)); arrow(d,190,500,190,300,TEAL,3,seg(t,0.1,0.3))
def sc_coins(d,t):
    cx,cy,rx,ry=640,375,440,185
    def pos(u):
        a=math.pi+2*math.pi*u; return cx+rx*math.cos(a),cy+ry*math.sin(a)
    # ring
    for k in range(240):
        u=k/240; x,y=pos(u); circ(d,x,y,2.2,fill=mix((60,58,84),TEAL if u<0.5 else GOLD,0.55))
    for u0 in (0.12,0.37,0.62,0.87):
        x1,y1=pos(u0); x2,y2=pos(u0+0.02); ang=math.atan2(y2-y1,x2-x1)
        col=TEAL if u0<0.5 else GOLD
        d.polygon([P(x2+14*math.cos(ang),y2+14*math.sin(ang)),P(x2-8*math.cos(ang-1.5),y2-8*math.sin(ang-1.5)),P(x2-8*math.cos(ang+1.5),y2-8*math.sin(ang+1.5))],fill=col)
    for k in range(10):
        u=(t*0.7+k/10)%1.0; x,y=pos(u); gold=u>=0.5
        circ(d,x,y,16 if gold else 12,fill=GOLD if gold else TEAL)
    nodes=[(0.0,"Home","earns and receives"),(0.25,"Grocer and café","accept Basic Units"),(0.5,"Conversion gate","better work, better rate"),(0.75,"Creators and makers","earn ordinary money")]
    for u,n1,n2 in nodes:
        x,y=pos(u); rect(d,x-110,y-34,220,68,fill=(40,38,62),outline=TEAL if u<0.5 else GOLD,wd=3)
        text(d,x,y-8,n1,20,INK,True); text(d,x,y+16,n2,15,MUTE)
    text(d,640,335,"A loop, not a line",30,INK,True,alpha=seg(t,0.1,0.25))
    text(d,640,372,"Basic Units expire monthly,",20,TEAL,False,alpha=seg(t,0.2,0.35)); text(d,640,398,"so they keep circulating",20,TEAL,False,alpha=seg(t,0.2,0.35))
    text(d,640,445,"Survival is secure.",22,GOLD,True,alpha=seg(t,0.8,0.92)); text(d,640,475,"Earning is unlimited.",22,GOLD,True,alpha=seg(t,0.86,0.98))
    text(d,640,95,"Money that flows round the community",30,INK,True,alpha=seg(t,0.02,0.15))
    circ(d,60,640,10,fill=TEAL); text(d,80,640,"Basic Units",18,TEAL,True,anchor='lm')
    circ(d,220,640,10,fill=GOLD); text(d,240,640,"Ordinary money",18,GOLD,True,anchor='lm')
def sc_neighbourhood(d,t):
    cols,rows=6,3; ox,oy=160,170
    for r in range(rows+1): d.line([P(ox-10,oy+r*140-20),P(ox+cols*150-10,oy+r*140-20)],fill=(52,50,74),width=int(6*S))
    for c in range(cols+1): d.line([P(ox+c*150-15,oy-20),P(ox+c*150-15,oy+rows*140-20)],fill=(52,50,74),width=int(6*S))
    hl=seg(t,0.2,0.5)
    for r in range(rows):
        for c in range(cols):
            x=ox+c*150; y=oy+r*140; ident=(r,c); sp=ident in ((1,1),(1,4))
            col=mix((46,44,70),TEAL,hl) if sp else (46,44,70)
            if sp: glow(x+60,y+50,90,TEAL,0.6*hl)
            rect(d,x,y,120,100,fill=col,outline=MUTE if not sp else TEAL,wd=2,r=8)
            if ident==(1,1): ic_shop(d,x+60,y+38,26,(14,40,40)); text(d,x+60,y+74,"Public Trust",12,(10,30,30),True); text(d,x+60,y+89,"Grocer",12,(10,30,30),True)
            elif ident==(1,4): ic_house(d,x+60,y+36,26,(14,40,40)); text(d,x+60,y+74,"Public Trust",12,(10,30,30),True); text(d,x+60,y+89,"Housing",12,(10,30,30),True)
            else:
                (ic_house if (r+c)%2 else ic_shop)(d,x+60,y+40,18,(86,84,112)); text(d,x+60,y+80,"private",13,MUTE)
    # circulating loop between grocer and housing
    g=seg(t,0.35,0.6)
    ax,ay,bx,by=ox+1*150+60,oy+140+50,ox+4*150+60,oy+140+50
    for k in range(60):
        u=k/60; a=math.pi*2*u; x=(ax+bx)/2+(bx-ax)/2*math.cos(a); y=(ay+by)/2+(115)*math.sin(a)
        circ(d,x,y,2,fill=mix((46,44,70),TEAL,0.7*g))
    for k in range(7):
        a=GT*1.1+k*2*math.pi/7; x=(ax+bx)/2+(bx-ax)/2*math.cos(a); y=(ay+by)/2+115*math.sin(a)
        glow(x,y,16,TEAL,0.9*g); circ(d,x,y,6,fill=TEAL if g>0 else MUTE)
    # equity trees growing
    gg=seg(t,0.5,1.0)
    for k in range(4):
        x=ox+4*150+16+k*28; z=6+gg*20*(0.7+0.3*((k*37)%5)/4)
        ic_tree(d,x,oy+140+8,z*0.6+4,GREEN)
    text(d,640,95,"Community-owned. Open alongside private business.",30,INK,True)
    text(d,640,660,"Residents build equity over time",24,GREEN,True,alpha=gg)
def sc_zones(d,t):
    z=[(110,150,300,190,GOLD,"Family",ic_house),(430,150,250,190,GREEN,"Artists",ic_palette),(700,150,250,190,BLUE,"Wellness",ic_leaf),(970,150,200,190,ROSE,"Mixed use",ic_shop),(110,360,300,190,VIOLET,"Makers",ic_cog),(430,360,520,190,TEAL,"Quiet homes",ic_tree)]
    zoom=1-0.18*seg(t,0.0,0.6); cx,cy=640,360
    cen=[]
    for i,(x,y,w,h,c,nm,fn) in enumerate(z):
        k=seg(t,0.05+i*0.1,0.25+i*0.1)
        X=cx+(x-cx)*zoom; Y=cy+(y-cy)*zoom; Wd=w*zoom; Hd=h*zoom
        cen.append((X+Wd/2,Y+Hd/2))
        if k>0:
            glow(X+Wd/2,Y+Hd/2,max(Wd,Hd)*0.5,c,0.35*k)
            rect(d,X,Y,Wd,Hd,fill=mix((28,27,46),c,0.62*k),r=14)
            fn(d,X+Wd/2,Y+Hd/2-14,26*zoom,mix(c,(255,255,255),0.6)); text(d,X+Wd/2,Y+Hd/2+36*zoom,nm,22,(16,16,26),True,alpha=k,bgc=c)
    p=seg(t,0.5,0.8)
    order=[0,1,2,3,5,4]; pts=[cen[i] for i in order]+[cen[0]]
    if p>0:
        for a,b in zip(pts[:-1],pts[1:]): d.line([P(*a),P(*b)],fill=mix((28,27,46),INK,0.45*p),width=int(3*S))
        L=[math.dist(a,b) for a,b in zip(pts[:-1],pts[1:])]; T0=sum(L)
        for k in range(8):
            u=((GT*0.12+k/8)%1)*T0; acc=0
            for (a,b),l in zip(zip(pts[:-1],pts[1:]),L):
                if u<=acc+l:
                    q=(u-acc)/l; x=a[0]+(b[0]-a[0])*q; y=a[1]+(b[1]-a[1])*q; glow(x,y,16,GOLD,0.9*p); circ(d,x,y,6,fill=GOLD); break
                acc+=l
    text(d,640,90,"Different ways of living, planned together",30,INK,True)
    text(d,640,650,"Local choice at the centre",24,GOLD,True,alpha=seg(t,0.7,0.9))
def sc_ledger(d,t):
    cx,cy=640,375
    glow(cx,cy,230,(60,90,150),0.7)
    rect(d,cx-230,cy-160,460,320,fill=(52,62,96),outline=(150,180,230),wd=3,r=14)
    rows=["Budget: public gardens","Vote: market hours","Decision: housing repairs","Report: how funds were used"]
    for i,r in enumerate(rows):
        k=seg(t,0.15+i*0.12,0.3+i*0.12); y=cy-135+i*72
        rect(d,cx-205,y,410,56,fill=mix((52,62,96),(230,235,245),0.14+0.12*k),r=6,shadow=False)
        text(d,cx-190,y+28,r,19,INK,True,anchor='lm',alpha=k)
        if k>0.9: circ(d,cx+180,y+28,13,outline=GREEN,w=3); d.line([P(cx+172,y+28),P(cx+178,y+34),P(cx+189,y+20)],fill=GREEN,width=int(4*S))
    N=8
    for n in range(N):
        a=-math.pi/2+n*2*math.pi/N+0.2; x=cx+500*math.cos(a)*0.95; y=cy+245*math.sin(a)
        ex=cx+240*math.cos(a)*0.95; ey=cy+170*math.sin(a)
        d.line([P(x,y),P(ex,ey)],fill=(60,70,104),width=int(2*S))
        for m in range(2):
            q=(GT*0.5+n*0.13+m*0.5)%1; inward=(m==0)
            px=x+(ex-x)*(q if inward else 1-q); py=y+(ey-y)*(q if inward else 1-q)
            c=GOLD if inward else TEAL; glow(px,py,12,c,0.8); circ(d,px,py,4.5,fill=c)
        badge(d,x,y,26,mix(BLUE,VIOLET,n/N),ic_person)
    mx=cx-120+int(240*(0.5+0.5*math.sin(GT*2))); my=cy-120+int(240*seg(t,0.3,0.9))
    circ(d,mx+10,my+10,24,outline=GOLD,w=4); d.line([P(mx+27,my+27),P(mx+52,my+52)],fill=GOLD,width=int(5*S))
    text(d,640,95,"Run in the open",32,INK,True)
    text(d,640,665,"A research proposal, not a live voting system",26,GOLD,True,alpha=seg(t,0.6,0.8))
def sc_fit(d,t):
    cx,cy,R=640,385,190
    nodes=[]
    for i,(nm,ab,c) in enumerate(LAYERS):
        a=-math.pi/2+i*2*math.pi/5; nodes.append((cx+R*1.35*math.cos(a),cy+R*math.sin(a),nm,ab,c))
    k0=seg(t,0.03,0.2)
    glow(cx,cy,200,(70,60,110),0.5)
    # chords (support between all layers)
    for i in range(5):
        for j in range(i+1,5):
            if (j-i) in (2,3):
                p=seg(t,0.15+0.03*(i+j),0.4+0.03*(i+j)); a,b=nodes[i],nodes[j]
                d.line([P(a[0],a[1]),P(a[0]+(b[0]-a[0])*p,a[1]+(b[1]-a[1])*p)],fill=mix((28,27,46),INK,0.22),width=int(2*S))
    # ring with flowing dots
    ring=seg(t,0.1,0.4)
    for i in range(5):
        a,b=nodes[i],nodes[(i+1)%5]
        d.line([P(a[0],a[1]),P(a[0]+(b[0]-a[0])*ring,a[1]+(b[1]-a[1])*ring)],fill=mix((28,27,46),nodes[i][4],0.8),width=int(5*S))
    for k in range(10):
        u=((GT*0.16+k/10)%1)*5; i=int(u)%5; q=u-int(u); a,b=nodes[i],nodes[(i+1)%5]
        x=a[0]+(b[0]-a[0])*q; y=a[1]+(b[1]-a[1])*q; c=mix(a[4],b[4],q); glow(x,y,15,c,0.9*ring); circ(d,x,y,6,fill=c)
    for i,(x,y,nm,ab,c) in enumerate(nodes):
        k=seg(t,0.05+i*0.06,0.18+i*0.06)
        glow(x,y,70,c,0.45*k); rect(d,x-92,y-30,184,60,fill=mix((28,27,46),c,0.85*k),r=30)
        text(d,x,y-6,nm,20,(18,18,28),True,alpha=k,bgc=c); text(d,x,y+16,ab,14,(30,30,44),False,alpha=k,bgc=c)
    text(d,cx,cy-8,"People",30,INK,True,alpha=k0); text(d,cx,cy+22,"at the centre",18,MUTE,alpha=k0)
    text(d,640,90,"Each layer supports the others",32,INK,True)
    q=seg(t,0.62,0.92)
    labs=[("Economics",GOLD),("Society",GREEN),("Politics",VIOLET)]
    for i,(l,c) in enumerate(labs):
        x=640+(i-1)*(260*(1-q)+150*q); y=650
        glow(x,y,50,c,0.4*seg(t,0.6,0.7)); rect(d,x-68,y-22,136,44,fill=mix((28,27,46),c,0.85),r=22)
        text(d,x,y,l,19,(18,18,28),True,bgc=c,alpha=seg(t,0.6,0.7))
    if q>0.8: text(d,640,610,"pulling together",20,GOLD,True,alpha=seg(t,0.85,0.98))
def sc_end(d,t):
    cx,cy=640,240
    for k in range(4):
        r=70+k*34; a=GT*(0.25+0.1*k)*(1 if k%2 else -1)
        d.arc([P(cx-r*1.0,cy-r*0.9)[0],P(cx-r,cy-r*0.9)[1],P(cx+r,cy+r*0.9)[0],P(cx+r,cy+r*0.9)[1]],math.degrees(a),math.degrees(a)+240,fill=mix((28,27,46),GOLD,0.5-0.08*k),width=int(2*S))
        x=cx+r*math.cos(a); y=cy+r*0.9*math.sin(a); glow(x,y,16,GOLD,0.8); circ(d,x,y,5,fill=GOLD)
    glow(cx,cy,120,GOLD,0.18)
    text(d,640,215,"Better To Best",46,GOLD,True,alpha=seg(t,0.05,0.2)); text(d,640,262,"Research Hub",34,GOLD,True,alpha=seg(t,0.08,0.22))
    text(d,640,400,"bettertobest.github.io/research-hub",30,INK,True,alpha=seg(t,0.15,0.3))
    text(d,640,445,"Open access  ·  CC BY 4.0",24,MUTE,alpha=seg(t,0.25,0.4))
    for i,l in enumerate(["Concepts: Duke Johnson, Better To Best.","Script, animation and production: Claude, an AI model made by Anthropic. Narration: an AI voice.","These are research proposals; they have not yet been reviewed by an independent economist."]):
        text(d,640,515+i*32,l,19,MUTE,alpha=seg(t,0.4+i*0.1,0.55+i*0.1))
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
    global GT
    GT=T; GLOWS.clear(); bokeh()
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
    im=finish(im)
    if fade<1: im=Image.blend(Image.new('RGB',(W,H),(0,0,0)),im,fade)
    return im
if __name__=="__main__":
    a,b=int(sys.argv[1]),int(sys.argv[2]); out=sys.argv[3]
    import os; os.makedirs(out,exist_ok=True)
    for fi in range(a,b): frame(fi).save(f"{out}/f{fi:06d}.png",compress_level=1)

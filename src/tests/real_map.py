"""real_map.py - drives over a made-up city, as an iPhone draws them for a driver display: with roads, names of places, tilted, and through H.264, for real_test.c. Needs cv2 and ffmpeg, so it runs by hand.

    python3 real_map.py FOLDER NAME SEED DARK TILTED DOTS_A_SECOND KIND KBIT SECONDS

KIND: 0 straight on, 1 with a stop at a light, 2 a corner, 3 a road that winds. Those of 0.14.0: stop 11 0 1 100 1 1500 20, corner 12 1 1 100 2 1500 20, winding 13 0 1 120 3 1200 20, poor 14 0 1 110 3 500 20,
flatcity 15 0 0 60 1 1500 20, highway 16 1 1 200 0 1500 20"""
import cv2,numpy as np,random,subprocess,sys,math
W,H=640,384
def ease(x): x=max(0,min(1,x)); return x*x*(3-2*x)
def drive(t,speed,turn):
    if turn==0: return speed,0.
    if turn==1: return speed*(1-ease((t-7)/3)+ease((t-13)/4)),0.                 # a light: stops for three seconds
    if turn==2: return speed*(1-.6*ease((t-6)/2)+.6*ease((t-11)/3)),math.radians(90*ease((t-8)/3))      # a corner to the right
    if turn==3: return speed*(1+.25*math.sin(t/3)),math.radians(14*math.sin(t/2.5))      # a road that winds
def world(seed,dark):
    random.seed(seed); S=2; w,h=2600*S//1,5000*S//1
    bg=(44,38,34) if dark else (232,240,242); im=np.full((h,w,3),bg,np.uint8)
    for _ in range(70):
        x,y=random.randrange(w),random.randrange(h); a,b=random.randrange(120,700),random.randrange(120,700); c=random.choice([(52,62,44),(80,60,40),(56,50,46)] if dark else [(200,232,206),(240,214,176),(222,228,232)])
        cv2.fillPoly(im,[np.array([[x,y],[x+a,y+random.randrange(-60,60)],[x+a+random.randrange(-90,90),y+b],[x+random.randrange(-90,90),y+b]])],c,cv2.LINE_AA)
    def road(p,t,main=False):
        p=np.array(p,np.int32); cv2.polylines(im,[p],False,(30,26,24) if dark else (196,204,210),t+6,cv2.LINE_AA); cv2.polylines(im,[p],False,(96,88,82) if dark else (255,255,255) if not main else (150,214,252),t,cv2.LINE_AA)
    for _ in range(46):
        y=random.randrange(h); road([(0,y),(w//2,y+random.randrange(-160,160)),(w,y+random.randrange(-300,300))],random.choice([10,14,14,22]))
    for _ in range(9):
        x=random.randrange(w); road([(x+int(90*math.sin(k/3+x)),k*h//24) for k in range(25)],random.choice([12,14,20]))
    c=[(w//2,k*h//60) for k in range(61)]; road(c,40,True); cv2.polylines(im,[np.array(c)],False,(246,132,30),22,cv2.LINE_AA)
    return im,[(random.randrange(w),random.randrange(h),random.choice("Main St,Oak Ave,Broadway,2nd St,River Rd,Elm St,Park Ln,Bardstown Rd,Eastern Pkwy,Shelby St".split(','))) for _ in range(170)],S
def frames(seed,dark,tilt,speed,turn,secs,fps):
    im,labels,S=world(seed,dark); h,w=im.shape[:2]; out=[]; px,py=w/2,h-900*S/2
    for i in range(int(secs*fps)):
        t=i/fps; v,a=drive(t,speed,turn); px+=math.sin(a)*v*S/fps; py-=math.cos(a)*v*S/fps; pos=py
        ca,sa=math.cos(a),math.sin(a); cx,cy=px,pos
        # screen -> world: car at (320,250)
        def sw(x,y):
            if tilt: u=y+200; X=(x-320)*450/u; Y=450-450*450/u
            else: X,Y=x-320,y-250
            Y*=-1 if False else 1
            X,Y=X*S,Y*S; return cx+X*ca-Y*sa, cy+X*sa+Y*ca
        src=np.float32([[0,0],[W,0],[W,H],[0,H]]); M=cv2.getPerspectiveTransform(src,np.float32([sw(*p) for p in src]))
        f=cv2.warpPerspective(im,M,(W,H),flags=cv2.INTER_AREA|cv2.WARP_INVERSE_MAP if False else cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP); I=np.linalg.inv(M)
        for lx,ly,s in labels:
            q=I@np.array([lx,ly,1.]); 
            if q[2]<=0: continue
            x,y=q[0]/q[2],q[1]/q[2]
            if -40<x<W and 0<y<H:
                p=(int(x*16),int(y*16)); cv2.putText(f,s,p,cv2.FONT_HERSHEY_SIMPLEX,.45,(30,30,30) if dark else (255,255,255),3,cv2.LINE_AA) if False else None
                M2=np.float32([[1,0,x-int(x)],[0,1,y-int(y)]]); 
                cv2.putText(f,s,(int(x),int(y)),cv2.FONT_HERSHEY_SIMPLEX,.45,(30,30,30) if dark else (255,255,255),3,cv2.LINE_AA); cv2.putText(f,s,(int(x),int(y)),cv2.FONT_HERSHEY_SIMPLEX,.45,(220,220,220) if dark else (70,70,80),1,cv2.LINE_AA)
        cv2.rectangle(f,(100,20),(540,82),(46,120,40),-1); cv2.putText(f,"0.%d mi  Eastern Pkwy"%(9-int(t)//3),(150,60),cv2.FONT_HERSHEY_SIMPLEX,.8,(255,255,255),2,cv2.LINE_AA); cv2.arrowedLine(f,(124,72),(124,32),(255,255,255),5,cv2.LINE_AA)
        cv2.circle(f,(320,250),20,(255,255,255),-1,cv2.LINE_AA); cv2.fillPoly(f,[np.array([[320,232],[334,264],[320,256],[306,264]])],(246,132,30),cv2.LINE_AA)
        out.append(f)
    return out
if __name__=='__main__':
    OUT=sys.argv.pop(1)
    name,seed,dark,tilt,speed,turn,kbit=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),float(sys.argv[5]),float(sys.argv[6]),int(sys.argv[7])
    a=frames(seed,dark,tilt,speed,turn,float(sys.argv[8]) if len(sys.argv)>8 else 14,60); np.stack(a).tofile('%s/%s.true'%(OUT,name))
    r=b''.join(x.tobytes() for x in a[::2])
    e=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','640x384','-r','30','-i','-','-c:v','libx264','-preset','veryfast','-tune','zerolatency','-bf','0','-refs','1','-g','300','-b:v','%dk'%kbit,'-maxrate','%dk'%kbit,'-bufsize','%dk'%(kbit//4),'-pix_fmt','yuv420p','-f','h264','%s/%s.264'%(OUT,name)],input=r); 
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i','%s/%s.264'%(OUT,name),'-f','rawvideo','-pix_fmt','bgr24','%s/%s.sent'%(OUT,name)])
    cv2.imwrite('%s/%s.png'%(OUT,name),a[300]); d=np.fromfile('%s/%s.sent'%(OUT,name),np.uint8).reshape(-1,H,W,3); cv2.imwrite('%s/%s_sent.png'%(OUT,name),d[150]); print(name,len(d))

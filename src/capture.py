"""Procedural object studio. Only RGB and calibration go into inputs/."""
from common import *
from functools import lru_cache
CASES={
'box':('富纹理纸盒','box','print',1),'small':('小纸盒','box','print',.48),
'cube':('立方体','cube','print',1),'cylinder':('圆柱体','cylinder','print',1),
'sphere':('球体','sphere','print',1),'can':('卷边易拉罐','can','print',1),
'bottle':('饮料瓶','bottle','print',1),'milk':('屋顶牛奶盒','milk','print',1),
'apple':('苹果','apple','print',1),'flute':('螺旋花器','flute','print',1),
'weak':('弱纹理纸盒','box','weak',1),'plain':('纯色纸盒','box','plain',1),
'gloss':('高光饮料瓶','bottle','gloss',1),'glass':('透射饮料瓶','bottle','glass',1)}
OFFSET=np.array([6.3,-4.7,3.2])
def cameras():
    W=384;f=900.;k=np.array([[f,0,191.5],[0,f,191.5],[0,0,1.]])
    out=[]
    for el,shift in [(0,0),(50,11.25),(-50,11.25)]:
        for j in range(16):
            az=22.5*j+shift;a,b=np.radians([az,el])
            C=520*np.array([np.sin(a)*np.cos(b),-np.cos(a)*np.cos(b),np.sin(b)])
            z=-unit(C);x=unit(np.cross(z,[0,0,1]));y=np.cross(z,x)
            R=np.array([x,y,z]);t=-R@C
            i=len(out)
            out.append(dict(id=i,file=f'{i:02}.png',time_s=i*.25,width=W,height=W,fx_px=f,fy_px=f,
                azimuth_deg=az,elevation_deg=el,pitch_deg=-el,distortion=[0]*5,
                C_mm=C.tolist(),R=R.tolist(),t_mm=t.tolist(),K=k.tolist(),P=(k@np.c_[R,t]).tolist()))
    return out

def geometry(kind,scale):
    if kind in ('box','cube','milk'):
        rings={'box':[(-62,43,32),(62,43,32)],'cube':[(-43,43,43),(43,43,43)],
               'milk':[(-72,32,32),(42,32,32),(65,32,2),(72,32,2)]}[kind]
        v=np.array([[[x*u,y*w,z] for u,w in [(-1,-1),(1,-1),(1,1),(-1,1)]] for z,x,y in rings],float)
    else:
        a=np.arange(128)*np.pi/64
        if kind in ('sphere','apple'):
            b=np.linspace(-np.pi/2+.001,np.pi/2-.001,81)[:,None]
            r=46*np.cos(b);z=46*np.sin(b)
            if kind=='apple':
                r=r*(1+.10*np.sin(b)+.05*np.cos(5*a+.3*np.sin(2*b))*(.4+np.sin(b)**2)+.028*np.sin(3*a))
                z=z*.92-12*np.exp(-((b-1.57)/.24)**2)+6*np.exp(-((b+1.57)/.24)**2)+1.7*np.cos(5*a)*np.cos(b)*np.sin(b)
        elif kind=='flute':
            z=np.linspace(-64,64,100)[:,None]
            r=(33+8*np.cos((z+20)*.067)+4*np.sin(9*a+z*.067)+1.6*np.cos(3*a-z*.12))
        else:
            profile={'cylinder':[(-54,38),(54,38)],
              'can':[(-61,26),(-60,28),(-56,29),(-53,32),(-49,33),(46,33),(50,32),(56,28),(57,29),(60,29),(61,28),(61,26),(59,25),(59,20)],
              'bottle':[(-75,26),(-74,30),(-70,32),(-62,32),(-60,30),(-57,32),(-51,32),(-48,30),(-45,31),(16,31),(20,33),(24,33),(32,31),(40,26),(47,19),(51,15),(57,15),(58,18),(61,18),(62,16),(64,17),(75,17)]}[kind]
            z,r=np.array(profile,float).T[:,:,None]
        x=r*np.cos(a);y=r*np.sin(a)
        v=np.stack([x,y,z+np.zeros_like(x)],axis=-1)
    h,w=v.shape[:2];v=v.reshape(-1,3)
    tri=[]
    for j in range(h-1):
        for i in range(w):
            a=j*w+i;b=j*w+(i+1)%w
            tri.extend([(a,b,a+w),(b,b+w,a+w)])
    for j in range(1,w-1):
        l=(h-1)*w
        tri.extend([(0,j+1,j),(l,l+j,l+j+1)])
    return v*scale+OFFSET,np.array(tri,np.int32)

@lru_cache(None)
def printmap(kind):
    rng=np.random.default_rng(712)
    im=np.empty((640,640,3),np.uint8)
    base,accent,label={
      'can':((181,52,26),(250,171,53),'CITRUS'),'milk':((32,105,173),(143,209,218),'MILK'),
      'bottle':((23,74,140),(34,164,183),'TIDE'),'box':((12,99,94),(246,146,62),'FIELD'),
      'flute':((32,65,113),(71,163,178),'')}.get(kind,((97,48,115),(227,108,79),'ORBIT'))
    im[:]=base
    for j in range(0,640,80):
        for i in range(0,640,80):
            color=tuple(int(x) for x in np.minimum(245,np.array(base)+rng.integers(-10,40)))
            cv2.ellipse(im,(i+40,j+40),(34,14),45 if (i+j)%160 else -45,0,360,color,-1)
    for i in range(32):
        x,y=rng.integers(640,size=2);cv2.circle(im,(x,y),int(rng.integers(6,34)),accent,3)
    if label:
        cv2.rectangle(im,(40,210),(600,416),(248,235,201),-1)
        cv2.rectangle(im,(40,393),(600,416),accent,-1)
        cv2.putText(im,label,(62,347),cv2.FONT_HERSHEY_DUPLEX,4.1 if len(label)<6 else 3.65,base,10,cv2.LINE_AA)
        cv2.putText(im,'01   /   STUDIO    +    480',(68,265),0,1.13,base,3,cv2.LINE_AA)
        for x in range(80,545,12):cv2.line(im,(x,470),(x,505),(250,220,186),int(rng.integers(2,9)))
    grain=cv2.resize(rng.normal(0,25,(160,160,3)).astype('f'),(640,640),interpolation=cv2.INTER_CUBIC)
    return np.clip(im+grain,18,255).astype('u1')

def paint(p,n,case,eye=None):
    _,kind,mat,scale=CASES[case];x,y,z=((p-OFFSET)/scale).T
    if kind in ('box','milk','cube'):
        axis=np.argmax(abs(n),axis=1)
        u=np.where(axis==0,-y,x)/np.where(axis==0,64,86)+.5
        h=np.where(axis==2,-y/74,-z/124)+.5
    else:
        u=np.arctan2(x,-y)/np.pi+.5;h=.5-z/130
        cap=(abs(n[:,2])>.84)
        u=np.where(cap,x/80+.5,u);h=np.where(cap,-y/80+.5,h)
    im=printmap(kind)
    col=im[(h*640).astype(int)%640,(u*640).astype(int)%640].astype('f')
    if kind=='apple':
        col=np.array([182,43,31])+np.sin(1.6*x+.09*z)[:,None]*[14,6,3]+(col-110)*.23
        col[:,1]+=np.clip(z,0,45)*1.4
    if kind in ('bottle','can'):
        top=z>(57 if kind=='bottle' else 50)
        col[top]=np.array([199,199,190])+.32*(col[top]-120)
    if mat=='weak':col=np.array([99,158,141])+.055*(col-100)
    if mat=='plain':col[:]=[99,158,141]
    light=unit(np.array([-.4,-.65,.78]))
    col=col*(.78+.22*np.maximum(0,n@light)[:,None])
    if eye is not None and mat in ('gloss','glass'):
        view=unit(eye-p)
        glint=np.maximum(0,(unit(view+light)*n).sum(1))**24
        r=2*(view*n).sum(1)[:,None]*n-view
        streak=np.exp(-((r[:,0]-.22)/.21)**2)
        if mat=='glass':
            # Simplified thin transparent shell against a dark studio background.
            fresnel=(1-np.clip((view*n).sum(1),0,1))**3
            col=np.array([12,18,28])*.85+.15*col+fresnel[:,None]*115
        col+=glint[:,None]*160+streak[:,None]*94
    return np.clip(col,0,255).astype('u1')

def capture(case):
    start=time.perf_counter();_,kind,mat,scale=CASES[case]
    folder=Path('inputs')/case;gt=Path('truth')/case
    for d in (folder,gt):d.mkdir(exist_ok=True,parents=True)
    meta=cameras();write(folder/'cameras.json',meta)
    v,f=geometry(kind,scale);n,area=faceinfo(v,f)
    assert np.all(area>0)
    z,face=raster(meta,v,f)
    assert not z[:,[0,-1],:].any() and not z[:,:,[0,-1]].any()
    np.savez_compressed(gt/'surface.npz',v=v,f=f,z=z)
    ply(gt/'surface.ply',v,paint(v,normals(v,f),case),f)
    for m,d,idx in zip(meta,z,face):
        y,x=np.nonzero(d);R=np.array(m['R']);eye=np.array(m['C_mm'])
        ray=np.c_[x,y,np.ones(len(y))]@np.linalg.inv(m['K']).T
        points=eye+(ray*d[y,x,None])@R
        image=np.full((*d.shape,3),[12,18,28],np.uint8)
        image[y,x]=paint(points,n[idx[y,x]-1],case,eye)
        png(folder/m['file'],image)
    print('capture',case,len(f),round(time.perf_counter()-start,2),flush=True)
if __name__=='__main__':
    for case in sys.argv[1:] or CASES:capture(case)

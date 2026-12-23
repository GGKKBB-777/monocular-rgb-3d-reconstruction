"""Scheme A. Receives an RGB + cameras directory only. No category or simulator imports."""
from common import *
import ctypes
def memory():
    class Mem(ctypes.Structure):
        _fields_=[('cb',ctypes.c_uint32),('fault',ctypes.c_uint32),('peak',ctypes.c_size_t),('extra',ctypes.c_size_t*7)]
    b=Mem();h=ctypes.windll.kernel32.GetCurrentProcess;h.restype=ctypes.c_void_p
    assert ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(h()),ctypes.byref(b),ctypes.sizeof(b))
    return b.peak/2**20

def masks(images):
    out=[]
    for im in images:
        bg=np.median(im[:6],axis=(0,1))
        mask=(np.max(abs(im.astype('f')-bg),axis=2)>9).astype('u1')
        contours=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
        dst=np.zeros_like(mask)
        if contours:cv2.drawContours(dst,[max(contours,key=cv2.contourArea)],-1,1,-1)
        out.append(dst)
    return np.stack(out)

def skin(grid):
    # Surface nets: one vertex per mixed cell, one oriented quad per crossing edge.
    offsets=np.indices((2,2,2)).reshape(3,-1).T
    count=np.zeros(np.array(grid.shape)-1,np.uint8)
    for i,j,k in offsets:count+=grid[i:i+len(count),j:j+len(count),k:k+len(count)]
    x=np.array(np.where((count>0)&(count<8))).T
    ids=np.full(count.shape,-1,'i4');ids[tuple(x.T)]=np.arange(len(x))
    parts=[]
    for d in range(3):
        a,b,c=np.roll(np.eye(3,dtype=int),-d,axis=0)
        q=np.array(np.where(np.diff(grid,axis=d)!=0)).T
        quad=np.stack([ids[tuple((q-o).T)] for o in (0,b,b+c,c)],axis=1)
        switch=grid[tuple(q.T)]==0
        quad[switch]=quad[switch][:,[0,3,2,1]]
        parts.extend([quad[:,[0,1,2]],quad[:,[0,2,3]]])
    tri=np.vstack(parts)
    assert len(x)>0 and tri.min()>=0
    return x+.5,tri

def smoothing(f,n):
    src=f.ravel();dst=f[:,[1,2,0]].ravel()
    count=np.bincount(src,minlength=n)[:,None].clip(1)
    def avg(x):
        return accum(src,x[dst],n)/count
    return avg

def search_shape(P,w,C,images,step):
    # Finite studio volume centred on least-squares intersection of optical axes.
    rays=unit(P[:,2,:3]);A=np.eye(3)-rays[:,:,None]*rays[:,None,:]
    center=np.linalg.solve(A.sum(0),np.einsum('nij,nj->i',A,C))
    F=np.linalg.norm(P[0,0,:3]-P[0,2,:3]*(w-1)/2)
    n=int(np.ceil(1.96*np.median(np.linalg.norm(C-center,axis=1))*w/2/F/step))+1
    start=center-step*(n-1)/2
    mask=masks(images)
    grid,=engine('hull',[[len(P),w,n],[step],start,P,mask],['i4','f8','f8','f8','u1'],[((n,n,n),'u1')])
    assert not any(np.take(grid,[0,-1],axis=i).any() for i in range(3))
    x,f=skin(grid)
    return start+x*step,f,mask

def match(P,w,C,images,v,n,m,steps,delta,offset,radius):
    scores=[]
    for eye in C:
        scores.append(np.sum(unit(eye-v)*n,axis=1))
    ids=np.argsort(-np.stack(scores,axis=1),axis=1,kind='stable')[:,:m]
    a,=engine('match',[[len(P),w,len(v),m,steps],[delta,offset,radius],P,v,n,ids,images],
              ['i4','f8','f8','f8','f8','i4','u1'],[((len(v),7),'f8')])
    return a,ids

def solve(path,out,version):
    t=time.perf_counter();meta=read(path/'cameras.json');P,w=settings(meta)
    assert len(meta)<=49
    allowed={m['file'] for m in meta}|{'cameras.json'}
    assert {p.name for p in path.iterdir()}==allowed
    C=np.array([m['C_mm'] for m in meta])
    assert np.max(abs(np.einsum('nij,nj->ni',P,np.c_[C,np.ones(len(C))])))<1e-6
    images=np.stack([load(path/m['file']) for m in meta])
    out.mkdir(parents=True,exist_ok=True)
    v,f,mask=search_shape(P,w,C,images,.72 if version=='v2' else 1.0)
    avg=smoothing(f,len(v))
    for _ in range(5):v+=.57*(avg(v)-v)
    n=normals(v,f)
    for _ in range(5):n=unit(avg(n)+n)
    t1=time.perf_counter()
    a,ids=match(P,w,C,images,v,n,7,45,.6,-24.,1.1)
    move,loss,alt,amp=a[:,:4].T
    accepted=(amp>5)&(loss<24)&(loss<.89*alt)&(move> -23.95)&(move<2.38)
    raw=v+move[:,None]*n
    points=raw.copy();colors=a[:,4:].clip(0,255).astype('u1')
    if version in ('v1','v2'):
        # Denoise the search centre only. Every vertex must pass a new photometric check.
        src=f.ravel();dst=f[:,[1,2,0]].ravel()
        order=np.argsort(src);counts=np.bincount(src)
        neigh=np.full((len(v),counts.max()+1),len(v),int)
        neigh[:,0]=np.arange(len(v))
        neigh[src[order],1+np.arange(len(src))-np.repeat(counts.cumsum()-counts,counts)]=dst[order]
        import warnings
        def median(x,ok):
            vals=np.r_[np.where(ok,x,np.nan),np.nan][neigh]
            with warnings.catch_warnings():
                warnings.simplefilter('ignore',RuntimeWarning)
                return np.nanmedian(vals,axis=1),np.sum(np.isfinite(vals),axis=1)
        guess=move.copy();ok=accepted.copy()
        for j in range(4):
            med,num=median(guess,ok)
            update=num>=2
            guess[update]=med[update];ok=update
        guess[~ok]=0.
        base=v+n*guess[:,None]
        smooth=base.copy()
        for j in range(3):smooth=.5*(smooth+avg(smooth))
        nn=normals(smooth,f)
        for j in range(3):nn=unit(nn+avg(nn))
        nn=np.where(((nn*n).sum(1)>.52)[:,None],nn,n)
        check,ids2=match(P,w,C,images,base,nn,6,17,.25,-2.,1.28)
        delta,err,second,texture=check[:,:4].T
        points=base+nn*delta[:,None]
        evidence=(err<30)&(texture>4.2)&(err<.975*second)&(abs(delta)<1.99)
        disp=((points-v)*n).sum(1)
        med,num=median(disp,evidence)
        accepted=evidence&(num>=3)&(abs(med-disp)<.86)
        # Retain connected photo-supported neighbourhoods. Avoid smoothing across creases.
        for j in range(2):
            med,num=median(disp,accepted)
            accepted&=(num>=3)&(abs(med-disp)<.80)
        points[accepted]+=n[accepted]*(.38*(med-disp)[accepted,None])
        if version=='v2':
            # Cross-check neighbouring patches away from edges and reject detached fragments.
            vals=np.r_[np.where(accepted,disp,np.nan),np.nan][neigh]
            local=(np.abs(vals-disp[:,None])<.64).sum(1)
            accepted&=local>=3
            accepted&=(texture>=5.5)&(err<26)
            dist=np.linalg.norm(points[src]-points[dst],axis=1)
            good=accepted[src]&accepted[dst]&(dist<1.65)
            deg=np.bincount(src[good],minlength=len(v))
            accepted&=deg>=2
            # Use original seven-view colour when the two searches agree.
            agree=(abs(move-disp)<.32)&(loss<err+3)
            check[agree,4:]=a[agree,4:]
        colors=check[:,4:].clip(0,255).astype('u1')
        np.savez_compressed(out/'refine.npz',check=check,ids=ids2,evidence=evidence)
    elif version!='v0':
        raise ValueError(version)
    t2=time.perf_counter()
    edges=points[f]-points[f[:,[1,2,0]]]
    keep=accepted[f].all(1)&((edges*edges).sum(2).max(1)<3.1**2)
    used,inv=np.unique(f[keep].ravel(),return_inverse=True)
    tri=inv.reshape(-1,3).astype('i4')
    verts=points[used];rgb=colors[used]
    ply(out/'points.ply',points[accepted],colors[accepted])
    ply(out/'surface.ply',verts,rgb,tri)
    np.savez_compressed(out/'model.npz',v=verts,f=tri,c=rgb)
    np.savez_compressed(out/'support.npz',seed=v,f=f,raw=raw,a=a,accept=accepted,ids=ids,points=points)
    t3=time.perf_counter()
    z,face=raster(meta,verts,tri)
    # A back face seen through an open mesh is not a valid measurement.
    if len(tri):
        fn=faceinfo(verts,tri)[0]
        for eye,d,idx in zip(C,z,face):
            front=(fn*(eye-verts[tri[:,0]])).sum(1)>0
            d[~np.r_[False,front][idx]]=0
    np.savez_compressed(out/'depth.npz',z=z)
    (out/'views').mkdir(exist_ok=True)
    for row,d,mk in zip(meta,z,mask):
        vis=cv2.applyColorMap(np.clip((605-d)*1.5,0,255).astype('u1'),cv2.COLORMAP_TURBO)[:,:,::-1].copy()
        vis[d==0]=[12,18,28]
        png(out/'views'/row['file'],vis)
    stats=dict(version=version,frames=[m['id'] for m in meta],sha256={k:digest(path/k) for k in sorted(allowed)},
      code={k:digest(ROOT/k) for k in ['reconstruct.py','common.py','core.cs']},seconds=t3-t,
      bounds_s=t1-t,matching_s=t2-t1,export_s=t3-t2,depth_s=time.perf_counter()-t3,
      peak_python_MiB=memory(),gpu_compute=False,seeds=len(v),passed=int(accepted.sum()),vertices=len(verts),faces=len(tri))
    write(out/'run.json',stats)
    print(out,round(t3-t,2),len(v),accepted.sum(),len(verts),len(tri),np.percentile(a[:,:4],[10,50,90],axis=0),flush=True)
if __name__=='__main__':
    solve(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])

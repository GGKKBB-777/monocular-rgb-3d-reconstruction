"""Evaluation only. Reads simulation truth after reconstruction, without ICP or rescaling."""
from common import *
from capture import paint
N=50000
TAU=1.
def sample(v,f,seed):
    n,w=faceinfo(v,f);rng=np.random.default_rng(seed)
    idx=rng.choice(len(f),N,p=w/w.sum())
    b=rng.dirichlet(np.ones(3),N)
    return np.einsum('ijk,ij->ik',v[f[idx]],b),n[idx],idx,b

def nearest(v,f,p):
    a,=engine('dist',[[len(v),len(f),len(p)],v,f,p],['i4','f8','i4','f8'],[((len(p),5),'f8')])
    return a[:,0],a[:,1].astype(int),a[:,2:]

def visible(meta,p,n,z):
    seen=np.zeros(len(p),bool);multi=seen.copy()
    first=np.zeros_like(p)
    for m,d in zip(meta,z):
        u=p@np.array(m['P'])[:,:3].T+np.array(m['P'])[:,3]
        x,y=np.rint(u[:,:2]/u[:,2:]).astype(int).T
        direction=unit(m['C_mm']-p);cos=(direction*n).sum(1)
        hit=(cos>0)&(abs(d[y,x]-u[:,2])<.55/np.maximum(cos,.20))
        seen|=hit
        ok=hit&(cos>=.35)
        has=(first*first).sum(1)>.8
        # Distinct cameras on this rig have separated bearings. Require >= 8 degrees.
        multi|=ok&has&((first*direction).sum(1)<np.cos(np.radians(8)))
        first[~has&ok]=direction[~has&ok]
    return seen,multi

def bounds(x):
    low=x.min(0);high=x.max(0)
    return (high+low)/2,high-low

def evaluate(case,out):
    gt=Path('truth')/case
    meta=read(Path('inputs')/case/'cameras.json')
    run=read(out/'run.json')
    with np.load(gt/'surface.npz') as t:v,f,z=t['v'],t['f'],t['z']
    with np.load(out/'model.npz') as t:x,g,c=t['v'],t['f'],t['c']
    p,n,_,_=sample(v,f,419)
    ref=paint(p,n,case)
    seen,multi=visible(meta,p,n,z)
    center,dim=bounds(v)
    metrics=dict(case=case,visible=seen.mean(),observable=multi.mean(),true_center=center.tolist(),
                 true_size=dim.tolist(),seconds=run['seconds'],peak_python_MiB=run['peak_python_MiB'],
                 faces=len(g),vertices=len(x),passed=run['passed'],seeds=run['seeds'])
    if len(g):
        q,qn,qi,qb=sample(x,g,712)
        backward,idx,weights=nearest(x,g,p)
        forward,match,_=nearest(v,f,q)
        ve,_,_=nearest(v,f,x)
        hit=backward<=TAU
        correct=forward<=TAU
        agree=abs((qn*faceinfo(v,f)[0][match]).sum(1))
        col=np.einsum('ijk,ij->ik',c[g[idx]],weights)
        colerr=abs(ref-col).mean(1)
        cen,size=bounds(x)
        metrics.update(center=cen.tolist(),size=size.tolist(),center_mm=float(np.linalg.norm(cen-center)),
            size_error_mm=(size-dim).tolist(),size_abs_pct=(abs(size/dim-1)*100).tolist(),
            mae_mm=forward.mean(),p50_mm=np.median(forward),p95_mm=np.percentile(forward,95),
            rel_mae_pct=100*forward.mean()/np.linalg.norm(dim),reverse_mm=backward.mean(),
            chamfer_mm=(forward.mean()+backward.mean())/2,normal_abs_cos=agree.mean(),
            rgb_mae=colerr[hit].mean() if hit.any() else None)
        np.savez_compressed(out/'vertex_error.npz',error=ve)
    else:
        backward=np.full(N,np.inf);forward=np.full(N,np.inf);hit=np.zeros(N,bool)
        np.savez_compressed(out/'vertex_error.npz',error=np.zeros(0))
        metrics.update({k:None for k in 'center size center_mm size_error_mm size_abs_pct mae_mm p50_mm p95_mm rel_mae_pct reverse_mm chamfer_mm normal_abs_cos rgb_mae'.split()})
    curve=[]
    for tau in [.25,.5,1.,2.,3.,5.]:
        precision=(forward<=tau).mean();recall=(backward<=tau).mean()
        curve.append(dict(mm=tau,precision=precision if len(g) else None,recall=recall,
                          f1=2*precision*recall/max(1e-12,precision+recall)))
    estimated=np.load(out/'depth.npz')['z']
    valid=(z>0)&(estimated>0)
    errors=abs(z[valid]-estimated[valid])
    metrics.update(curve=curve,recall=hit.mean(),precision=curve[2]['precision'],f1=curve[2]['f1'],
        recovered_observable=(hit&multi).sum()/multi.sum() if multi.any() else None,
        unseen=(~seen).mean(),poor_angle=(seen&~multi).mean(),missed=(multi&~hit).mean(),
        incidental=(hit&~multi).mean(),depth_support=valid.sum()/(z>0).sum(),
        depth_p50_mm=float(np.median(errors)) if len(errors) else None,
        depth_p95_mm=float(np.percentile(errors,95)) if len(errors) else None)
    np.savez_compressed(out/'audit.npz',p=p,ref=ref,seen=seen,multi=multi,dist=backward)
    write(out/'metrics.json',metrics)
    print(out,'R P F MAE p95 CD RGB center',*[round(metrics[k],4) if metrics[k]!=None else '-' for k in
        ['recall','precision','f1','mae_mm','p95_mm','chamfer_mm','rgb_mae','center_mm']],flush=True)
if __name__=='__main__':
    evaluate(sys.argv[1],Path(sys.argv[2]))

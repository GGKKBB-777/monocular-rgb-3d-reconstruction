"""Bundle real arrays for a file:// WebGL viewer, retaining raw evaluation data."""
from common import *
from capture import CASES,OFFSET,printmap
import csv,base64

def pack(x,dtype):
    return base64.b64encode(np.ascontiguousarray(x,dtype=dtype)).decode()
def original(case):
    # Use the actual archived triangle topology, including for contrast diagnostics.
    key=case.removeprefix('gain_')
    _,kind,material,scale=CASES[key]
    with np.load(Path('truth')/key/'surface.npz') as mesh:
        xyz,faces=mesh['v'],mesh['f']
    tex=printmap(kind)
    return dict(p=pack(xyz,'f4'),g=pack(faces,'u4'),offset=OFFSET.tolist(),scale=scale,
                kind=kind,material=material,w=tex.shape[1],h=tex.shape[0],pixels=pack(tex,'u1'))

def asset(case,row,out=None,viewer_only=False):
    out=out or Path('results')/case
    with np.load(out/'model.npz') as m:x,g,c=m['v'],m['f'],m['c']
    with np.load(out/'audit.npz') as a:
        p,ref,seen,multi,dist=[a[k] for k in ('p','ref','seen','multi','dist')]
    ve=np.load(out/'vertex_error.npz')['error']
    support=np.load(out/'support.npz')
    cloud=support['points'][support['accept']]
    colors=np.load(out/'refine.npz')['check'][support['accept'],4:].clip(0,255).astype('u1')
    state=np.where(~seen,3,np.where(~multi,2,np.where(dist>1,1,0)))
    if not viewer_only:
        if not case.startswith('gain_'):ply(Path('truth')/case/'appearance.ply',p,ref)
        ply(out/'sparse.ply',cloud[::16],colors[::16])
    # Keep the evaluation samples independent of the display mesh.
    obj=dict(truth=original(case),p=pack(p,'f4'),ref=pack(ref,'u1'),state=pack(state,'u1'),
        x=pack(x,'f4'),g=pack(g,'u4'),c=pack(c,'u1'),norm=pack(normals(x,g),'f4') if len(g) else '',
        ve=pack(ve,'f4'),cloud=pack(cloud,'f4'),colors=pack(colors,'u1'))
    (Path('web')/(case+'.js')).write_text('display("'+case+'",'+json.dumps(obj)+');',encoding='utf8')
    if viewer_only:return
    if len(x):
        trimmed=np.percentile(x,[.5,99.5],axis=0)
        row['trimmed_size_mm']=(trimmed[1]-trimmed[0]).tolist()
        row['trimmed_center_mm']=float(np.linalg.norm(trimmed.mean(0)-row['true_center']))
    else:row.update(trimmed_size_mm=None,trimmed_center_mm=None)

def main():
    Path('web').mkdir(exist_ok=True)
    if '--viewer-only' in sys.argv:
        for key in CASES:asset(key,{},viewer_only=True)
        for key in ('weak','plain','box'):
            case='gain_'+key
            asset(case,{},Path('tests')/case,viewer_only=True)
        return
    rows=[]
    for key,(label,*_) in CASES.items():
        row=read(Path('results')/key/'metrics.json')
        row.update(label=label)
        asset(key,row);rows.append(row)
    write('summary.json',rows)
    with open('metrics.csv','w',newline='',encoding='utf-8-sig') as s:
        w=csv.DictWriter(s,fieldnames=[k for k in rows[0] if k!='curve'],extrasaction='ignore')
        w.writeheader();w.writerows(rows)
    with open('curves.csv','w',newline='',encoding='utf-8-sig') as s:
        w=csv.writer(s);w.writerow(['case','mm','precision','recall','f1'])
        for row in rows:
            for point in row['curve']:w.writerow([row['case'],*point.values()])
    for key in ('weak','plain','box'):
        case='gain_'+key;folder=Path('tests')/case
        row=read(folder/'metrics.json');row.update(label=CASES[key][0]+' · 增强诊断',case=case)
        asset(case,row,folder);rows.append(row)
    meta=read('inputs/box/cameras.json')
    Path('web/index.js').write_text('const results='+json.dumps(rows,ensure_ascii=False)+';\nconst cameras='+json.dumps(meta)+';',encoding='utf8')
if __name__=='__main__':main()

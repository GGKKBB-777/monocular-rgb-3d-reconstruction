"""Mechanical checks and a blind replay with only RGB, poses and code available locally."""
from common import *
import shutil
from evaluate import nearest
os.environ['OPENBLAS_NUM_THREADS']='1'
meta=read('inputs/box/cameras.json')
summary=read('summary.json')
assert len(meta)==48 and len(summary)==14
for row in summary:
    case=row['case'];inp=Path('inputs')/case;out=Path('results')/case
    run=read(out/'run.json')
    assert read(inp/'cameras.json')==meta and run['frames']==list(range(48))
    for k,sha in run['sha256'].items():assert digest(inp/k)==sha
    for k,sha in run['code'].items():assert digest(k)==sha
    assert len(list(inp.glob('*.png')))==48 and len(list((out/'views').glob('*.png')))==48
    for m in meta:
        for d in (inp,out/'views'):
            assert load(d/m['file']).shape==(384,384,3)
    with np.load(out/'model.npz') as data:
        assert np.isfinite(data['v']).all() and len(data['f'])==row['faces']
        assert data['f'].min()>=0 and data['f'].max()<len(data['v'])
        assert len(data['c'])==len(data['v'])
    assert abs(row['observable']-row['missed']+row['incidental']-row['recall'])<1e-8
    assert all(a['recall']<=b['recall'] for a,b in zip(row['curve'],row['curve'][1:]))
    assert (out/'surface.ply').stat().st_size>row['faces']*13+row['vertices']*15
    for p in ('surface.ply','points.ply','sparse.ply'):
        assert (out/p).read_bytes().startswith(b'ply\nformat binary_little_endian')
    assert (Path('web')/(case+'.js')).exists()
p=np.array([[3.,-4.,2.],[12.,8.,-9.],[-25.,4.,7.]])
err=0
for m in meta:
    R=np.array(m['R']);P=np.array(m['P'])
    assert np.allclose(R@R.T,np.eye(3)) and np.isclose(np.linalg.det(R),1)
    h=np.c_[p,np.ones(len(p))]@P.T
    q=h@np.linalg.inv(m['K']).T@R+m['C_mm']
    err=max(err,np.abs(p-q).max())
assert err<1e-8
d,_,_=nearest(np.array([[0,0,0],[1,0,0],[0,1,0]]),np.array([[0,1,2]]),
              np.array([[.3,.3,3],[1,1,0],[0,-1,0]]))
assert np.allclose(d,[3,np.sqrt(.5),1])
# Independent analytic check of the nearest-surface evaluator for an axis-aligned box.
t=np.load('truth/box/surface.npz')['v']
v=np.load('results/box/model.npz')['v']
a=np.abs(v-(t.max(0)+t.min(0))/2)-np.ptp(t,axis=0)/2
expect=np.linalg.norm(a.clip(0),axis=1)-a.max(1).clip(max=0)
maxdiff=np.max(abs(expect-np.load('results/box/vertex_error.npz')['error']))
assert maxdiff<1e-7
with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
    tmp=Path(tmp)
    for file in ['reconstruct.py','common.py','core.exe','core.cs']:shutil.copyfile(file,tmp/file)
    shutil.copytree('inputs/box',tmp/'anonymous')
    subprocess.run([sys.executable,'-B','reconstruct.py','anonymous','replay','v2'],cwd=tmp,check=True)
    hashes={}
    for file in ['surface.ply','points.ply','depth.npz']:
        hashes[file]=digest(tmp/'replay'/file)
        assert hashes[file]==digest(Path('results/box')/file)
write('verification.json',dict(cases=len(summary),frames=48*len(summary),cam_max_abs_mm=err,analytic_box_max_diff_mm=maxdiff,
                               replay=hashes,numpy=np.__version__,cv2=cv2.__version__,python=sys.version))
print(read('verification.json'))

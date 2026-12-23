"""Supplement only. Keep capture, view count and matching thresholds fixed."""
from common import *
os.environ['OPENBLAS_NUM_THREADS']='1'
for name in ('weak','plain','box'):
    path=Path('inputs')/name;out=Path('tests')/('gain_'+name)
    inp=out/'inputs';inp.mkdir(parents=True,exist_ok=True)
    meta=read(path/'cameras.json');write(inp/'cameras.json',meta)
    for m in meta:
        im=load(path/m['file'])
        fg=(np.max(abs(im.astype('f')-np.median(im[:6],axis=(0,1))),axis=2)>9)
        # Isolate details varying on a scale of a few pixels. Normalize masked blur at edges.
        def low(a):return cv2.GaussianBlur(a,(0,0),3)
        mu=low(im.astype('f')*fg[:,:,None])/np.maximum(low(fg.astype('f'))[:,:,None],1e-4)
        im[fg]=np.clip(135+10*(im[fg]-mu[fg]),32,238).astype('u1')
        png(inp/m['file'],im)
    subprocess.run([sys.executable,'-B','reconstruct.py',inp,out,'v2'],check=True)
    subprocess.run([sys.executable,'-B','evaluate.py',name,out],check=True)

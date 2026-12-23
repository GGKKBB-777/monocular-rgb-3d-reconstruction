"""Shared geometry conventions and binary I/O. No experiment-specific constants."""
import numpy as np, cv2, json, os, sys, tempfile, subprocess, time, hashlib
from pathlib import Path
cv2.setNumThreads(3)
ROOT=Path(__file__).resolve().parent
def write(path,x):
    Path(path).write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf8')
def read(path):return json.loads(Path(path).read_text(encoding='utf8'))
def png(path,img):
    cv2.imencode('.png',img[:,:,::-1] if img.ndim==3 else img)[1].tofile(path)
def load(path):return cv2.imdecode(np.fromfile(path,np.uint8),1)[:,:,::-1]
def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-10)
def faceinfo(v,f):
    a,b,c=v[f].transpose(1,0,2)
    n=np.cross(b-a,c-a)
    return unit(n),np.linalg.norm(n,axis=1)*.5
def normals(v,f):
    n,w=faceinfo(v,f)
    return unit(accum(f,np.repeat(n*w[:,None],3,axis=0),len(v)))
def accum(i,x,n):
    return np.array([np.bincount(i.ravel(),a,minlength=n) for a in x.T]).T
def ply(path,v,c,f=None):
    h=f'ply\nformat binary_little_endian 1.0\ncomment coordinates mm\nelement vertex {len(v)}\nproperty float x\nproperty float y\nproperty float z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\n'
    if f is not None:h+=f'element face {len(f)}\nproperty list uchar int vertex_indices\n'
    with open(path,'wb') as s:
        s.write((h+'end_header\n').encode())
        d=np.empty(len(v),dtype=[('v','<f4',3),('rgb','u1',3)])
        d['v']=v;d['rgb']=c;d.tofile(s)
        if f is not None:
            d=np.empty(len(f),dtype=[('n','u1'),('f','<i4',3)])
            d['n']=3;d['f']=f;d.tofile(s)
def engine(mode,arrays,types,outputs):
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        p=Path(tmp)
        with (p/'i').open('wb') as s:
            for a,t in zip(arrays,types):np.asarray(a,dtype=t).tofile(s)
        subprocess.run([str(ROOT/'core.exe'),mode],cwd=p,check=True)
        with (p/'o').open('rb') as s:
            result=[np.fromfile(s,dtype=t,count=int(np.prod(shape))).reshape(shape) for shape,t in outputs]
            assert not s.read(1)
        return result
def settings(meta):
    return np.array([m['P'] for m in meta]),meta[0]['width']
def raster(meta,v,f):
    P,w=settings(meta)
    shape=(len(P),w,w)
    return engine('raster',[[len(P),w,len(v),len(f)],P,v,f],['i4','f8','f8','i4'],[(shape,'f4'),(shape,'i4')])
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

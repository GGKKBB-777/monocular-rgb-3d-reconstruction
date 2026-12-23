"""Run from this folder. Python 3.12, NumPy 1.26.4 and OpenCV 4.10."""
import os,subprocess,sys,time
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONUTF8='1')
from capture import CASES
from common import write,read
def call(*args):
    subprocess.run([sys.executable,'-B',*map(str,args)],check=True)
if __name__=='__main__':
    if '--capture' in sys.argv:
        call('capture.py')
    cases=[s for s in sys.argv[1:] if not s.startswith('--')] or list(CASES)
    for case in cases:
        out=Path('results')/case
        start=time.perf_counter()
        call('reconstruct.py',Path('inputs')/case,out,'v2')
        call('evaluate.py',case,out)
        print('Done',case,time.perf_counter()-start,flush=True)

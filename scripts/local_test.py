#!/usr/bin/env python3
"""Local single-case correctness + native-only timing; not the official judge."""
import argparse, os, resource, statistics, subprocess, tempfile, time
from pathlib import Path
from caseio import unpack, unpack_output
ROOT=Path(__file__).resolve().parents[1]

def run(argv, *, stdin=None, timeout=30):
    p=subprocess.run(argv,input=stdin,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
    if p.returncode: raise RuntimeError(f'{argv[0]} exited {p.returncode}: {p.stderr.decode(errors="replace")[:1500]}')
    return p.stdout

def cpu_seconds():
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime+r.ru_stime

def main():
    p=argparse.ArgumentParser(); p.add_argument('--check-only',action='store_true'); p.add_argument('--rounds',type=int,default=3); a=p.parse_args()
    if a.rounds<1: p.error('rounds must be positive')
    src,inputs=unpack((ROOT/'testcases/project6/in/001.in').read_bytes())
    expected=unpack_output((ROOT/'testcases/project6/out/001.out').read_bytes())
    assert len(inputs)==len(expected)==1
    for name,data in [('sample.spl',src),('sample.stdin',inputs[0]),('sample.stdout',expected[0])]:
        if (ROOT/'examples'/name).read_bytes()!=data: raise ValueError(f'Public fixture mismatch: {name}')
    if a.check_only: print('[PASS] public case format'); return
    antlr=os.environ.get('ANTLR_JAR','/usr/local/share/antlr/antlr.jar')
    tmp_root=Path.home()/'tmp/project6'; tmp_root.mkdir(parents=True,exist_ok=True); os.environ['TMPDIR']=str(tmp_root)
    with tempfile.TemporaryDirectory(prefix='cs323-p6-',dir=tmp_root) as tmp:
        w=Path(tmp); spl=w/'sample.spl'; spl.write_bytes(src); ll=w/'program.ll'; exe=w/'program'
        ll.write_bytes(run([os.environ.get('JAVA','java'),'-Xmx128m','-cp',f'{ROOT}/target/project.jar:{antlr}','Main','--emit-ir',str(spl)]))
        run([os.environ.get('P6_OPT','opt-19'),'-passes=verify','-disable-output',str(ll)])
        run([os.environ.get('P6_CLANG','clang-19'),'-O0',str(ll),str(ROOT/'runtime/runtime.c'),'-o',str(exe)])
        times=[]; walls=[]
        for i in range(a.rounds+1):
            c=cpu_seconds(); w0=time.perf_counter()
            actual=run([str(exe)],stdin=inputs[0],timeout=20)
            cpu=cpu_seconds()-c; wall=time.perf_counter()-w0
            if actual!=expected[0]: raise RuntimeError(f'Wrong answer: expected {expected[0]!r}, got {actual[:200]!r}')
            if i: times.append(cpu); walls.append(wall)
        print('[PASS] public sample (all executions)')
        print(f'Native CPU median: {statistics.median(times)*1000:.3f} ms; wall median: {statistics.median(walls)*1000:.3f} ms')
        print('Local measurements only; not comparable to official OJ scores.')
if __name__=='__main__':
    try: main()
    except (RuntimeError,ValueError,OSError,subprocess.TimeoutExpired) as e: raise SystemExit(f'[FAIL] {e}')

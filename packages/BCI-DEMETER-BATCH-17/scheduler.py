# BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12 | BCI-DEMETER-FUNCTIONAL-002 | AUTH-01
# BEACON COMPUTING INITIATIVE | BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12
# INT-28 | Dispatch if and only if session authorization, novelty and resource gates pass.
import datetime, fcntl, json, os, pathlib, shutil, signal, stat, subprocess, time
import stable as s
import relational as r
import contextual as c
H={**s.H,'campaign':'DEMETER-BATCH-17','production':'HOLD'}
STATE=pathlib.Path.home()/'.local/state/bci-demeter/autonomous-17'
ARMS=('facts','relations','context')
MAX_RUNS=3; COOLDOWN=30; WALL=300; CPU=240

def pending(store,mem,n):
    # Use actual inherited eligibility and checkpoint fingerprints; never log values.
    facts,_=s.snapshot(store,mem); groups,_=r.snapshot(store,mem); records,_=c.snapshot(store,mem)
    p=s.STATE/'active.pt'; f=s.load_bundle(p) if p.exists() else s.initial(n,s.LEGACY)
    p=r.STATE/'active.pt'; g=r.load(p) if p.exists() else r.empty()
    p=c.STATE/'active.pt'; e=c.load(p) if p.exists() else c.empty()
    desired={'facts':s.fp(facts),'relations':{r.gid(*k):r.digest(v) for k,v in groups.items()},'context':{k:s.ident(v) for k,(_,v) in records.items()}}
    current={'facts':{k:f['experts'][i]['fingerprints'][k] for k,i in f['routes'].items()},'relations':{k:v['digest'] for k,v in g['groups'].items()},'context':{k:v['digest'] for k,v in e['records'].items()}}
    return {a:{'new_or_revised':sum(current[a].get(k)!=v for k,v in desired[a].items()),'removed':len(current[a].keys()-desired[a].keys()),'eligible':len(desired[a]),'revision':s.ident(json.dumps(desired[a],sort_keys=True))} for a in ARMS}

def worker(arm):
    root=pathlib.Path.home()/'BCI/Projects'
    available=int(next(line.split()[1] for line in pathlib.Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:')))*1024
    if available<2*1024**3 or shutil.disk_usage(root).free<1024**3:
        return {'status':'HOLD','promoted':False,'reason':'insufficient available memory or disk space'}
    project,mode={'facts':('BCI-DEMETER-14.1','consolidate'),'relations':('BCI-DEMETER-BATCH-15','learn-relations'),'context':('BCI-DEMETER-BATCH-16','learn-context')}[arm]
    cmd=['/bin/bash','-c','ulimit -t "$1" || exit 3; shift; exec /bin/bash "$@"','bci-worker',str(CPU),str(root/project/'run.sh'),mode,'--authorize']
    env={**os.environ,'OMP_NUM_THREADS':'2','MKL_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'}
    proc=subprocess.Popen(cmd,cwd=root/project,env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,start_new_session=True)
    try:
        out,_=proc.communicate(timeout=WALL)
    except (subprocess.TimeoutExpired,KeyboardInterrupt) as exc:
        try:os.killpg(proc.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        proc.communicate()
        if isinstance(exc,KeyboardInterrupt):return {'status':'INTERRUPTED','promoted':False,'reason':'operator interruption; inspect active checkpoint'}
        return {'status':'TIMEOUT','promoted':False,'reason':'wall budget reached; inspect active checkpoint'}
    try:
        report=json.loads(out[out.index('\n{')+1:] if '\n{' in out else out)
    except (ValueError,TypeError):return {'status':'HOLD','promoted':False,'reason':'worker did not return a valid report','exit_code':proc.returncode}
    passed=(proc.returncode==0 and report.get('status')=='PASS' and report.get('promoted') is True and report.get('after',{}).get('all') is True and report.get('retention',{}).get('all') is True and report.get('serialized_recall',{}).get('all') is True and report.get('frozen_prior_weights') is True)
    return {'status':'PASS' if passed else 'HOLD','promoted':passed,'exit_code':proc.returncode,'after':{k:report.get('after',{}).get(k) for k in ('correct','total')},'retention':{k:report.get('retention',{}).get(k) for k in ('correct','total')},'weight_updates':len(report.get('training',[])),'checkpoint_sha256':report.get('checkpoint_sha256'),'reported_rollback':report.get('rollback_byte_identical')}

def private_file(path,flags):
    fd=os.open(path,flags|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    st=os.fstat(fd)
    if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077 or st.st_nlink!=1:
        os.close(fd);raise ValueError('Unsafe scheduler file')
    return fd

class Scheduler:
    def __init__(self,inspect,run=worker,state=STATE,clock=time.monotonic):
        self.inspect=inspect;self.run=run;self.state=s.safe_dir(state);self.clock=clock;self.enabled=False;self.count=0;self.last=-float('inf');self.failed=set()
    def audit(self,row):
        row={**H,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),**row}
        fd=private_file(self.state/'audit.jsonl',os.O_WRONLY|os.O_CREAT|os.O_APPEND)
        with os.fdopen(fd,'a') as f:
            fcntl.flock(f,fcntl.LOCK_EX);f.write(json.dumps(row,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
    def status(self):
        return {**H,'enabled_for_session':self.enabled,'attempts':self.count,'max_attempts':MAX_RUNS,'cooldown_seconds':COOLDOWN,'worker_wall_seconds':WALL,'worker_cpu_seconds':CPU,'pending':{a:{k:v for k,v in d.items() if k!='revision'} for a,d in self.inspect().items()}}
    def tick(self,now=False):
        if not self.enabled:return {'status':'DISABLED'}
        if self.count>=MAX_RUNS:return {'status':'BUDGET_EXHAUSTED'}
        if not now and self.clock()-self.last<COOLDOWN:return {'status':'COOLDOWN'}
        fd=private_file(self.state/'dispatch.lock',os.O_RDWR|os.O_CREAT)
        with os.fdopen(fd,'r+') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:return {'status':'BUSY'}
            pending=self.inspect();selected=None
            for a in ARMS:
                d=pending[a]
                if d['new_or_revised'] or d['removed']:
                    if (a,d['revision']) in self.failed:return {'status':'HOLD','arm':a,'reason':'previous attempt rejected; review before retry'}
                    selected=a;break
            if selected is None:return {'status':'NO_CHANGE'}
            a=selected;d=pending[a];self.count+=1
            self.audit({'event':'START','arm':a,'attempt':self.count,'new_or_revised':d['new_or_revised'],'removed':d['removed']})
            print('[AUTO] Training '+a+'; bounded foreground worker. Ctrl+C cancels.',flush=True)
            try:result=self.run(a)
            except (ValueError,OSError,RuntimeError) as exc:result={'status':'HOLD','promoted':False,'reason':type(exc).__name__}
            self.last=self.clock()
            if result.get('status')!='PASS':self.failed.add((a,d['revision']));self.enabled=False
            self.audit({'event':'FINISH','arm':a,'attempt':self.count,'result':result})
            return {'arm':a,**result}
    def command(self,t):
        if t=='/auto on':
            self.audit({'event':'AUTHORIZE_SESSION'});self.enabled=True;return {'status':'ENABLED','scope':'eligible active local memories; this session only','max_attempts':MAX_RUNS,'note':'next ordinary input triggers evaluation; /auto now checks immediately'}
        if t=='/auto off':self.enabled=False;self.audit({'event':'DISABLE_SESSION'});return {'status':'DISABLED'}
        if t=='/auto status':return self.status()
        if t=='/auto now':return self.tick(now=True)
        return {'status':'HOLD','reason':'use /auto on, off, status or now'}

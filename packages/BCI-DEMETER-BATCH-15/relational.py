# BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12 | BCI-DEMETER-FUNCTIONAL-002 | AUTH-01
# BEACON COMPUTING INITIATIVE | BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12
# INT-25/26 | Promote if and only if acquisition, retention and integrity gates pass.
import argparse, copy, fcntl, hashlib, json, os, tempfile, re
from pathlib import Path
import torch
import stable as s
H={**s.H,'campaign':'DEMETER-BATCH-15','production':'HOLD'}
STATE=Path.home()/'.local/state/bci-demeter/relational-15'
RELATIONS=('is part of','is related to','belongs to','depends on','is derived from')
LIMIT=128; MAX_EXPERTS=64; MAX_DEPTH=4

def gid(a,r):return s.ident(json.dumps([a,r],separators=(',',':')))
def slot(a,r,i):return json.dumps([a,r,i],separators=(',',':'))
def digest(values):return s.ident(json.dumps(values,separators=(',',':')))
def snapshot(store,mem):
    rows=store._query("SELECT * FROM records WHERE active=1 AND kind IN ('association','link','relation','edge') ORDER BY subject,relation,id")
    groups={}; excluded=0
    for row in rows:
        a,r,b=s.key(row['subject']),s.key(row['relation']),s.key(row['value'])
        if r not in RELATIONS or not a or not b or len(a.encode())>100 or len(b.encode())>64 or mem.SECRET.search(a+' '+r+' '+b):
            excluded+=1;continue
        groups.setdefault((a,r),set()).add(b)
    groups={k:sorted(v) for k,v in groups.items()}
    if sum(map(len,groups.values()))>LIMIT:raise ValueError('Relationship capacity exceeded; prior checkpoint unchanged')
    return groups,excluded

def empty():return {'format':1,'parent':s.PIN,'experts':[],'groups':{}}
def load(path):
    b=s.safe_load(path)
    if b['format']!=1 or b['parent']!=s.PIN or len(b['experts'])>MAX_EXPERTS:raise ValueError('Relation checkpoint format mismatch')
    for e in b['experts']:
        if s.wh(e['weights'])!=e['weight_hash']:raise ValueError('Relation weights failed integrity check')
    for g in b['groups'].values():
        for k,i in g['routes'].items():
            if not isinstance(i,int) or i<0 or i>=len(b['experts']) or k not in b['experts'][i]['fingerprints']:raise ValueError('Invalid relation route')
    return b

def raw(b,a,r):
    # No database, target lookup or expected answer is supplied to this decoder.
    g=b['groups'].get(gid(a,r))
    if g is None:return None
    out=[]
    for j in range(g['count']):
        k=slot(a,r,j); h=s.ident(k); i=g['routes'].get(h)
        if i is None:return None
        e=b['experts'][i];m=s.Expert();m.load_state_dict(e['weights']);m.eval()
        v=s.decode(m,s.vec(k)[None])[0]
        if v is None or s.ident(v)!=e['fingerprints'][h]:return None
        out.append(v)
    return out if digest(out)==g['digest'] else None

def recall(b,groups,a,r):
    values=groups.get((a,r));g=b['groups'].get(gid(a,r))
    if values is None or g is None or digest(values)!=g['digest']:return None
    return raw(b,a,r)

def evaluate(b,groups):
    correct=0;total=0
    for (a,r),v in groups.items():
        out=raw(b,a,r);total+=len(v)
        if out==v:correct+=len(v)
    return {'correct':correct,'total':total,'all':correct==total}

def paths(b,groups,start,relation='is part of',depth=MAX_DEPTH):
    # Deterministic bounded composition of neural-decoded edges, not a learned inference algorithm.
    queue=[(start,[start])];out=[];unknown=[];visited=0
    while queue:
        a,p=queue.pop(0)
        if len(p)-1>=depth:continue
        visited+=1
        if visited>512:raise ValueError('Traversal budget exceeded')
        vs=recall(b,groups,a,relation)
        if vs is None:
            unknown.append(a);continue
        for v in vs:
            if v in p:continue
            route=p+[v];out.append(route);queue.append((v,route))
    return out,sorted(set(unknown))

def fact_hash(p):return s.sha(p.read_bytes()) if p.exists() else None

def consolidate(store,mem,state=STATE,fact_path=s.STATE/'active.pt',force_reject=False):
    torch.set_num_threads(2);state=s.safe_dir(state);path=state/'active.pt'
    fd=os.open(state/'train.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX);store.db.execute('BEGIN IMMEDIATE');tmp=None
        try:
            parent=fact_hash(fact_path)
            if parent is None:raise ValueError('Qualified Batch 14.1 factual checkpoint required')
            old=load(path) if path.exists() else empty();oldhash=fact_hash(path);b=copy.deepcopy(old)
            groups,excluded=snapshot(store,mem)
            retained={k:v for k,v in groups.items() if old['groups'].get(gid(*k),{}).get('digest')==digest(v)}
            new={k:v for k,v in groups.items() if k not in retained};b['groups']={gid(*k):old['groups'][gid(*k)] for k in retained}
            print(f'[01] Relationships: {sum(map(len,groups.values()))}; retained groups: {len(retained)}; new/revised groups: {len(new)}',flush=True)
            entries={};routes={};logs=[]
            for (a,r),vs in new.items():
                for j,v in enumerate(vs):entries[slot(a,r,j)]=v
            def train(keys,seed):
                if len(b['experts'])>=MAX_EXPERTS:raise ValueError('Expert capacity exceeded')
                try:e,report=s.train_expert({k:entries[k] for k in keys},seed)
                except s.FitFailure:
                    if len(keys)==1:raise
                    mid=len(keys)//2;train(keys[:mid],seed+1);train(keys[mid:],seed+2);return
                if not report['weights_changed']:raise ValueError('No neural weight change')
                e['weight_hash']=s.wh(e['weights']);i=len(b['experts']);b['experts'].append(e);logs.append(report)
                routes.update({s.ident(k):i for k in keys})
            keys=sorted(entries)
            for i in range(0,len(keys),s.SHARD):train(keys[i:i+s.SHARD],25100+i)
            for (a,r),vs in new.items():
                b['groups'][gid(a,r)]={'count':len(vs),'digest':digest(vs),'routes':{s.ident(slot(a,r,j)):routes[s.ident(slot(a,r,j))] for j in range(len(vs))}}
            print(f'[02] Neural relationship groups trained: {len(logs)}',flush=True)
            after=evaluate(b,groups);ret=evaluate(b,retained);frozen=[s.wh(e['weights']) for e in old['experts']]==[s.wh(e['weights']) for e in b['experts'][:len(old['experts'])]]
            report={**H,'status':'HOLD','edges':after['total'],'excluded':excluded,'retained_edges':ret['total'],'training':logs,'after':after,'retention':ret,'frozen_prior_weights':frozen,'fact_checkpoint_unchanged':parent==fact_hash(fact_path),'promoted':False}
            if after['all'] and ret['all'] and frozen and report['fact_checkpoint_unchanged'] and (groups or oldhash) and not force_reject:
                fd,tmp=tempfile.mkstemp(dir=state,prefix='.candidate-')
                with os.fdopen(fd,'wb') as f:torch.save(b,f);f.flush();os.fsync(f.fileno())
                report['serialized_recall']=evaluate(load(Path(tmp)),groups)
                if report['serialized_recall']['all'] and parent==fact_hash(fact_path):
                    os.replace(tmp,path);tmp=None;dfd=os.open(state,os.O_RDONLY|os.O_DIRECTORY);os.fsync(dfd);os.close(dfd)
                    report.update(status='PASS',promoted=True,checkpoint_sha256=fact_hash(path))
            if not report['promoted'] and oldhash:report['rollback_byte_identical']=oldhash==fact_hash(path)
            print('[03] Qualification:',report['status'],flush=True);return report
        finally:
            if tmp:Path(tmp).unlink(missing_ok=True)
            store.db.rollback()

def main():
    import neural_memory as n, memory_arm as mem
    p=argparse.ArgumentParser();p.add_argument('mode',nargs='?',default='talk',choices=['talk','verify','learn-relations','relations','infer']);p.add_argument('subject',nargs='?');p.add_argument('--relation',choices=RELATIONS,default='is part of');p.add_argument('--authorize',action='store_true');a=p.parse_args();os.umask(0o077);torch.set_num_threads(2)
    if n.parent()!=s.PIN:raise SystemExit('[HOLD] Parent pin mismatch')
    if a.mode=='verify':
        s.load_bundle(s.STATE/'active.pt');print('[PASS] Batch 15 interface imports, parent pin and qualified fact checkpoint');return 0
    store=mem.Store(mem.DEFAULT);intent=s.fit_intent();session=mem.Session(store,Path.home()/'.local/state/bci-demeter/batch10/evidence.sqlite3')
    def query(subject,relation,infer=False):
        groups,_=snapshot(store,mem);path=STATE/'active.pt'
        if not path.exists():return '[HOLD] Relationships not yet consolidated; /learn-relations.'
        b=load(path);subject=s.key(subject)
        if infer:
            ps,unknown=paths(b,groups,subject,relation)
            return json.dumps({'source':'NEURAL EDGES + DETERMINISTIC PATH COMPOSITION','paths':ps,'unknown_frontier':unknown,'depth_limit':MAX_DEPTH,'closed_world':False,'evidence_status':'stored user assertions; not independently verified'},indent=2)
        values=recall(b,groups,subject,relation)
        return '[NEURAL RELATION] '+subject+' — '+relation+' → '+', '.join(values) if values else '[UNKNOWN/HOLD] No current qualified relation; absence is not established.'
    def run(t):
        if t=='/learn-relations':return json.dumps(consolidate(store,mem),indent=2)
        if t=='/consolidate':return json.dumps(s.consolidate(store,mem,n),indent=2)
        if t.startswith('/relations '):
            parts=t[11:].split('|',1);r=s.key(parts[1]) if len(parts)>1 else 'is part of'
            if r not in RELATIONS:return '[HOLD] Unsupported relation'
            return query(parts[0],r)
        if t.startswith('/infer '):return query(t[7:],'is part of',True)
        q=s.key(t)
        for pattern,r in [(r'what is (.+) part of','is part of'),(r'what does (.+) belong to','belongs to'),(r'what does (.+) depend on','depends on'),(r'what is (.+) related to','is related to'),(r'what is (.+) derived from','is derived from')]:
            match=re.fullmatch(pattern,q)
            if match:return query(match[1],r)
        explicit=t.startswith('/neural ');q=t[8:] if explicit else t;facts,_=s.snapshot(store,mem);label=s.select(q,facts,intent)
        if label:
            path=s.safe_dir(s.STATE)/'active.pt';b=s.load_bundle(path) if path.exists() else s.initial(n,s.LEGACY);v=s.recall(b,n,label,facts[label],q)
            return '[NEURAL] '+v if v is not None else '[HOLD] Fact not qualified; /consolidate.'
        if explicit:return '[HOLD] Unsupported or ambiguous neural question.'
        return '[EXPLICIT/BASELINE] '+session.answer(t)
    try:
        if a.mode=='learn-relations':
            if not a.authorize:p.error('requires --authorize')
            r=consolidate(store,mem);print(json.dumps(r,indent=2));return 0 if r['promoted'] else 2
        if a.mode in ('relations','infer'):
            if not a.subject:p.error('subject required')
            print(query(a.subject,a.relation,a.mode=='infer'));return 0
        print('DEMETER 15 | /learn-relations | /relations SUBJECT | RELATION | /infer SUBJECT | /consolidate (facts) | /quit')
        while True:
            try:t=input('You> ').strip()
            except (EOFError,KeyboardInterrupt):break
            if t=='/quit':break
            if t:
                try:print('DEMETER> '+run(t))
                except (ValueError,OSError,RuntimeError,KeyError) as e:print('[HOLD]',e)
    finally:store.close()
if __name__=='__main__':raise SystemExit(main())

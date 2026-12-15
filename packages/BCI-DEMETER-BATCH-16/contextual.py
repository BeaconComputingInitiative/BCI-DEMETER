# BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12 | BCI-DEMETER-FUNCTIONAL-002 | AUTH-01
# BEACON COMPUTING INITIATIVE | BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12
# INT-27: promote if and only if all acquisition, retention and integrity gates pass.
import copy, fcntl, json, os, re, tempfile
from pathlib import Path
import torch
import stable as s
import relational as r
H={**s.H,'campaign':'DEMETER-BATCH-16','production':'HOLD'}
STATE=Path.home()/'.local/state/bci-demeter/contextual-16'
LIMIT=64; CHUNKS=256; EXPERTS=64; MAX_BYTES=1024

def chunks(value):
    out=[]; part=''
    for c in value:
        if len((part+c).encode())>64:out.append(part);part=''
        part+=c
    if part:out.append(part)
    return out

def rid(topic,record):return s.ident(json.dumps([topic,record],separators=(',',':')))
def slot(record,j):return 'context '+record+' '+str(j)
def snapshot(store,mem):
    rows=store._query("SELECT * FROM records WHERE active=1 AND kind IN ('episode','note') ORDER BY subject,id")
    records={};excluded=0
    for row in rows:
        topic=s.key(row['subject']);value=row['value'];record=rid(topic,str(row['id']))
        if not topic or len(topic.encode())>100 or not value or len(value.encode())>MAX_BYTES or mem.SECRET.search(topic+' '+value):excluded+=1;continue
        records[record]=(topic,value)
    if len(records)>LIMIT or sum(len(chunks(v)) for _,v in records.values())>CHUNKS:raise ValueError('Context capacity exceeded; previous checkpoint unchanged')
    return records,excluded

def empty():return {'format':1,'parent':s.PIN,'experts':[],'records':{}}
def load(path):
    b=s.safe_load(path)
    if b['format']!=1 or b['parent']!=s.PIN or len(b['experts'])>EXPERTS or len(b['records'])>LIMIT:raise ValueError('Context bundle format mismatch')
    for e in b['experts']:
        if s.wh(e['weights'])!=e['weight_hash']:raise ValueError('Context weight integrity mismatch')
    for k,g in b['records'].items():
        if not 1<=g['count']<=CHUNKS or len(g['routes'])!=g['count']:raise ValueError('Invalid chunk count')
        for j in range(g['count']):
            h=s.ident(slot(k,j));i=g['routes'].get(h)
            if not isinstance(i,int) or not 0<=i<len(b['experts']) or h not in b['experts'][i]['fingerprints']:raise ValueError('Invalid context route')
    return b

def raw(b,record):
    # No database content or plaintext answer table is supplied to the decoder.
    g=b['records'].get(record)
    if not g:return None
    out=[];models={}
    for j in range(g['count']):
        k=slot(record,j);h=s.ident(k);i=g['routes'][h];e=b['experts'][i]
        if i not in models:
            m=s.Expert();m.load_state_dict(e['weights']);models[i]=m.eval()
        v=s.decode(models[i],s.vec(k)[None])[0]
        if v is None or s.ident(v)!=e['fingerprints'][h]:return None
        out.append(v)
    v=''.join(out)
    return v if s.ident(v)==g['digest'] else None

def evaluate(b,records):
    good=0;cg=0;total=0;fail=[]
    for k,(_,v) in records.items():
        n=len(chunks(v));total+=n
        if raw(b,k)==v:good+=1;cg+=n
        else:fail.append(k)
    return {'correct':good,'total':len(records),'all':good==len(records),'chunks_in_exact_records':cg,'total_chunks':total,'failed_record_ids':fail}

def current(b,record,value):
    g=b['records'].get(record)
    return raw(b,record) if g and g['digest']==s.ident(value) else None

def retrieve(b,records,topic):
    topic=s.key(topic);out=[];held=0
    for k,(t,v) in records.items():
        if t!=topic:continue
        text=current(b,k,v)
        if text is None:held+=1
        else:out.append(text)
    return out,held

STOP=set('a an the is are was were do does did of to in on about what which who why how tell me you my and or for with'.split())
def evidence(texts,question):
    # Deterministic evidence selection, not neural language generation or entailment.
    terms=set(s.key(question).split())-STOP
    if not terms:return []
    ranked=[]
    for text in texts:
        for sentence in re.split(r'(?<=[.!?])\s+|\n+',text):
            score=len(terms & set(s.key(sentence).split()))
            if score:ranked.append((score,sentence))
    return [v for _,v in sorted(ranked,key=lambda x:(-x[0],x[1]))[:3]]

def consolidate(store,mem,state=STATE,parents=None,force_reject=False):
    torch.set_num_threads(2);state=s.safe_dir(state);path=state/'active.pt'
    parents=parents if parents is not None else (s.STATE/'active.pt',r.STATE/'active.pt')
    fd=os.open(state/'train.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX);store.db.execute('BEGIN IMMEDIATE');tmp=None
        try:
            pins=[r.fact_hash(p) for p in parents]
            if any(h is None for h in pins):raise ValueError('Qualified factual and relational checkpoints required')
            old=load(path) if path.exists() else empty();oldhash=r.fact_hash(path);b=copy.deepcopy(old)
            records,excluded=snapshot(store,mem)
            retained={k:v for k,v in records.items() if old['records'].get(k,{}).get('digest')==s.ident(v[1])}
            new={k:v for k,v in records.items() if k not in retained};b['records']={k:old['records'][k] for k in retained}
            print(f'[01] Context records: {len(records)}; retained: {len(retained)}; new/revised: {len(new)}',flush=True)
            entries={slot(k,j):v for k,(_,text) in new.items() for j,v in enumerate(chunks(text))};routes={};logs=[]
            def train(keys,seed):
                if len(b['experts'])>=EXPERTS:raise ValueError('Context expert capacity exceeded')
                try:e,report=s.train_expert({k:entries[k] for k in keys},seed)
                except s.FitFailure:
                    if len(keys)==1:raise
                    mid=len(keys)//2;train(keys[:mid],seed+1);train(keys[mid:],seed+2);return
                if not report['weights_changed']:raise ValueError('No neural weight change')
                e['weight_hash']=s.wh(e['weights']);i=len(b['experts']);b['experts'].append(e);logs.append(report);routes.update({s.ident(k):i for k in keys})
            keys=sorted(entries)
            for i in range(0,len(keys),s.SHARD):train(keys[i:i+s.SHARD],27100+i)
            for k,(_,v) in new.items():
                count=len(chunks(v));b['records'][k]={'count':count,'digest':s.ident(v),'routes':{s.ident(slot(k,j)):routes[s.ident(slot(k,j))] for j in range(count)}}
            print(f'[02] Context experts trained: {len(logs)}',flush=True)
            after=evaluate(b,records);ret=evaluate(b,retained);frozen=[s.wh(e['weights']) for e in old['experts']]==[s.wh(e['weights']) for e in b['experts'][:len(old['experts'])]]
            unchanged=pins==[r.fact_hash(p) for p in parents]
            report={**H,'status':'HOLD','records':len(records),'new_records':len(new),'retained_records':len(retained),'excluded':excluded,'training':logs,'after':after,'retention':ret,'frozen_prior_weights':frozen,'parent_checkpoints_unchanged':unchanged,'promoted':False}
            if after['all'] and ret['all'] and frozen and unchanged and (records or oldhash) and not force_reject:
                fd,tmp=tempfile.mkstemp(dir=state,prefix='.candidate-')
                with os.fdopen(fd,'wb') as f:torch.save(b,f);f.flush();os.fsync(f.fileno())
                report['serialized_recall']=evaluate(load(Path(tmp)),records)
                if report['serialized_recall']['all'] and pins==[r.fact_hash(p) for p in parents]:
                    os.replace(tmp,path);tmp=None;dfd=os.open(state,os.O_RDONLY|os.O_DIRECTORY);os.fsync(dfd);os.close(dfd)
                    report.update(status='PASS',promoted=True,checkpoint_sha256=r.fact_hash(path))
            if not report['promoted'] and oldhash:report['rollback_byte_identical']=oldhash==r.fact_hash(path)
            print('[03] Qualification:',report['status'],flush=True);return report
        finally:
            if tmp:Path(tmp).unlink(missing_ok=True)
            store.db.rollback()

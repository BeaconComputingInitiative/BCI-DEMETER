# BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12 | BCI-DEMETER-FUNCTIONAL-002 | AUTH-01
# BEACON COMPUTING INITIATIVE | BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12
# DEMETER-MEMORY-R01 | Store and recall if and only if the applicable integrity and authorization gates pass.
import argparse, hashlib, json, os, re, sqlite3, stat, unicodedata, uuid
from datetime import datetime, timezone
from pathlib import Path

HEADER='BEACON COMPUTING INITIATIVE'; SEAL='CJB-DEV-2026-12'
DEFAULT=Path.home()/'.local/state/bci-demeter/memory/recall.sqlite3'
SECRET=re.compile(r'\b(passwords?|passphrases?|api[ -]?keys?|access[ -]?tokens?|private[ -]?keys?|credentials?|seed phrase|social security|credit card|pin code|secret[s]?)\b',re.I)
STOP=set('a an the my i me you your is was are were do did does what about of to for and in on at that it please tell recall remember know can could'.split())
ALIASES={'favourite':'favorite','colour':'color','organisation':'organization','job':'occupation','workplace':'employer','project':'project','birthday':'birthday'}
FIELDS=('id','kind','subject','relation','value','topic','time','session','source','active')

def clean(s,limit=1500):
    s=unicodedata.normalize('NFKC',s).strip().rstrip('.!?').strip()
    if not s or len(s)>limit or any(unicodedata.category(c).startswith('C') for c in s):raise ValueError('Invalid or oversized memory text')
    return s

def tokens(s):return [ALIASES.get(w,w) for w in re.findall(r'[^\W_]+',s.casefold())]
def key(s):return ' '.join(tokens(clean(s,160))) or (_ for _ in ()).throw(ValueError('Empty memory label'))
def stamp():return datetime.now(timezone.utc).isoformat(timespec='microseconds')
def digest(r):return hashlib.sha256(json.dumps([r[k] for k in FIELDS],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def check(r):
    if digest(r)!=r['sha256']:raise ValueError('Memory record integrity mismatch; recall withheld')
    return dict(r)

class Store:
    def __init__(self,path,session=None):
        os.umask(0o077);path=Path(path).absolute();path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        if path.parent.is_symlink() or path.parent.stat().st_uid!=os.getuid() or path.parent.stat().st_mode & 0o077:raise ValueError('Memory directory must be private and user-owned')
        if path.parent.resolve()!=path.parent:raise ValueError('Memory directory cannot traverse symbolic links')
        fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
        try:
            st=os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode & 0o077 or st.st_nlink!=1:raise ValueError('Memory database must be a private regular file')
        finally:os.close(fd)
        self.db=sqlite3.connect(path,timeout=10);self.db.row_factory=sqlite3.Row;self.session=session or uuid.uuid4().hex
        self.db.execute('PRAGMA foreign_keys=ON');self.db.execute('PRAGMA secure_delete=ON');self.db.execute('PRAGMA journal_mode=DELETE');self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY,kind TEXT NOT NULL,subject TEXT NOT NULL,relation TEXT NOT NULL,value TEXT NOT NULL,topic TEXT NOT NULL,time TEXT NOT NULL,session TEXT NOT NULL,source TEXT NOT NULL,active INTEGER NOT NULL CHECK(active IN(0,1)),sha256 TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS exact_lookup ON records(kind,subject,relation,active,time);
        CREATE INDEX IF NOT EXISTS edges ON records(kind,value,active);
        CREATE TABLE IF NOT EXISTS recall_feedback(record_id TEXT NOT NULL REFERENCES records(id) ON DELETE CASCADE,term TEXT NOT NULL,weight INTEGER NOT NULL CHECK(weight BETWEEN -5 AND 5),PRIMARY KEY(record_id,term));
        CREATE INDEX IF NOT EXISTS feedback_term ON recall_feedback(term);
        CREATE VIRTUAL TABLE IF NOT EXISTS recall_index USING fts5(subject,relation,value,topic,content='records',content_rowid='rowid');
        CREATE TRIGGER IF NOT EXISTS record_insert AFTER INSERT ON records BEGIN INSERT INTO recall_index(rowid,subject,relation,value,topic) VALUES(new.rowid,new.subject,new.relation,new.value,new.topic); END;
        CREATE TRIGGER IF NOT EXISTS record_delete AFTER DELETE ON records BEGIN INSERT INTO recall_index(recall_index,rowid,subject,relation,value,topic) VALUES('delete',old.rowid,old.subject,old.relation,old.value,old.topic); END;''')
    def close(self):self.db.close()
    def _query(self,sql,args=()):return [check(r) for r in self.db.execute(sql,args)]
    def facts(self,label,history=False):return self._query('SELECT * FROM records WHERE kind=\'fact\' AND subject=? '+('' if history else 'AND active=1 ')+'ORDER BY time DESC,id',(self.resolve(label),))
    def resolve(self,label):
        current=key(label);seen=set()
        for _ in range(8):
            if current in seen:raise ValueError('Alias cycle; please clarify')
            seen.add(current)
            rows=self._query("SELECT * FROM records WHERE kind='link' AND relation='alias for' AND subject=? AND active=1",(current,))
            targets={r['value'] for r in rows}
            if not targets:return current
            if len(targets)!=1:raise ValueError('Conflicting alias definitions; please clarify')
            current=targets.pop()
        raise ValueError('Alias depth exceeded')
    def write(self,kind,subject,relation,value,topic='',correct=False):
        subject=key(subject);relation=key(relation);value=clean(value);topic=key(topic) if topic else ''
        if kind=='fact':subject=self.resolve(subject)
        if kind not in ('fact','episode','link') or SECRET.search(' '.join((subject,relation,value,topic))):raise ValueError('Credential-like or unsupported memory; not saved')
        if kind=='link':
            value=key(value)
            if relation=='alias for' and (subject==value or self.resolve(value)==subject):raise ValueError('Alias cycle refused')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            old=self._query('SELECT * FROM records WHERE kind=? AND subject=? AND relation=? AND active=1',(kind,subject,relation))
            same=next((r for r in old if r['value'].casefold()==value.casefold() and r['topic']==topic),None)
            if same and (not correct or len(old)==1):self.db.commit();return same,'duplicate'
            if correct:
                if kind!='fact' and not (kind=='link' and relation=='alias for'):raise ValueError('Only facts and alias definitions can be corrected')
                for r in old:
                    r['active']=0;self.db.execute('UPDATE records SET active=0,sha256=? WHERE id=?',(digest(r),r['id']))
            r=dict(zip(FIELDS,(uuid.uuid4().hex,kind,subject,relation,value,topic,stamp(),self.session,'user_statement',1)))
            r['sha256']=digest(r);self.db.execute('INSERT INTO records VALUES(?,?,?,?,?,?,?,?,?,?,?)',tuple(r[k] for k in (*FIELDS,'sha256')));self.db.commit()
            return r,'conflict' if (kind=='fact' or relation=='alias for') and old and not correct else 'corrected' if correct and old else 'saved'
        except BaseException:self.db.rollback();raise
    def query_terms(self,query):
        normalized=key(query)
        # User-taught aliases extend the vocabulary without code or schema changes.
        for r in self._query("SELECT * FROM records WHERE kind='link' AND relation='alias for' AND active=1 ORDER BY length(subject) DESC LIMIT 2000"):
            if re.search(r'(?<!\w)'+re.escape(r['subject'])+r'(?!\w)',normalized):
                normalized=re.sub(r'(?<!\w)'+re.escape(r['subject'])+r'(?!\w)',self.resolve(r['subject']),normalized)
        return list(dict.fromkeys(w for w in tokens(normalized) if w not in STOP))[:20]
    def search(self,query,limit=8):
        q=self.query_terms(clean(query,300))
        if not q:return []
        expression=' OR '.join('"'+w.replace('"','""')+'"' for w in q)
        rows=self._query('SELECT r.* FROM recall_index JOIN records r ON r.rowid=recall_index.rowid WHERE recall_index MATCH ? AND r.active=1 ORDER BY bm25(recall_index),r.time DESC LIMIT 150',(expression,))
        ph=','.join('?' for _ in q)
        learned=self.db.execute(f'SELECT record_id,SUM(weight) FROM recall_feedback WHERE term IN ({ph}) GROUP BY record_id',q)
        weights=dict(learned)
        # Positive feedback can retrieve even when an earlier query used different wording.
        for rid in sorted(weights,key=weights.get,reverse=True)[:50]:
            if weights[rid]>0 and not any(r['id']==rid for r in rows):rows.extend(self._query('SELECT * FROM records WHERE id=? AND active=1',(rid,)))
        def score(r):
            groups=[set(tokens(r[k])) for k in ('subject','relation','topic','value')];terms=set(q)
            return (sum(len(terms&g)*w for g,w in zip(groups,(5,2,4,1)))+max(-12,min(12,weights.get(r['id'],0)*3)),len(terms&set().union(*groups)),r['time'])
        return sorted(rows,key=score,reverse=True)[:limit]
    def feedback(self,query,prefix,positive):
        if not re.fullmatch(r'[0-9a-f]{8,32}',prefix):raise ValueError('Use the memory ID shown in the recall result')
        with self.db:
            rows=self._query('SELECT * FROM records WHERE id LIKE ? AND active=1',(prefix+'%',))
            if len(rows)!=1:raise ValueError('Memory ID absent or ambiguous')
            terms=self.query_terms(query)
            if not terms:raise ValueError('No usable query terms')
            for term in terms:
                self.db.execute('INSERT INTO recall_feedback VALUES(?,?,?) ON CONFLICT(record_id,term) DO UPDATE SET weight=max(-5,min(5,weight+excluded.weight))',(rows[0]['id'],term,1 if positive else -1))
        return rows[0]['id']
    def related(self,entity,depth=2):
        entity=self.resolve(entity);seen={entity};front=[entity];out=[];ids=set()
        for level in range(1,depth+1):
            nxt=[]
            for x in front[:32]:
                for r in self._query('SELECT * FROM records WHERE kind=\'link\' AND active=1 AND (subject=? OR value=?) ORDER BY time DESC LIMIT 32',(x,x)):
                    if r['id'] not in ids:ids.add(r['id']);out.append((level,r))
                    y=r['value'] if r['subject']==x else r['subject']
                    if y not in seen:seen.add(y);nxt.append(y)
                    if len(out)>=32:return out
            front=nxt
        return out
    def recent(self,kind=None):return self._query('SELECT * FROM records WHERE active=1 '+('AND kind=? ' if kind else '')+'ORDER BY time DESC LIMIT 20',(kind,) if kind else ())
    def forget(self,label):
        k=key(label)
        with self.db:
            if re.fullmatch(r'[0-9a-f]{8,32}',label):
                rows=self._query('SELECT * FROM records WHERE id LIKE ?',(label+'%',))
                if len(rows)>1:raise ValueError('Ambiguous memory ID')
            else:rows=self._query('SELECT * FROM records WHERE id=? OR subject=? OR topic=? OR (kind=\'link\' AND value=?)',(label,k,k,k))
            self.db.executemany('DELETE FROM records WHERE id=?',[(r['id'],) for r in rows]);return len(rows)
    def forget_all(self):
        with self.db:return self.db.execute('DELETE FROM records').rowcount

def cite(r):return f"[memory {r['id'][:12]} | {r['time'][:19]} UTC | user statement]"
def describe(r):
    if r['kind']=='link':s=f"{r['subject']} — {r['relation']} → {r['value']}"
    elif r['kind']=='episode':s=f"{r['topic']}: {r['value']}"
    else:s=f"{r['subject']}: {r['value']}"
    return s+' '+cite(r)+(' (superseded)' if not r['active'] else '')
def render(rows):return '\n'.join(describe(r) for r in rows) if rows else 'I do not have matching saved information.'
def recall_fact(store,label):
    rows=store.facts(label)
    if not rows:return None
    if len({r['value'].casefold() for r in rows})>1:return 'You gave me conflicting statements. Please clarify or explicitly correct this fact:\n'+render(rows)
    return 'You told me '+describe(rows[0])+'.'

def handle(store,text):
    text=clean(text);s=text.casefold()
    if s in ('what can you do','what are you capable of doing','what are your capabilities'):return 'I support bounded arithmetic, read-only system awareness, persistent user-stated facts, episodes, associations, aliases, revision history and feedback-adjusted recall.'
    if s in ('what do you remember','what do you remember about me','show my memories','/memories'):return render(store.recent())
    if s in ('what happened recently','show my recent episodes','/episodes'):return render(store.recent('episode'))
    if s=='forget all my memories':return 'Type confirm forget all my memories to remove this conversational store. Other DEMETER stores are unchanged.'
    if s=='confirm forget all my memories':return f'Removed {store.forget_all()} memory records from this store.'
    m=re.fullmatch(r'forget (?:about |that |my )?(.+)',text,re.I)
    if m:return f'Removed {store.forget(m[1])} exact matching records, including revisions and direct links.'
    m=re.fullmatch(r'(?:history of|show history of|what did i previously tell you about|when did i tell you about) (?:my )?(.+)',text,re.I)
    if m:return render(store.facts(m[1],history=True))
    m=re.fullmatch(r'(?:what is related to|what is connected to|how is .*? connected to|show connections for) (.+)',text,re.I)
    if m:
        rows=store.related(m[1]);return '\n'.join(f'{n} hop(s): '+describe(r) for n,r in rows) if rows else 'No saved associations for that topic.'
    m=re.fullmatch(r'(?:what do you remember about|what did i tell you about|recall memories about|find memories about|search memories for) (.+)',text,re.I)
    if m:return render(store.search(m[1]))
    m=re.fullmatch(r'(?:when i say|(?:remember that )?) ?(.+?) (?:i mean|means|is another name for) (.+)',text,re.I)
    if m and (s.startswith('when i say ') or s.startswith('remember that ')):
        r,status=store.write('link',m[1],'alias for',m[2]);return 'Vocabulary '+status+': '+describe(r)
    m=re.fullmatch(r'(?:remember|record) (?:an? )?(?:episode|event) (.+?)\s*:\s*(.+)',text,re.I)
    if m:
        r,status=store.write('episode',m[1],'reported event',m[2],m[1]);return 'Episode '+status+': '+describe(r)
    m=re.fullmatch(r'remember that (.+?) (is part of|belongs to|depends on|works with|is related to|is owned by) (.+)',text,re.I)
    if m:
        r,status=store.write('link',m[1],m[2],m[3]);return 'Association '+status+': '+describe(r)
    m=re.fullmatch(r'(?:remember|link) (?:relationship )?(.+?)\s*->\s*(.+?)\s*->\s*(.+)',text,re.I)
    if m:
        r,status=store.write('link',m[1],m[2],m[3]);return 'Association '+status+': '+describe(r)
    if s in ('who am i','what is my name','do you remember my name','tell me my name','what did i say my name was','remember my name','can you recall my name'):return recall_fact(store,'name') or 'I do not have your name saved.'
    personal={'where do i work':'employer','where do i live':'residence','what do i prefer':'preference'}
    if s in personal:return recall_fact(store,personal[s]) or 'I do not have that saved fact.'
    m=re.fullmatch(r'(?:what is my|what was my|recall|tell me my|what is) (.+)',text,re.I)
    if m:
        a=recall_fact(store,m[1]);
        if a:return a
        if s.startswith('recall ') and ' at time ' not in s:return render(store.search(m[1]))
        if key(m[1]).startswith('favorite '):return 'I do not have that saved fact.'
    m=re.fullmatch(r'(?:actually,? |correct: )?(?:my name is|call me) (.+)',text,re.I)
    if m:label,value='name',m[1]
    else:
        natural=[(r'(?:actually,? )?i work (?:at|for) (.+)','employer'),(r'(?:actually,? )?i live in (.+)','residence'),(r'(?:actually,? )?i prefer (.+)','preference'),(r'(?:actually,? )?i use (.+) as my (.+)',None)]
        for pattern,field in natural:
            n=re.fullmatch(pattern,text,re.I)
            if n:
                label,value=(field,n[1]) if field else (n[2],n[1]);break
        else:label=value=None
        m=re.fullmatch(r'(?:remember (?:that )?|actually,? |correct: )?my (.{1,100}?) is (.+)',text,re.I)
        if label is not None:pass
        elif m:label,value=m[1],m[2]
        else:
            m=re.fullmatch(r'(?:remember (?:that )?|correct: )(.+?)\s*:\s*(.+)',text,re.I)
            if m:label,value=m[1],m[2]
            else:
                m=re.fullmatch(r'remember that (.{1,100}?) (?:is|are) (.+)',text,re.I)
                if m:
                    r,status=store.write('fact',m[1],'user assertion',m[2]);return 'Memory '+status+': '+describe(r)
                m=re.fullmatch(r'remember (?:that )?(.+)',text,re.I)
                if m:
                    r,status=store.write('episode','note','reported statement',m[1],'general');return 'Note '+status+': '+describe(r)
                return None
    if '?' in text:raise ValueError('A question cannot be saved as a fact')
    r,status=store.write('fact',label,'user assertion',value,correct=s.startswith(('actually ','actually,','correct:')))
    if status=='conflict':return 'Saved as conflicting evidence; I will not choose between your statements. Say “Actually, my '+label+' is …” to correct it. '+cite(r)
    return 'Memory '+status+': '+describe(r)

class Session:
    def __init__(self,store,db):self.store=store;self.db=db;self.parent=None;self.last=None;self.topic=None
    def answer(self,text):
        try:
            if text.rstrip().endswith('?') and re.match(r'(?i)^(?:my |actually,? (?:my |i )|i |call me |when i say |remember (?!my name\b)|record |link |correct:)',text):return '[HOLD] Please state the information rather than asking a question.'
            s=text.strip().casefold().rstrip('.!?')
            fb=re.fullmatch(r'(?:memory (?:was )?)?(helpful|not helpful|relevant|not relevant) ([0-9a-f]{8,32})',s)
            if fb:
                if not self.topic:return '[HOLD] Run a topic recall before giving feedback.'
                rid=self.store.feedback(self.topic,fb[2],fb[1] in ('helpful','relevant'))
                return 'Recall ranking updated for '+rid[:12]+'. Facts and neural weights unchanged.'
            if s in ('repeat that','say that again','repeat your last answer','what was your last answer'):return self.last or 'No previous answer in this session.'
            if s in ('tell me more about that','what else do you remember about that'):
                result=render(self.store.search(self.topic)) if self.topic else 'No prior recall topic in this session.'
            else:
                result=handle(self.store,text)
                m=re.fullmatch(r'(?:what do you remember about|what did i tell you about|recall memories about|find memories about|search memories for) (.+)',s)
                if m:self.topic=m[1]
            if result is not None:self.last=result;return result
            if self.parent is None:
                import torch,batch13
                torch.set_num_threads(2);self.parent=batch13.Session(*batch13.load(),self.db)
            out=self.parent.answer(text)
            if out.get('response'):self.last=out['response'];return self.last
            return '[HOLD] '+out.get('reason','Unqualified request')
        except (ValueError,OSError,sqlite3.Error,RuntimeError) as e:return '[HOLD] '+str(e)

def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['talk','ask']);p.add_argument('text',nargs='?');p.add_argument('--memory-db',type=Path,default=DEFAULT);p.add_argument('--db',type=Path,default=Path.home()/'.local/state/bci-demeter/batch10/evidence.sqlite3');a=p.parse_args()
    store=Store(a.memory_db);s=Session(store,a.db)
    try:
        if a.mode=='ask':
            if not a.text:p.error('ask requires text')
            print(s.answer(a.text));return
        print('DEMETER Memory R01 | adaptive persistent facts, episodes, associations, aliases and ranked recall | /memories, /episodes, /clear, /quit')
        while True:
            try:t=input('You> ').strip()
            except (EOFError,KeyboardInterrupt):break
            if t=='/quit':break
            if t=='/clear':s.last=s.topic=s.parent=None;print('DEMETER> Session cleared; saved memories retained.');continue
            if t:print('DEMETER> '+s.answer(t))
    finally:store.close()
if __name__=='__main__':main()

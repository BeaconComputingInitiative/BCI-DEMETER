# BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12 | BCI-DEMETER-FUNCTIONAL-002 | AUTH-01
# BEACON COMPUTING INITIATIVE | BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12
# Native learned clause-level semantic supervision; no answer rules at inference.
import re, torch
from torch import nn
import torch.nn.functional as F
from foundation.model import BYTE

def words(s): return re.findall(r'\w+|[^\w\s]',s.casefold())
def clauses(s): return [x.strip() for x in re.split(r'[.!?]+',s) if x.strip()]
def encode(rows, labels=False):
    # Fixed dimensions prevent batch-dependent padding effects. Punctuation splitting is not semantic parsing.
    n=len(rows); C,W,B=5,32,32
    e=torch.zeros(n,C,W,B,dtype=torch.long);q=torch.zeros(n,W,B,dtype=torch.long)
    er=torch.full((n,C,W),-100,dtype=torch.long);qr=torch.full((n,W),-100,dtype=torch.long)
    aux=torch.full((n,C,5),-100,dtype=torch.long)
    def fill(dst, toks):
        if len(toks)>W or any(len(t.encode())>B for t in toks):raise ValueError('Input outside pilot bounds')
        for j,t in enumerate(toks):dst[j,:len(t.encode())]=torch.tensor([BYTE+b for b in t.encode()])
    def roles(toks, subj, prop):
        z=torch.zeros(len(toks),dtype=torch.long)
        for phrase,role in ((subj,1),(prop,2)):
            p=words(phrase)
            hits=[j for j in range(len(toks)-len(p)+1) if toks[j:j+len(p)]==p]
            if not hits:raise ValueError(('annotation span missing',toks,phrase))
            j=hits[-1];z[j:j+len(p)]=role
        return z
    for i,r in enumerate(rows):
        cs=clauses(r['evidence']); qt=words(r['question']);
        if not cs or len(cs)>C or not qt:raise ValueError('Invalid clause count or question')
        fill(q[i],qt)
        for j,s in enumerate(cs):fill(e[i,j],words(s))
        if not labels:continue
        w=r['world'];subj,prop=w['query'];qr[i,:len(qt)]=roles(qt,subj,prop)
        facts=[(a,b,int(v)) for a,b,v in w['facts']]+[(a,b,2) for a,b in w.get('unknown',[])]
        for j,s in enumerate(cs):
            matches=[(a,b,v) for a,b,v in facts if s.casefold().endswith(f'{a} is {"not " if v==0 else ""}{b}'.casefold()) and ((v==2)==('unknown whether' in s.casefold()))]
            if len(matches)!=1:raise ValueError(('ambiguous supervision',s,matches))
            a,b,v=matches[0];t=words(s);er[i,j,:len(t)]=roles(t,a,b)
            em=int(a.casefold()==subj.casefold());pm=int(b.casefold()==prop.casefold());aux[i,j]=torch.tensor([em,pm,em*pm,int(em*pm and v!=2),v])
    return e,q,er,qr,aux,torch.tensor([r.get('label',2) for r in rows])
class Repair(nn.Module):
    def __init__(self):
        super().__init__();self.emb=nn.Embedding(303,24,padding_idx=0);self.char=nn.Conv1d(24,32,3,padding=1);self.rnn=nn.GRU(32,24,batch_first=True,bidirectional=True);self.role=nn.Linear(48,3)
        self.match=nn.Sequential(nn.Linear(48*4+8,64),nn.GELU(),nn.Linear(64,11));self.final=nn.Sequential(nn.Linear(11*2,32),nn.GELU(),nn.Linear(32,3))
    def seq(self,t):
        n,w,b=t.shape;mask=t.ne(0).any(-1);x=self.emb(t.reshape(-1,b)).transpose(1,2);x=F.gelu(self.char(x)).masked_fill(~t.reshape(-1,b).ne(0).unsqueeze(1),-1e4).amax(-1).reshape(n,w,32);x=x.masked_fill(~mask.unsqueeze(-1),0)
        # Pack to avoid backward GRU reading padding.
        packed=nn.utils.rnn.pack_padded_sequence(x,mask.sum(1).clamp_min(1).cpu(),batch_first=True,enforce_sorted=False);h,_=self.rnn(packed);h,_=nn.utils.rnn.pad_packed_sequence(h,batch_first=True,total_length=w);return h,self.role(h),mask
    def forward(self,e,q,details=False):
        n,c,w,b=e.shape;et=e.flatten(0,1);qt=q[:,None].expand(-1,c,-1,-1).reshape(n*c,w,b)
        eh,er,em=self.seq(et);qh,qr,qm=self.seq(qt);ep=er.softmax(-1)*em[...,None];qp=qr.softmax(-1)*qm[...,None]
        eq=(et[:,:,None,:]==qt[:,None,:,:]).all(-1)&em[:,:,None]&qm[:,None,:];eq=eq.float()
        # Soft role-aligned overlap, not symbolic assertion evaluation.
        v=[];pooled=[]
        for k in (1,2):
            a=ep[:,:,k];d=qp[:,:,k];joint=eq*a[:,:,None]*d[:,None,:];v.extend([joint.sum((1,2))/(a.sum(1)*d.sum(1)).clamp_min(.01),joint.sum((1,2))/a.sum(1).clamp_min(.01),joint.sum((1,2))/d.sum(1).clamp_min(.01),joint.amax((1,2))]);pooled.extend([(eh*a[...,None]).sum(1)/a.sum(1,keepdim=True).clamp_min(.01),(qh*d[...,None]).sum(1)/d.sum(1,keepdim=True).clamp_min(.01)])
        raw=self.match(torch.cat(pooled+ [torch.stack(v,1)],1)).reshape(n,c,11);mask=em.any(1).reshape(n,c)
        z=self.final(torch.cat((raw.masked_fill(~mask[...,None],-1e4).amax(1),(raw*mask[...,None]).sum(1)/mask.sum(1,keepdim=True).clamp_min(1)),1))
        return (z,er.reshape(n,c,w,3),qr.reshape(n,c,w,3)[:,0],raw) if details else z

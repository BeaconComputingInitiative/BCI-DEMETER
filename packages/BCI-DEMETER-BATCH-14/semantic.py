# BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12 | BCI-DEMETER-FUNCTIONAL-002 | AUTH-01
# BEACON COMPUTING INITIATIVE | BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12
# DEMETER-F02 — learned semantic front end; no answer rules in inference.
import re
import torch
from torch import nn
from foundation.model import BYTE, QUERY, STATE, OPS, SEP, ENTITY

def tokenize(pairs):
    es,qs=zip(*[(re.findall(r'\w+|[^\w\s]',e.casefold()),re.findall(r'\w+|[^\w\s]',q.casefold())) for e,q in pairs]);w=max(len(x) for x in (*es,*qs));c=max(len(s.encode()) for x in (*es,*qs) for s in x)
    if w>128 or c>64:raise ValueError('Text exceeds pilot bounds')
    def pack(rows):
        a=torch.zeros((len(rows),w,c),dtype=torch.long)
        for i,r in enumerate(rows):
            for j,s in enumerate(r):
                b=[BYTE+x for x in s.encode()];a[i,j,:len(b)]=torch.tensor(b)
        return a
    return pack(es),pack(qs)
class Semantic(nn.Module):
    def __init__(self):
        super().__init__();self.emb=nn.Embedding(303,32,padding_idx=0);self.char=nn.Conv1d(32,48,3,padding=1);self.word=nn.GRU(49,32,batch_first=True);self.head=nn.Sequential(nn.Linear(64,48),nn.GELU(),nn.Linear(48,3))
    def encode(self,t,other):
        b,w,c=t.shape;v=self.emb(t.flatten(0,1)).transpose(1,2);h=self.char(v).gelu() if hasattr(torch.Tensor,'gelu') else torch.nn.functional.gelu(self.char(v));cm=t.flatten(0,1).ne(0);h=h.masked_fill(~cm.unsqueeze(1),-1e4).max(-1).values.reshape(b,w,48);mask=t.ne(0).any(-1);om=other.ne(0).any(-1);h=h.masked_fill(~mask.unsqueeze(-1),0);match=(t[:,:,None,:]==other[:,None,:,:]).all(-1)&mask[:,:,None]&om[:,None,:]
        h,_=self.word(torch.cat((h,match.any(-1).float().unsqueeze(-1)),dim=-1));return h.masked_fill(~mask.unsqueeze(-1),-1e4).max(1).values
    def forward(self,e,q):return self.head(torch.cat((self.encode(e,q),self.encode(q,e)),dim=-1))
def bridge(foundation,logits):
    # One-predicate verification interface: learned state AND known TRUE.
    a=logits.argmax(-1);s=torch.tensor([QUERY,STATE[0],OPS[0],STATE[1],SEP,ENTITY+12,ENTITY+13],device=a.device).repeat(len(a),1);s[:,1]=a+STATE[0];return foundation(s)['conclusion']

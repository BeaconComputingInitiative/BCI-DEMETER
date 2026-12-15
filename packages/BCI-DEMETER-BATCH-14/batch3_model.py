# BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12 | BCI-DEMETER-FUNCTIONAL-002 | AUTH-01
# BEACON COMPUTING INITIATIVE | BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12
# DEMETER R04: learned roles, role-restricted token equality, learned aggregation.
import torch
from torch import nn
from batch_model import Repair
class Repair04(Repair):
 def __init__(self):
  super().__init__();self.align=nn.Sequential(nn.Linear(8,24),nn.GELU(),nn.Linear(24,8));self.route=nn.Sequential(nn.Linear(14,32),nn.GELU(),nn.Linear(32,3))
 def forward(self,e,q,details=False):
  n,c,w,b=e.shape;et=e.flatten(0,1);qt=q[:,None].expand(-1,c,-1,-1).reshape(n*c,w,b)
  eh,er,em=self.seq(et);qh,qr,qm=self.seq(qt);ep=er.softmax(-1)*em[...,None];qp=qr.softmax(-1)*qm[...,None]
  eq=(et[:,:,None,:]==qt[:,None,:,:]).all(-1)&em[:,:,None]&qm[:,None,:];eq=eq.float();v=[];pooled=[];strict=[]
  for k in (1,2):
   a=ep[:,:,k];d=qp[:,:,k];joint=eq*a[:,:,None]*d[:,None,:];v.extend([joint.sum((1,2))/(a.sum(1)*d.sum(1)).clamp_min(.01),joint.sum((1,2))/a.sum(1).clamp_min(.01),joint.sum((1,2))/d.sum(1).clamp_min(.01),joint.amax((1,2))]);pooled.extend([(eh*a[...,None]).sum(1)/a.sum(1,keepdim=True).clamp_min(.01),(qh*d[...,None]).sum(1)/d.sum(1,keepdim=True).clamp_min(.01)])
   # Token coverage over learned role assignments. No truth labels or symbolic answer rules.
   aa=(er.argmax(-1)==k)&em;dd=(qr.argmax(-1)==k)&qm;hit=eq.bool()&aa[:,:,None]&dd[:,None,:];ac=hit.any(2).sum(1)/aa.sum(1).clamp_min(1);dc=hit.any(1).sum(1)/dd.sum(1).clamp_min(1);strict.extend([ac,dc,aa.sum(1).eq(dd.sum(1)).float(),((ac==1)&(dc==1)).float()])
  raw=self.match(torch.cat(pooled+[torch.stack(v,1)],1));raw=torch.cat((raw[:,:8]+self.align(torch.stack(strict,1)),raw[:,8:]),1).reshape(n,c,11);mask=em.any(1).reshape(n,c)
  prob=torch.cat([raw[...,j:j+2].softmax(-1)[...,1:2] for j in (0,2,4,6)]+[raw[...,8:].softmax(-1)],-1)
  rel=prob[...,3:4];state=prob[...,4:];route=torch.cat((prob,rel*state,prob[...,2:3]*state,mask[...,None].float()),-1)
  r=self.route(route);z=r.masked_fill(~mask[...,None],-1e4).amax(1)+self.final(torch.cat((raw.masked_fill(~mask[...,None],-1e4).amax(1),(raw*mask[...,None]).sum(1)/mask.sum(1,keepdim=True).clamp_min(1)),1))
  return (z,er.reshape(n,c,w,3),qr.reshape(n,c,w,3)[:,0],raw) if details else z

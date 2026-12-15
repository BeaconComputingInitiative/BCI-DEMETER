# BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12 | BCI-DEMETER-FUNCTIONAL-002 | AUTH-01
# BEACON COMPUTING INITIATIVE | BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12
# R08: learned clause sufficiency and learned aggregation.
import torch
from torch import nn
from batch3_model import Repair04
class Repair08(Repair04):
 def __init__(self):
  super().__init__();self.sufficient=nn.Sequential(nn.Linear(7,24),nn.GELU(),nn.Linear(24,3));self.aggregate=nn.Sequential(nn.Linear(7,24),nn.GELU(),nn.Linear(24,3))
 def local(self,raw):
  prob=torch.cat([raw[...,j:j+2].softmax(-1)[...,1:2] for j in (0,2,4,6)]+[raw[...,8:].softmax(-1)],-1);return self.sufficient(prob)
 def forward(self,e,q,details=False):
  _,er,qr,raw=super().forward(e,q,True);mask=e.ne(0).any(-1).any(-1);p=self.local(raw).softmax(-1)*mask[...,None];features=torch.cat([p.amax(1),p.sum(1)/mask.sum(1,keepdim=True).clamp_min(1),mask.sum(1,keepdim=True).float()/5],-1);z=self.aggregate(features);return (z,er,qr,raw) if details else z

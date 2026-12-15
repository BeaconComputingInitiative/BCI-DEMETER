# BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12 | BCI-DEMETER-FUNCTIONAL-002 | AUTH-01
# BEACON COMPUTING INITIATIVE | BEACON COMPUTING INITIATIVE | CJB-DEV-2026-12
# DEMETER-F01 — original native neural foundation; no inherited weights.
from dataclasses import dataclass
import torch
from torch import nn

PAD, BOS, EOS, QUERY, SEP = 0, 1, 2, 3, 4
BYTE = 5
STATE = (261, 262, 263)  # False, True, Unknown
OPS = (264, 265, 266, 267, 268, 269)  # AND, OR, NOT, IMPLIES, IFF, XOR
ENTITY = 270
LABELS = ('False', 'True', 'Unknown')

@dataclass(frozen=True)
class Config:
    vocab: int = 303
    width: int = 128
    heads: int = 4
    ff: int = 256
    encoder_layers: int = 4
    relation_layers: int = 1
    decoder_layers: int = 2
    context: int = 1024


def encode_text(text):
    return [BOS, *[BYTE+b for b in text.encode('utf-8')], EOS]


def decode_text(ids):
    return bytes(i-BYTE for i in ids if BYTE <= i < BYTE+256).decode('utf-8', errors='strict')


class Demeter(nn.Module):
    def __init__(self, cfg=Config()):
        super().__init__()
        self.cfg = cfg
        d = cfg.width
        self.tokens = nn.Embedding(cfg.vocab,d,padding_idx=PAD)
        self.positions = nn.Embedding(cfg.context,d)
        def block():
            return nn.TransformerEncoderLayer(d,cfg.heads,cfg.ff,dropout=0.0,activation='gelu',batch_first=True,norm_first=True)
        self.encoder = nn.TransformerEncoder(block(),cfg.encoder_layers,norm=nn.LayerNorm(d),enable_nested_tensor=False)
        self.relations = nn.TransformerEncoder(block(),cfg.relation_layers,norm=nn.LayerNorm(d),enable_nested_tensor=False)
        self.state_head = nn.Linear(d,3)
        self.relation_head = nn.Linear(d,6)
        self.conclusion_head = nn.Sequential(nn.LayerNorm(d),nn.Linear(d,d),nn.GELU(),nn.Linear(d,3))
        # F01 expression is deliberately restricted to the learned conclusion distribution.
        self.conclusion_bridge = nn.Linear(3,d)
        self.decoder_tokens = nn.Embedding(cfg.vocab,d,padding_idx=PAD)
        self.decoder_positions = nn.Embedding(cfg.context,d)
        self.decoder = nn.TransformerDecoder(nn.TransformerDecoderLayer(d,cfg.heads,cfg.ff,dropout=0.0,activation='gelu',batch_first=True,norm_first=True),cfg.decoder_layers,norm=nn.LayerNorm(d))
        self.output = nn.Linear(d,cfg.vocab)
        self.reset_parameters()

    def reset_parameters(self):
        # Independently initialize cloned transformer layers; avoid identical initial blocks.
        for m in self.modules():
            if isinstance(m,nn.Linear):
                nn.init.xavier_uniform_(m.weight)
                if m.bias is not None: nn.init.zeros_(m.bias)
            elif isinstance(m,nn.Embedding):
                nn.init.normal_(m.weight,std=0.02)
                if m.padding_idx is not None:
                    with torch.no_grad(): m.weight[m.padding_idx].zero_()
            elif isinstance(m,nn.LayerNorm):
                nn.init.ones_(m.weight); nn.init.zeros_(m.bias)
            elif isinstance(m,nn.MultiheadAttention):
                nn.init.xavier_uniform_(m.in_proj_weight)
                if m.in_proj_bias is not None: nn.init.zeros_(m.in_proj_bias)

    def _check(self,x):
        if x.ndim!=2 or x.dtype!=torch.long or not 0<x.shape[1]<=self.cfg.context:
            raise ValueError('Invalid token shape/type/context')
        if torch.any((x<0)|(x>=self.cfg.vocab)) or torch.any((x==PAD).all(1)):
            raise ValueError('Invalid token IDs or entirely padded row')

    def forward(self,source):
        self._check(source)
        if source.shape[1]<7 or not torch.all(source[:,0]==QUERY):
            raise ValueError('F01 expects a structured query beginning with QUERY')
        # F01 accepts the typed fixture interface only; no natural-language claims.
        valid = ((source[:,1]>=STATE[0]) & (source[:,1]<=STATE[-1]) &
                 (source[:,3]>=STATE[0]) & (source[:,3]<=STATE[-1]) &
                 (source[:,2]>=OPS[0]) & (source[:,2]<=OPS[-1]) &
                 source[:,4].eq(SEP) & (source[:,5]>=ENTITY) & (source[:,6]>=ENTITY))
        if not torch.all(valid) or torch.any(source[:,7:]!=PAD):
            raise ValueError('Malformed typed F01 query')
        pos=torch.arange(source.size(1),device=source.device)
        pad=source.eq(PAD)
        x=self.tokens(source)+self.positions(pos)
        encoded=self.encoder(x,src_key_padding_mask=pad)
        relational=self.relations(encoded,src_key_padding_mask=pad)
        # No ground-truth labels, symbolic solver, or decoder targets enter this pathway.
        return {'states':self.state_head(encoded[:,[1,3]]),
                'relation':self.relation_head(relational[:,2]),
                'conclusion':self.conclusion_head(relational[:,0]),
                'encoded':encoded,'relational':relational}

    def express(self,conclusion_logits,target):
        self._check(target)
        pos=torch.arange(target.size(1),device=target.device)
        x=self.decoder_tokens(target)+self.decoder_positions(pos)
        memory=self.conclusion_bridge(conclusion_logits.softmax(-1)).unsqueeze(1)
        causal=torch.ones(target.size(1),target.size(1),device=target.device,dtype=torch.bool).triu(1)
        return self.output(self.decoder(x,memory,tgt_mask=causal,tgt_key_padding_mask=target.eq(PAD)))

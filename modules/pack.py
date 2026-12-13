# SPDX-License-Identifier: GPL-3.0-or-later
"""Pack trusted UER Flax tensors only, without pickle or installing an ML runtime."""
from pathlib import Path
from hashlib import sha256
import io,struct,sys,math
specs={
 '19cd8430e8c69b35c0f7cc4d6962acbb66fe8250a799132f3a918ccf67d42ab3':(128,2,'f7863b040bae29ac474065729355252248c92d41141c1e09fbf21dd3e593a238'),
 '45efcb7a87181f59d0bf7538f21710fb818034dfb1a5da63d632bbce63695469':(256,4,'45bbac6b341c319adc98a532532882e91a9cefc0329aa57bac9ae761c27b291c')}
def parse(f):
 def num(n):return int.from_bytes(f.read(n),'big')
 t=f.read(1)[0]
 if t<128:return t
 if 128<=t<144:return {parse(f):parse(f) for _ in range(t-128)}
 if 144<=t<160:return [parse(f) for _ in range(t-144)]
 if 160<=t<192:return f.read(t-160).decode()
 if 196<=t<=198:return f.read(num(1<<(t-196)))
 if 199<=t<=201:
  length=num(1<<(t-199))
  if num(1)!=1:raise ValueError('only dense arrays')
  return parse(io.BytesIO(f.read(length)))
 if 204<=t<=206:return num(1<<(t-204))
 if 217<=t<=219:return f.read(num(1<<(t-217))).decode()
 raise ValueError(t)
src=Path(sys.argv[1]);data=(src/'flax_model.msgpack').read_bytes()
h,n,vhash=specs[sha256(data).hexdigest()]
vocab=(src/'vocab.txt').read_bytes()
if sha256(vocab).hexdigest()!=vhash:raise ValueError('vocab')
weights={}
def unpack(root,pre=''):
 for k,v in root.items():
  if isinstance(v,dict):unpack(v,pre+k+'.')
  else:
   shape,fmt,buf=v
   if fmt!='float32' or len(buf)!=4*math.prod(shape):raise ValueError(k)
   weights[pre+k]=(shape,buf)
unpack(parse(io.BytesIO(data)))
if len(sys.argv)==2:
 for name,(shape,_) in weights.items():print(name,shape)
 sys.exit()
v=vocab.decode().replace('\r','').split('\n')[:-1]
if len(v)!=21128 or v[100:104]!=['[UNK]','[CLS]','[SEP]','[MASK]']:raise ValueError('bad ids')
# Remap the four special tokens and only the supported single Hanzi.
ids=[100,101,102,103]+[i for i,x in enumerate(v) if len(x)==1 and 0x4e00<=ord(x)<=0x9fff]
with open(sys.argv[2],'wb') as f:
 f.write(struct.pack('<4sIII',b'FP03',h,n,len(ids)))
 for i in ids:f.write(struct.pack('<H',ord(v[i]) if i>=104 else 0))
 def tensor(name,*dims,rows=False):
  shape,buf=weights.pop(name)
  if tuple(shape)!=dims:raise ValueError((shape,dims))
  if rows:
   stride=len(buf)//21128
   for i in ids:f.write(buf[i*stride:(i+1)*stride])
  else:f.write(buf)
 def dense(name,a,b):
  tensor(name+'.kernel',a,b);tensor(name+'.bias',b)
 def norm(name):
  tensor(name+'.LayerNorm.scale',h);tensor(name+'.LayerNorm.bias',h)
 emb='bert.embeddings'
 tensor(emb+'.word_embeddings.embedding',21128,h,rows=True)
 tensor('cls.predictions.bias',21128,rows=True)
 tensor(emb+'.position_embeddings.embedding',512,h)
 tensor(emb+'.token_type_embeddings.embedding',2,h)
 norm(emb)
 for i in range(n):
  p='bert.encoder.layer.'+str(i)+'.'
  for t in ['query','key','value']:dense(p+'attention.self.'+t,h,h)
  dense(p+'attention.output.dense',h,h);norm(p+'attention.output')
  dense(p+'intermediate.dense',h,4*h)
  dense(p+'output.dense',4*h,h);norm(p+'output')
 dense('cls.predictions.transform.dense',h,h);norm('cls.predictions.transform')
 if weights:raise ValueError(list(weights))
print(sys.argv[2],len(ids))

import hashlib,json,os,stat
from pathlib import Path
root=Path('/data/tasks/feature-8227-importa_gim9c2mm');project='kd_8227_pair366';tag=project+'_app_base:php84-366r10'
h=lambda b:hashlib.sha256(b).hexdigest()
def read(path,limit):
 assert path.resolve(strict=True)==path
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,'rb') as f:
  before=os.fstat(f.fileno());assert stat.S_ISREG(before.st_mode) and before.st_nlink==1
  data=f.read(limit+1);assert len(data)<=limit
  stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
  assert stamp(before)==stamp(os.fstat(f.fileno()))==stamp(path.stat(follow_symlinks=False))
 return data
base=Path('/data/agent-docker-models');task=base/h(str(root).encode());clone=h(str(root).encode())
paths={'claim':base/'projects'/(h(project.encode())+'.json'),'saved_model':task/(h(project.encode())+'.json'),
 'receipt':task/'successful-builds'/clone/(h(tag.encode())+'.json')}
state={name:h(read(path,1048576)) for name,path in paths.items()}
# Only inspect existing exact capture directories, not source or sibling roots.
matched=[]
for directory in (root/'.kandev/pair-366/metadata-c376',root/'co-up/.kandev/pair-366/metadata-c376'):
 if not directory.exists():continue
 assert directory.resolve()==directory and not directory.is_symlink()
 files=list(directory.iterdir());assert len(files)<=32
 for path in files:
  s=path.lstat()
  if not stat.S_ISREG(s.st_mode) or s.st_size!=3847:continue
  data=read(path,3847)
  if h(data)!='a845131848a61e3efe094e721696bf85bfc7665e86ce7a2554d839ae98aa2978':continue
  obj=json.loads(data);assert isinstance(obj,list) and len(obj)==1 and isinstance(obj[0],dict)
  matched.append({'sha256':h(data),'bytes':len(data),'top_fields':sorted(obj[0]),'config_fields':sorted(obj[0].get('Config',{})),
   'engine_id_equals_reported_native_target':obj[0].get('Id')=='sha256:b341fecdb97d66942f1eb3501343760ffdb1e26e9c77a603eca31354fd3bd137'})
assert len(matched)==1,'exact capture not uniquely found; do not expand search'
print(json.dumps({'protected_sha256':state,'capture_schema_only':matched[0],'values_exported':False,'engine_calls':0,'task_commands':0},sort_keys=True))

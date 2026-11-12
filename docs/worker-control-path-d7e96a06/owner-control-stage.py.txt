"""Original-owner-only byte-exact manifest CONTROL staging, request d7e96a06.

This is not a worker command, manifest generator or activation. It reads one
identified nonsecret control artifact and creates one supported control outside
all selected directories. No source/cache file or opaque credential is read.
"""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys

REQUEST='d7e96a06-0ff8-4a9b-bf44-2f26ec845f3e'
ROOT=Path('/data/tasks/8353-establish-the-i_lmgwxk88')
CWD='.kandev-release-candidates/fr-auth-20261112T213130Z/inatrace-backend'
SOURCE='.kandev/worker-c87351d-qualification-20261112T233000Z/source-manifest.json'
TARGET='.kandev-test-worker/source-manifest-d7e96a06.json'
SOURCE_SHA='94710b5669ea0742d015756c4548d374fc5cd29e93a352e392a5536fa30ab7ec'
SOURCE_BYTES=2444684
TASK='63034467-16d2-40bf-8bf4-404e06a60297'
SESSION='a8f5343a-d7f8-49ec-a338-d7f76af2191e'
WORKSPACE='25f53734-5aea-490e-b7ba-d5da6fe821dd'
ARGV=['mvn','-B','--no-transfer-progress','-Dtest=FreshInstallMigrationTest,DatabaseUpgradeTest,LegacyUniqueIndexMigrationTest,FrenchLanguageMigrationTest,UserAuthApiTest','test']
PROVENANCE={'control_sha256':'6a09ebeb96429f955546cf8b30616cd287cf92fe36156ea54f7d7b843ad78a96',
 'policy_sha256':'4655089a4c82325ce3341f6a65e32e9de991cd8381a5d02060d08cdce25a18c2',
 'selected_policy_sha256':'1b26bdf5976d5b615a5c2d3e96188bd88f471b12fb8119a2ab55356f94e249d9'}

class RecoveryError(RuntimeError):pass
def require(ok,code):
    if not ok:raise RecoveryError(code)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def identity(info):
    return (info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_gid,
            info.st_nlink,info.st_size,info.st_mtime_ns,info.st_ctime_ns)
def anchor(info):return info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_gid

def parent(rootfd,relative):
    parts=PurePosixPath(relative).parts
    require(str(PurePosixPath(relative))==relative and not relative.startswith('/')
            and '..' not in parts,'CONTROL_PATH_REJECTED')
    fd=os.dup(rootfd)
    try:
        for part in parts[:-1]:
            nextfd=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd);fd=nextfd
        return fd,parts[-1]
    except BaseException:os.close(fd);raise

def stage(root=ROOT,cwd=None,env=None):
    """Alternate root/env arguments are solely for owned synthetic fixtures."""
    env=os.environ if env is None else env
    require(env.get('KANDEV_TASK_ID')==TASK and env.get('KANDEV_SESSION_ID')==SESSION
            and env.get('KANDEV_WORKSPACE_ID',WORKSPACE)==WORKSPACE,'ORIGINAL_CALLER_REQUIRED')
    cwd=Path.cwd() if cwd is None else cwd
    require(root.resolve(strict=True)==root and cwd.resolve(strict=True)==root/CWD,'REGISTERED_CWD_REQUIRED')
    rootfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    sourceparent=targetparent=None
    try:
        rootinfo=os.fstat(rootfd);require(rootinfo.st_uid==os.getuid(),'ROOT_OWNER_REJECTED')
        sourceparent,sourceleaf=parent(rootfd,SOURCE)
        sourceparentinfo=os.fstat(sourceparent)
        sourcefd=os.open(sourceleaf,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=sourceparent)
        with os.fdopen(sourcefd,'rb') as f:
            sourceinfo=os.fstat(f.fileno())
            require(stat.S_ISREG(sourceinfo.st_mode) and sourceinfo.st_nlink==1
                    and sourceinfo.st_uid==rootinfo.st_uid and sourceinfo.st_size==SOURCE_BYTES
                    and SOURCE_BYTES<=16777216,'CONTROL_CUSTODY_REJECTED')
            raw=f.read(SOURCE_BYTES+1)
            require(len(raw)==SOURCE_BYTES and sha(raw)==SOURCE_SHA,'CONTROL_BYTES_CHANGED')
            require(identity(sourceinfo)==identity(os.fstat(f.fileno()))
                    ==identity(os.stat(sourceleaf,dir_fd=sourceparent,follow_symlinks=False)),
                    'CONTROL_CHANGED_DURING_READ')
        document=json.loads(raw)
        require(document['version']==2 and document['metadata_scope']=='selected-closure-v2'
                and document['root']==str(root) and document['cwd']==CWD
                and document['owner']['task_id']==TASK and document['owner']['session_id']==SESSION
                and document['argv_sha256']==sha(json.dumps(ARGV).encode())
                and all(document[k]==v for k,v in PROVENANCE.items()),'CONTROL_BINDING_REJECTED')
        require(not any(TARGET==entry['path'] or TARGET.startswith(entry['path']+'/')
                        for entry in document['directories']),'CONTROL_INSIDE_SELECTED_DIRECTORY')
        require(not any(TARGET==entry['path'] for entry in document['files']),'CONTROL_IS_SELECTED')
        targetparent,targetleaf=parent(rootfd,TARGET)
        targetinfo=os.fstat(targetparent)
        require(targetinfo.st_uid==rootinfo.st_uid,'CONTROL_PARENT_OWNER_REJECTED')
        # No parent creation, chmod, rename, overwrite, source/cache access or
        # worker invocation. A partial failure is retained for reconciliation.
        fd=os.open(targetleaf,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o400,dir_fd=targetparent)
        with os.fdopen(fd,'w+b') as f:
            f.write(raw);f.flush();os.fsync(f.fileno());f.seek(0)
            require(f.read(SOURCE_BYTES+1)==raw,'STAGED_CONTROL_READBACK_FAILED')
            stagedinfo=os.fstat(f.fileno())
            require(stat.S_ISREG(stagedinfo.st_mode) and stagedinfo.st_nlink==1
                    and stagedinfo.st_uid==rootinfo.st_uid and stat.S_IMODE(stagedinfo.st_mode)==0o400,
                    'STAGED_CONTROL_CUSTODY_REJECTED')
            require(identity(stagedinfo)==identity(os.stat(targetleaf,dir_fd=targetparent,follow_symlinks=False)),
                    'STAGED_CONTROL_REPLACED')
        os.fsync(targetparent)
        require(root.resolve(strict=True)==root and anchor(root.lstat())==anchor(rootinfo),
                'REGISTERED_ROOT_CHANGED')
        require(anchor((root/PurePosixPath(TARGET).parent).lstat())==anchor(targetinfo),
                'CONTROL_PARENT_CHANGED')
        require(identity(sourceinfo)==identity(os.stat(sourceleaf,dir_fd=sourceparent,follow_symlinks=False)),
                'ORIGINAL_CONTROL_CHANGED')
        sourcepath=root/SOURCE
        require(sourcepath.resolve(strict=True)==sourcepath
                and anchor(sourcepath.parent.lstat())==anchor(sourceparentinfo)
                and identity(sourcepath.lstat())==identity(sourceinfo),'ORIGINAL_CONTROL_PATH_REPLACED')
        targetpath=root/TARGET
        require(targetpath.resolve(strict=True)==targetpath
                and identity(targetpath.lstat())==identity(stagedinfo),'STAGED_CONTROL_PATH_REPLACED')
        return {'request_id':REQUEST,'state':'BYTE_EXACT_CONTROL_STAGED_NOT_PREFLIGHTED',
          'source_control':SOURCE,'target_control':TARGET,'bytes':len(raw),'sha256':sha(raw),
          'selected_file_rows_unchanged':len(document['files']),
          'selected_directory_rows_unchanged':len(document['directories']),
          'cwd_argv_owner_provenance_and_source_cache_selection_unchanged':True,
          'source_cache_file_reads_or_writes':0,'worker_invocations':0,
          'old_control_preserved':True,'new_file_mode':'0400','automatic_retry':False}
    finally:
        for fd in (sourceparent,targetparent,rootfd):
            if fd is not None:os.close(fd)

if __name__=='__main__':
    try:
        require(len(sys.argv)==1,'NO_ARGUMENTS_SUPPORTED')
        print(json.dumps(stage(),sort_keys=True))
    except (OSError,ValueError,KeyError,RecoveryError):
        print('Control staging failed or partial: preserve both controls; inspect exact outcome; do not overwrite or automatically retry.',file=sys.stderr)
        raise SystemExit(78)

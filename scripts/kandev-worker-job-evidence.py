"""Original-owner private capture of EXISTING exact-job status/receive only.

No probe, manifest, preflight, job, Maven, application-source/cache read or
environment change. Raw output stays in new0700/0600 task-owned artifacts.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import stat
import subprocess
import sys
import time

ROOT=Path('/data/tasks/8353-establish-the-i_lmgwxk88')
TASK='63034467-16d2-40bf-8bf4-404e06a60297'
SESSION='a8f5343a-d7f8-49ec-a338-d7f76af2191e'
JOB='b66bf8d2-a1a2-4892-98ef-133a6f7ee6c2'
DIRECTORY='worker-job-b66bf8d2-3220efdb'
MAX_CAPTURE=32*1024*1024+64*1024

def require(ok):
    if not ok:raise RuntimeError('exact-owned report capture precondition failed')
def sha(raw):return hashlib.sha256(raw).hexdigest()

def fetch(operation,fd,executor=subprocess.Popen):
    require(operation in ('status','receive'))
    command=['docker','kandev','testcontainers',operation,JOB]
    process=executor(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                     stderr=subprocess.PIPE,close_fds=True)
    outputs={};counts={};digests={};deadline=time.monotonic()+60
    try:
        with selectors.DefaultSelector() as selected:
            for name,stream in (('stdout',process.stdout),('stderr',process.stderr)):
                os.set_blocking(stream.fileno(),False)
                output=os.open(operation+'.'+name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
                outputs[name]=os.fdopen(output,'wb');counts[name]=0;digests[name]=hashlib.sha256()
                selected.register(stream,selectors.EVENT_READ,name)
            while selected.get_map():
                require(time.monotonic()<deadline)
                for key,_ in selected.select(timeout=0.2):
                    chunk=os.read(key.fileobj.fileno(),65536)
                    if not chunk:selected.unregister(key.fileobj);continue
                    counts[key.data]+=len(chunk);require(sum(counts.values())<=MAX_CAPTURE)
                    outputs[key.data].write(chunk);digests[key.data].update(chunk)
        code=process.wait(timeout=max(0.1,deadline-time.monotonic()))
        for output in outputs.values():output.flush();os.fsync(output.fileno())
        return {'operation':operation,'exit':code,'files':{operation+'.'+name:{'bytes':counts[name],
          'sha256':digests[name].hexdigest(),'mode':'0600','private':True} for name in counts}}
    except BaseException:
        # Terminate only this helper's own read-only CLI request, never a job,
        # executor, service, session or Docker resource. Partial files remain.
        if process.poll() is None:process.kill();process.wait()
        raise
    finally:
        for output in outputs.values():output.close()
        process.stdout.close();process.stderr.close()

def private_read(fd,name,maximum):
    streamfd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
    with os.fdopen(streamfd,'rb') as f:
        info=os.fstat(f.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==os.getuid()
                and stat.S_IMODE(info.st_mode)==0o600 and info.st_size<=maximum)
        raw=f.read(maximum+1)
        identity=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        require(len(raw)==info.st_size and identity(info)==identity(os.fstat(f.fileno()))
                ==identity(os.stat(name,dir_fd=fd,follow_symlinks=False)))
        return raw

def markers(raw):
    # Only fixed markers/counts cross the public receipt boundary. No log line,
    # exception body, arbitrary profile name, property value or credential.
    lines=raw.splitlines();active=[line for line in lines if re.search(rb'profiles?.*(?:are |is )?active',line,re.I)]
    return {'no_active_profile_marker_count':sum(b'No active profile set' in line for line in lines),
      'known_test_active_profile_marker_count':sum(bool(re.search(rb'[\"\x27]test[\"\x27]',line)) for line in active),
      'other_active_profile_marker_count_redacted':sum(not bool(re.search(rb'[\"\x27]test[\"\x27]',line)) for line in active),
      'known_unresolved_property_counts':{key:raw.count(b'Could not resolve placeholder \x27'+key.encode()+b'\x27')
        for key in ('INATrace.agstack.email','INATrace.auth.accessTokenCookieName')},
      'profile_root_cause_proved':False,'raw_lines_or_values_exported':False}

def capture(root=ROOT,env=None,cwd=None,fetcher=fetch):
    env=os.environ if env is None else env;cwd=Path.cwd() if cwd is None else cwd
    require(env.get('KANDEV_TASK_ID')==TASK and env.get('KANDEV_SESSION_ID')==SESSION)
    require(root.resolve(strict=True)==root and cwd.resolve(strict=True).is_relative_to(root))
    rootfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);parentfd=fd=None
    try:
        rootinfo=os.fstat(rootfd);require(rootinfo.st_uid==os.getuid())
        parentfd=os.open('.kandev',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=rootfd)
        parentinfo=os.fstat(parentfd);require(parentinfo.st_uid==os.getuid())
        os.mkdir(DIRECTORY,0o700,dir_fd=parentfd)
        fd=os.open(DIRECTORY,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parentfd)
        anchor=os.fstat(fd)
        def verify_directory():
            require(root.resolve(strict=True)==root)
            for named,retained in ((root.lstat(),rootinfo),((root/'.kandev').lstat(),parentinfo),
                                   ((root/'.kandev'/DIRECTORY).lstat(),anchor)):
                require(stat.S_ISDIR(named.st_mode) and named.st_uid==os.getuid()
                        and (named.st_dev,named.st_ino)==(retained.st_dev,retained.st_ino))
            require(stat.S_IMODE((root/'.kandev'/DIRECTORY).lstat().st_mode)==0o700)
        verify_directory()
        status=fetcher('status',fd);require(status['exit']==0)
        status_raw=private_read(fd,'status.stdout',65536)
        require(sha(status_raw)==status['files']['status.stdout']['sha256'])
        metadata=json.loads(status_raw);require(metadata['id']==JOB and metadata['state']=='FAILED'
                                                and metadata['cleaned'] is True)
        verify_directory()
        received=fetcher('receive',fd)
        # The original job failed; successful retrieval must not turn that into
        # a passing test. An unexpected transport exit is preserved, not retried.
        require(received['exit']==1)
        received_raw=private_read(fd,'receive.stdout',MAX_CAPTURE)
        require(sha(received_raw)==received['files']['receive.stdout']['sha256'])
        projection=markers(received_raw)
        for operation in (status,received):
            for name,pin in operation['files'].items():
                raw=private_read(fd,name,MAX_CAPTURE)
                require(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'])
        verify_directory()
        receipt={'job_id':JOB,'state':'RETAINED_FAILED_JOB_OUTPUT_CAPTURED_NOT_REEXECUTED',
          'status':status,'receive':received,'private_directory':'.kandev/'+DIRECTORY,
          'sanitized_existing_log_markers':projection,'original_test_pass':False,
          'surefire_xml':'NOT_COLLECTED_BY_CURRENT_GUEST_PROTOCOL; not reconstructed',
          'probe_preflight_manifest_job_or_tests_executed':0,'automatic_retry':False}
        raw=(json.dumps(receipt,sort_keys=True)+'\n').encode()
        out=os.open('receipt.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
        with os.fdopen(out,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        os.fsync(fd);os.fsync(parentfd)
        verify_directory()
        return receipt
    finally:
        for descriptor in (fd,parentfd,rootfd):
            if descriptor is not None:os.close(descriptor)

if __name__=='__main__':
    try:
        require(len(sys.argv)==1);print(json.dumps(capture(),sort_keys=True))
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
        print('Exact-job evidence capture failed or partial; preserve private artifacts and do not automatically retry.',file=sys.stderr)
        raise SystemExit(78)

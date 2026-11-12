"""Bounded in-process transaction for a future authenticated runtime owner.

Not a public agent operation or a standalone installer. The running generation6
supervisor has NO callable gateway for this contract. Nothing in this module
creates that authority, fences a live service, scans processes or renews a
registration. Owner methods must be supplied by a reviewed retained-supervisor
integration; caller-authored dictionaries/booleans are not a substitute.
"""
import hashlib
import json
import os
from pathlib import PurePosixPath
import stat
import uuid

BASE='aa6e8d2236ed463ccabec7e2ea7c0bacb92f428b55cbd81921619749efc447f4'
CANDIDATE='1e2cd6996ec33a80615b23549357da41c3dbf66a948184bb8545288686f9ea1d'
ACTIVATION='19ce663f862a3fc916770b7edb14b00c59af94a25c19df8ec41956ccb79e9be7'
CAPSULE='c56f67d1f3888966e5c5ef705f1bf877e5f52268db05eb5beb524281b040ca6f'
EXPECTED={'task_id':'63034467-16d2-40bf-8bf4-404e06a60297','workspace_id':'25f53734-5aea-490e-b7ba-d5da6fe821dd','session_id':'a8f5343a-d7f8-49ec-a338-d7f76af2191e','execution_id':'8b50332f-2e4c-46a0-8f24-0dfce32785b4','incarnation':'ba808b3e-6ef1-49f3-82b8-65028919fe87','environment_id':'49a07aec-5455-47e5-9ade-e68defa546f8','ownership_generation':1,'root':'/data/tasks/8353-establish-the-i_lmgwxk88'}
NAME='.support-effective-runner-contract-93968b7f'

class Held(RuntimeError):pass
class Unknown(RuntimeError):pass

def require(value,reason):
    if not value:raise Held(reason)

def activation_bytes(previous):
    require(hashlib.sha256(previous).hexdigest()==ACTIVATION,'activation base differs')
    policy=json.loads(previous);require(policy['control_sha256']==BASE,'control base differs')
    policy['control_sha256']=CANDIDATE
    return (json.dumps(policy,indent=2,sort_keys=True)+'\n').encode()

def expected_activation():
    return (json.dumps({'base_policy_sha256':'4655089a4c82325ce3341f6a65e32e9de991cd8381a5d02060d08cdce25a18c2',
                        'control_sha256':CANDIDATE,'enabled':True,
                        'metadata_scope':'selected-closure-v2','version':1},
                       indent=2,sort_keys=True)+'\n').encode()

def create_adapter(source, original):
    require(hashlib.sha256(source).hexdigest()==CANDIDATE,'candidate differs')
    namespace={'__file__':'/usr/local/bin/kandev-test-worker.py','__name__':'kandev_native_admission_v6'}
    exec(compile(source,namespace['__file__'],'exec'),namespace)
    return namespace['ExistingRegisteredService'](original,None,CANDIDATE,protocol_generation=6)

def activate_from_authenticated_owner(owner, operation_id, candidate, activation, journal):
    """Owner authenticates/fences first, then CASes files AND cached adapter.

    owner.transaction is a required in-process primitive, currently absent.
    It must cover all affected handlers and retention locks, not a filesystem
    flock or a guessed empty ledger. An UNKNOWN path retains the fence until
    exact reconciliation. There is deliberately no blind retry/rollback path.
    """
    try:canonical=str(uuid.UUID(operation_id))
    except (ValueError,TypeError,AttributeError):raise Held('operation id differs') from None
    require(canonical==operation_id,'operation id differs')
    require(hashlib.sha256(candidate).hexdigest()==CANDIDATE,'candidate differs')
    require(activation==expected_activation(),'activation bytes differ')
    journal.create_exclusive(operation_id) # Existing operation cannot be replayed.
    if owner is None:
        journal.append('HELD_NO_RUNTIME_GATEWAY')
        return {'state':'HELD','reason':'AUTHENTICATED_RETAINED_SUPERVISOR_GATEWAY_UNAVAILABLE','installed':False,'activated':False}
    lease=owner.transaction(operation_id,CANDIDATE,EXPECTED)
    effect=False
    try:
        with lease:
            before=lease.snapshot()
            require(before['owner']==EXPECTED,'owner differs')
            require(before['complete'] is True and before['active_handlers']==0
                    and before['active_jobs']==0 and before['legacy_accepted_consumers']==0,
                    'complete quiescence unavailable')
            require(before['control_sha256']==BASE and before['selected_sha256']==ACTIVATION,
                    'before pins differ')
            original=lease.original;old_adapter=lease.cached_adapter
            require(old_adapter.original is original and old_adapter.control_hash==BASE,
                    'cached adapter differs')
            retained=(original,original.launches,original.lock,original.docker,
                      lease.runner_lock,original.launches.epoch)
            def verify_retained():
                current=(lease.original,original.launches,original.lock,original.docker,
                         lease.runner_lock,original.launches.epoch)
                require(all(a is b for a,b in zip(retained[:5],current[:5]))
                        and retained[5]==current[5],'retained runtime ownership differs')
            adapter=create_adapter(candidate,original)
            require(adapter.original is original and adapter.launches.original is original.launches,
                    'registrar ownership differs')
            lease.stage_and_backup(candidate,activation,before)
            journal.append('STAGED_WITH_BACKUPS');lease.revalidate(before,retained);verify_retained()
            # arm_fail_closed must latch retention before it can throw. __exit__
            # cannot release an armed lease on success, failure or lost journal.
            # This helper NEVER unfences; only the real supervisor can finalize.
            effect=True
            lease.arm_fail_closed(operation_id)
            for phase,action in [('WORKER',lambda:lease.publish_worker(candidate)),
                                 ('ACTIVATION',lambda:lease.publish_activation(activation)),
                                 ('CACHE',lambda:lease.compare_and_swap_adapter(old_adapter,adapter))]:
                journal.append(phase+'_REQUESTED');action();journal.append(phase+'_CONFIRMED')
            after=lease.snapshot()
            stable=lambda x:{k:v for k,v in x.items() if k not in ('control_sha256','selected_sha256','loaded_sha256')}
            require(stable(after)==stable(before),'preservation vector differs')
            require(after['control_sha256']==after['loaded_sha256']==CANDIDATE
                    and after['selected_sha256']==hashlib.sha256(activation).hexdigest(),
                    'installed or loaded readback differs')
            require(lease.cached_adapter is adapter,'cache CAS readback differs')
            lease.revalidate(after,retained);verify_retained()
            journal.append('VERIFIED_HELD_FOR_OWNER_COMMIT')
            result={'state':'VERIFIED_HELD_FOR_OWNER_COMMIT','installed':True,'activated':False,
                    'loaded_sha256':CANDIDATE,'original_caller_acceptance':'NOT_RUN'}
        return result
    except Exception:
        if effect:
            # The owner lease already retains the fence. A failed journal must
            # never require a second callback to make that retention effective.
            try:journal.append('UNKNOWN_RECONCILE_EXACT_OPERATION')
            except Exception:pass
            raise Unknown('operation outcome unknown; retained fence; no replay or blind rollback') from None
        journal.append('HELD_NO_LIVE_CONTROL_EFFECT')
        raise


def provision_under_authenticated_lease(lease, files, source_manifest):
    """Write only approved public bytes under the owner's authenticated root FD.

    Not callable with a host path or externally asserted root identity. The
    gateway must authenticate/revalidate the SAME caller before and after this
    helper. No existing product source/cache/file is read or enumerated.
    """
    require(hashlib.sha256(source_manifest).hexdigest()==CAPSULE,'capsule manifest differs')
    manifest=json.loads(source_manifest)
    require(set(files)==set(manifest['files']) and len(files)==36,'capsule inventory differs')
    require(sum(len(v) for v in files.values())==532219,'capsule size differs')
    for name,raw in files.items():
        path=PurePosixPath(name)
        require(not path.is_absolute() and '..' not in path.parts and str(path)==name
                and len(raw)<=1024*1024,'capsule path or size differs')
        expected=manifest['files'][name]
        require(len(raw)==expected['bytes'] and hashlib.sha256(raw).hexdigest()==expected['sha256'],
                'capsule bytes differ')
    lease.verify_same_owner(EXPECTED)
    root_fd=lease.authenticated_root_fd()
    root_identity=os.fstat(root_fd)
    uid,gid=lease.provision_identity()
    # A descriptor supplied by the retained owner is required; no path fallback.
    require(stat.S_ISDIR(os.fstat(root_fd).st_mode),'authenticated root FD unavailable')
    os.mkdir(NAME,0o700,dir_fd=root_fd) # Existing paths reject without overwrite.
    top=os.open(NAME,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=root_fd)
    directories={'':top};written={};created={}
    def check_directory(fd):
        info=os.fstat(fd)
        require(stat.S_ISDIR(info.st_mode) and stat.S_IMODE(info.st_mode)==0o700
                and (info.st_uid,info.st_gid)==(uid,gid),'new directory custody differs')
    def write_new(parent,name,raw):
        fd=os.open(name,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o400,dir_fd=parent)
        with os.fdopen(fd,'w+b') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
            info=os.fstat(stream.fileno());stream.seek(0)
            require(stream.read()==raw and stat.S_IMODE(info.st_mode)==0o400
                    and (info.st_uid,info.st_gid)==(uid,gid) and info.st_nlink==1,
                    'new public payload readback or custody differs')
            created[(parent,name)]=(info,raw)
    check_directory(top)
    try:
        for name,raw in sorted(files.items()):
            parts=PurePosixPath(name).parts;parent=''
            for part in parts[:-1]:
                child=parent+'/'+part if parent else part
                if child not in directories:
                    os.mkdir(part,0o700,dir_fd=directories[parent])
                    directories[child]=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directories[parent])
                    check_directory(directories[child])
                parent=child
            write_new(directories[parent],parts[-1],raw)
            written[name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'mode':'0400'}
        lease.verify_same_owner(EXPECTED)
        record=(json.dumps({'source_manifest_sha256':CAPSULE,'files':written,
                            'execution_authorized':False,'original_owner_qualification':'NOT_RUN'},indent=2,sort_keys=True)+'\n').encode()
        write_new(top,'manifest.json',record)
        delivery=(json.dumps({'files':len(written),'manifest_sha256':hashlib.sha256(record).hexdigest(),
                              'state':'PUBLIC_ONLY_OWNER_QUALIFICATION_PENDING',
                              'execution_authorized':False},sort_keys=True)+'\n').encode()
        write_new(top,'delivery.json',delivery)
        require((os.fstat(root_fd).st_dev,os.fstat(root_fd).st_ino)==
                (root_identity.st_dev,root_identity.st_ino),'root descriptor changed')
        for name,fd in directories.items():
            check_directory(fd)
            parent,_,leaf=name.rpartition('/')
            current=os.stat(leaf or NAME,dir_fd=directories[parent] if name else root_fd,follow_symlinks=False)
            require((current.st_dev,current.st_ino)==(os.fstat(fd).st_dev,os.fstat(fd).st_ino),
                    'new directory path changed')
            os.fsync(fd)
        lease.verify_same_owner(EXPECTED)
        # Read only files created by this operation. Recheck named identity,
        # custody and content after all writes; no existing task input is read.
        fingerprint=lambda x:(x.st_dev,x.st_ino,x.st_mode,x.st_uid,x.st_gid,x.st_nlink,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
        for (parent,name),(before,raw) in created.items():
            fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=parent)
            with os.fdopen(fd,'rb') as stream:
                require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode) and
                        fingerprint(os.fstat(stream.fileno()))==fingerprint(before),
                        'new payload named identity changed')
                require(stream.read(len(raw)+1)==raw,'new payload bytes changed')
                current=os.stat(name,dir_fd=parent,follow_symlinks=False)
                require(fingerprint(current)==fingerprint(before)==fingerprint(os.fstat(stream.fileno())),
                        'new payload changed during readback')
        lease.verify_same_owner(EXPECTED)
        for name,fd in directories.items():
            parent,_,leaf=name.rpartition('/')
            current=os.stat(leaf or NAME,dir_fd=directories[parent] if name else root_fd,follow_symlinks=False)
            require((current.st_dev,current.st_ino)==(os.fstat(fd).st_dev,os.fstat(fd).st_ino),
                    'new directory path changed after readback')
        os.fsync(root_fd)
        return {'state':'PUBLIC_BYTES_WRITTEN_OWNER_QUALIFICATION_PENDING','files':len(written),
                'manifest_sha256':hashlib.sha256(record).hexdigest(),'execution_authorized':False}
    finally:
        for fd in directories.values():os.close(fd)

if __name__=='__main__':
    raise SystemExit('Library only: no installed authenticated runtime-owner gateway; no apply command')

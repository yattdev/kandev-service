#!/usr/bin/env python3
"""N390 PRIVATE proposal tests. Supplied test anchors are NOT original launch trust.
No production route, provider auth, original-recipient access or trust grant.
"""
import array
import base64
import errno
import fcntl
import hashlib
import json
import os
import re
from pathlib import Path
import signal
import socket
import struct
import subprocess
import tempfile
import threading
import unittest

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


class PrivateAcquisition(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='n390-issuer-', dir='/tmp')
        self.root = Path(self.temp.name)
        self.root.chmod(0o700)
        # New keys exist ONLY as non-authoritative private test inputs.
        self.signer = Ed25519PrivateKey.generate()
        self.expected = {'workspace':'fixture-w', 'task':'fixture-t', 'session':'fixture-s',
                         'profile':'fixture-p', 'execution':'fixture-e', 'generation':7,
                         'birth':'fixture-original-birth', 'issuer_birth':'fixture-issuer-birth',
                         'endpoint':'fixture-channel', 'binary':'fixture-digest',
                         'preexec_policy':'fixture-policy-v2', 'lifetime':'fixture-lease',
                         'child_birth':'fixture-child-birth', 'context_digest':'fixture-context',
                         'auth_view':'fixture-original-auth-view'}
        self.used = set()
        self.config_touches = 0
        self.observed_peers = []

    def tearDown(self):
        self.temp.cleanup()

    def exchange(self, *, signer=None, change=None, expected_client=None):
        key = self.signer if signer is None else signer
        path = self.root / 'private.sock'
        if path.exists(): path.unlink()
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.settimeout(3)
        listener.bind(str(path)); path.chmod(0o600); listener.listen(1)
        errors = []
        def serve():
            try:
                with listener.accept()[0] as peer:
                    peer.settimeout(3)
                    creds = struct.unpack('3i',peer.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
                    self.observed_peers.append(creds)
                    chunks=[]; total=0
                    while True:
                        part=peer.recv(min(4096,8193-total))
                        if not part:break
                        total+=len(part);assert total<=8192;chunks.append(part)
                    message = json.loads(b''.join(chunks))
                    if expected_client is not None and creds[0] != expected_client:
                        return
                    body = dict(self.expected, nonce=message['nonce'], issued=100, expires=110, operation='fixture-operation')
                    if change: change(body)
                    signature = base64.b64encode(key.sign(canonical(body))).decode()
                    response = canonical({'body':body, 'signature':signature})
                    assert len(response) <= 8192
                    peer.sendall(response)
            except BaseException as error:
                errors.append(error)
            finally:
                listener.close()
        worker = threading.Thread(target=serve)
        worker.start()
        try:
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as client:
                client.settimeout(3); client.connect(str(path))
                client.sendall(canonical({'nonce':'fixture-fresh-challenge'})); client.shutdown(socket.SHUT_WR)
                chunks=[]; total=0
                while True:
                    part=client.recv(min(4096,8193-total))
                    if not part: break
                    total += len(part); assert total <= 8192; chunks.append(part)
                reply=b''.join(chunks)
        finally:
            worker.join(4)
            if worker.is_alive():
                listener.close(); worker.join(4)
            self.assertFalse(worker.is_alive(), 'private listener did not settle')
        if errors: raise errors[0]
        return json.loads(reply) if reply else None

    def verify(self, envelope, *, nonce='fixture-fresh-challenge', now=105, revoked=False):
        if envelope is None: return False
        try:
            self.signer.public_key().verify(base64.b64decode(envelope['signature'],validate=True), canonical(envelope['body']))
        except (InvalidSignature, ValueError): return False
        body=envelope['body']
        if set(body) != set(self.expected)|{'nonce','issued','expires','operation'}: return False
        if any(body.get(k)!=v for k,v in self.expected.items()): return False
        if body['nonce']!=nonce or not body['issued']<=now<body['expires'] or revoked: return False
        if body['operation'] in self.used: return False
        self.used.add(body['operation'])
        # Synthetic effect boundary only; no glab/config/account access.
        self.config_touches += 1
        return True

    def test_conditional_private_anchor_and_real_peer_positive(self):
        self.assertTrue(self.verify(self.exchange(expected_client=os.getpid())))
        self.assertEqual(self.observed_peers[0],(os.getpid(),os.getuid(),os.getgid()))
        self.assertEqual(self.config_touches,1)

    def test_same_uid_counterfeit_reflection_has_no_signature_authority(self):
        envelope=self.exchange(signer=Ed25519PrivateKey.generate())
        self.assertEqual(self.observed_peers[0][1],os.getuid())
        self.assertFalse(self.verify(envelope)); self.assertEqual(self.config_touches,0)

    def test_each_signed_identity_mismatch_is_closed(self):
        for key in self.expected:
            with self.subTest(field=key):
                envelope=self.exchange(change=lambda b,k=key:b.update({k:'wrong'}))
                self.assertFalse(self.verify(envelope))
        self.assertEqual(self.config_touches,0)

    def test_signature_tamper_and_body_anchor_substitution_are_closed(self):
        envelope=self.exchange(); envelope['body']['task']='other'
        self.assertFalse(self.verify(envelope))
        envelope=self.exchange(change=lambda b:b.update(public_key='task-supplied-anchor'))
        self.assertFalse(self.verify(envelope)); self.assertEqual(self.config_touches,0)

    def test_nonce_lifetime_revocation_and_duplicate_before_effect(self):
        envelope=self.exchange()
        self.assertFalse(self.verify(envelope,nonce='another-challenge'))
        self.assertFalse(self.verify(envelope,now=99))
        self.assertFalse(self.verify(envelope,now=110))
        self.assertFalse(self.verify(envelope,revoked=True))
        self.assertTrue(self.verify(envelope))
        self.assertFalse(self.verify(envelope)); self.assertEqual(self.config_touches,1)

    def test_wrong_forward_peer_has_no_reply_or_effect(self):
        self.assertFalse(self.verify(self.exchange(expected_client=os.getpid()+100000)))
        self.assertEqual(self.config_touches,0)


class PrivateSealedCapsule(unittest.TestCase):
    """Counterexample ONLY: data seals and same-UID transport are not origin."""
    def setUp(self):
        self.fds=[]
        self.public_body=canonical({'launch':'fixture-original-launch','scope':'fixture-public-scope',
                                    'nonce':'fixture-reflected-nonce','phase':'local'})
        self.mask=(fcntl.F_SEAL_SEAL|fcntl.F_SEAL_SHRINK|fcntl.F_SEAL_GROW|fcntl.F_SEAL_WRITE)

    def tearDown(self):
        for fd in self.fds:os.close(fd)

    def capsule(self, *, sealed=True):
        # This deliberately counterfeit producer has no original issuer input.
        fd=os.memfd_create('n390-private-counterfeit',os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
        self.fds.append(fd)
        self.assertEqual(os.write(fd,self.public_body),len(self.public_body))
        if sealed:fcntl.fcntl(fd,fcntl.F_ADD_SEALS,self.mask)
        return fd

    def unsafe_public_fact_recognizer(self, fd):
        # A diagnostic intentionally inadequate predicate, NOT production auth.
        return (fcntl.fcntl(fd,fcntl.F_GET_SEALS)&self.mask)==self.mask and (
            os.pread(fd,8193,0)==self.public_body)

    def denied_write(self, fd):
        with self.assertRaises(OSError) as caught:os.pwrite(fd,b'X',0)
        self.assertEqual(caught.exception.errno,errno.EPERM)

    def test_counterfeit_public_capsule_is_genuinely_sealed(self):
        fd=self.capsule()
        self.denied_write(fd)
        self.assertTrue(self.unsafe_public_fact_recognizer(fd))
        # Passing this weak predicate did not change the unqualified issuer gate.
        self.assertEqual(os.pread(fd,len(self.public_body),0),self.public_body)

    def test_scm_rights_and_same_uid_preserve_object_not_producer_authority(self):
        fd=self.capsule()
        left,right=socket.socketpair(socket.AF_UNIX,socket.SOCK_STREAM)
        with left,right:
            left.settimeout(2);right.settimeout(2)
            rights=array.array('i',[fd])
            left.sendmsg([b'F'],[(socket.SOL_SOCKET,socket.SCM_RIGHTS,rights)])
            body,anc,flags,_=right.recvmsg(1,socket.CMSG_SPACE(rights.itemsize),socket.MSG_CMSG_CLOEXEC)
            received=[]
            for level,kind,data in anc:
                if (level,kind)==(socket.SOL_SOCKET,socket.SCM_RIGHTS):
                    values=array.array('i')
                    values.frombytes(data[:len(data)//values.itemsize*values.itemsize])
                    self.fds.extend(values);received.extend(values)
            # Adopt kernel-delivered rights before any validation can fail.
            self.assertEqual(body,b'F');self.assertFalse(flags&socket.MSG_CTRUNC)
            self.assertTrue(all((level,kind)==(socket.SOL_SOCKET,socket.SCM_RIGHTS)
                                for level,kind,_ in anc))
            self.assertEqual(len(received),1)
            got=received[0]
            self.assertTrue(fcntl.fcntl(got,fcntl.F_GETFD)&fcntl.FD_CLOEXEC)
            peer=struct.unpack('3i',right.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
            self.assertEqual(peer,(os.getpid(),os.getuid(),os.getgid()))
            self.assertEqual((os.fstat(fd).st_dev,os.fstat(fd).st_ino),
                             (os.fstat(got).st_dev,os.fstat(got).st_ino))
            self.denied_write(got)
            self.assertTrue(self.unsafe_public_fact_recognizer(got))

    def test_distinct_sealed_objects_have_identical_public_capsule_bytes(self):
        first=self.capsule();second=self.capsule()
        self.assertNotEqual(os.fstat(first).st_ino,os.fstat(second).st_ino)
        self.assertTrue(self.unsafe_public_fact_recognizer(first))
        self.assertTrue(self.unsafe_public_fact_recognizer(second))
        self.assertEqual(hashlib.sha256(os.pread(first,8193,0)).digest(),
                         hashlib.sha256(os.pread(second,8193,0)).digest())

    def test_unsealed_capsule_fails_even_the_weak_data_predicate(self):
        fd=self.capsule(sealed=False)
        self.assertFalse(self.unsafe_public_fact_recognizer(fd))


def owned(argv, *, env, cwd, timeout=15, input_data=None):
    p=subprocess.Popen(argv,env=env,cwd=cwd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE,start_new_session=True)
    try: stdout,stderr=p.communicate(input=input_data,timeout=timeout)
    except subprocess.TimeoutExpired:
        try: os.killpg(p.pid,signal.SIGKILL)
        except ProcessLookupError: pass
        p.communicate(); raise RuntimeError('private exact group deadline') from None
    return subprocess.CompletedProcess(argv,p.returncode,stdout,stderr)


class PrivatePreexec(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='n390-preexec-',dir='/tmp')
        cls.root=Path(cls.temp.name); cls.root.chmod(0o700)
        cls.binary=Path('/tmp/kandev-70dc3e3d/bin/glab-candidate-pass1')
        cls.pin='7a40ed9cdb147125a4653539188d063090bb6c05bf776d91e2d8e719d0497a41'
        assert hashlib.sha256(cls.binary.read_bytes()).hexdigest()==cls.pin
        cls.canary=cls.root/'private-synthetic-auth';cls.canary.write_text('synthetic-not-auth\n')
        cls.marker=cls.root/'constructor-before-supervisor'
        source=cls.root/'private-constructor.c'
        source.write_text('#include <fcntl.h>\n#include <unistd.h>\n'
          '__attribute__((constructor)) static void early(void){int fd=open('+json.dumps(str(cls.canary))+',O_RDONLY);'
          'if(fd<0)return;char b[64];ssize_t n=read(fd,b,sizeof(b));close(fd);'
          'int m=open('+json.dumps(str(cls.marker))+',O_CREAT|O_WRONLY,0600);if(m>=0){write(m,&n,sizeof(n));close(m);}}\n')
        cls.library=cls.root/'private-constructor.so'
        cls.env={'PATH':'/usr/bin:/bin','HOME':str(cls.root),'LANG':'C.UTF-8','LC_ALL':'C.UTF-8'}
        r=owned(['/usr/bin/cc','-shared','-fPIC','-O2','-o',str(cls.library),str(source)],env=cls.env,cwd=cls.root)
        assert r.returncode==0,r.stderr
        cls.supervisor=cls.root/'conditional-preexec.py'
        cls.supervisor.write_text(r"""import hashlib,json,os,sys
s=json.load(sys.stdin)
# A conditionally trusted supervisor acts before child ELF execution.
# Starting THIS dynamic interpreter under an untrusted loader is not secured.
if any(k.startswith('LD_') or k.startswith('GLIBC_') for k in s['child_env']):
 sys.stderr.write('PREEXEC_DENIED\n');sys.exit(78)
if hashlib.sha256(open(s['binary'],'rb').read()).hexdigest()!=s['digest']:
 sys.stderr.write('PREEXEC_DENIED\n');sys.exit(78)
os.execve(s['binary'],[s['binary'],'kandev-exact-read','local'],s['child_env'])
""")
        compile(cls.supervisor.read_text(),str(cls.supervisor),'exec')
        cls.artifacts={name:hashlib.sha256(path.read_bytes()).hexdigest() for name,path in {
            'native_binary':cls.binary,'private_C_source':source,'private_library':cls.library,
            'conditional_supervisor':cls.supervisor,'cc':Path('/usr/bin/cc').resolve(),
            'strace':Path('/usr/bin/strace')}.items()}
        cls.reports=[]

    @classmethod
    def tearDownClass(cls):
        print(json.dumps({'fixture':'N390_PRIVATE_PREEXEC_ONLY','observations':cls.reports,
                          'artifact_sha256':cls.artifacts,
                          'original_recipient_environment':'UNKNOWN','original_acquisition_qualified':False}))
        cls.temp.cleanup()

    def trace_case(self, name, *, child_env=None, digest=None, parent_preload=False):
        if self.marker.exists():self.marker.unlink()
        trace=self.root/(name+'.trace')
        argv=['/usr/bin/strace','-ff','-qq','-s','4096','-e','trace=execve,openat,openat2,read,close,%network',
              '-e','raw=read,%network','-o',str(trace)]
        if parent_preload:argv+=['-E','LD_PRELOAD='+str(self.library)]
        argv+=['/usr/bin/python3','-I',str(self.supervisor)]
        spec={'binary':str(self.binary),'digest':digest or self.pin,'child_env':child_env or dict(self.env)}
        r=owned(argv,env=self.env,cwd=self.root,input_data=canonical(spec))
        self.assertEqual((r.returncode,r.stdout,r.stderr),(78,b'',b'PREEXEC_DENIED\n'))
        traces=list(self.root.glob(name+'.trace.*'));self.assertTrue(traces)
        candidate_execs=canary_opens=network=total_execs=0
        for p in traces:
            for line in p.read_text().splitlines():
                if line.startswith('execve('):
                    total_execs+=1
                    if 'execve('+json.dumps(str(self.binary))+',' in line:candidate_execs+=1
                if line.startswith(('openat(','openat2(')) and str(self.canary) in line:canary_opens+=1
                call=re.match(r'([A-Za-z0-9_]+)\(',line)
                if call and call[1] not in {'execve','openat','openat2','read','close'}:network+=1
        self.assertEqual(candidate_execs,0);self.assertEqual(total_execs,1);self.assertEqual(network,0)
        if parent_preload:
            self.assertTrue(self.marker.exists());self.assertGreaterEqual(canary_opens,1)
            self.assertEqual(int.from_bytes(self.marker.read_bytes(),'little',signed=True),self.canary.stat().st_size)
        else:self.assertFalse(self.marker.exists());self.assertEqual(canary_opens,0)
        self.reports.append({'case':name,'native_execs':candidate_execs,'private_canary_opens':canary_opens,
                             'parent_constructor_effect':self.marker.exists(),'network_calls':network,'total_execs':total_execs,
                             'trace_sha256':[hashlib.sha256(p.read_bytes()).hexdigest() for p in traces]})

    def test_child_loader_environment_denied_before_native_elf(self):
        self.trace_case('child-loader',child_env=dict(self.env,LD_PRELOAD=str(self.library)))

    def test_wrong_build_denied_before_native_elf(self):
        self.trace_case('wrong-build',digest='0'*64)

    def test_loader_can_run_before_a_dynamic_supervisor_checks_child(self):
        self.trace_case('parent-loader',digest='0'*64,parent_preload=True)


if __name__=='__main__':
    unittest.main(verbosity=2)

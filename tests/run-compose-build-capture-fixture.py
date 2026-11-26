#!/usr/bin/env python3
"""Run public capture tests in the installed-parser private namespace."""
import argparse
import json
from pathlib import Path
import subprocess

parser=argparse.ArgumentParser()
parser.add_argument('mode',choices=['candidate','installed'])
args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
names=('tests/test-compose-build-capture.py','tests/test-fresh-build-bootstrap.py',
       'scripts/kandev-agent-docker-operations.py')
payload=json.dumps({name:(root/name).read_text() for name in names}).encode()
helper='''import json,pathlib,sys,tempfile,subprocess
with tempfile.TemporaryDirectory(prefix='support-compose-capture-public-') as directory:
 root=pathlib.Path(directory)
 for name,source in json.load(sys.stdin).items():
  assert name in ('tests/test-compose-build-capture.py','tests/test-fresh-build-bootstrap.py','scripts/kandev-agent-docker-operations.py')
  path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(source)
 result=subprocess.run(['/usr/bin/python3','-I',str(root/'tests/test-compose-build-capture.py'),'--'+sys.argv[1]])
 raise SystemExit(result.returncode)
'''
raise SystemExit(subprocess.run(['docker','exec','-i','kandev','/usr/bin/python3','-I','-c',helper,args.mode],input=payload).returncode)

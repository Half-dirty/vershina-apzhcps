#!/usr/bin/python3
"""Forced SSH command for delivery of this application only.

Install root-owned outside the repository. Run as lab through an authorized_keys
entry with restrict,command=...; no shell, forwarding or general file access.
"""
from pathlib import Path
import gzip
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request

ROOT=Path('/srv/vershina-container')
REPOSITORY='nkuznetsov241326/vershina'
TAG=re.compile(r'ci-[0-9]+-([0-9a-f]{40})\Z')
MAX_ARCHIVE_BYTES=768*1024*1024
STANDS={'STAGE':('dev','192.168.26.52'),'PROD':('prod','192.168.26.53')}

def command(*args):
    result=subprocess.run(args,cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    if result.returncode:
        # Docker/Compose errors may contain environment data. Keep details local.
        private=ROOT/'.local/delivery-error.log'
        private.write_text(result.stdout+'\n'+result.stderr);private.chmod(0o600)
        raise RuntimeError('Delivery command failed; private details retained on the stand.')
    return result.stdout.strip()

def compose(*args):
    return command('docker','compose','--env-file','.local/compose.env',*args)

def validate(original,stand):
    arguments=shlex.split(original)
    if stand not in STANDS:raise ValueError('Delivery is enabled only on STAGE/PROD.')
    if arguments==['status']:return 'status',None,None
    if len(arguments) not in [2,3] or arguments[0] not in ['load','deploy']:raise ValueError('Unsupported delivery request.')
    match=TAG.fullmatch(arguments[1])
    if not match:raise ValueError('Only immutable application CI tags are accepted.')
    if arguments[0]=='load' and len(arguments)==2:return 'load',arguments[1],match.group(1)
    if arguments[0]=='deploy' and len(arguments)==3 and arguments[2]==match.group(1):return 'deploy',arguments[1],arguments[2]
    raise ValueError('Image tag and source revision must match.')

def validate_oci(archive,entries,tag):
    named=[entry for entry in entries if 'io.containerd.image.name' in entry.get('annotations',{})]
    if len(named)!=1 or len(entries)>32:raise ValueError('Expected exactly one named OCI image reference.')
    main=named[0];annotations=main['annotations']
    if annotations.get('io.containerd.image.name') not in [REPOSITORY+':'+tag,'docker.io/'+REPOSITORY+':'+tag] or annotations.get('org.opencontainers.image.ref.name')!=tag:
        raise ValueError('OCI index contains an unexpected image reference.')
    extras=[entry for entry in entries if entry is not main]
    if not extras:return

    def metadata(descriptor):
        digest=descriptor.get('digest','')
        if not re.fullmatch(r'sha256:[0-9a-f]{64}',digest):raise ValueError('Invalid OCI metadata digest.')
        member=archive.getmember('blobs/sha256/'+digest.split(':')[1])
        if not member.isfile() or member.size>2*1024*1024:raise ValueError('Invalid OCI metadata blob.')
        raw=archive.extractfile(member).read()
        if hashlib.sha256(raw).hexdigest()!=digest.split(':')[1]:raise ValueError('OCI metadata checksum mismatch.')
        return json.loads(raw)

    # Docker 29 can attach untagged in-toto provenance references. Accept only
    # attestations tied to the expected image graph, never another named image.
    reachable=set();pending=[main]
    while pending:
        descriptor=pending.pop();digest=descriptor.get('digest')
        if digest in reachable:continue
        if len(reachable)>=32:raise ValueError('OCI image graph exceeds the course limit.')
        reachable.add(digest)
        if descriptor.get('mediaType')=='application/vnd.oci.image.index.v1+json':
            pending.extend(metadata(descriptor).get('manifests',[]))
    for entry in extras:
        annotations=entry.get('annotations',{})
        if set(annotations)!={'io.containerd.manifest.subject'} or annotations['io.containerd.manifest.subject'] not in reachable:
            raise ValueError('Unexpected untagged OCI reference.')
        layers=metadata(entry).get('layers',[])
        if not layers or any(layer.get('mediaType')!='application/vnd.in-toto+json' for layer in layers):
            raise ValueError('Only linked in-toto provenance metadata is accepted.')

def load_image(tag,stream):
    private=ROOT/'.local';private.mkdir(exist_ok=True)
    # No extraction onto the guest filesystem. Docker receives only a validated
    # archive with exactly one application tag; database/system tags are refused.
    with tempfile.NamedTemporaryFile(dir=private,prefix='incoming-',suffix='.tar',delete_on_close=False) as temporary:
        total=0
        with gzip.GzipFile(fileobj=stream) as compressed:
            while True:
                block=compressed.read(1024*1024)
                if not block:break
                total+=len(block)
                if total>MAX_ARCHIVE_BYTES:raise ValueError('Application archive exceeds the course limit.')
                temporary.write(block)
        temporary.flush()
        with tarfile.open(temporary.name,'r:') as archive:
            names=archive.getnames()
            if names.count('manifest.json')!=1 or names.count('index.json')!=1 or len(names)>4096:
                raise ValueError('Unexpected archive metadata.')
            member=archive.getmember('manifest.json')
            if member.size>65536:raise ValueError('Invalid image manifest.')
            manifest=json.load(archive.extractfile(member))
            if len(manifest)!=1 or manifest[0].get('RepoTags')!=[REPOSITORY+':'+tag]:
                raise ValueError('Archive contains an unexpected image tag.')
            index_member=archive.getmember('index.json')
            if index_member.size>65536:raise ValueError('Invalid OCI index.')
            entries=json.load(archive.extractfile(index_member)).get('manifests',[])
            validate_oci(archive,entries,tag)
        command('docker','load','--input',temporary.name)
    user=command('docker','image','inspect',REPOSITORY+':'+tag,'--format','{{.Config.User}}')
    if user!='10001:10001':raise ValueError('Application must run as UID/GID 10001.')
    return {'action':'load','image':REPOSITORY+':'+tag,'validated':True}

def health(address):
    with urllib.request.urlopen('http://'+address+':8080/health/',timeout=15) as response:return json.load(response)

def deploy(tag,revision,stand):
    _,address=STANDS[stand]
    check_release(tag,revision,stand)
    image=REPOSITORY+':'+tag
    old_revision=command('git','rev-parse','HEAD')
    env=ROOT/'.local/compose.env';previous=env.read_bytes()
    backup=ROOT/'.local/compose.env.previous';backup.write_bytes(previous);backup.chmod(0o600)
    try:
        command('git','checkout','--detach',revision)
        values=dict(line.split('=',1) for line in previous.decode().splitlines() if '=' in line)
        base_version=(ROOT/'VERSION').read_text().strip() if (ROOT/'VERSION').exists() else '0.3.0'
        if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',base_version):raise ValueError('Invalid application version.')
        values['APP_IMAGE']=image;values['APP_VERSION']=base_version+'+'+revision[:7]
        replacement=env.with_suffix('.new')
        replacement.write_text('\n'.join(key+'='+value for key,value in values.items())+'\n');replacement.chmod(0o600)
        os.replace(replacement,env)
        compose('config','--quiet')
        compose('up','-d','--wait','db')
        # Database changes must pass the separately authorized schema workflow.
        compose('run','--rm','-T','web','python','manage.py','migrate','--check')
        compose('up','-d','--no-deps','--wait','web')
        result=health(address)
        if result.get('status')!='ok' or result.get('version')!=values['APP_VERSION'] or result.get('database')!='postgresql':
            raise RuntimeError('Updated application did not pass its health check.')
        return {'action':'deploy','stand':stand,'revision':revision,'image':image,'health':result,'database_volume_removed':False}
    except Exception:
        env.write_bytes(previous);env.chmod(0o600)
        command('git','checkout','--detach',old_revision)
        compose('up','-d','--no-deps','--wait','web')
        raise

def check_release(tag,revision,stand):
    branch,_=STANDS[stand]
    if command('git','status','--porcelain'):raise ValueError('Working tree has changes; delivery refused.')
    for attempt in range(3):
        try:
            command('git','fetch','origin',branch)
            break
        except RuntimeError:
            if attempt==2:raise
            time.sleep(2**attempt)
    if command('git','rev-parse','FETCH_HEAD')!=revision:
        raise ValueError('Branch has advanced; wait for its current successful build.')
    image=REPOSITORY+':'+tag
    if command('docker','image','inspect',image,'--format','{{.Config.User}}')!='10001:10001':
        raise ValueError('Validated application image is missing.')

def main():
    stand=Path('/etc/vershina-stand').read_text().strip()
    from vershina_schema import DatabaseDelivery,parse_request
    request=parse_request(os.environ.get('SSH_ORIGINAL_COMMAND',''),stand)
    if request:
        delivery=DatabaseDelivery(ROOT,stand,command,compose)
        action=request.pop('action')
        if action!='schema':check_release(request['tag'],request['revision'],stand)
        method=getattr(delivery,action.replace('-','_'))
        print(json.dumps(method(**request),ensure_ascii=False))
        return
    action,tag,revision=validate(os.environ.get('SSH_ORIGINAL_COMMAND',''),stand)
    if action=='load':result=load_image(tag,sys.stdin.buffer)
    elif action=='deploy':result=deploy(tag,revision,stand)
    else:result={'stand':stand,'health':health(STANDS[stand][1])}
    print(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':
    try:main()
    except Exception as error:
        print('Application delivery refused: '+str(error),file=sys.stderr)
        raise SystemExit(1)

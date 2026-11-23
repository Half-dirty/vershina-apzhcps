"""Fixed stand workflow; no arbitrary SSH, SQL, credentials or database export."""
from pathlib import Path
import hashlib,json,os,re,subprocess,sys,time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'infra/lr8'))
from schema_tools import schema_hash

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports'
REPOSITORY='nkuznetsov241326/vershina'
BASELINE='aa47689fc7359b93308009031e9050f8a5d443910db4c11f8c286b4696b36a51'
NOTE='5075eb173e27c5d1c6935bc796d445ba58a2f46f355c15e80dbe0408e1c5f24e'

def run(args,attempts=1):
    for attempt in range(attempts):
        process=subprocess.run(args,text=True,capture_output=True,check=False)
        if process.returncode==0:return process.stdout.strip()
        if attempt+1<attempts:time.sleep(2**attempt)
    if process.returncode:
        # The restricted receiver emits only a sanitized error. Never echo a
        # Docker or environment dump into CI output.
        raise RuntimeError('Database delivery command failed: '+process.stderr[-600:])

def remote(stand,request):
    address={'stage':'192.168.26.52','prod':'192.168.26.53'}[stand]
    return run(['ssh','-T','-i','/run/vershina-deploy/'+stand,'-o','BatchMode=yes',
        '-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile=/run/vershina-deploy/known_hosts',
        '-o','ConnectTimeout=15','lab@'+address,request])

def save(name,value):
    OUT.mkdir(exist_ok=True)
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')

def identity():
    build=os.environ.get('BUILD_ID') or os.environ['BUILD_NUMBER'];revision=os.environ['BUILD_REVISION']
    if not re.fullmatch(r'[0-9]+',build) or not re.fullmatch(r'[0-9a-f]{40}',revision):
        raise ValueError('Invalid immutable build identity.')
    return 'ci-'+build+'-'+revision,revision

def transfer(stand,tag):
    image=REPOSITORY+':'+tag
    run(['docker','pull',image],attempts=3)
    # Bash pipefail propagates failures from every part of the image stream.
    address={'stage':'192.168.26.52','prod':'192.168.26.53'}[stand]
    run(['bash','-o','pipefail','-c',
        'docker save "$1" | gzip -c | ssh -T -i "$2" -o BatchMode=yes -o StrictHostKeyChecking=yes '
        '-o UserKnownHostsFile=/run/vershina-deploy/known_hosts -o ConnectTimeout=15 "$3" "load $4"',
        'transfer',image,'/run/vershina-deploy/'+stand,'lab@'+address,tag])

def context(stand,tag,revision):
    expected=schema_hash((ROOT/'schema/current.sql').read_text(encoding='utf8'))
    if stand=='stage':
        # Read the running TEST PostgreSQL, not a disposable CI database.
        raw=run(['docker','exec','vershina-db-1','pg_dump','-U','postgres','-d','vershina',
            '--schema-only','--schema=public','--no-owner','--no-privileges'])
        reference={'stand':'TEST','schema_sha256':schema_hash(raw)}
    else:
        reference=json.loads(remote('stage','schema'))
        reference.pop('sql',None)
    current=json.loads(remote(stand,'schema'));current.pop('sql',None)
    target=reference['schema_sha256'];before=current['schema_sha256']
    if target!=expected:raise ValueError('Reference stand differs from this exact committed target schema.')
    if before not in [BASELINE,NOTE,target]:raise ValueError('Unknown schema drift; no migration attempted.')
    data={'stand':stand.upper(),'tag':tag,'revision':revision,'reference':reference,
        'schema_before':before,'target_schema':target,'committed_schema':expected,
        'precomparison_passed':True,'already_identical':before==target}
    save('schema-comparison.json',data)
    return data

def main():
    stand,mode=sys.argv[1:]
    if stand not in ['stage','prod'] or mode not in ['all','backup','verify','migrate','deploy']:
        raise ValueError('Unsupported workflow.')
    branch=os.environ['BUILD_BRANCH']
    expected='dev' if stand=='stage' else 'prod'
    # The PROD VCS root has prod as its default branch.
    if branch not in [expected,'refs/heads/'+expected,'<default>']:
        print('Delivery skipped for this feature branch.');return
    tag,revision=identity()
    if mode in ['all','backup']:
        transfer(stand,tag)
        data=context(stand,tag,revision)
        record=json.loads(remote(stand,'backup '+tag+' '+revision+' '+data['schema_before']+' '+data['target_schema']))
        save('database-backup.json',record)
    else:
        data=json.loads((OUT/'schema-comparison.json').read_text(encoding='utf8'))
        if data['tag']!=tag or data['revision']!=revision:raise ValueError('Stale delivery context.')
    if mode in ['all','verify']:
        save('backup-verification.json',json.loads(remote(stand,'verify-backup '+tag+' '+revision)))
    if mode in ['all','migrate']:
        migrated=json.loads(remote(stand,'migrate '+tag+' '+revision+' '+data['schema_before']+' '+data['target_schema']))
        save('schema-migration.json',migrated)
    if mode in ['all','deploy']:
        result=json.loads(remote(stand,'deploy '+tag+' '+revision))
        actual=json.loads(remote(stand,'schema'))['schema_sha256']
        if actual!=data['target_schema']:raise ValueError('Final stand schema differs from reference.')
        result['schema_sha256']=actual;result['matches_reference']=True
        save(stand+'-deployment.json',result)
        print(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':
    try:main()
    except Exception as error:
        print('Delivery stopped: '+str(error),file=sys.stderr);raise SystemExit(1)

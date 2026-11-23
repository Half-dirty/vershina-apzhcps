"""Bounded database operations for the two additive LR8 changes only."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,re,secrets,shlex,subprocess,tempfile,time

SCHEMAS={
    'aa47689fc7359b93308009031e9050f8a5d443910db4c11f8c286b4696b36a51',
    '5075eb173e27c5d1c6935bc796d445ba58a2f46f355c15e80dbe0408e1c5f24e',
}
# Filled from the actual TEST pg_dump after the second change, before enabling
# the new receiver. No arbitrary future schema is authorized by this module.
PHONE_SCHEMA='e016bbd69b315bada3d67ec42645feda25e5e4ff471e51b5ceff304e580650a5'
TAG=re.compile(r'ci-([0-9]+)-([0-9a-f]{40})\Z')
HASH=re.compile(r'[0-9a-f]{64}\Z')
DATABASE_ACTIONS={'schema','backup','verify-backup','migrate'}
ALLOWED_FIELDS={
    '0002_ascentgroup_note':('ascentgroup','note','TextField',1000),
    '0003_climber_phone':('climber','phone','CharField',30),
}

def normalize(text):
    headers=('-- PostgreSQL database dump','-- Dumped from database version ',
             '-- Dumped by pg_dump version ','-- Started on ','-- Completed on ')
    lines=[line for line in text.replace('\r\n','\n').splitlines()
           if not line.startswith(('\\restrict ','\\unrestrict '))
           and not any(line.startswith(prefix) for prefix in headers)]
    return '\n'.join(lines).strip('\n')+'\n'

def schema_hash(text):
    return hashlib.sha256(normalize(text).encode()).hexdigest()

def parse_request(original,stand):
    parts=shlex.split(original)
    if not parts or parts[0] not in DATABASE_ACTIONS:return None
    if stand not in ['STAGE','PROD']:raise ValueError('Database delivery is not enabled on this stand.')
    action=parts[0]
    if action=='schema' and len(parts)==1:return {'action':action}
    count=5 if action in ['backup','migrate'] else 3
    if action=='schema' or len(parts)!=count:raise ValueError('Invalid database delivery request.')
    match=TAG.fullmatch(parts[1])
    if not match or parts[2]!=match.group(2):raise ValueError('Immutable image and revision must match.')
    result={'action':action,'tag':parts[1],'revision':parts[2]}
    if count==5:
        if not HASH.fullmatch(parts[3]) or not HASH.fullmatch(parts[4]):raise ValueError('Invalid schema checksum.')
        result.update(before=parts[3],target=parts[4])
    return result

def validate_plan(plan):
    """Never authorize RunSQL/RunPython, removals, backwards or foreign apps."""
    for migration in plan:
        expected=ALLOWED_FIELDS.get(migration.get('name'))
        if migration.get('app')!='club' or migration.get('backwards') or expected is None:
            raise ValueError('Only the two approved forward club migrations are allowed.')
        operations=migration.get('operations',[])
        if len(operations)!=1:raise ValueError('Unexpected migration operations.')
        operation=operations[0]
        actual=(operation.get('model'),operation.get('name'),operation.get('field_type'),operation.get('max_length'))
        if operation.get('operation')!='AddField' or operation.get('null') is not True or actual!=expected:
            raise ValueError('Only the approved nullable note/phone fields may be added.')

PLAN_SCRIPT="""import os,json
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django
django.setup()
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
executor=MigrationExecutor(connection)
result=[]
for migration,backwards in executor.migration_plan(executor.loader.graph.leaf_nodes()):
 result.append({'app':migration.app_label,'name':migration.name,'backwards':backwards,
  'operations':[{'operation':type(op).__name__,'model':getattr(op,'model_name',None),
   'name':getattr(op,'name',None),'null':getattr(getattr(op,'field',None),'null',None),
   'field_type':op.field.get_internal_type() if hasattr(op,'field') else None,
   'max_length':getattr(getattr(op,'field',None),'max_length',None)} for op in migration.operations]})
print(json.dumps(result))
"""

class DatabaseDelivery:
    def __init__(self,root,stand,command,compose):
        self.root,self.stand,self.command,self.compose=Path(root),stand,command,compose
        self.private=self.root/'.local/backups'
        self.private.mkdir(exist_ok=True);self.private.chmod(0o700)

    def psql(self,query,container=None,database='vershina'):
        args=['psql','-U','postgres','-d',database,'-AtX','-v','ON_ERROR_STOP=1','-c',query]
        return self.command('docker','exec',container,*args) if container else self.compose('exec','-T','db',*args)

    def dump(self,container=None,database='vershina'):
        args=['pg_dump','-U','postgres','-d',database,'--schema-only','--schema=public','--no-owner','--no-privileges']
        return self.command('docker','exec',container,*args) if container else self.compose('exec','-T','db',*args)

    def schema(self):
        text=self.dump()
        return {'stand':self.stand,'schema_sha256':schema_hash(text),'sql':text}

    def fingerprint(self,container=None,database='vershina'):
        tables=self.psql("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename",container,database).splitlines()
        values={};counts={}
        for table in tables:
            identifier='"'+table.replace('"','""')+'"'
            raw=self.psql("SET TIME ZONE 'UTC'; SELECT coalesce(jsonb_agg(to_jsonb(t) ORDER BY to_jsonb(t)::text),'[]'::jsonb)::text FROM public."+identifier+' t',container,database)
            # psql emits a SET command tag before the JSON; data never leaves
            # this process, only its digest and record counts are reported.
            raw=raw.splitlines()[-1]
            records=json.loads(raw);counts[table]=len(records)
            values[table]=hashlib.sha256(json.dumps(records,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
        sequences={}
        for sequence in self.psql("SELECT sequencename FROM pg_sequences WHERE schemaname='public' ORDER BY sequencename",container,database).splitlines():
            identifier='"'+sequence.replace('"','""')+'"'
            sequences[sequence]=self.psql('SELECT last_value,is_called FROM public.'+identifier,container,database)
        digest=hashlib.sha256(json.dumps({'tables':values,'sequences':sequences},sort_keys=True).encode()).hexdigest()
        return {'sha256':digest,'table_counts':counts,'sequence_count':len(sequences)}

    def business(self):
        result={}
        for table in ['club_mountain','club_climber','club_ascentgroup','club_membership']:
            raw=self.psql("SELECT coalesce(jsonb_agg((to_jsonb(t)-'note'-'phone') ORDER BY (to_jsonb(t)-'note'-'phone')::text),'[]'::jsonb)::text FROM public."+table+' t')
            rows=json.loads(raw)
            result[table]={'count':len(rows),'sha256':hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
        optional={}
        for table,column in [('club_ascentgroup','note'),('club_climber','phone')]:
            present=self.psql("SELECT count(*) FROM information_schema.columns WHERE table_schema='public' AND table_name='"+table+"' AND column_name='"+column+"'")
            if present=='1':
                raw=self.psql('SELECT coalesce(jsonb_agg(jsonb_build_array(id,'+column+") ORDER BY id),'[]'::jsonb)::text FROM public."+table)
                optional[table+'.'+column]=hashlib.sha256(raw.encode()).hexdigest()
        return {'base':result,'optional':optional}

    def contract(self,revision,before,target):
        known=SCHEMAS|({PHONE_SCHEMA} if PHONE_SCHEMA else set())
        if before not in known or target not in known:raise ValueError('Schema is outside the approved two-change contract.')
        expected=self.command('git','show',revision+':schema/current.sql')
        if schema_hash(expected)!=target:raise ValueError('Target differs from the exact committed schema.')
        actual=schema_hash(self.dump())
        if actual!=before:raise ValueError('Database schema changed since comparison; deployment refused.')

    def receipt_path(self,tag):
        if not TAG.fullmatch(tag):raise ValueError('Invalid backup tag.')
        return self.private/(self.stand.lower()+'-'+tag+'.json')

    def backup(self,tag,revision,before,target):
        self.contract(revision,before,target)
        receipt=self.receipt_path(tag)
        if receipt.exists():raise ValueError('A backup receipt for this immutable build already exists.')
        stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        filename=self.stand.lower()+'-'+tag+'-'+stamp+'.dump'
        path=self.private/filename
        args=['docker','compose','--env-file','.local/compose.env','exec','-T','db',
              'pg_dump','-U','postgres','-d','vershina','-Fc']
        with path.open('xb') as stream:
            path.chmod(0o600)
            process=subprocess.run(args,cwd=self.root,stdout=stream,stderr=subprocess.PIPE,check=False)
        if process.returncode:raise RuntimeError('Database backup failed; no schema change was attempted.')
        if path.stat().st_size<1000:raise RuntimeError('Database backup is unexpectedly small.')
        record={'stand':self.stand,'tag':tag,'revision':revision,'created_utc':stamp,'file':filename,
                'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                'schema_before':before,'target_schema':target,'snapshot':self.fingerprint(),
                'business_before':self.business(),'verified':False}
        receipt.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n');receipt.chmod(0o600)
        return {key:value for key,value in record.items() if key!='snapshot'}|{'snapshot_sha256':record['snapshot']['sha256']}

    def load_receipt(self,tag,revision):
        path=self.receipt_path(tag);record=json.loads(path.read_text())
        if record['tag']!=tag or record['revision']!=revision or record['stand']!=self.stand:
            raise ValueError('Backup receipt does not match this delivery.')
        file=self.private/record['file']
        if file.parent!=self.private or not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest()!=record['sha256']:
            raise ValueError('Backup checksum or location differs.')
        return path,record,file

    def verify_backup(self,tag,revision):
        receipt,record,backup=self.load_receipt(tag,revision)
        name='vershina-restore-'+self.stand.lower()+'-'+TAG.fullmatch(tag).group(1)
        temporary=self.root/'.local'
        with tempfile.NamedTemporaryFile(mode='w',dir=temporary,prefix='restore-',suffix='.env') as env:
            env.write('POSTGRES_DB=restorecheck\nPOSTGRES_PASSWORD='+secrets.token_urlsafe(32)+'\n');env.flush()
            created=False
            try:
                self.command('docker','run','-d','--rm','--name',name,'--label','org.vershina.backup-check='+tag,
                    '--network','none','--read-only','--user','postgres','--cap-drop','ALL',
                    '--security-opt','no-new-privileges','--memory','384m',
                    '--tmpfs','/var/lib/postgresql/data:rw,uid=999,gid=999,mode=0700',
                    '--tmpfs','/var/run/postgresql:rw,uid=999,gid=999,mode=0755','--tmpfs','/tmp',
                    '--env-file',env.name,'postgres:16')
                created=True
                for attempt in range(40):
                    # Docker's entrypoint briefly starts a temporary bootstrap
                    # server. pg_isready alone can accept that server just before
                    # it shuts down. Wait for the final postgres process as PID 1.
                    process=subprocess.run(['docker','exec',name,'sh','-c',
                        'test "$(cat /proc/1/comm)" = postgres && pg_isready -U postgres -d restorecheck'],
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
                    if process.returncode==0:break
                    time.sleep(1)
                else:raise RuntimeError('Isolated restore database did not become ready.')
                with backup.open('rb') as stream:
                    process=subprocess.run(['docker','exec','-i',name,'pg_restore','-U','postgres','-d','restorecheck',
                        '--clean','--if-exists','--no-owner','--no-privileges','--exit-on-error'],
                        stdin=stream,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
                if process.returncode:
                    diagnostic=self.private/(self.stand.lower()+'-'+tag+'-restore-error.log')
                    diagnostic.write_bytes(process.stdout+b'\n'+process.stderr);diagnostic.chmod(0o600)
                    raise RuntimeError('Isolated database restore failed; private diagnostic retained; production data not changed.')
                restored=self.fingerprint(name,'restorecheck')
                if restored!=record['snapshot']:raise RuntimeError('Restored records differ from the backup snapshot.')
                if schema_hash(self.dump(name,'restorecheck'))!=record['schema_before']:
                    raise RuntimeError('Restored schema differs from the pre-change database.')
                record['verified']=True;record['restored_snapshot_sha256']=restored['sha256']
                receipt.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n');receipt.chmod(0o600)
                return {'stand':self.stand,'tag':tag,'backup_sha256':record['sha256'],'bytes':record['bytes'],
                        'verified_by_isolated_restore':True,'all_table_counts':restored['table_counts'],
                        'snapshot_sha256':restored['sha256'],'host_ports_published':False}
            finally:
                if created:
                    subprocess.run(['docker','rm','-f',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)

    def application(self,image,*args):
        return self.command('docker','run','--rm','--network','vershina_default','--read-only',
            '--tmpfs','/tmp','--cap-drop','ALL','--security-opt','no-new-privileges','--memory','384m',
            '--env-file',str(self.root/'.local/web.env'),'-v','vershina_app_logs:/app/logs',
            '-e','PGOPTIONS=-c lock_timeout=5s -c statement_timeout=120s',
            '--entrypoint','python',image,*args)

    def migrate(self,tag,revision,before,target):
        self.contract(revision,before,target)
        _,backup,_=self.load_receipt(tag,revision)
        if not backup.get('verified') or backup['schema_before']!=before or backup['target_schema']!=target:
            raise ValueError('A matching verified backup is required before migration.')
        image='nkuznetsov241326/vershina:'+tag
        plan=json.loads(self.application(image,'-c',PLAN_SCRIPT));validate_plan(plan)
        if before!=target and not plan:raise ValueError('Schema differs but no approved migration is pending.')
        old_business=self.business()
        self.application(image,'manage.py','migrate','--noinput')
        after=schema_hash(self.dump())
        if after!=target:raise ValueError('Applied schema does not match the checked TEST/STAGE target.')
        new_business=self.business()
        if new_business['base']!=old_business['base'] or any(new_business['optional'].get(key)!=value for key,value in old_business['optional'].items()):
            raise RuntimeError('Existing business records changed unexpectedly during migration.')
        return {'stand':self.stand,'revision':revision,'schema_before':before,'schema_after':after,
                'target_schema':target,'approved_migrations':[row['name'] for row in plan],
                'backup_sha256':backup['sha256'],'verified_backup':True,'business_records_preserved':True,
                'database_volume_removed':False}

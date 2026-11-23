"""Run with sudo on a new LR2 VM after cloning into /srv/vershina.

Existing credentials and existing application data are preserved.
"""
from pathlib import Path
import os,pwd,secrets,subprocess

root=Path('/srv/vershina')
if os.geteuid()!=0:raise SystemExit('Run with sudo on a course VM.')
stand=Path('/etc/vershina-stand').read_text().strip()
addresses={'TEST':'192.168.26.51','STAGE':'192.168.26.52','PROD':'192.168.26.53'}
if stand not in addresses:raise SystemExit('Unknown stand; no changes made.')
if not (root/'.git').is_dir():raise SystemExit('Clone into /srv/vershina first.')
account=pwd.getpwnam('lab')

def run(args,**kwargs):return subprocess.run(args,check=True,**kwargs)
def as_lab(args,**kwargs):return run(['runuser','-u','lab','--',*map(str,args)],cwd=root,**kwargs)
def owned(path,content,mode=0o600):
 path.write_text(content,encoding='utf8');path.chmod(mode);os.chown(path,account.pw_uid,account.pw_gid)
def psql(sql,database='postgres'):
 return subprocess.run(['runuser','-u','postgres','--','psql','-X','-v','ON_ERROR_STOP=1','-At','-d',database],input=sql,text=True,capture_output=True,check=True).stdout.strip()

envfile=root/'.env'
if not envfile.exists():
 values={'DJANGO_SECRET_KEY':secrets.token_urlsafe(48),'DJANGO_DEBUG':'1',
 'DJANGO_ALLOWED_HOSTS':f"127.0.0.1,localhost,{addresses[stand]},vershina-{stand.lower()}",
 'DB_ENGINE':'postgresql','POSTGRES_DB':'vershina','POSTGRES_USER':'vershina',
 'POSTGRES_PASSWORD':secrets.token_urlsafe(32),'POSTGRES_HOST':'127.0.0.1','POSTGRES_PORT':'5432',
 'APP_ENV':stand,'APP_VERSION':'0.1.0','ENABLE_PERIOD_FILTER':'0'}
 owned(envfile,'\n'.join(k+'='+v for k,v in values.items())+'\n')
else:values=dict(line.split('=',1) for line in envfile.read_text().splitlines() if '=' in line and not line.startswith('#'))

run(['systemctl','enable','--now','postgresql'],stdout=subprocess.DEVNULL)
if psql("SELECT 1 FROM pg_roles WHERE rolname='vershina';")!='1':
 password=values['POSTGRES_PASSWORD'].replace("'","''")
 psql("CREATE ROLE vershina LOGIN "+('CREATEDB' if stand=='TEST' else 'NOCREATEDB')+" PASSWORD '"+password+"';")
if psql("SELECT 1 FROM pg_database WHERE datname='vershina';")!='1':psql('CREATE DATABASE vershina OWNER vershina;')
if not (root/'.venv/bin/python').exists():as_lab(['python3','-m','venv','.venv'])
as_lab([root/'.venv/bin/python','-m','pip','install','--disable-pip-version-check','-r','requirements.txt'])
as_lab([root/'.venv/bin/python','manage.py','migrate','--noinput'])
local=root/'.local';local.mkdir(exist_ok=True);os.chown(local,account.pw_uid,account.pw_gid)
helper=local/'initialize_stand.py'
owned(helper,"""import os,json,secrets,sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django
django.setup()
from django.contrib.auth import get_user_model
from django.core.management import call_command
from club.models import Mountain
U=get_user_model()
if not U.objects.filter(username='nikita').exists():
 p=secrets.token_urlsafe(18)
 U.objects.create_user(username='nikita',password=p)
 a=Path('.local/access.json');a.write_text(json.dumps({'username':'nikita','password':p}),encoding='utf8');a.chmod(0o600)
if not Mountain.objects.exists():call_command('seed_demo')
print('User and demo records initialized; credentials remain in .local/access.json.')
""")
as_lab([root/'.venv/bin/python',helper])
as_lab([root/'.venv/bin/python','manage.py','check'])
unit=f'''[Unit]
Description=Vershina {stand} LR2 native prototype
After=network-online.target postgresql.service
Wants=network-online.target

[Service]
User=lab
Group=lab
WorkingDirectory=/srv/vershina
ExecStart=/srv/vershina/.venv/bin/python manage.py runserver {addresses[stand]}:8000 --noreload
Restart=on-failure
RestartSec=3
UMask=0077
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
'''
Path('/etc/systemd/system/vershina-lr2.service').write_text(unit)
run(['systemctl','daemon-reload']);run(['systemctl','enable','--now','vershina-lr2.service'])
print(f'{stand}: native LR2 prototype configured at http://{addresses[stand]}:8000')

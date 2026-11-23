from pathlib import Path
import json
import os
import subprocess
import sys

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root));os.chdir(root)
values=dict(line.split('=',1) for line in (root/'.local/postgres.env').read_text(encoding='utf8').splitlines() if '=' in line)
os.environ.update(values)
os.environ.update(DB_ENGINE='postgresql',POSTGRES_HOST='127.0.0.1',POSTGRES_PORT='55432')
subprocess.run([sys.executable,'manage.py','migrate','--noinput'],check=True)
subprocess.run([sys.executable,'-m','pytest','-q','--junitxml=.local/tests-postgres.xml'],check=True)
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django
django.setup()
from django.contrib.auth import get_user_model
from django.db import connection
from club.models import Mountain
if not Mountain.objects.exists():
    subprocess.run([sys.executable,'manage.py','seed_demo'],check=True)
if not get_user_model().objects.filter(username='nikita').exists():
    password=next(line.split(': ',1)[1] for line in (root/'.local/access.txt').read_text(encoding='utf8').splitlines() if line.startswith('Пароль: '))
    get_user_model().objects.create_user(username='nikita',password=password)
with connection.cursor() as cursor:
    cursor.execute('SELECT version()');version=cursor.fetchone()[0]
evidence={'django':django.get_version(),'database_vendor':connection.vendor,'database_version':version,
          'tests_report':'.local/tests-postgres.xml','stand':'LOCAL PostgreSQL container; not the three LR2 VMs'}
(root/'.local/postgres-verification.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf8')
# Switch only this project's preview to its tested PostgreSQL. Keep SQLite data intact.
env=root/'.env'
current=dict(line.split('=',1) for line in env.read_text(encoding='utf8').splitlines() if '=' in line and not line.startswith('#'))
current.update(values)
current.update(DB_ENGINE='postgresql',POSTGRES_HOST='127.0.0.1',POSTGRES_PORT='55432')
env.write_text('\n'.join(k+'='+v for k,v in current.items())+'\n',encoding='utf8')
print('PostgreSQL tests passed. Demo data and local preview configured; secrets not printed.')


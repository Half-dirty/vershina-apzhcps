from pathlib import Path
import os
import secrets
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
local = root / '.local'
local.mkdir(exist_ok=True)
env = root / '.env'
if not env.exists():
    env.write_text('\n'.join([
        'DJANGO_SECRET_KEY='+secrets.token_urlsafe(48), 'DJANGO_DEBUG=1',
        'DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost,testserver',
        'DB_ENGINE=sqlite', 'APP_ENV=LOCAL', 'ENABLE_PERIOD_FILTER=1',
        'APP_VERSION='+(root/'VERSION').read_text(encoding='utf-8').strip(), '',
    ]), encoding='utf-8')
os.chdir(root)
subprocess.run([sys.executable,'manage.py','migrate','--noinput'],check=True)
subprocess.run([sys.executable,'manage.py','collectstatic','--noinput'],check=True)
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django
django.setup()
from django.contrib.auth import get_user_model
from club.models import Mountain
user_model=get_user_model()
if not user_model.objects.filter(username='nikita').exists():
    password=secrets.token_urlsafe(18)
    user_model.objects.create_user(username='nikita',password=password)
    (local/'access.txt').write_text('Локальный кабинет Вершина\nАдрес: http://127.0.0.1:8882\nЛогин: nikita\nПароль: '+password+'\n',encoding='utf-8')
if not Mountain.objects.exists():
    subprocess.run([sys.executable,'manage.py','seed_demo'],check=True)
print('Local preview initialized. Login data is in .local/access.txt (not tracked by Git).')

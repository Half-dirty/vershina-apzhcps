"""Generate private runtime files on a course VM; never print their values."""
from pathlib import Path
import json,secrets

root=Path(__file__).resolve().parents[2]
stand=Path('/etc/vershina-stand').read_text().strip()
addresses={'TEST':'192.168.26.51','STAGE':'192.168.26.52','PROD':'192.168.26.53'}
if stand not in addresses:raise SystemExit('Unknown course stand.')
private=root/'.local';private.mkdir(exist_ok=True);private.chmod(0o700)
envfile=private/'compose.env'
if not envfile.exists():
 values={'APP_ENV':stand,'APP_VERSION':'0.2.0','APP_IMAGE':'nkuznetsov241326/vershina:lr3',
 'APP_PORT':'8080','BIND_ADDRESS':addresses[stand],
 'DJANGO_SECRET_KEY':secrets.token_urlsafe(48),
 'DJANGO_ALLOWED_HOSTS':f"127.0.0.1,localhost,{addresses[stand]},vershina-{stand.lower()}",
 'POSTGRES_DB':'vershina','POSTGRES_USER':'vershina',
 'POSTGRES_PASSWORD':secrets.token_urlsafe(32),'POSTGRES_ADMIN_PASSWORD':secrets.token_urlsafe(32),
 'ENABLE_PERIOD_FILTER':'0'}
 envfile.write_text('\n'.join(k+'='+v for k,v in values.items())+'\n');envfile.chmod(0o600)
else:values=dict(line.split('=',1) for line in envfile.read_text().splitlines() if '=' in line)
web={k:values[k] for k in ['APP_ENV','APP_VERSION','DJANGO_SECRET_KEY','DJANGO_ALLOWED_HOSTS','POSTGRES_DB','POSTGRES_USER','POSTGRES_PASSWORD','ENABLE_PERIOD_FILTER']}
web.update({'DB_ENGINE':'postgresql','POSTGRES_HOST':'db','POSTGRES_PORT':'5432','DJANGO_DEBUG':'0'})
file=private/'web.env';file.write_text('\n'.join(k+'='+v for k,v in web.items())+'\n');file.chmod(0o600)
credentials=json.loads(Path('/srv/vershina/.local/access.json').read_text())
credentials['with_demo']=True
file=private/'bootstrap.json';file.write_text(json.dumps(credentials));file.chmod(0o600)
print(f'{stand}: private runtime configuration prepared; values not printed.')

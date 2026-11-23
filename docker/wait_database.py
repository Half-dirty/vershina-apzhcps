"""Wait for PostgreSQL without printing credentials or changing the schema."""
import os,time,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django
django.setup()
from django.db import connection,OperationalError

for attempt in range(1,31):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
        connection.close()
        break
    except OperationalError:
        connection.close()
        if attempt==30:
            raise SystemExit('Database did not become ready within 60 seconds.')
        print(f'Waiting for database ({attempt}/30)...',flush=True)
        time.sleep(2)

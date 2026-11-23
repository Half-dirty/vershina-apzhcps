from pathlib import Path
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser

root=Path(__file__).resolve().parents[1]
url='http://127.0.0.1:8882'
def ready():
    try:
        with urllib.request.urlopen(url+'/health/',timeout=2) as response:
            return json.load(response).get('project')=='vershina'
    except (OSError,ValueError):
        return False

if not ready():
    os.environ['APP_VERSION']=(root/'VERSION').read_text().strip()
    with socket.socket() as port:
        try:port.bind(('127.0.0.1',8882))
        except OSError:
            sys.exit('Порт 8882 занят другой программой. Другую службу не останавливаем.')
    local=root/'.local';local.mkdir(exist_ok=True)
    with (local/'server.log').open('ab') as log:
        process=subprocess.Popen([sys.executable,'-u',str(root/'manage.py'),'runserver','127.0.0.1:8882','--noreload'],
            cwd=root,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    (local/'server.pid').write_text(str(process.pid),encoding='ascii')
    for _ in range(30):
        if ready():break
        if process.poll() is not None:break
        time.sleep(.3)
    else:
        sys.exit('Приложение не ответило. Проверьте Docker/PostgreSQL и журнал .local/server.log.')
    if not ready():sys.exit('Не удалось запустить приложение. Подробности: .local/server.log.')
webbrowser.open(url)
print('Открыт кабинет Вершина. Данные входа: .local/access.txt')

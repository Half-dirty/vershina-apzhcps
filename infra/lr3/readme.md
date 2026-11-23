# Контейнерный запуск «Вершины»

На всех трёх ВМ используются Docker 29.1.3 и Compose 2.40.3. Нативный прототип ЛР2 в `/srv/vershina` на порту 8000 сохранён отдельно; контейнерная версия находится в `/srv/vershina-container` на порту 8080.

Перед первым запуском из каталога контейнерного проекта:

```sh
python3 infra/lr3/init_runtime.py
docker compose --env-file .local/compose.env build
docker compose --env-file .local/compose.env up -d db --wait
docker compose --env-file .local/compose.env run --rm web python manage.py migrate --noinput
docker compose --env-file .local/compose.env run --rm -T web python manage.py bootstrap_stand < .local/bootstrap.json
docker compose --env-file .local/compose.env up -d --wait
```

Генератор определяет стенд по `/etc/vershina-stand`, созданному при развёртывании ЛР2. Основной файл `compose.env` при повторном запуске сохраняется; вспомогательные файлы обновляются из него. Учётная запись приложения берётся из приватной конфигурации нативного стенда ЛР2. На существующих стендах повторное создание окружения не нужно.

Образ `nkuznetsov241326/vershina:lr3` собран на TEST и перенесён на STAGE/PROD через `docker save` / `docker load`; его идентификатор совпадает на трёх стендах. Для ЛР4 образ загружен в закрытый Docker Hub.

Секреты хранятся только в `.local/compose.env`, `.local/web.env` и `.local/bootstrap.json`. Их нельзя помещать в Git, отчёт, архив для сдачи или скриншот. `docker compose config` раскрывает подставленные значения; для проверки синтаксиса используйте `config --quiet`.

Остановка с сохранением базы: `docker compose --env-file .local/compose.env down`. Повторный запуск: `docker compose --env-file .local/compose.env up -d --wait`. Не добавлять `-v`: он удалит именованные тома. На каждом стенде отдельные `pgdata` и `app_logs`.

В проверке ЛР3 на TEST через интерфейс добавлена гора «Учебная вершина ЛР3», ID 7. После пересоздания web и db сохранились её ID, название и высота 1000 м. Доказательства: `docs/evidence/lr3/persistence.json` и отчёт ЛР3.

# TeamCity на учебной TEST-ВМ

Сервер: http://192.168.26.51:8111. Запущены официальные `jetbrains/teamcity-server` и `jetbrains/teamcity-agent`; фактическая версия сервера 2026.2.2, build 239308. Лицензия принята и администратор admin создан лично пользователем. Настройка завершена: успешные сборки fix №2, dev №4 и prod №5, по 42 теста; dev/prod опубликованы в Docker Hub.

Серверный каталог `/srv/teamcity/data` и журналы `/srv/teamcity/logs` сохраняются на TEST. Для учебного одиночного сервера выбрана встроенная HSQLDB; она не заменяет PostgreSQL приложения и не предназначена для промышленной установки TeamCity.

Сборщик `Vershina-TEST` использует Docker на TEST через сокет. Пользователь отдельно разрешил этот доступ, чтение приватного учебного GitHub и использование входа Docker Hub на TEST/TeamCity. В сборщик не передаются доступы Docker Desktop Windows. Стенды STAGE/PROD на этом этапе не получают Docker Hub credentials.

В сервер смонтированы только отдельный deploy key без права записи и known_hosts GitHub. В сборщик — только файл Docker CLI authentication для уже разрешённого аккаунта, без копирования всей папки SSH. Эти файлы отсутствуют в Git и сдаваемом архиве.

После завершения мастера настройки можно выполнить `configure_teamcity.py` с авторизацией через переменные `TEAMCITY_TOKEN` либо `TEAMCITY_ADMIN_USER` / `TEAMCITY_ADMIN_PASSWORD`. Значения секретов не вводятся в аргументы команд и не печатаются. Сценарий создаёт:

- проект `Vershina`;
- отдельного личного пользователя `nikita`; его автоматически сгенерированный пароль сохраняется локально в `.local/teamcity-personal.json`. Существующий режим прав сервера сохраняется: в простом режиме Professional вошедшие пользователи имеют права разработчика всех проектов сервера; на этом закрытом учебном сервере создан только проект «Вершина». Если сервер уже использует права по проектам, назначается разработчик только «Вершины»;
- VCS root `Vershina_Git`, основная ветка `dev`, ветки `+:refs/heads/*`, server-side checkout через ключ чтения;
- конфигурацию `Vershina_Container`, запускающую `sh ci/build.sh` при изменениях всех веток, с отчётом JUnit и артефактами `reports`.

Сборка создаёт образ из текущего коммита и проверяет его на отдельной временной PostgreSQL. Тестовые контейнеры и сеть удаляются по завершении. В Docker Hub отправляются только успешные dev/prod: неизменяемый тег `ci-<номер>-<полный SHA>` и указатель соответствующей ветки. Feature/Fix проходят сборку и тесты без публикации. Параметры TeamCity: `env.BUILD_NUMBER=%build.number%`, `env.BUILD_BRANCH=%teamcity.build.branch%`, `env.BUILD_REVISION=%build.vcs.number%`.

Ручная предварительная проверка сценария на TEST: 42 теста PostgreSQL прошли, публикация была пропущена. Это проверка сценария, а не результат ещё не настроенного запуска TeamCity. После предварительной проверки выполнены реальные успешные сборки TeamCity №2, №4 и №5. Публикации dev/prod подтверждены журналами и Docker Hub; подробности — docs/evidence/lr4/publications.json.

Официальные инструкции: [серверный Docker-образ](https://hub.docker.com/r/jetbrains/teamcity-server/), [Docker на сборщике](https://hub.docker.com/r/jetbrains/teamcity-agent/), [REST для конфигураций](https://www.jetbrains.com/help/teamcity/rest/create-and-delete-build-configurations.html), [VCS roots](https://www.jetbrains.com/help/teamcity/rest/manage-vcs-roots.html).

# HTTPS на домашнем Windows-ПК

Сейчас HTTPS-адрес ещё не создан. Публичный адрес без покупки домена можно получить через бесплатный поддомен DuckDNS, например web-final-unique.duckdns.org. Это настоящий публичный DNS-адрес, а не локальное имя .local. DuckDNS позволяет обновлять запись на меняющийся IP через token API: [официальная спецификация](https://www.duckdns.org/spec.jsp).

Caddy получает и обновляет сертификат автоматически, когда поддомен указывает на этот ПК и порты доступны из интернета: [Automatic HTTPS](https://caddyserver.com/docs/automatic-https). Для стандартной проверки ACME HTTP-01 требуется входящий TCP порт 80; Caddy также принимает TLS на 443: [Let’s Encrypt challenge types](https://letsencrypt.org/docs/challenge-types/).

## 1. Создать публичный адрес

1. Создайте бесплатный поддомен DuckDNS. Возьмите короткое уникальное имя без пробелов; сохраните полный адрес, например web-final-unique.duckdns.org.
2. Сохраните DuckDNS token как пользовательскую переменную Windows DUCKDNS_TOKEN. В DUCKDNS_DOMAIN укажите только имя до .duckdns.org, например web-final-unique. Не помещайте token в Git, .env.example, скриншоты или сообщения.
3. В корне проекта запустите PowerShell-скрипт:

       .\scripts\update-duckdns.ps1

   Он не выводит token. Настройте его запуск через Task Scheduler при входе в Windows и затем периодически, чтобы DNS обновлялся при смене домашнего IP.

## 2. Проверить сеть и маршрутизатор

1. Зарезервируйте за Windows-ПК постоянный локальный IP в DHCP-настройках роутера.
2. Проверьте, что WAN IPv4 в роутере совпадает с публичным IPv4, который показывает DuckDNS или внешний сервис определения IP. Если значения различаются или WAN адрес находится в CGNAT, входящий доступ не дойдёт до вашего роутера. Попросите провайдера подключить публичный IPv4.
3. Направьте только входящие TCP порты 80 и 443 на локальный IP этого ПК. Не направляйте 3000, 8000 или PostgreSQL-порт: web/API доступны снаружи через Caddy.
4. Разрешите входящие TCP 80/443 в Windows Defender Firewall и убедитесь, что эти порты не заняты другим web-сервером.
5. Не разрешайте публичный вход на 3000, 8000 или PostgreSQL. Если Windows-ПК сам получает публичный адрес без NAT, явно закройте входящие 3000/8000 в firewall и оставьте 80/443 для Caddy. Проверьте страницу и сертификат с устройства через мобильный интернет, не только из домашнего Wi-Fi. Некоторые роутеры не поддерживают проверку своего публичного имени из той же локальной сети.

## 3. Настроить production

Остановите development-стек, сохранив его данные:

       docker compose down

Откройте локальный .env и измените production настройки. Используйте собственные значения; не вставляйте их в репозиторий.

    ENV=production
    FRONTEND_ORIGIN=https://web-final-unique.duckdns.org
    NEXT_PUBLIC_WS_URL=wss://web-final-unique.duckdns.org/ws
    PUBLIC_HOSTNAME=web-final-unique.duckdns.org
    GRAPHQL_INTROSPECTION=false
    AI_MODE=mock
    SECRET_KEY=<случайный секрет не короче 32 символов и не начинающийся с local->
    POSTGRES_PASSWORD=<новый случайный пароль БД>
    DATABASE_URL=postgresql+psycopg://catalog_app:<тот-же-пароль>@db:5432/course_catalog
    ADMIN_EMAIL=<ваш адрес администратора>
    ADMIN_PASSWORD=<уникальный пароль не короче 15 символов>

Для простоты укажите в DB-пароле только URL-безопасные буквы и цифры, иначе специальные символы нужно URL-кодировать внутри DATABASE_URL. Оставьте OPENAI_API_KEY пустым, пока AI_MODE=mock.

Запустите отдельный production-стек с собственными пустыми томами БД и видео, не удаляя данные локальной разработки:

       docker compose -p web-final-prod -f docker-compose.yml -f compose.public.yml up --build --wait -d

Caddy хранит сертификаты в отдельном именованном томе. База и видео также сохраняются между обычными перезапусками. Не используйте down -v: эта команда удаляет данные и сертификаты выбранного Compose-проекта.

## 4. Проверить запуск

- Откройте https://web-final-unique.duckdns.org и убедитесь, что браузер показывает доверенный сертификат.
- Проверьте вход под созданным production-администратором. Локальные demo-аккаунты не должны существовать в новой production-базе.
- Проверьте /docs и /openapi.json: в production они должны отдавать 404; GraphQL introspection должен быть выключен.
- Загрузите видео больше 1 МиБ и выполните перемотку. Обратный прокси должен пропустить значение MAX_VIDEO_MB (по умолчанию 50 МиБ) и не обрывать длительную загрузку.
- Проверьте после перезапуска Docker, что база, загруженные видео и сертификат HTTPS сохранились.
- Проверьте страницу через мобильную сеть. Если DuckDNS обновлён, но Caddy не выдаёт сертификат, проверьте DNS, CGNAT, Windows Firewall и проброс 80/443.

Обычный Compose публикует web на 3000 и API на 8000 для разработки. При использовании compose.public.yml эти порты снимаются с публикации. Снаружи доступны только 80/443 Caddy. PostgreSQL остаётся внутри сети Compose. Caddy обращается к web и API по внутренним именам Compose.

Бесплатные временные Cloudflare Quick Tunnels создают случайный поддомен и предназначены для временной разработки, поэтому не дают стабильного адреса для сдачи: [документация Quick Tunnels](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/do-more-with-tunnels/trycloudflare/).

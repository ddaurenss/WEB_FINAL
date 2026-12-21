-- 1. Версия PostgreSQL и текущее подключение

SELECT
    current_setting('server_version') AS postgres_version,
    current_database() AS database_name,
    current_user AS username;


-- 2. Проверка роли приложения

SELECT
    rolname AS role_name,
    rolcanlogin AS can_login,
    rolsuper AS is_superuser,
    rolcreatedb AS can_create_databases,
    rolcreaterole AS can_create_roles
FROM pg_roles
WHERE rolname = 'catalog_app';


-- 3. Проверка учебных баз и их владельцев

SELECT
    datname AS database_name,
    pg_get_userbyid(datdba) AS owner
FROM pg_database
WHERE datname IN ('course_catalog', 'idx_demo', 'norm_demo')
ORDER BY datname;
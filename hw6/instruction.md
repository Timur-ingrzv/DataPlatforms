# Инструкция для загрузки данных в Apache Cloudberry

Команда 32. Кластер уже развернут. Работаем в БД `idp`, схеме `team32`.

### 1. Подключение

С локального компьютера, из папки `hw6`:
```bash
ssh team32@171.22.73.82 'mkdir -p ~/hw6'
scp script_hw6.sh queries.sql team32@171.22.73.82:~/hw6/
ssh team32@171.22.73.82
```

Проверяем пользователя и БД:
```bash
team32@team-05-en:~$ source /usr/cloudberry-db/cloudberry-env.sh
team32@team-05-en:~$ psql -h team-05-nn -U team32 -d idp
```
```sql
SELECT current_user, current_database();
```
```text
current_user | current_database
team32       | idp
```
Выход из psql: `\q`.

### 2. Подготовка CSV

Скрипт копирует общий `/srv/gpfdist/taxi_small.csv` в `/srv/gpfdist/team32/taxi_small.csv`. Общий файл не изменяется. Заголовок проверяется, строки считаются без заголовка.

### 3. Внешняя таблица

`queries.sql` создает `team32.team32_ext` с `FORMAT 'CSV' (HEADER)`:
```text
gpfdist://team-05-en:8081/team32/taxi_small.csv
```

Количество строк внешней таблицы проверяется на совпадение с CSV.

### 4. Внутренняя таблица

Данные загружаются через `INSERT ... SELECT` в `team32.team32_taxi`.

Ключ — `DISTRIBUTED BY (pickup_at)`: время начала поездки имеет много различных значений и обеспечивает близкое к равномерному распределение. `vendor_id` содержит мало значений, а зоны имеют разную популярность.

### 5. Проверка распределения

```sql
SELECT gp_segment_id, count(*)
FROM team32.team32_taxi
GROUP BY gp_segment_id ORDER BY gp_segment_id;
```

Результат запуска:
```text
gp_segment_id | count
0             | 50357
1             | 49643
```

Оба сегмента присутствуют. Перекос — 1,014×, меньше 2×.

### 6. Аналитические запросы

В `queries.sql` выполняются два запроса: показатели по поставщикам и топ-10 зон по выручке с `JOIN public.taxi_zones`. Выручка — `sum(amount_cents) / 100.0`, в долларах; дистанция — в милях.

Результат по поставщикам:
```text
vendor_id | trips | revenue    | avg_distance
2         | 77128 | 2354513.50 | 4.294
1         | 22872 |  649866.92 | 3.903
```

Результат JOIN:
```text
borough   | zone                        | trips | revenue
Queens    | JFK Airport                 | 8035  | 620416.07
Queens    | LaGuardia Airport           | 3879  | 238102.51
Manhattan | Midtown Center              | 4073  | 103208.12
Manhattan | Penn Station/Madison Sq West | 4302  | 102142.93
Manhattan | Times Sq/Theatre District   | 3057  |  99239.31
Manhattan | Midtown East                | 3345  |  79597.89
Manhattan | Clinton East                | 3104  |  79110.28
Manhattan | East Chelsea                | 2768  |  72370.09
Manhattan | Midtown North               | 2594  |  70503.98
Manhattan | Murray Hill                 | 2945  |  69148.65
```

Больше поездок у поставщика 2. Лидер по выручке среди зон — JFK Airport.

### 7. Дневная витрина

`team32.team32_daily` создается через `CREATE TABLE ... AS SELECT ... GROUP BY pickup_day`: число поездок, выручка и средняя дистанция.

Результат:
```text
pickup_day | trips | revenue    | avg_distance
2002-12-31 |     2 |       0.00 | 0.630
2009-01-01 |     1 |       9.40 | 0.460
2023-12-31 |    10 |     224.62 | 2.601
2024-01-01 | 70495 | 2142721.65 | 4.227
2024-01-02 | 29491 |  861406.75 | 4.152
2024-01-03 |     1 |      18.00 | 1.410
```

Основная часть поездок — 1–2 января 2024. В исходнике есть 13 строк с датами вне января 2024; они сохранены, чтобы не менять число загруженных строк.

### 8. Статистика и уборка

Выполняются `ANALYZE` обеих внутренних таблиц и `DROP EXTERNAL TABLE team32.team32_ext`. После успешного SQL удаляется только временная копия CSV из каталога команды.

Самопроверка выполненного запуска:

| Проверка | Результат |
|---|---|
| Строк CSV / внешней / внутренней таблицы | 100000 / 100000 / 100000 |
| Сумма поездок витрины | 100000 |
| Размер CSV | 7063247 байт |
| Размер `team32_taxi` в БД | 8454144 байт |
| Размер `team32_daily` в БД | 163840 байт |
| Обе таблицы в БД | 8617984 байт, меньше 1 ГБ |
| Внешняя таблица | Удалена |
| CSV в каталоге команды | Удален |

Размеры таблиц получены через `gp_toolkit.gp_size_of_table_disk` с учетом TOAST и дополнительных файлов.

### Автоматический запуск

```bash
team32@team-05-en:~$ cd ~/hw6
team32@team-05-en:~/hw6$ bash script_hw6.sh
```

Скрипт выполняет все шаги и останавливается при ошибке. Повторный запуск пересоздает только три таблицы задания в схеме `team32`. Другие схемы используются только для чтения.

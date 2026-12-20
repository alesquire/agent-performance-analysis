---
role: "Текстовая запись метрик Prometheus на примере HTTP-запросов и соединений HikariCP"
slide: "05-model"
section: "Сигналы"
show_section: false
duration_seconds: 18
message: "Для RPS сравниваем два значения счётчика во времени. Для размера пула складываем два состояния в момент сбора."
---

# Физика метрики

## Резюме

В текстовом формате Prometheus строка `name{label="value"} value [timestamp]` показывает имя, метки, значение и время точки. На примерах `visits-service` читаем частоту HTTP-запросов и число открытых соединений JDBC.

## Слайд

![Таблица сравнивает имя, тип, метки, значение и время для HTTP и JDBC. Счётчик вырос на 600 за 30 секунд, в среднем 20 запросов в секунду. В пуле занято 10 соединений и свободных нет. Под таблицей показана одна строка Prometheus для HTTP-счётчика.](./05-metric-model.drawio.png)

## Заметки докладчика

Сравним две колонки таблицы. Для HTTP нас интересует прирост счётчика за интервал, а для JDBC — состояние пула в один момент. Под таблицей показана вторая точка HTTP-счётчика. До фигурных скобок стоит имя, внутри — метки, после скобок — значение. Последнее поле с временем точки необязательно. Здесь `1767268830000` — время в миллисекундах Unix, 1 января 2026 года, 12:00:30 UTC. Тип метрики в Prometheus задают отдельно через `# TYPE`.

**HTTP.** Для одного экземпляра сервиса сравним два последовательных сбора по одному маршруту. У обеих точек одинаковы имя и метки. В 12:00:00 UTC счётчик показывал 12 000 запросов, в 12:00:30 — 12 600. Прирост составил 600 за 30 секунд. В среднем сервис завершал 20 запросов в секунду. Счётчик за это время не сбрасывался.

**JDBC.** У двух точек совпадают время и имя пула `visits`. Различается метка состояния. Значение `used` даёт 10 занятых соединений, `idle` — 0 свободных. Всего в этот момент открыто 10 соединений. Значение каждого ряда может увеличиваться и уменьшаться, поэтому в Prometheus это `gauge`.

Числа выбраны для примера. На следующем слайде увидим те же метрики в Java API. При переводе в показанный формат точки в именах заменяются подчёркиваниями, а к имени счётчика добавляется `_total`. Нашему счётчику приложения `petclinic.http.requests` соответствует `petclinic_http_requests_total`. Наблюдаемый счётчик пула `db.client.connection.count` в Java создаётся как `ObservableUpDownCounter`. Java SDK отправляет данные в OpenTelemetry Collector по OTLP.

[Как Java SDK записывает и читает метрики](05-metrics-architecture.md)

## Источники

- [Prometheus. Текстовый формат метрик](https://prometheus.io/docs/instrumenting/exposition_formats/#text-based-format)
- [OpenTelemetry. Преобразование метрик в формат Prometheus](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/)
- [OpenTelemetry Java Agent 2.31.1. Инструменты и атрибуты пула](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation-api-incubator/src/main/java/io/opentelemetry/instrumentation/api/incubator/semconv/db/DbConnectionPoolMetrics.java)

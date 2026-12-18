---
role: "Два способа записи метрик в OpenTelemetry на примерах HikariCP и Tomcat"
slide: "06b"
section: "Автоинструментация"
show_section: false
duration_seconds: 18
message: "Агент может опросить готовое состояние библиотеки при сборе или добавить запись измерения при выполнении метода."
---

# Два способа записывать метрики

## Резюме

В HikariCP агент читает готовое состояние пула при сборе. В Tomcat агент добавляет запись измерения при завершении HTTP-запроса.

## Слайд

![Слева агент получает PoolStats и регистрирует функцию через batchCallback(). При сборе SDK вызывает её и получает 10 занятых и 0 свободных соединения. Справа уже добавленный для трейсов Advice на CoyoteAdapter.service() запускает запись при завершении запроса, и count HTTP-гистограммы растёт на один.](./06-metrics-pool.drawio.png)

## Заметки докладчика

**Читаем готовое состояние.** HikariCP уже ведёт статистику пула. Агент получает `PoolStats` через API фабрики трекеров, подключаемой в `setMetricsTrackerFactory()`. В примере `stats` — этот объект, а `connections` — наблюдатель из предыдущего слайда. В агенте 2.31.1 для имени `db.client.connection.count` используется настройка `OTEL_SEMCONV_STABILITY_OPT_IN=database`.

`Meter.batchCallback()` регистрирует функцию и указывает, в какие наблюдатели она может писать. При каждом сборе SDK вызывает функцию. Она считывает занятые и свободные соединения и передаёт два значения одному наблюдателю `connections` с разными атрибутами. Через ту же функцию можно писать и в другие наблюдатели. Например, в агенте она также читает число потоков, ожидающих соединение. На слайде вызов `Meter` показан напрямую. В агенте вызов выполняется через `DbConnectionPoolMetrics.batchCallback()`.

**Оборачиваем вызов метода.** При завершении синхронного запроса тот же Advice на `CoyoteAdapter.service()`, который агент добавил для трассировки, приводит к вызову `HttpServerMetrics.onEnd()`. Он записывает одно измерение в HTTP-гистограмму. Для числа запросов используем поле `count`. При каждом измерении оно увеличивается на единицу. Делим прирост `count` на длительность интервала в секундах и получаем средний RPS. На предыдущих слайдах ту же величину выводили из отдельного счётчика приложения.

Оба способа могут использоваться в одной библиотеке. Например, трекер HikariCP передаёт состояние пула при опросе и увеличивает счётчик таймаутов при событии `recordConnectionTimeout()`.

[Как отправить метрики в OpenTelemetry Collector](backup/06-metrics-to-collector.md)

## Источники

- [OpenTelemetry Java API 1.65.0. Регистрация Meter.batchCallback()](https://github.com/open-telemetry/opentelemetry-java/blob/v1.65.0/api/all/src/main/java/io/opentelemetry/api/metrics/Meter.java#L113-L140)
- [OpenTelemetry Java SDK. Порядок вызовов callback и collect](https://github.com/open-telemetry/opentelemetry-java/blob/v1.65.0/sdk/metrics/src/main/java/io/opentelemetry/sdk/metrics/SdkMeter.java#L115-L139)
- [OpenTelemetry Agent 2.31.1. Advice на методе установки фабрики](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/hikaricp-3.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/hikaricp/v3_0/HikariPoolInstrumentation.java)
- [OpenTelemetry Agent 2.31.1. Регистрация опроса PoolStats](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/hikaricp-3.0/library/src/main/java/io/opentelemetry/instrumentation/hikaricp/v3_0/OpenTelemetryMetricsTrackerFactory.java)
- [OpenTelemetry Agent 2.31.1. Имена инструментов пула](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation-api-incubator/src/main/java/io/opentelemetry/instrumentation/api/incubator/semconv/db/DbConnectionPoolMetrics.java)
- [OpenTelemetry Agent 2.31.1. Счётчик таймаутов HikariCP](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/hikaricp-3.0/library/src/main/java/io/opentelemetry/instrumentation/hikaricp/v3_0/OpenTelemetryMetricsTracker.java)
- [OpenTelemetry Agent 2.31.1. Advice на входе и выходе Tomcat service()](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-10.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/v10_0/Tomcat10InstrumentationModule.java)
- [OpenTelemetry Agent 2.31.1. Запись в HTTP-гистограмму](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation-api/src/main/java/io/opentelemetry/instrumentation/api/semconv/http/HttpServerMetrics.java)

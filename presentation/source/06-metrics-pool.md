---
role: "Инструментация HikariCP через фабрику MetricsTrackerFactory и периодический сбор SDK"
slide: "06b"
section: "Автоинструментация"
duration_seconds: 18
message: "Агент подключает трекер при настройке пула. Трекер читает состояние при сборе и записывает ожидание при выдаче соединения."
---

# Как агент собирает метрики пула HikariCP

## Резюме

Агент инструментирует `HikariPool.setMetricsTrackerFactory(...)`. При настройке пула Advice подключает OpenTelemetry-трекер. Трекер регистрирует чтение состояния пула при сборе SDK и получает события выдачи соединений.

## Слайд

![Advice подключает трекер HikariCP. При сборе SDK читает число занятых, свободных соединений и ожидающих потоков. При выдаче соединения трекер записывает время ожидания.](./06-metrics-pool.drawio.png)

## Заметки докладчика

Вызов `setMetricsTrackerFactory(...)` выполняется при создании `HikariPool`. Advice подставляет фабрику с OpenTelemetry-трекером. При сборе метрик зарегистрированный обработчик читает `PoolStats`. Значения `getActiveConnections()` и `getIdleConnections()` идут в `db.client.connection.count` с состояниями `used` и `idle`. `getPendingThreads()` даёт число потоков, ожидающих соединение, для `db.client.connection.pending_requests`.

У событий другая точка записи. Когда HikariCP выдаёт соединение, `recordConnectionAcquiredNanos()` получает время ожидания. Трекер записывает его в гистограмму `db.client.connection.wait_time`. Таймаут вызывает `recordConnectionTimeout()` и увеличивает счётчик. Имена в примере соответствуют настройке `database` с предыдущего слайда.

Если SQL выполняется быстро, а запрос всё равно медленный, проверяем длительность ожидания и число ожидающих потоков. [Как отправить метрики в OpenTelemetry Collector](06-metrics-to-collector.md)

## Источники

- [OpenTelemetry Agent 2.31.1. HikariPoolInstrumentation](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/hikaricp-3.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/hikaricp/v3_0/HikariPoolInstrumentation.java)
- [OpenTelemetry Agent 2.31.1. OpenTelemetryMetricsTrackerFactory](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/hikaricp-3.0/library/src/main/java/io/opentelemetry/instrumentation/hikaricp/v3_0/OpenTelemetryMetricsTrackerFactory.java)
- [OpenTelemetry Agent 2.31.1. OpenTelemetryMetricsTracker](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/hikaricp-3.0/library/src/main/java/io/opentelemetry/instrumentation/hikaricp/v3_0/OpenTelemetryMetricsTracker.java)

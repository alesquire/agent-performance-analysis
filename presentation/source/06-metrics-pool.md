---
role: "Подключение OpenTelemetry к HikariCP и опрос PoolStats"
slide: "06b"
section: "Автоинструментация"
duration_seconds: 18
message: "При создании пула агент регистрирует функцию чтения числа занятых и свободных соединений."
---

# Как агент собирает метрики пула HikariCP

## Резюме

Агент инструментирует `HikariPool.setMetricsTrackerFactory(...)`. При создании пула он подключает трекер OpenTelemetry. Через `batchCallback()` трекер регистрирует функцию чтения `PoolStats`.

## Слайд

![Advice подставляет фабрику трекеров. При сборе функция агента вызывает getActiveConnections() и getIdleConnections(). Для пула visits агент передаёт 8 занятых и 2 свободных соединения.](./06-metrics-pool.drawio.png)

## Заметки докладчика

При создании `HikariPool` вызывается `setMetricsTrackerFactory(...)`. Входной Advice передаёт фабрику, которая подключает трекер OpenTelemetry. В методе `OpenTelemetryMetricsTrackerFactory.create()` агент получает имя пула и объект `PoolStats` для чтения его состояния.

На предыдущем слайде мы создали `connections` через `meter.upDownCounterBuilder(...).buildObserver()`. Теперь связываем его с функцией опроса через `meter.batchCallback()`. При каждом сборе SDK вызывает эту функцию. Переменная `stats` указывает на `PoolStats`. В агенте вызовы `Meter` выполняет вспомогательный класс `DbConnectionPoolMetrics` через методы `connections()` и `batchCallback()`.

Значения `getActiveConnections()` и `getIdleConnections()` передаются через `connections.record()` с атрибутами одного пула и разными состояниями. В нашем срезе заняты 8 соединений и свободны 2. Всего открыто 10. У настроенного верхнего предела пула есть своя метрика `db.client.connection.max`.

Для показанных имён в Java Agent 2.31.1 задаём `OTEL_SEMCONV_STABILITY_OPT_IN=database`. [Как отправить метрики в OpenTelemetry Collector](06-metrics-to-collector.md)

## Источники

- [OpenTelemetry Agent 2.31.1. HikariPoolInstrumentation](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/hikaricp-3.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/hikaricp/v3_0/HikariPoolInstrumentation.java)
- [OpenTelemetry Agent 2.31.1. Регистрация функции опроса](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/hikaricp-3.0/library/src/main/java/io/opentelemetry/instrumentation/hikaricp/v3_0/OpenTelemetryMetricsTrackerFactory.java)
- [OpenTelemetry Agent 2.31.1. Имя инструмента и атрибуты состояний](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation-api-incubator/src/main/java/io/opentelemetry/instrumentation/api/incubator/semconv/db/DbConnectionPoolMetrics.java)

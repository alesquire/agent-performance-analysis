---
role: "Запись гистограммы длительности JDBC в Java-агенте OpenTelemetry"
slide: "06a"
section: "Автоинструментация"
duration_seconds: 18
message: "Обёртка PreparedStatement.executeQuery() даёт JDBC-измерение. DbClientMetrics добавляет длительность в гистограмму db.client.operation.duration."
---

# Как агент измеряет длительность SQL-вызова

## Резюме

Обработчик `PreparedStatementAdvice` получает подготовленный SQL и передаёт данные операции в `Instrumenter`. При завершении операции `DbClientMetrics` записывает длительность в `db.client.operation.duration`.

## Слайд

![PrepareAdvice сохраняет SQL, PreparedStatementAdvice запускает отсчёт, DbClientMetrics записывает длительность. Показаны имя гистограммы, секунды, MySQL, SELECT и настройка стабильных имён.](./06-metrics-jdbc.drawio.png)

## Заметки докладчика

Из разбора спана уже известны два этапа. `PrepareAdvice` запоминает SQL при подготовке. Когда вызывается `executeQuery()`, обработчик получает тот же объект statement. JDBC-интеграция заполняет данные операции и вызывает `Instrumenter`, у которого подключён `DbClientMetrics`. По завершении операции `DbClientMetrics.onEnd()` записывает разницу времени в гистограмму. Для `SELECT visits` длительность 700 мс становится измерением 0,700 с.

В агенте 2.31.1 для показанного стабильного JDBC-инструмента указываем `OTEL_SEMCONV_STABILITY_OPT_IN=database`. Эта же настройка выбирает стабильные имена на следующем слайде. Измерение относится к выполнению вызова драйвера, включая сетевой обмен. За получением соединения из пула наблюдаем отдельно. [Метрики пула HikariCP](06-metrics-pool.md)

## Источники

- [OpenTelemetry Agent 2.31.1. Подключение DbClientMetrics к JDBC Instrumenter](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/jdbc/library/src/main/java/io/opentelemetry/instrumentation/jdbc/internal/JdbcInstrumenterFactory.java)
- [OpenTelemetry Agent 2.31.1. DbClientMetrics](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation-api-incubator/src/main/java/io/opentelemetry/instrumentation/api/incubator/semconv/db/DbClientMetrics.java)
- [OpenTelemetry. Стабильные метрики клиента БД](https://opentelemetry.io/docs/specs/semconv/db/database-metrics/)

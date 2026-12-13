---
role: "Запись HTTP-гистограммы инструментированным методом на примере Tomcat"
slide: "06"
section: "Автоинструментация"
duration_seconds: 95
message: "Код агента на входе и выходе CoyoteAdapter.service() фиксирует границы запроса. HttpServerMetrics записывает длительность с методом, маршрутом и статусом."
---

# Как агент измеряет HTTP-запрос

## Резюме

Знакомая обёртка `CoyoteAdapter.service()` даёт точку входа и выхода. В синхронном пути HTTP-инструментация сохраняет время начала, получает данные ответа и записывает длительность в `http.server.request.duration`.

## Слайд

![Вход в service фиксирует время, Spring MVC сопоставляет маршрут, выход даёт статус. HttpServerMetrics записывает длительность в секундах с методом, маршрутом и HTTP-статусом.](./06-java-agent.drawio.png)

## Заметки докладчика

Вернёмся к знакомому Tomcat Advice. При входе код запускает `Instrumenter`. Его обработчик измерений `HttpServerMetrics.onStart()` сохраняет время начала и атрибуты, доступные на входе. Пока работает приложение, фреймворк определяет шаблон маршрута. При завершении синхронного запроса `Instrumenter.end()` обрабатывает ответ. `HttpServerMetrics.onEnd()` объединяет доступные атрибуты и вызывает `DoubleHistogram.record()` с разницей времени в секундах. Слайд показывает основные строки этого расчёта.

Для примера целевой набор атрибутов — метод `GET`, шаблон `/pets/visits` и статус 200. Маршрут берём из интеграции с фреймворком, если он доступен. Шаблон маршрута позволяет агрегировать обращения к одному обработчику. Гистограмма показывает распределение длительности, а её `count` даёт число завершённых запросов в этой группе.

Как тот же механизм измеряет JDBC? [Длительность SQL-вызова](06-metrics-jdbc.md)

## Источники

- [OpenTelemetry Agent 2.31.1. HttpServerMetrics](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation-api/src/main/java/io/opentelemetry/instrumentation/api/semconv/http/HttpServerMetrics.java)
- [OpenTelemetry. Метрики HTTP-сервера](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/#http-server)

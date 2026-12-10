---
role: "Последовательность синхронного HTTP-запроса с ручным Servlet-фильтром"
slide: "03b"
section: "Сигналы"
duration_seconds: 18
message: "Написанный нами Servlet-фильтр открывает и закрывает серверный спан."
---

# HTTP-трассировка вручную

## Резюме

Написанный нами Servlet-фильтр открывает серверный спан перед `chain.doFilter(...)` и завершает его после выполнения цепочки. Внутри неё Spring MVC вызывает исходный `VisitResource.read()`.

## Слайд

![Синхронный запрос GET /pets/visits. Tomcat вызывает наш Servlet-фильтр. Тот извлекает traceparent, вызывает OpenTelemetry API для старта спана, передаёт запрос Spring MVC и завершает спан при выходе. Пользовательский метод и JDBC показаны отдельно.](./03-http-manual-sequence.drawio.png)

## Заметки докладчика

Регистрируем свой Servlet-фильтр и подключаем OpenTelemetry SDK как зависимость приложения. Фильтр извлекает входной контекст из `traceparent`, запускает `tracer.spanBuilder("GET /pets/visits").setSpanKind(SpanKind.SERVER)` с этим родителем и делает спан текущим через `makeCurrent()`. Цепочка фильтров передаёт запрос в `DispatcherServlet`. После её возврата фильтр читает статус ответа, а `span.end()` вызывается в `finally`. На схеме показан успешный синхронный запрос.

Далее тот же запрос и пользовательский метод в [варианте Spring Boot](03-http-sequence.md).

## Источники

- [OpenTelemetry Java API. Спаны и контекст](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry. Серверные HTTP-спаны](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)

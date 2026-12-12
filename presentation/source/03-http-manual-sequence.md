---
role: "Последовательность синхронного HTTP-запроса с ручным Servlet-фильтром"
slide: "03b"
section: "Сигналы"
duration_seconds: 18
message: "Написанный нами Servlet-фильтр открывает и закрывает серверный спан."
---

# HTTP-трассировка вручную

## Резюме

При запуске регистрируем свой Servlet-фильтр для `/pets/visits`. Он открывает серверный спан, вызывает `chain.doFilter(...)` и завершает спан при выходе. Spring MVC вызывает тот же `VisitResource.read()`, что и [до подключения трассировки](03-http-flow.md).

## Слайд

![Слева запрос GET /pets/visits с новым фильтром перед Spring MVC. Справа регистрация фильтра при запуске и его код на каждый запрос. Вызов chain.doFilter передаёт управление в прежнюю цепочку, которая вызывает VisitResource.read.](./03-http-manual-sequence.drawio.png)

## Заметки докладчика

В верхней части правой колонки показана регистрация при инициализации Servlet-контейнера, например из `ServletContextInitializer`. `filter` — экземпляр нашего фильтра. Сопоставление с `/pets/visits` ставит его в цепочку этого запроса перед объявленными фильтрами. В нижней части показано выполнение фильтра на запросе. `propagator` читает W3C Trace Context, а `HTTP_HEADERS` — адаптер чтения заголовков Servlet-запроса. Цепочка передаёт запрос в `DispatcherServlet`. После её возврата фильтр читает статус ответа, а `span.end()` вызывается в `finally`. На схеме показан успешный синхронный запрос.

Зелёная стрелка `chain.doFilter(...)` показывает передачу запроса из фильтра в обычную Servlet-цепочку. Следующая зелёная стрелка `read(petIds)` показывает вызов `public Visits read(...)` из Spring MVC к `VisitResource`. Вариант [Spring Boot](03-http-sequence.md) вызывает этот же метод.

## Источники

- [OpenTelemetry Java API. Спаны и контекст](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry. Серверные HTTP-спаны](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)
- [Jakarta Servlet. Сопоставление фильтра с URL](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/FilterRegistration.html#addMappingForUrlPatterns(java.util.EnumSet,boolean,java.lang.String...))

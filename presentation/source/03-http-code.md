---
role: "Происхождение имени, атрибутов, времени и идентификаторов HTTP-спана PetClinic"
slide: "03"
section: "Сигналы"
duration_seconds: 45
message: "Разбираем, откуда берутся имя трейсера, имя спана, HTTP-атрибуты, длительность и идентификаторы."
---

# Как собрать HTTP-спан в Java

## Резюме

Слева исходный `VisitResource.read()`. Справа два отдельных фрагмента OpenTelemetry API. Код берёт метод из запроса, дополняет имя спана шаблоном маршрута Spring MVC и записывает код ответа. SDK присваивает идентификаторы и фиксирует время начала и окончания спана.

## Слайд

![Слева исходный метод VisitResource.read() и пояснения к имени трейсера, traceId, spanId и длительности. Справа два фрагмента OpenTelemetry API. До вызова создаём серверный спан с именем GET. После вызова читаем шаблон Spring MVC, меняем имя на GET /pets/visits, записываем HTTP-код 200 и завершаем спан.](./03-http-code.drawio.png)

## Заметки докладчика

- **Настройка перед запросом.** При инициализации SDK получает идентификаторы сервиса и экземпляра из конфигурации. `otel.getTracer("petclinic.http")` выбирает имя модуля, которое попадает в `scope.name`. [Ресурс и scope в OTLP JSON](02-trace-otlp.md)
- **Имя спана и данные запроса.** `request.getMethod()` сразу даёт `GET`, а `request.getScheme()` даёт схему `http` в нашем примере. Позже Spring MVC сопоставляет запрос с `@GetMapping("pets/visits")` и сохраняет шаблон `/pets/visits` в атрибуте запроса. Код читает его после обработки, записывает `http.route` и вызовом `updateName()` получает `GET /pets/visits`. Из запроса `GET /pets/visits?petId=8` в имя попадёт шаблон маршрута без параметров. Если Spring не нашёл шаблон, спан сохранит имя `GET`.
- **Результат.** Контроллер возвращает объект `Visits`. После подготовки ответа `response.getStatus()` даёт HTTP-код, в нашем примере `200`. Код записывает его числом в `http.response.status_code`. У статуса OpenTelemetry своё поле. Для успешного HTTP-ответа в примере оно остаётся `UNSET`.
- **Идентификаторы.** Пропагатор извлекает `parent` из входного `traceparent`. При `startSpan()` SDK наследует `traceId` и связывает новый спан с ID родителя. Без валидного родителя SDK создаёт новый `traceId`. У нового спана всегда свой `spanId`. Оба значения можно прочитать через `span.getSpanContext()`. `makeCurrent()` делает этот контекст доступным коду ниже по стеку, а `scope.close()` восстанавливает предыдущий контекст.
- **Время.** При этих вызовах SDK фиксирует начало в `startSpan()` и конец в `end()`. HTTP-спан Visits занимает 714 мс внутри общего запроса в 750 мс. При экспорте OpenTelemetry записывает две абсолютные временные отметки. [Отметки начала и конца в OTLP JSON](02-trace-otlp.md)

Справа два отдельных фрагмента для успешного синхронного запроса. Чтобы их подключить, сначала найдём место, где доступны и запрос, и готовый ответ. Затем сравним ручной фильтр, Spring и Java Agent. Позже посмотрим, какие из этих данных доступны eBPF. [Путь запроса без трассировки](03-http-flow.md)

## Источники

- [Spring PetClinic. Исходный метод VisitResource.read](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/web/VisitResource.java#L66-L70)
- [OpenTelemetry Java API. Спаны и контекст](https://opentelemetry.io/docs/languages/java/api/#span)
- [OpenTelemetry. Имя трейсера, контекст и время спана](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OpenTelemetry. Генерация идентификаторов в SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/#id-generators)
- [OpenTelemetry. Имя и атрибуты HTTP-спана](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)
- [Spring MVC. Атрибут сопоставленного шаблона](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/servlet/HandlerMapping.html#BEST_MATCHING_PATTERN_ATTRIBUTE)

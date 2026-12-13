---
role: "Оборачивание вызова HTTP-обработчика и доступ к данным для спана PetClinic"
slide: "03"
section: "Сигналы"
duration_seconds: 45
message: "OpenTelemetry уже умеет создавать и завершать спаны, фиксировать время и записывать атрибуты. Инструментация вызывает готовый API в нужных точках и передаёт значения из приложения, запроса и ответа."
---

# OpenTelemetry даёт API, мы выбираем точки вызова

## Резюме

OpenTelemetry создаёт спан, фиксирует начало и конец и записывает переданные атрибуты. Для `VisitResource.read()` остаётся выбрать точки вызова API и передать нужные данные. Открываем спан с контекстом запроса до вызова контроллера. Когда готов HTTP-ответ, передаём его статус и завершаем спан.

## Слайд

![Слева исходный read() и данные, доступные из приложения, входящего запроса, аргументов метода, результата и HTTP-ответа. Справа фрагменты трассировки до вызова и после обработки запроса.](./03-http-code.drawio.png)

## Заметки докладчика

Механика уже в OpenTelemetry. `startSpan()` и `end()` фиксируют границы, по которым видна длительность. `setAttribute()` записывает переданное значение. Задача инструментации заключается в выборе места вызова и источника данных. Где нам доступны входящий контекст, шаблон маршрута и статус ответа?

- **Настройка перед запросом.** При инициализации SDK получает идентификаторы сервиса и экземпляра из конфигурации. `otel.getTracer("petclinic.http")` выбирает имя модуля, которое попадает в `scope.name`. [Ресурс и scope в OTLP JSON](02-trace-otlp.md)
- **Имя спана и данные запроса.** `request.getMethod()` сразу даёт `GET`, а `request.getScheme()` даёт схему `http` в нашем примере. Позже Spring MVC сопоставляет запрос с `@GetMapping("pets/visits")` и сохраняет шаблон `/pets/visits` в атрибуте запроса. Код читает его после обработки, записывает `http.route` и вызовом `updateName()` получает `GET /pets/visits`. Из запроса `GET /pets/visits?petId=8` в имя попадёт шаблон маршрута без параметров. Если Spring не нашёл шаблон, спан сохранит имя `GET`.
- **Аргументы и результат метода.** Spring MVC превращает HTTP-параметр `petId` в аргумент `List<Integer> petIds`. В момент вызова контроллера доступны аргументы, а после вызова — возвращённый `Visits` или исключение. Если нужны атрибуты из этих значений, их собирают на границе вызова контроллера. В показанном HTTP-спане записываем код ответа. Его даёт `response.getStatus()` после подготовки ответа. Для `200` статус OpenTelemetry остаётся `UNSET`.
- **Идентификаторы.** Пропагатор извлекает `parent` из входного `traceparent`. При `startSpan()` SDK наследует `traceId` и связывает новый спан с ID родителя. Без валидного родителя SDK создаёт новый `traceId`. У нового спана всегда свой `spanId`. Оба значения можно прочитать через `span.getSpanContext()`. `makeCurrent()` делает этот контекст доступным коду ниже по стеку, а `scope.close()` восстанавливает предыдущий контекст.
- **Время.** При этих вызовах SDK фиксирует начало в `startSpan()` и конец в `end()`. HTTP-спан Visits занимает 714 мс внутри общего запроса в 750 мс. При экспорте OpenTelemetry записывает две абсолютные временные отметки. [Отметки начала и конца в OTLP JSON](02-trace-otlp.md)

Справа два отдельных фрагмента для успешного синхронного запроса. Следом проследим, кто вызывает `read()`, где видны его аргументы и результат и где уже можно прочитать статус HTTP-ответа. Затем сравним точки, в которых работают наш фильтр, Spring, Java Agent и eBPF. [Где обернуть вызов](03-http-flow.md)

## Источники

- [Spring PetClinic. Исходный метод VisitResource.read](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/web/VisitResource.java#L66-L70)
- [OpenTelemetry Java API. Спаны и контекст](https://opentelemetry.io/docs/languages/java/api/#span)
- [OpenTelemetry. Имя трейсера, контекст и время спана](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OpenTelemetry. Генерация идентификаторов в SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/#id-generators)
- [OpenTelemetry. Имя и атрибуты HTTP-спана](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)
- [Spring MVC. Атрибут сопоставленного шаблона](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/servlet/HandlerMapping.html#BEST_MATCHING_PATTERN_ATTRIBUTE)

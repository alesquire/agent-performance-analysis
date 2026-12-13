---
role: "Оборачивание вызова HTTP-обработчика и доступ к данным для спана PetClinic"
slide: "03"
section: "Сигналы"
duration_seconds: 45
message: "Чтобы собрать HTTP-спан, оборачиваем вызов read(). Смотрим, где доступны данные приложения, входящий запрос, аргументы метода, результат и готовый HTTP-ответ."
---

# Как обернуть вызов read() для трассировки

## Резюме

Слева `VisitResource.read()` и источники данных для спана. Справа код, который надо выполнить вокруг вызова. Перед вызовом открываем спан с контекстом входящего запроса. Spring MVC передаёт в метод `petIds` и получает `Visits` или исключение. Когда готов HTTP-ответ, записываем его статус и завершаем спан.

## Слайд

![Слева исходный read() и данные, доступные из приложения, входящего запроса, аргументов метода, результата и HTTP-ответа. Справа фрагменты трассировки до вызова и после обработки запроса.](./03-http-code.drawio.png)

## Заметки докладчика

Мы уже знаем, какие поля нужны. Теперь смотрим, кто сможет выполнить код до и после `read()` и какие параметры будут доступны в этой точке.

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

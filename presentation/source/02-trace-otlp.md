---
role: "Учебный HTTP-спан PetClinic в OTLP JSON и карта источников его полей"
slide: "02a"
section: "Сигналы"
duration_seconds: 33
message: "Показываем, что пишем в HTTP-спан и откуда берутся поля ресурса, контекст, время и HTTP-атрибуты."
---

# Что записываем в HTTP-спан

## Резюме

Смотрим на серверный спан `GET /pets/visits` длительностью 714 мс внутри запроса в 750 мс. Справа пример OTLP JSON, слева источники данных. Ресурс описывает сервис и экземпляр, `scope` указывает модуль инструментации, а сам спан содержит параметры вызова и HTTP-атрибуты.

## Слайд

![Стрелки ведут от конфигурации сервиса к resource.attributes, от getTracer к scope.name, от входного контекста и SDK к идентификаторам и времени. Запрос и маршрут Spring MVC дают имя операции и атрибуты HTTP, ответ даёт код 200. Справа серверный спан GET /pets/visits в OTLP JSON.](./02-http-span-otlp.drawio.png)

## Заметки докладчика

- **Где выполнился запрос.** `service.name` и `service.instance.id` позволяют найти сервис и экземпляр. В примере их задаёт конфигурация OpenTelemetry. В OTLP они лежат в `resource.attributes` и могут относиться к нескольким спанам. `scope.name` идентифицирует модуль, который записал эти спаны.
- **Что произошло в этом запросе.** Пропагатор извлекает из входного `traceparent` ID трейса и ID родителя. SDK создаёт новый `spanId` и фиксирует время. `kind: 2` обозначает серверный спан. Временные отметки показаны как строки с целым числом наносекунд Unix. Разность в этом примере составляет 714 мс.
- **Что знаем о HTTP.** На входе доступны метод и схема запроса. Когда Spring MVC сопоставил маршрут, его шаблон `/pets/visits` можно прочитать через `HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE`. Метод и шаблон складываются в имя `GET /pets/visits`. По завершении обработки берём `200` из ответа. В OTLP значение атрибута имеет тип `intValue`, который в JSON передаётся строкой.
- **Кто соберёт данные.** Начнём с Java-кода, который открывает спан до вызова и дополняет его после. Затем посмотрим, где эти действия выполняют наш фильтр, Spring и OpenTelemetry Java Agent. eBPF считывает доступные поля на точках наблюдения за HTTP. Доступ к данным вроде точного шаблона Spring зависит от инструмента и конфигурации. [Код сбора полей](03-http-code.md)

## Пример OTLP JSON

```json
{ "resourceSpans": [{
  "resource": { "attributes": [
    {"key":"service.name","value":{"stringValue":"visits-service"}},
    {"key":"service.instance.id","value":{"stringValue":"visits-7c9d4"}}
  ] },
  "scopeSpans": [{
    "scope": {"name":"petclinic.http"},
    "spans": [{
      "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
      "parentSpanId": "0000000000000004",
      "spanId": "0000000000000005",
      "startTimeUnixNano": "1797163200030000000",
      "endTimeUnixNano": "1797163200744000000",
      "kind": 2,
      "name": "GET /pets/visits",
      "attributes": [
        {"key":"http.request.method","value":{"stringValue":"GET"}},
        {"key":"url.scheme","value":{"stringValue":"http"}},
        {"key":"http.route","value":{"stringValue":"/pets/visits"}},
        {"key":"http.response.status_code","value":{"intValue":"200"}}
      ]
    }]
  }]
}] }
```

## Источники

- [OpenTelemetry. Кодирование OTLP JSON](https://opentelemetry.io/docs/specs/otlp/#json-protobuf-encoding)
- [OpenTelemetry. Структура ResourceSpans, ScopeSpans и Span](https://github.com/open-telemetry/opentelemetry-proto/blob/main/opentelemetry/proto/trace/v1/trace.proto)
- [OpenTelemetry. Имя спана и HTTP-атрибуты](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)
- [OpenTelemetry. Атрибуты сервиса и экземпляра](https://opentelemetry.io/docs/specs/semconv/resource/service/)
- [Spring MVC. Атрибут сопоставленного шаблона](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/servlet/HandlerMapping.html#BEST_MATCHING_PATTERN_ATTRIBUTE)

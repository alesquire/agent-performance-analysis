---
role: "Черновик слайда доклада о наблюдаемости Java"
slide: "02"
section: "Сигналы"
duration_seconds: 60
message: "Два спана visits-service связывают обработку GET /pets/visits с JDBC-вызовом из findByPetIdIn. Код ответа виден в HTTP-спане, а операция и запрос к БД — в дочернем спане."
---

# Из чего складывается трейс

## Резюме

В учебном трейсе `VisitResource.read()` обрабатывает `GET /pets/visits` за 214 мс. Из них 196 мс занимает JDBC-вызов, до которого доходит `visitRepository.findByPetIdIn(petIds)`. Слева видна вложенность, справа — идентификаторы и атрибуты обоих спанов.

## Слайд

![Слева учебный таймлайн Jaeger от 0 до 250 мс. Выделены HTTP SERVER visits-service на 214 мс и дочерний JDBC CLIENT на 196 мс. Справа две карточки. Для VisitResource.read() показаны HTTP-метод GET, маршрут /pets/visits и код 200. Для JDBC-вызова из findByPetIdIn(petIds) показаны операция SELECT, таблица visits и шаблон SQL. У JDBC-спана parentSpanId совпадает со spanId HTTP-спана.](./02-petclinic-jaeger.drawio.png)

## Заметки докладчика

Показать тот же запрос, что и на [схеме PetClinic](01-signals.md). На левой панели ноль соответствует входу запроса в Gateway. Для разбора выбираем две последние строки. `GET /pets/visits` обрабатывается методом `VisitResource.read()`. Внутри него есть вызов `visitRepository.findByPetIdIn(petIds)`. Spring Data JPA и Hibernate доводят его до JDBC, где записывается клиентский спан SQL-запроса.

Попросить зал найти, какая часть HTTP-обработки заняла больше всего времени. В примере обработка с 30 до 244 мс завершилась HTTP-кодом `200`. Внутри неё с 37 до 233 мс Java-клиент выполнял SQL-запрос. В карточках `parentSpanId` JDBC-спана заканчивается на `0005`, как и `spanId` HTTP-спана.

У обоих спанов один `traceId` и один ресурс с `service.name=visits-service`. Атрибуты описывают конкретный вызов. Для HTTP показываем `http.request.method=GET`, `http.route=/pets/visits` и `http.response.status_code=200`. Для JDBC показываем `db.operation.name=SELECT`, `db.collection.name=visits` и упрощённый `db.query.text` с параметром `?`. Идентификаторы, SQL и интервалы на иллюстрации учебные. Имена атрибутов JDBC даны по стабильным семантическим соглашениям OpenTelemetry.

На [следующем слайде](03-visits-spans.md) разбираем, что добавляем в Java-код, чтобы записать эти спаны и их атрибуты.

## Источники

- [PetClinic. Маршрут Visits и вызов `findByPetIdIn`](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/web/VisitResource.java#L66-L70)
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OpenTelemetry. Атрибуты HTTP-спанов](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)
- [OpenTelemetry. Атрибуты клиентских спанов БД](https://opentelemetry.io/docs/specs/semconv/db/database-spans/#span-definition)
- [Jaeger. Trace View](https://www.jaegertracing.io/docs/2.dev/features/#trace-view)

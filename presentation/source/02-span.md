---
role: "Черновик слайда доклада о наблюдаемости Java"
slide: "02"
section: "Сигналы"
duration_seconds: 33
message: "Два спана описывают разные операции одного процесса visits-service. Ресурс обозначает экземпляр сервиса, процесс и JVM. Поля спана показывают связь, время, статус и атрибуты вызова."
---

# Из чего складывается трейс

## Резюме

В учебном трейсе запрос к Gateway занимает 750 мс. Вложенный HTTP-спан `GET /pets/visits` длится 714 мс, из которых 700 мс занимает JDBC-вызов из `visitRepository.findByPetIdIn(petIds)`. HTTP- и JDBC-спаны Visits имеют общий ресурс с экземпляром сервиса, PID и параметрами JVM.

## Слайд

![Слева таймлайн Jaeger. Запрос к Gateway занимает 750 мс. Справа HTTP-спан Visits длится 714 мс, а вложенный JDBC-спан занимает 700 мс. Сверху общий ресурс visits-service. У JDBC-спана parentSpanId совпадает со spanId HTTP-спана.](./02-petclinic-jaeger.drawio.png)

## Заметки докладчика

Показать тот же запрос, что и на [схеме PetClinic](01-signals.md). На левой панели ноль соответствует входу запроса в Gateway. Для разбора выбираем две последние строки. `GET /pets/visits` обрабатывается методом `VisitResource.read()`. Внутри него есть вызов `visitRepository.findByPetIdIn(petIds)`. Spring Data JPA и Hibernate доводят его до JDBC, где записывается клиентский спан SQL-запроса.

Попросить зал найти, какая часть запроса заняла больше всего времени. Gateway завершил запрос на 750-й мс. Обработка в Visits с 30 до 744 мс завершилась HTTP-кодом `200`. Внутри неё с 37 до 737 мс Java-клиент выполнял SQL-запрос. На всё за пределами этого JDBC-интервала пришлось 50 мс от общего времени запроса. В карточках `parentSpanId` JDBC-спана заканчивается на `0005`, как и `spanId` HTTP-спана.

Общий `traceId` связывает спаны одного запроса. Общий ресурс описывает процесс, который их записал. `service.name` — имя сервиса, `service.instance.id` — конкретный экземпляр, `process.pid` — PID в окружении процесса, `process.executable.name` — имя исполняемого файла. Для JVM `process.runtime.name` и `process.runtime.version` берутся из свойств `java.runtime.name` и `java.runtime.version`.

В карточках поле `operation` показывает имя спана. У HTTP-спана `SERVER` имя `GET /pets/visits`, у JDBC-спана `CLIENT` — `SELECT visits`. Карточки также показывают `spanId`, `parentSpanId`, начало и конец относительно входа запроса и статус OpenTelemetry. Здесь статус обоих спанов `UNSET`. Код `200` отдельно записан как HTTP-атрибут. Для SQL учебная конфигурация использует MySQL и адрес `visits-db`. В карточке показаны операция `SELECT`, таблица `visits` и упрощённый текст запроса с параметром `?`. Значения ресурса, идентификаторы, SQL и интервалы учебные. Имена атрибутов JDBC даны по стабильным семантическим соглашениям OpenTelemetry.

После [исходного метода Visits](03-http-code.md) покажем запрос [без трассировки](03-http-flow.md) и сравним его с [ручным фильтром](03-http-manual-sequence.md), [Spring Boot](03-http-sequence.md) и [Java Agent](03-http-server-agent.md).

## Источники

- [PetClinic. Маршрут Visits и вызов `findByPetIdIn`](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/web/VisitResource.java#L66-L70)
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OpenTelemetry. Атрибуты процесса и среды выполнения](https://opentelemetry.io/docs/specs/semconv/resource/process/)
- [OpenTelemetry. Атрибуты HTTP-спанов](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)
- [OpenTelemetry. Атрибуты клиентских спанов БД](https://opentelemetry.io/docs/specs/semconv/db/database-spans/#span-definition)
- [Jaeger. Trace View](https://www.jaegertracing.io/docs/2.dev/features/#trace-view)

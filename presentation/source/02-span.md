---
role: "Черновик слайда доклада о наблюдаемости Java"
slide: "02"
section: "Сигналы"
show_section: false
duration_seconds: 33
message: "Два спана описывают разные операции одного процесса visits-service. Ресурс обозначает экземпляр сервиса, процесс и JVM. Поля спана показывают связь, время, статус и атрибуты вызова."
---

# Где может быть проблема?

## Резюме

Запрос к Gateway занимает 750 мс. HTTP-спан `GET /pets/visits` длится 714 мс, а вложенный JDBC-вызов `SELECT visits` занимает 10 мс. HTTP- и JDBC-спаны Visits имеют общий ресурс с экземпляром сервиса, PID и параметрами JVM.

## Слайд

![Слева таймлайн Jaeger. Запрос к Gateway занимает 750 мс. Справа HTTP-спан Visits длится 714 мс, а вложенный JDBC-спан занимает 10 мс. Внизу общий ресурс visits-service. У JDBC-спана parentSpanId совпадает со spanId HTTP-спана.](./02-petclinic-jaeger.drawio.png)

## Заметки докладчика

Показать тот же запрос, что и на [схеме PetClinic](01-signals.md). На левой панели ноль соответствует входу запроса в Gateway. Для разбора выбираем две последние строки. `GET /pets/visits` обрабатывается методом `VisitResource.read()`. Внутри него есть вызов `visitRepository.findByPetIdIn(petIds)`. Spring Data JPA и Hibernate доводят его до JDBC, где записывается клиентский спан SQL-запроса.

Gateway завершил запрос на 750-й мс. Обработка в Visits с 30-й до 744-й мс завершилась HTTP-кодом `200`. JDBC-вызов `SELECT visits` занял 10 мс, с 727-й до 737-й мс. Попросить зал найти, где прошла основная часть времени. В сценарии задержку даёт ожидание свободного соединения, а на таймлайне видим короткий SQL-спан в конце HTTP-запроса. В карточках `parentSpanId` JDBC-спана заканчивается на `0005`, как и `spanId` HTTP-спана.

Общий `traceId` связывает спаны одного запроса. Общий ресурс описывает процесс, который их записал. `service.name` — имя сервиса, `service.instance.id` — конкретный экземпляр, `process.pid` — PID в окружении процесса, `process.executable.name` — имя исполняемого файла. Для JVM `process.runtime.name` и `process.runtime.version` берутся из свойств `java.runtime.name` и `java.runtime.version`.

В карточках поле `operation` показывает имя спана. У HTTP-спана `SERVER` имя `GET /pets/visits`, у JDBC-спана `CLIENT` — `SELECT visits`. Карточки также показывают `spanId`, `parentSpanId`, начало и конец относительно входа запроса и статус OpenTelemetry. Здесь статус обоих спанов `UNSET`. Код `200` отдельно записан как HTTP-атрибут. JDBC-вызов идёт в MySQL по адресу `visits-db`. В карточке показаны операция `SELECT`, таблица `visits` и текст запроса с параметром `?`. Имена атрибутов JDBC даны по стабильным семантическим соглашениям OpenTelemetry.

Дальше посмотрим, где обработчик HTTP-запроса обращается к базе данных. [Пример метода read()](03-http-flow-00-read-jdbc.md)

## Источники

- [PetClinic. Маршрут Visits и вызов `findByPetIdIn`](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/web/VisitResource.java#L66-L70)
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OpenTelemetry. Атрибуты процесса и среды выполнения](https://opentelemetry.io/docs/specs/semconv/resource/process/)
- [OpenTelemetry. Атрибуты HTTP-спанов](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)
- [OpenTelemetry. Атрибуты клиентских спанов БД](https://opentelemetry.io/docs/specs/semconv/db/database-spans/#span-definition)
- [Jaeger. Trace View](https://www.jaegertracing.io/docs/2.dev/features/#trace-view)

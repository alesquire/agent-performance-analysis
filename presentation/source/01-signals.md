---
role: "Черновик слайда доклада о наблюдаемости Java"
slide: "01"
section: "Сигналы"
duration_seconds: 80
message: "Фронтенд запрашивает карточку Барсика, а Java-трейс показывает её путь от Gateway до БД."
---

# Кто задержал карточку Барсика?

## Резюме

Фронтенд запрашивает карточку Барсика. Метрики описывают поток запросов к Customers, а Java-трейс показывает путь одного запроса от Gateway до БД.

## Слайд

### Метрики customers-service (Java)

`GET /owners/{ownerId}`, окно 5 минут

- **120 запросов/с**
- **0,5%** ответов 5xx
- **45 мс** — p99 времени ответа

JVM heap в конце окна — **192 МиБ**.

Значения на слайде учебные.

## Заметки докладчика

В браузере открываем карточку владельца №6, чтобы узнать, когда Барсик был у ветеринара. Фронтенд отправляет HTTP-запрос к Gateway. Gateway сначала спрашивает у Customers, кто хозяин и какой у питомца ID. Затем он обращается к Visits, который читает историю визитов из БД. Gateway собирает карточку и возвращает её фронтенду.

Спросить зал, где прошла бо́льшая часть четверти секунды после входа запроса в Gateway. В учебном примере вызов БД из Visits занял 196 мс. Это часть 214 мс серверного спана Visits и 250 мс серверного спана Gateway. Затем сравнить 18 мс, которые занял Customers в этом запросе, с p99 этого маршрута за пять минут (45 мс). Лог с тем же trace ID может уточнить, что происходило в конкретном сервисе.

Для примера метрик берём Micrometer `http.server.requests` с фильтрами `method=GET`, `uri=/owners/{ownerId}`. Частоту и долю 5xx считаем по счётчикам таймера за пять минут, p99 — по распределению длительности при включённой гистограмме. `jvm.memory.used` с `area=heap` суммируется по пулам памяти в конце окна.

В учебном примере инструментирован Java-бэкенд, поэтому корень трейса — серверный спан `api-gateway`. От него отсчитываем начало и конец остальных спанов. Номера на схеме показывают порядок вызовов из Gateway. Спан JDBC создаётся в `visits-service` как дочерний спан обработки HTTP-запроса. [На следующем слайде](02-span.md) те же спаны разложены по шкале времени в стиле Jaeger.

| Сервис | Вид | Операция | Интервал |
|---|---|---|---:|
| api-gateway | SERVER | `GET /api/gateway/owners/{ownerId}` | 0–250 мс |
| api-gateway | CLIENT | `GET /owners/6` | 5–26 мс |
| customers-service | SERVER | `GET /owners/{ownerId}` | 6–24 мс |
| api-gateway | CLIENT | `GET /pets/visits?petId=8` | 28–248 мс |
| visits-service | SERVER | `GET /pets/visits` | 30–244 мс |
| visits-service | CLIENT | JDBC `SELECT` в БД визитов | 37–233 мс |

## Визуал

![Фронтенд запрашивает карточку Барсика у Gateway. Gateway сначала вызывает Customers, затем Visits. Вызов БД из Visits занимает 196 мс из 214 мс Visits.](./01-petclinic-calls.drawio.png)

## Источники

- [PetClinic. Фронтенд и API Gateway](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/README.md#starting-services-locally-without-docker)
- [PetClinic. Контроллер API Gateway](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-api-gateway/src/main/java/org/springframework/samples/petclinic/api/boundary/web/ApiGatewayController.java)
- [PetClinic. Маршрут Customers Service](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-customers-service/src/main/java/org/springframework/samples/petclinic/customers/web/OwnerResource.java)
- [PetClinic. Запрос к Visits Service](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-api-gateway/src/main/java/org/springframework/samples/petclinic/api/application/VisitsServiceClient.java)
- [Spring Boot Actuator. Метрики HTTP и JVM](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [OpenTelemetry. Клиентские спаны обращений к БД](https://opentelemetry.io/docs/specs/semconv/db/database-spans/#span-definition)

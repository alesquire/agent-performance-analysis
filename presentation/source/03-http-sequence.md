---
role: "Подробная последовательность синхронного HTTP-запроса в Spring MVC"
slide: "03c"
section: "Сигналы"
duration_seconds: 18
message: "Spring Boot автоматически регистрирует ServerHttpObservationFilter. Вокруг того же chain.doFilter() Micrometer Tracing открывает спан, делает его текущим и завершает."
---

# Spring Boot подключает готовую обёртку

## Резюме

При включённой автоконфигурации Servlet-наблюдений Spring Boot регистрирует `ServerHttpObservationFilter`. Фильтр оборачивает тот же `chain.doFilter()`, что и в ручном примере. При настроенном Micrometer Tracing спан открывается на `onStart()`, становится текущим в `openScope()` и завершается на `onStop()`.

## Слайд

![Http11Processor вызывает CoyoteAdapter.service(req, res). Spring Boot регистрирует ServerHttpObservationFilter. Таблица связывает startSpan, makeCurrent и end ручного фильтра с onStart, openScope и onStop в Spring.](./03-http-sequence.drawio.png)

## Заметки докладчика

Пройдите слева направо по нижней таблице. В ручной версии мы явно вызываем `startSpan()`, `makeCurrent()` и `end()`. В варианте с Spring MVC и Actuator Spring Boot регистрирует фильтр, а настроенный Micrometer Tracing подключает к реестру наблюдений обработчик входящих запросов `PropagatingReceiverTracingObservationHandler`. В таблице показаны соответствующие этапы работы со спаном.

На первом входе `createOrFetchObservation` создаёт и запускает наблюдение. Реестр уведомляет обработчик через `onStart`. Тот извлекает контекст и открывает серверный спан. Внутри `openScope()` он доступен контроллеру. После записи JSON фильтр вызывает `stop()`, и обработчик получает `onStop`. На схеме успешный синхронный путь, имена переменных сокращены.

Спросите зал, что поменяется при переходе от чтения визитов к созданию визита. Маршрут, аргументы и результат будут другими. Servlet-цепочка сохранит свой контракт, а в начале диаграммы останется тот же `CoyoteAdapter.service(req, res)`. Сам адаптер уже получает запрос и ответ. Как один раз описать обёртку и подключать её в сервисах с поддерживаемой версией Tomcat? [Вопрос и ответ про переход к агенту](03-http-sequences-to-agent.md)

## Источники

- [Spring Framework. HTTP-наблюдения в Servlet-приложениях](https://docs.spring.io/spring-framework/reference/integration/observability.html)
- [Spring Framework 6.2.0. Код ServerHttpObservationFilter](https://github.com/spring-projects/spring-framework/blob/v6.2.0/spring-web/src/main/java/org/springframework/web/filter/ServerHttpObservationFilter.java#L95-L146)
- [Spring Boot. Micrometer Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html)
- [Spring PetClinic. Вызов репозитория из VisitResource](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/web/VisitResource.java#L66-L70)
- [Micrometer Tracing. Регистрация обработчиков Observation](https://docs.micrometer.io/tracing/reference/configuring.html)

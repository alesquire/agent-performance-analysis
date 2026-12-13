---
role: "Подробная последовательность синхронного HTTP-запроса в Spring MVC"
slide: "03c"
section: "Сигналы"
duration_seconds: 18
message: "Spring использует общую Servlet-цепочку для разных маршрутов. Именно повторяющийся вызов с известными типами запроса и ответа можно инструментировать один раз."
---

# Разные контроллеры проходят через один фильтр

## Резюме

`VisitResource.read(petIds)` и `VisitResource.create(...)` выполняются внутри одной HTTP-цепочки. Spring подключает фильтр вокруг `FilterChain.doFilter(ServletRequest, ServletResponse)`. Через `Observation` Micrometer открывает и завершает спаны для запросов, которые проходят через фильтр.

## Слайд

![Слева события onStart и onStop. Справа фильтр Spring оборачивает FilterChain.doFilter(ServletRequest, ServletResponse) с помощью Observation. Разные методы контроллеров проходят через эту цепочку.](./03-http-sequence.drawio.png)

## Заметки докладчика

Сравните строки со знаком `+` с ручным фильтром. Куда исчез `startSpan()`? При автоконфигурации Spring MVC с Actuator фильтр `ServerHttpObservationFilter` работает с реестром наблюдений. При настроенном Micrometer Tracing в реестре есть обработчик входящих запросов `PropagatingReceiverTracingObservationHandler`. Само наличие фильтра ещё не гарантирует трассировку.

На первом входе `createOrFetchObservation` создаёт и запускает наблюдение. Реестр уведомляет обработчик через `onStart`. Тот извлекает контекст и открывает серверный спан. Внутри `openScope()` он доступен контроллеру. После записи JSON фильтр вызывает `stop()`, и обработчик получает `onStop`. На схеме успешный синхронный путь, имена переменных сокращены.

Спросите зал, что поменяется при переходе от чтения визитов к созданию визита. Маршрут, аргументы и результат будут другими. Servlet-цепочка сохранит контракт, через который доступны запрос и ответ. Tomcat тоже имеет общий метод, через который эти запросы входят в контейнер. Если заранее записать его сигнатуру и код обёртки, агент сможет подключить её при загрузке класса. [Правило агента для Tomcat](03-http-server-agent.md)

## Источники

- [Spring Framework. HTTP-наблюдения в Servlet-приложениях](https://docs.spring.io/spring-framework/reference/integration/observability.html)
- [Spring Framework 6.2.0. Код ServerHttpObservationFilter](https://github.com/spring-projects/spring-framework/blob/v6.2.0/spring-web/src/main/java/org/springframework/web/filter/ServerHttpObservationFilter.java#L95-L146)
- [Spring Boot. Micrometer Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html)
- [Spring PetClinic. Вызов репозитория из VisitResource](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/web/VisitResource.java#L66-L70)
- [Micrometer Tracing. Регистрация обработчиков Observation](https://docs.micrometer.io/tracing/reference/configuring.html)

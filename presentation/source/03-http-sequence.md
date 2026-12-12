---
role: "Подробная последовательность синхронного HTTP-запроса в Spring MVC"
slide: "03c"
section: "Сигналы"
duration_seconds: 18
message: "Сопоставляем последовательность HTTP-запроса и вызовы внутри фильтра Spring."
---

# HTTP-трассировка в Spring Boot

## Резюме

В варианте Spring Boot Servlet-фильтр открывает наблюдение до вызова контроллера и закрывает после возвращения из цепочки. Внутри неё Spring MVC вызывает `VisitResource.read()`.

## Слайд

![Слева диаграмма запроса с трассировкой Spring Boot. Tomcat вызывает фильтр, Micrometer открывает спан, Spring MVC выполняет пользовательский метод. Справа сокращённый код ServerHttpObservationFilter для синхронного пути.](./03-http-sequence.drawio.png)

## Заметки докладчика

Показан успешный синхронный запрос к `GET /pets/visits`. На входе Tomcat запускает цепочку фильтров. `ServerHttpObservationFilter` начинает наблюдение. Обработчик Micrometer Tracing извлекает родителя из входящего `traceparent` и открывает серверный спан. Фильтр затем вызывает `chain.doFilter(...)`. Стрелка к `DispatcherServlet` сворачивает остальные фильтры цепочки.

Spring MVC сопоставляет маршрут, передаёт `petIds` пользовательскому методу и сериализует возвращённый `Visits` в JSON. Справа сокращённый фрагмент `ServerHttpObservationFilter` для успешного синхронного пути. `createOrFetchObservation()` запускает наблюдение при его создании. `observation.stop()` завершает его при выходе.

Когда цепочка возвращается, наблюдение имеет доступ к HTTP-статусу, и обработчик трассировки завершает спан. Последняя стрелка показывает ответ с точки зрения Gateway. Схема не задаёт точный момент записи сетевых байтов относительно выхода из фильтра.

При подключённых Actuator и Micrometer Tracing Spring Boot регистрирует HTTP-фильтр. Сравнить с [ручным Servlet-фильтром](03-http-manual-sequence.md), где вызовы API прописаны в нашем коде. Далее тот же запрос обработает [Java Agent с Byte Buddy](03-http-server-agent.md).

## Источники

- [Spring Framework. HTTP-наблюдения в Servlet-приложениях](https://docs.spring.io/spring-framework/reference/integration/observability.html)
- [Spring Framework 6.2.0. Код ServerHttpObservationFilter](https://github.com/spring-projects/spring-framework/blob/v6.2.0/spring-web/src/main/java/org/springframework/web/filter/ServerHttpObservationFilter.java#L95-L146)
- [Spring Boot. Micrometer Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html)
- [Spring PetClinic. Вызов репозитория из VisitResource](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/web/VisitResource.java#L66-L70)

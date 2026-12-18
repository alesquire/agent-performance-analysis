---
role: "HTTP- и JDBC-инструментация Spring Boot на диаграмме вызовов visits-service"
slide: "03c-spring-flow"
section: "Сигналы"
show_section: false
duration_seconds: 18
message: "Spring Boot регистрирует HTTP-фильтр, а Datasource Micrometer добавляет JDBC-прокси. Рамки показывают вызовы, которые открывают и завершают спаны."
---

# Что Spring добавляет в цепочку вызовов

## Резюме

В той же последовательности от `GET /pets/visits` до MySQL появляются две обёртки. `ServerHttpObservationFilter` запускает наблюдение до `chain.doFilter()` и завершает после возврата. JDBC-прокси вызывает `beforeQuery()` перед передачей `executeQuery()` драйверу и `afterQuery()` после возврата драйвера.

## Слайд

![Последовательность запроса от Gateway через Tomcat, Servlet-фильтры и Spring MVC к VisitResource, HikariCP, JDBC-драйверу и MySQL. Розовые рамки выделяют старт и завершение наблюдения в ServerHttpObservationFilter, новый JDBC-прокси и вызовы beforeQuery и afterQuery вокруг executeQuery.](./03-http-sequences-00-spring-tracing-flow.drawio.png)

## Заметки докладчика

- **HTTP.** При запуске Spring Boot регистрирует `ServerHttpObservationFilter`. На входе синхронного запроса фильтр запускает `Observation` и вызывает `openScope()`. Затем `chain.doFilter()` передаёт управление дальше по Servlet-цепочке, до `DispatcherServlet`. После возврата фильтр закрывает область текущего контекста и в `finally` вызывает `observation.stop()`.
- **JDBC.** С зависимостью `datasource-micrometer-spring-boot` Spring оборачивает бин `DataSource`. `read()` получает проксированные `Connection` и `PreparedStatement`. Когда код вызывает `executeQuery()`, прокси вызывает `DataSourceObservationListener.beforeQuery()`, который запускает наблюдение и открывает его область. После вызова драйвера `afterQuery()` завершает наблюдение, затем `ResultSet` возвращается контроллеру. Получение соединения выполняется раньше и входит в длительность HTTP-спана.
- **Спаны.** Micrometer Tracing реагирует на `start()` и `stop()` и через настроенный мост создаёт и завершает спаны OpenTelemetry. На схеме для JDBC выделено наблюдение за выполнением SQL. Datasource Micrometer также умеет наблюдать за жизненным циклом соединения и чтением `ResultSet`.

[А если код менять нельзя или не хочется?](03-http-sequences-00-zero-code.md)

## Источники

- [Spring Boot. Регистрация ServerHttpObservationFilter](https://github.com/spring-projects/spring-boot/blob/main/module/spring-boot-webmvc/src/main/java/org/springframework/boot/webmvc/autoconfigure/WebMvcObservationAutoConfiguration.java)
- [Spring Framework. Обёртка вокруг filterChain.doFilter()](https://github.com/spring-projects/spring-framework/blob/main/spring-web/src/main/java/org/springframework/web/filter/ServerHttpObservationFilter.java)
- [Datasource Micrometer. Проксирование DataSource и виды наблюдений](https://jdbc-observations.github.io/datasource-micrometer/docs/current/docs/html/)
- [Datasource Micrometer. Код beforeQuery() и afterQuery()](https://github.com/jdbc-observations/datasource-micrometer/blob/main/datasource-micrometer/src/main/java/net/ttddyy/observation/tracing/DataSourceObservationListener.java)
- [Spring Boot 4. Micrometer Tracing с OpenTelemetry](https://docs.spring.io/spring-boot/4.0/reference/actuator/tracing.html#actuator.micrometer-tracing.tracer-implementations.opentelemetry-with-otlp)

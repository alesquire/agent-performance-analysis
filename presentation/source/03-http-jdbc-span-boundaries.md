---
role: "Общие операции для HTTP- и JDBC-спанов в Spring Boot и OpenTelemetry Java Agent"
slide: "03a-observation"
section: "Сигналы"
duration_seconds: 18
message: "Spring и Java-агент наблюдают за одними и теми же операциями: обработкой HTTP-запроса и выполнением SQL. Обёртки ставятся в разных местах стека."
---

# Что оборачиваем в Spring и Java-агенте

## Резюме

Внешняя рамка показывает обработку `GET /pets/visits`, внутренняя — выполнение `PreparedStatement.executeQuery()`. В обоих вариантах JDBC-спан возникает внутри HTTP-спана. Ожидание соединения в `getConnection()` приходится на HTTP-спан и происходит до начала JDBC-спана запроса.

## Слайд

![На диаграмме с предыдущего слайда две рамки. Голубая охватывает серверную обработку HTTP-запроса, включая получение соединения. Зелёная охватывает executeQuery от вызова до возврата ResultSet. Эти две операции наблюдаем и в Spring, и в Java-агенте.](./03-http-jdbc-observation.drawio.png)

## Заметки докладчика

- **Голубая рамка — HTTP.** Spring открывает наблюдение в `ServerHttpObservationFilter` перед `chain.doFilter()` и закрывает при выходе. Агент ставит обёртку на входе и выходе `CoyoteAdapter.service(req, res)`, уровнем выше в Tomcat. В обоих случаях спан охватывает работу обработчика и формирование HTTP-ответа.
- **Зелёная рамка — JDBC.** В Spring подключаем Datasource Micrometer. Прокси открывает наблюдение перед вызовом `PreparedStatement.executeQuery()` и завершает после него. Агент открывает и закрывает спан в реализации этого метода в JDBC-драйвере. Обе обёртки охватывают вызов с обменом с MySQL вплоть до возврата `ResultSet`.

Цвет показывает операцию, которую измеряем. Точные отметки начала и конца зависят от места обёртки. `getConnection()` завершается до входа в зелёную рамку, поэтому ожидание свободного соединения увеличит длительность HTTP-спана, а длительность `executeQuery()` покажет работу с БД после получения соединения.

## Источники

- [Spring Framework. ServerHttpObservationFilter](https://github.com/spring-projects/spring-framework/blob/v6.2.0/spring-web/src/main/java/org/springframework/web/filter/ServerHttpObservationFilter.java#L95-L146)
- [Datasource Micrometer. Наблюдение выполнения SQL](https://jdbc-observations.github.io/datasource-micrometer/docs/current/docs/html/)
- [OpenTelemetry Java Agent. Правило для CoyoteAdapter](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-common-7.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/common/v7_0/TomcatServerHandlerInstrumentation.java)
- [OpenTelemetry Java Agent. Правило для PreparedStatement](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/jdbc/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/jdbc/PreparedStatementInstrumentation.java)

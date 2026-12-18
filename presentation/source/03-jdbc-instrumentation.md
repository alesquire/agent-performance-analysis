---
role: "Точки инструментации Spring Boot и OpenTelemetry Agent на JDBC-вызове PetClinic"
slide: "03e"
section: "Сигналы"
duration_seconds: 18
message: "Границы спана зависят от места обёртки. Spring Boot оборачивает JDBC-вызов в прокси, агент — метод драйвера."
---

# Где обернуть вызов JDBC

## Резюме

Внутри HTTP-запроса `VisitResource.read()` вызывает `visitRepository.findByPetIdIn(petIds)`. Hibernate выполняет SELECT через `PreparedStatement.executeQuery()`. На sequence-диаграмме показаны обёртка JDBC-вызова в прокси Spring Boot и код на входе и выходе JDBC-драйвера.

## Слайд

![На sequence-диаграмме две точки инструментации: executeQuery в прокси JDBC и executeQuery в драйвере, включая обмен с MySQL.](./03-jdbc-instrumentation.drawio.png)

## Заметки докладчика

- **Spring Boot.** В PetClinic подключена зависимость `datasource-micrometer-spring-boot`. Она позволяет Spring Boot обернуть `DataSource` в прокси. Когда Hibernate вызывает метод на проксированном JDBC-объекте, слушатель запускает `Observation` перед выполнением и останавливает после. При настроенном Micrometer Tracing обработчик наблюдения создаёт и завершает спан.
- **OpenTelemetry Agent.** Агент меняет байткод метода в реализации JDBC-драйвера. Код на входе и выходе управляет спаном.

Схема показывает возможное место обёртки. Оба варианта рассматриваются по отдельности. Как агент находит метод, если у каждой БД свой JDBC-драйвер? [Одно правило для разных JDBC-драйверов](03-jdbc-rules.md)

## Источники

- [PetClinic. Зависимости visits-service](../../external/spring-petclinic-microservices/spring-petclinic-visits-service/pom.xml)
- [Datasource Micrometer. Прокси DataSource и наблюдения JDBC](https://jdbc-observations.github.io/datasource-micrometer/docs/current/docs/html/)
- [Hibernate ORM. Подготовка и выполнение SELECT через PreparedStatement](https://github.com/hibernate/hibernate-orm/blob/main/hibernate-core/src/main/java/org/hibernate/sql/results/jdbc/internal/DeferredResultSetAccess.java)

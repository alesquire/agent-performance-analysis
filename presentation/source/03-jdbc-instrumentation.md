---
role: "Точки ручной инструментации, Spring Boot и OpenTelemetry Agent на JDBC-вызове PetClinic"
slide: "03e"
section: "Сигналы"
duration_seconds: 18
message: "Границы спана зависят от места обёртки. В приложении можно обернуть репозиторий, на границе JDBC — вызов прокси, а в агенте — метод драйвера."
---

# Где обернуть вызов JDBC

## Резюме

Внутри HTTP-запроса `VisitResource.read()` вызывает `visitRepository.findByPetIdIn(petIds)`. Hibernate выполняет SELECT через `PreparedStatement.executeQuery()`. На одной sequence-диаграмме показаны три границы: ручная обёртка репозитория в приложении, обёртка JDBC-вызова в прокси Spring Boot и код на входе и выходе JDBC-драйвера.

## Слайд

![На sequence-диаграмме три цветных интервала. Первый охватывает вызов findByPetIdIn в VisitResource. Второй охватывает executeQuery в прокси JDBC. Третий охватывает выполнение executeQuery в драйвере, включая обмен с MySQL.](./03-jdbc-instrumentation.drawio.png)

## Заметки докладчика

На таймлайне `SELECT visits` занимает 700 мс. Это время JDBC-вызова со стороны клиента, включая обмен с БД. [Структура трейса](02-span.md)

- **Вручную в приложении.** В `VisitResource.read()` можем вызвать `startSpan()` перед `findByPetIdIn()` и завершить спан в `finally`. Такой спан измеряет весь вызов репозитория, включая работу JPA. Для точного JDBC-спана свою обёртку можно поставить в точке 2, на `DataSource` и возвращаемые JDBC-объекты. Тогда оборачиваем уже `executeQuery()`.
- **Spring Boot.** В PetClinic подключена зависимость `datasource-micrometer-spring-boot`. Она позволяет Spring Boot обернуть `DataSource` в прокси. Когда Hibernate вызывает метод на проксированном JDBC-объекте, слушатель запускает `Observation` перед выполнением и останавливает после. При настроенном Micrometer Tracing обработчик наблюдения создаёт и завершает спан.
- **OpenTelemetry Agent.** Агент меняет байткод метода в реализации JDBC-драйвера. Код на входе и выходе управляет спаном.

Схема показывает возможное место обёртки. Три варианта рассматриваются по отдельности. Как агент находит метод, если у каждой БД свой JDBC-драйвер? [Одно правило для разных JDBC-драйверов](03-jdbc-rules.md)

## Источники

- [PetClinic. Зависимости visits-service](../../external/spring-petclinic-microservices/spring-petclinic-visits-service/pom.xml)
- [Datasource Micrometer. Прокси DataSource и наблюдения JDBC](https://jdbc-observations.github.io/datasource-micrometer/docs/current/docs/html/)
- [Hibernate ORM. Подготовка и выполнение SELECT через PreparedStatement](https://github.com/hibernate/hibernate-orm/blob/main/hibernate-core/src/main/java/org/hibernate/sql/results/jdbc/internal/DeferredResultSetAccess.java)

---
role: "Последовательность синхронного HTTP-запроса от Gateway до JDBC по методу read()"
slide: "03a"
section: "Сигналы"
show_section: false
duration_seconds: 18
message: "Tomcat и Spring MVC доводят запрос до read(). Метод получает соединение в HikariCP, затем выполняет SQL через JDBC и возвращает результат."
---

# Нужно измерить длительность методов и получить параметры

## Резюме

Gateway отправляет запрос в `visits-service`. Tomcat передаёт его в Servlet-цепочку и Spring MVC. Внутри `VisitResource.read(petId)` видны отдельные вызовы `getConnection()` и `executeQuery()`. Результат возвращается через Spring MVC в HTTP-ответ.

## Слайд

![Диаграмма последовательности показывает GET /pets/visits?petId=8, Tomcat CoyoteAdapter.service, Servlet-фильтры, Spring MVC и VisitResource.read. Контроллер получает соединение из HikariCP, готовит SQL и выполняет запрос через JDBC-драйвер MySQL. Строки возвращаются в ResultSet, завершаются JDBC-вызовы, а клиент получает HTTP 200 и JSON.](03-http-flow.drawio.png)

## Заметки докладчика

Идём слева направо по участникам диаграммы. `Http11Processor` разбирает запрос и вызывает `CoyoteAdapter.service(req, res)`. Стрелка к фильтрам сворачивает промежуточные вызовы контейнера. Последний вызов в Servlet-цепочке передаёт управление Spring MVC.

Spring MVC берёт `petId=8` из строки запроса и передаёт это значение в параметр `petId` метода `read()` на предыдущем слайде. Вызов `getConnection()` ждёт выдачи соединения из HikariCP. После получения соединения метод подготавливает SQL и вызывает `executeQuery()`. Стрелка к MySQL показывает смысл запроса после подстановки параметра.

Обрабатываем `ResultSet` и возвращаем соединение в пул вызовом `connection.close()` при выходе из `try`. Spring MVC получает объект `Visits` и записывает JSON в HTTP-ответ. Затем управление возвращается через цепочку фильтров в Tomcat.

Для HTTP-спана оборачиваем `chain.doFilter()`. Эта граница охватывает и получение соединения, и выполнение SQL, и запись HTTP-ответа. [Границы HTTP- и JDBC-спанов](../03-http-jdbc-span-boundaries.md)

## Источники

- [Apache Tomcat. Вызов адаптера в Http11Processor](https://github.com/apache/tomcat/blob/10.1.x/java/org/apache/coyote/http11/Http11Processor.java)
- [Apache Tomcat. Реализация CoyoteAdapter.service](https://github.com/apache/tomcat/blob/10.1.x/java/org/apache/catalina/connector/CoyoteAdapter.java)
- [Java. PreparedStatement.executeQuery](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/PreparedStatement.html#executeQuery())
- [HikariCP. Возврат соединения в пул при close()](https://github.com/brettwooldridge/HikariCP/blob/dev/src/main/java/com/zaxxer/hikari/pool/ProxyConnection.java)

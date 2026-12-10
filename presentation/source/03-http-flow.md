---
role: "Исходная последовательность HTTP-запроса без трассировки в visits-service"
slide: "03a"
section: "Сигналы"
duration_seconds: 18
message: "Показываем исходный путь GET /pets/visits от Gateway до JDBC."
---

# HTTP-запрос без трассировки

## Резюме

Tomcat передаёт запрос через цепочку фильтров в Spring MVC. `VisitResource.read()` вызывает репозиторий, а Spring MVC возвращает результат в JSON.

## Слайд

![Последовательность GET /pets/visits без трассировки. Gateway отправляет запрос в Tomcat, который запускает Servlet-цепочку. DispatcherServlet вызывает VisitResource.read, контроллер обращается к репозиторию и JDBC. Результат возвращается через Spring MVC, цепочку фильтров и Tomcat как HTTP 200 с JSON.](./03-http-flow.drawio.png)

## Заметки докладчика

Исходное состояние для сравнения. Показываем тот же успешный синхронный запрос к `visits-service`. Приложение выполняет обычный путь запроса от Tomcat до JDBC, а трассировка внутри `visits-service` выключена. Дорожка Servlet-цепочки сворачивает обычные фильтры. На [следующей диаграмме](03-http-manual-sequence.md) в эту цепочку добавится ручной фильтр трассировки.

## Источники

- [Spring PetClinic. Исходный метод VisitResource.read](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/web/VisitResource.java#L66-L70)

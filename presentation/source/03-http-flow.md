---
role: "Исходная последовательность HTTP-запроса без трассировки в visits-service"
slide: "03a"
section: "Сигналы"
duration_seconds: 18
message: "Сначала Tomcat вызывает CoyoteAdapter.service(Request, Response). Глубже в цепочке фильтр видит HTTP-запрос и ответ, а Spring MVC видит аргументы и результат read()."
---

# Где обернуть вызов read()

## Резюме

В Tomcat `Http11Processor` вызывает `CoyoteAdapter.service(Request, Response)`, и запрос входит в цепочку контейнера. Дальше Spring MVC вызывает `read(petIds)` и получает `Visits`. Servlet-фильтр оборачивает `chain.doFilter()`, внутри которого выполняются и контроллер, и сериализация.

## Слайд

![Слева ход запроса без трассировки. Http11Processor вызывает CoyoteAdapter.service(req, res), после чего Tomcat выполняет цепочку фильтров. Справа исходный read() из VisitResource.java.](./03-http-flow.drawio.png)

## Заметки докладчика

Начните с голубой стрелки. `Http11Processor` разбирает HTTP/1.1 и вызывает `getAdapter().service(request, response)`. Здесь работает `org.apache.catalina.connector.CoyoteAdapter`, внутренний Java-класс Tomcat. Он получает `org.apache.coyote.Request` и `org.apache.coyote.Response` и передаёт запрос в конвейер контейнера. Стрелка к фильтрам сворачивает промежуточные вызовы Tomcat. Этот же вход увидим в каждом следующем варианте.

Проследите зелёные стрелки. Spring MVC получает `petIds` из запроса, передаёт их в `read()` и забирает `Visits`. Здесь можно перехватить Java-аргументы, возвращаемое значение или исключение. Затем Spring MVC сериализует результат. На синхронном пути управление вернётся в фильтр после обеих операций, и фильтр прочитает статус ответа. Справа раскрыт вызов `chain.doFilter()`. На следующих слайдах знаком `+` отмечены строки инструментации.

Для HTTP-спана выберем границу цепочки. Добавим код до `chain.doFilter()` и после возврата. [Ручная инструментация в фильтре](03-http-manual-sequence.md)

## Источники

- [Spring PetClinic. Исходный метод VisitResource.read](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/web/VisitResource.java#L66-L70)
- [Apache Tomcat. Вызов адаптера в Http11Processor](https://github.com/apache/tomcat/blob/10.1.x/java/org/apache/coyote/http11/Http11Processor.java)
- [Apache Tomcat. Реализация CoyoteAdapter.service](https://github.com/apache/tomcat/blob/10.1.x/java/org/apache/catalina/connector/CoyoteAdapter.java)

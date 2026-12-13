---
role: "Исходная последовательность HTTP-запроса без трассировки в visits-service"
slide: "03a"
section: "Сигналы"
duration_seconds: 18
message: "Выбираем точку оборачивания по доступным данным. Spring MVC видит аргументы и результат read(), Servlet-фильтр видит запрос и HTTP-ответ."
---

# Где обернуть вызов read()

## Резюме

Spring MVC вызывает `read(petIds)` и получает `Visits`. Servlet-фильтр оборачивает `chain.doFilter()`, внутри которого выполняются и контроллер, и сериализация. До вызова цепочки фильтр может прочитать HTTP-запрос, а после возврата — статус ответа.

## Слайд

![Слева ход запроса без трассировки. Справа внутри chain.doFilter показан исходный read() из VisitResource.java. После возврата из цепочки JSON уже записан.](./03-http-flow.drawio.png)

## Заметки докладчика

Проследите зелёные стрелки. Spring MVC получает `petIds` из запроса, передаёт их в `read()` и забирает `Visits`. Здесь можно перехватить Java-аргументы, возвращаемое значение или исключение. Затем Spring MVC сериализует результат. На синхронном пути управление вернётся в фильтр после обеих операций, и фильтр прочитает статус ответа. Справа раскрыт вызов `chain.doFilter()`. На следующих слайдах знаком `+` отмечены строки инструментации.

Для HTTP-спана выберем границу цепочки. Добавим код до `chain.doFilter()` и после возврата. [Ручная инструментация в фильтре](03-http-manual-sequence.md)

## Источники

- [Spring PetClinic. Исходный метод VisitResource.read](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/web/VisitResource.java#L66-L70)

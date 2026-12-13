---
role: "Исходная последовательность HTTP-запроса без трассировки в visits-service"
slide: "03a"
section: "Сигналы"
duration_seconds: 18
message: "Вызов chain.doFilter() охватывает и работу контроллера, и сериализацию ответа."
---

# Как Spring MVC вызывает read() без трассировки

## Резюме

Вызов `chain.doFilter()` охватывает и работу контроллера, и сериализацию ответа.

## Слайд

![Слева ход запроса без трассировки. Справа внутри chain.doFilter показан исходный read() из VisitResource.java. После возврата из цепочки JSON уже записан.](./03-http-flow.drawio.png)

## Заметки докладчика

Проследите зелёные стрелки. Метод уже вернул `Visits`, а Spring MVC ещё предстоит записать JSON. На синхронном пути управление вернётся в фильтр после обеих операций. Справа раскрыт вызов `chain.doFilter()`. Зелёный фрагмент взят из `VisitResource.java` и остаётся в своём классе. На следующих слайдах знаком `+` отмечены строки, которые добавляет инструментирование.

Где поставить начало и конец спана? [Добавим фильтр](03-http-manual-sequence.md) и обернём вызов цепочки.

## Источники

- [Spring PetClinic. Исходный метод VisitResource.read](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/web/VisitResource.java#L66-L70)

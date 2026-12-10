---
role: "Исходный HTTP-обработчик Visits в Spring PetClinic"
slide: "03"
section: "Сигналы"
duration_seconds: 18
message: "Показываем исходный Java-код маршрута GET /pets/visits."
---

# Исходный код Visits

## Резюме

`VisitResource.read()` принимает идентификаторы питомцев, читает визиты через репозиторий и возвращает `Visits`.

## Слайд

![Исходный метод VisitResource.read без изменений. GetMapping задаёт путь pets/visits. Метод передаёт petIds в findByPetIdIn и возвращает new Visits.](./03-http-code.drawio.png)

## Заметки докладчика

Показываем точный фрагмент `VisitResource.java` для `GET /pets/visits`. Spring MVC извлекает параметры запроса, вызывает `read()` и сериализует возвращённый `Visits`. Вызов репозитория приводит к JDBC-операции из трейса [на слайде 02](02-span.md). Сначала покажем [последовательность запроса без трассировки](03-http-flow.md), затем сравним три способа её подключить.

## Источники

- [Spring PetClinic. Исходный метод VisitResource.read](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/web/VisitResource.java#L66-L70)

---
role: "Ручная трассировка вызова репозитория visits-service"
slide: "03b"
section: "Сигналы"
duration_seconds: 45
message: "Выделяем вызов VisitRepository.findByPetIdIn() в дочерний спан."
---

# Трассировка обращения к БД

## Резюме

Добавляем `inSpan()` вокруг `visitRepository.findByPetIdIn(petIds)`. Дочерний спан показывает, сколько времени занял вызов репозитория внутри HTTP-обработчика.

## Слайд

![Слева прямой вызов findByPetIdIn. Справа тот же вызов внутри inSpan. Зелёным выделена добавленная обёртка.](./03-visits-storage.drawio.png)

## Заметки докладчика

Обе колонки показывают фрагмент `VisitResource.read()` внутри обёртки с [предыдущего слайда](03-visits-spans.md). Слева вызов репозитория ещё выполняется напрямую. Справа передаём его в ту же функцию `inSpan()`. Spring Data JPA предоставляет реализацию `findByPetIdIn()`.

В момент вызова `inSpan()` активен спан `VisitResource.read`. Поэтому спан `VisitRepository.findByPetIdIn` получает его `spanId` как `parentSpanId`. Этот ручной спан типа `INTERNAL` измеряет вызов репозитория целиком. При включённой JDBC-инструментации драйвер добавляет вложенный спан `CLIENT` со своими атрибутами БД, как в примере [на слайде 02](02-span.md).

## Источники

- [PetClinic. VisitRepository.findByPetIdIn()](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/model/VisitRepository.java#L30-L34)
- [OpenTelemetry. Java API и контекст](https://opentelemetry.io/docs/languages/java/api/)

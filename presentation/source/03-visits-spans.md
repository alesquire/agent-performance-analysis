---
role: "Ручная трассировка HTTP-обработчика visits-service"
slide: "03"
section: "Сигналы"
duration_seconds: 45
message: "Оборачиваем тело HTTP-обработчика VisitResource.read() в inSpan()."
---

# Трассировка HTTP-обработчика

## Резюме

Оборачиваем тело `VisitResource.read()` в `inSpan()`. Спан измеряет время выполнения Java-обработчика `GET /pets/visits`.

## Слайд

![Слева исходный метод VisitResource.read. Справа то же тело метода внутри inSpan. Зелёным выделена добавленная обёртка.](./03-visits-spans.drawio.png)

## Заметки докладчика

Для примера берём `VisitResource.read()` для маршрута `GET /pets/visits`. Ручной спан типа `INTERNAL` измеряет время внутри метода. При включённой автоинструментации он вложен в HTTP-спан `SERVER`, показанный [на слайде 02](02-span.md). HTTP-атрибуты, например маршрут и код ответа, записывает серверная инструментация.

Подключаем в Spring настроенный OpenTelemetry SDK с OTLP-экспортёром и передаём в контроллер `Tracer`, полученный из `otel.getTracer("petclinic.visits")`. Для сквозного трейса входная HTTP-инструментация извлекает `traceparent` и устанавливает текущий контекст. Без входного контекста первый ручной спан начинает собственный трейс.

```java
private <T> T inSpan(String name, Supplier<T> call) {
    Span span = tracer.spanBuilder(name).startSpan();
    try (Scope scope = span.makeCurrent()) {
        return call.get();
    } catch (RuntimeException | Error e) {
        span.recordException(e);
        span.setStatus(StatusCode.ERROR);
        throw e;
    } finally {
        span.end();
    }
}
```

`startSpan()` берёт родителя из текущего контекста. `makeCurrent()` делает новый спан доступным для вложенных операций. На [следующем слайде](03-visits-storage.md) добавим спан вокруг вызова репозитория.

## Источники

- [PetClinic. VisitResource.read()](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/web/VisitResource.java#L66-L70)
- [OpenTelemetry. Java API и контекст](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry. Конфигурация SDK](https://opentelemetry.io/docs/languages/java/configuration/)

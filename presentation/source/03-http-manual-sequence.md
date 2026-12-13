---
role: "Последовательность синхронного HTTP-запроса с ручным Servlet-фильтром"
slide: "03b"
section: "Сигналы"
duration_seconds: 18
message: "В своём фильтре вызываем startSpan(), делаем спан текущим и завершаем его в finally."
---

# Как мы добавляем спан в Servlet-фильтре

## Резюме

В своём фильтре вызываем `startSpan()`, делаем спан текущим и завершаем его в `finally`.

## Слайд

![Слева последовательность вызовов. Справа вокруг chain.doFilter добавлены извлечение контекста, startSpan, makeCurrent и end. Зелёным показан исходный read().](./03-http-manual-sequence.drawio.png)

## Заметки докладчика

При запуске регистрируем Servlet-фильтр для `/pets/visits`. На запросе `propagator.extract` читает родительский контекст из заголовков через адаптер `HTTP_HEADERS`. С валидным `traceparent` новый серверный спан продолжает трейс Gateway.

Белая строка запускает прежнюю цепочку. Зелёным показан тот же метод `read()` из контроллера. Пока открыт `Scope`, инструментированный код ниже по стеку может найти текущий спан. Закрытие `Scope` восстанавливает предыдущий контекст. Сам спан завершает `end()`. Пример сокращён, запись статуса и ошибки опущена. [Что из этого сделает Spring?](03-http-sequence.md)

## Источники

- [OpenTelemetry Java API. Спаны и контекст](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry. Серверные HTTP-спаны](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)
- [Jakarta Servlet. Сопоставление фильтра с URL](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/FilterRegistration.html#addMappingForUrlPatterns(java.util.EnumSet,boolean,java.lang.String...))

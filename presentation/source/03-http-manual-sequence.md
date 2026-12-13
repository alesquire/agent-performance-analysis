---
role: "Последовательность синхронного HTTP-запроса с ручным Servlet-фильтром"
slide: "03b"
section: "Сигналы"
duration_seconds: 18
message: "Вручную оборачиваем общую точку Servlet-цепочки. У неё есть HTTP-запрос и ответ, с которыми работает трассировка любого маршрута."
---

# Как мы добавляем спан в Servlet-фильтре

## Резюме

Вручную добавляем код вокруг `chain.doFilter(req, res)`. Он читает контекст из запроса, открывает спан и завершает его при выходе. Эту обёртку можно использовать для других маршрутов, потому что Servlet-фильтр получает те же типы запроса и ответа.

## Слайд

![Слева последовательность вызовов. Справа вокруг chain.doFilter добавлены извлечение контекста, startSpan, makeCurrent и end. Зелёным показан исходный read().](./03-http-manual-sequence.drawio.png)

## Заметки докладчика

При запуске регистрируем Servlet-фильтр для `/pets/visits`. На запросе `propagator.extract` читает родительский контекст из заголовков через адаптер `HTTP_HEADERS`. С валидным `traceparent` новый серверный спан продолжает трейс Gateway.

Белая строка запускает прежнюю цепочку. Зелёным показан `read()` из контроллера. Пока открыт `Scope`, инструментированный код ниже по стеку может найти текущий спан. Закрытие `Scope` восстанавливает предыдущий контекст. Сам спан завершает `end()`. Запись статуса и ошибки опущена в сокращённом примере.

Фильтр сейчас привязан к одному маршруту. Если подключить его к другому маршруту, `chain.doFilter(req, res)` сохранит тот же контракт. Меняться будут выбранный контроллер и его аргументы. Для общего фильтра имя спана берём из реального метода HTTP и сопоставленного шаблона. [Где Spring ставит общую обёртку](03-http-sequence.md)

## Источники

- [OpenTelemetry Java API. Спаны и контекст](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry. Серверные HTTP-спаны](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)
- [Jakarta Servlet. Сопоставление фильтра с URL](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/FilterRegistration.html#addMappingForUrlPatterns(java.util.EnumSet,boolean,java.lang.String...))

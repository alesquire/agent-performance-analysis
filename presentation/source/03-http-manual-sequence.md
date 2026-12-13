---
role: "Последовательность синхронного HTTP-запроса с ручным Servlet-фильтром"
slide: "03b"
section: "Сигналы"
duration_seconds: 18
message: "Мы пишем и регистрируем Servlet-фильтр сами. Он делает вокруг chain.doFilter() те же три действия, которые Spring Boot подключит автоматически."
---

# Мы оборачиваем запрос своим фильтром

## Резюме

Вручную добавляем код вокруг `chain.doFilter(req, res)`. Он читает контекст из запроса, открывает спан и завершает его при выходе. Эту обёртку можно использовать для других маршрутов, потому что Servlet-фильтр получает те же типы запроса и ответа.

## Слайд

![Http11Processor вызывает CoyoteAdapter.service(req, res). В цепочке наш Servlet-фильтр оборачивает chain.doFilter. Таблица сравнивает открытие спана, область текущего контекста и завершение спана в ручном фильтре и Spring Boot.](./03-http-manual-sequence.drawio.png)

## Заметки докладчика

При запуске регистрируем Servlet-фильтр для `/pets/visits`. Запрос входит через знакомый `CoyoteAdapter.service(req, res)`. Фильтр срабатывает потом, внутри Servlet-цепочки. В нём `propagator.extract` читает родительский контекст из заголовков через адаптер `HTTP_HEADERS`. С валидным `traceparent` новый серверный спан продолжает трейс Gateway.

Белая строка запускает прежнюю цепочку. Зелёным показан `read()` из контроллера. Пока открыт `Scope`, инструментированный код ниже по стеку может найти текущий спан. Закрытие `Scope` восстанавливает предыдущий контекст. Сам спан завершает `end()`. Запись статуса и ошибки опущена в сокращённом примере.

Сравним три действия в нижней таблице. В этом примере мы сами пишем и регистрируем фильтр. Spring Boot может автоматически зарегистрировать готовый фильтр для той же Servlet-цепочки. Там те же действия выполняет Micrometer Tracing через события наблюдения. [Как Spring Boot подключает обёртку](03-http-sequence.md)

## Источники

- [OpenTelemetry Java API. Спаны и контекст](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry. Серверные HTTP-спаны](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)
- [Jakarta Servlet. Сопоставление фильтра с URL](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/FilterRegistration.html#addMappingForUrlPatterns(java.util.EnumSet,boolean,java.lang.String...))

---
role: "Последовательность HTTP-запроса с OpenTelemetry Java Agent и Byte Buddy"
slide: "03d"
section: "Сигналы"
duration_seconds: 18
message: "Агент вставляет обработчики в серверный байткод и использует свой SDK."
---

# HTTP-трассировка через Java Agent

## Резюме

При запуске с `-javaagent` Byte Buddy добавляет обработчики входа и выхода в поддерживаемый серверный код. Встроенный в агент SDK открывает и закрывает серверный спан вокруг обработки запроса.

## Слайд

![Синхронный GET /pets/visits с Java Agent. Логическая дорожка Advice показывает встроенный в серверный байткод код агента. Он запускает SERVER-спан перед Servlet-цепочкой и завершает после обработки ответа. Spring MVC вызывает прежний пользовательский метод и JDBC.](./03-http-server-agent.drawio.png)

## Заметки докладчика

Агент выбирает поддерживаемые классы серверной инфраструктуры Tomcat и добавляет Advice через Byte Buddy. Дорожка Advice показывает встроенный в серверный байткод код, а стрелки от Tomcat обозначают точки выполнения на входе и выходе. Входной обработчик вызывает `Instrumenter.start()` и делает контекст текущим. На успешном синхронном пути обработчик выхода передаёт результат в `Instrumenter.end()`.

После входного Advice Tomcat продолжает обычную обработку запроса через Servlet-цепочку. Spring MVC сообщает шаблон маршрута для имени HTTP-спана и вызывает `VisitResource.read()`. При включённой штатной инструментации JDBC агент также может создать дочерний `CLIENT`-спан, показанный [на слайде 02](02-span.md). На схеме раскрываем именно серверную границу.

Варианты показаны как альтернативы для одного запроса. В Spring вход и выход обрабатывает фильтр, у Java Agent — встроенные обработчики серверного кода. Точные точки перехвата зависят от контейнера и версии агента.

## Источники

- [OpenTelemetry Java Agent. Поддерживаемые серверы и фреймворки](https://opentelemetry.io/docs/zero-code/java/agent/supported-libraries/)
- [OpenTelemetry Java Agent. Byte Buddy Advice](https://opentelemetry.io/docs/zero-code/java/agent/extensions/)
- [OpenTelemetry. Instrumenter API](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/docs/contributing/using-instrumenter-api.md)

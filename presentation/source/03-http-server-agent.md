---
role: "Выполнение обработчиков Tomcat 10 во время синхронного HTTP-запроса"
slide: "03d"
section: "Сигналы"
duration_seconds: 18
message: "Внутри service() обработчик onEnter() открывает спан и возвращает состояние. При выходе stopSpan() получает то же состояние и завершает спан."
---

# Как onEnter() и stopSpan() обрабатывают один запрос

## Резюме

Класс уже загружен. Когда `Http11Processor` вызывает `CoyoteAdapter.service(req, res)`, срабатывает `onEnter()`. Внутри цепочки Spring MVC вызывает `VisitResource.read()`. На выходе из `service()` обработчик `stopSpan()` получает сохранённое состояние и ответ.

## Слайд

![Слева последовательность для одного HTTP-запроса. CoyoteAdapter вызывает onEnter(), который обращается к AdviceScope.start(). После обработки запроса stopSpan() вызывает state.end(). Справа тот же порядок в псевдокоде и исходный метод VisitResource.read().](./03-http-server-agent.drawio.png)

## Заметки докладчика

Проследим один успешный синхронный запрос. Класс уже преобразован. Повторно вызывать трансформер для запроса не требуется.

На входе `service()` вызывает `onEnter(req, res)`. Этот обработчик делегирует работу `AdviceScope.start(req, res)`. Если нужно начать спан, код агента создаёт его, делает контекст текущим и возвращает объект `state` типа `AdviceScope`.

Tomcat передаёт управление по цепочке фильтров в Spring MVC. Внутри выполняется знакомый `read()`. В ответе появляется статус 200. Конкретный маршрут дополняет отдельная интеграция со Spring MVC.

На выходе `service()` вызывает `stopSpan(req, res, error, state)`. При успешном ответе `error` равен `null`. Если `state` существует, обработчик вызывает `state.end(req, res, error)`. Так один и тот же объект связывает начало и завершение спана. [Как спан связывается с Gateway](04-context.md)

## Источники

- [OpenTelemetry Java Agent. Поддерживаемые серверы и фреймворки](https://opentelemetry.io/docs/zero-code/java/agent/supported-libraries/)
- [OpenTelemetry Java Agent. Byte Buddy Advice](https://opentelemetry.io/docs/zero-code/java/agent/extensions/)
- [OpenTelemetry. Instrumenter API](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/docs/contributing/using-instrumenter-api.md)
- [Правила выбора класса и метода Tomcat](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-common-7.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/common/v7_0/TomcatServerHandlerInstrumentation.java)
- [Tomcat 10. Реализация Advice](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-10.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/v10_0/Tomcat10InstrumentationModule.java)

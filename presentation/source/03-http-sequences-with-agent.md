---
role: "Применение правила OpenTelemetry для Tomcat 10 к CoyoteAdapter.service()"
slide: "03c.2"
section: "Сигналы"
duration_seconds: 18
message: "Правило Tomcat выбирает CoyoteAdapter.service(Request, Response). Byte Buddy добавляет вызов onEnter() перед телом метода и stopSpan() при выходе."
---

# Как трансформер меняет CoyoteAdapter.service()

## Резюме

Рассмотрим три части правила из предыдущего слайда. В модуле Tomcat 10 указаны класс `CoyoteAdapter`, метод `service(Request, Response)` и класс обработчиков `Tomcat10ServerHandlerAdvice`. Вызовы `onEnter()` и `stopSpan()` добавляются при загрузке класса и выполняются при обработке HTTP-запроса.

## Слайд

![Слева условия выбора CoyoteAdapter и публичного service с аргументами Request и Response, а также имя класса Tomcat10ServerHandlerAdvice. Справа псевдокод service() после преобразования. onEnter(req, res) возвращает state. При выходе stopSpan(req, res, error, state) получает то же состояние.](./03-http-sequences-with-agent.drawio.png)

## Заметки докладчика

Механизм `Instrumentation` передал байткод `CoyoteAdapter` в `t2.transform()`. Подставим в знакомое правило три значения из модуля OpenTelemetry для Tomcat 10.

Первое условие, `classMatcher`, проверяет полное имя класса. Второе, `methodMatcher`, выбирает публичный метод с именем `service`, у которого первые два аргумента имеют типы `org.apache.coyote.Request` и `org.apache.coyote.Response`. Третья часть, `adviceClassName`, указывает на вложенный класс `Tomcat10ServerHandlerAdvice`. На слайде его имя сокращено.

Внутри этого класса аннотация `@Advice.OnMethodEnter` отмечает метод `onEnter`. Аннотация `@Advice.OnMethodExit(onThrowable = Throwable.class)` отмечает метод `stopSpan`. Для обоих указано `inline = false`, поэтому Byte Buddy вставляет вызовы этих обработчиков.

Справа псевдокод. Значение `state` — результат `onEnter`, который Byte Buddy передаёт в `stopSpan` через `@Advice.Enter`. Значение `error` поступает через `@Advice.Thrown`. При обычном возврате оно равно `null`. Если спан не создавался, `state` равен `null`, и `stopSpan` ничего не завершает.

Что происходит, когда Tomcat выполняет изменённый метод? [Как onEnter() и stopSpan() обрабатывают один запрос](03-http-server-agent.md)

## Источники

- [Byte Buddy. Advice и его аннотации](https://javadoc.io/static/net.bytebuddy/byte-buddy/1.18.12/net/bytebuddy/asm/Advice.html)
- [OpenTelemetry. Правило выбора метода Tomcat](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-common-7.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/common/v7_0/TomcatServerHandlerInstrumentation.java)
- [OpenTelemetry. Обработчики модуля Tomcat](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-10.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/v10_0/Tomcat10InstrumentationModule.java)

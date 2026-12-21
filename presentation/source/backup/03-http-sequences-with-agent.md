---
role: "Применение правила OpenTelemetry для Tomcat 10 к CoyoteAdapter.service()"
slide: "03c.2"
section: "Сигналы"
show_section: false
duration_seconds: 18
message: "Правило Tomcat выбирает CoyoteAdapter.service(Request, Response). Byte Buddy встраивает тела onEnter() и stopSpan() на входе и выходе метода."
---

# Как трансформер меняет CoyoteAdapter.service()

## Резюме

Рассмотрим три части правила из предыдущего слайда. В модуле Tomcat 10 указаны класс `CoyoteAdapter`, метод `service(Request, Response)` и класс обработчиков `Tomcat10ServerHandlerAdvice`. Код `onEnter()` и `stopSpan()` переносится в метод при загрузке класса и выполняется при обработке HTTP-запроса.

## Слайд

![Слева условия выбора CoyoteAdapter и публичного service с аргументами Request и Response, а также имя класса Tomcat10ServerHandlerAdvice. Справа псевдокод service() после преобразования. На входе AdviceScope.start(req, res) возвращает state. При выходе выполняется state.end(req, res, error).](03-http-sequences-with-agent.drawio.png)

## Заметки докладчика

Механизм `Instrumentation` передал байткод `CoyoteAdapter` в метод `transform()` трансформера. Подставим в знакомое правило три значения из модуля OpenTelemetry для Tomcat 10.

Первое условие, `classMatcher`, проверяет полное имя класса. Второе, `methodMatcher`, выбирает публичный метод с именем `service`, у которого первые два аргумента имеют типы `org.apache.coyote.Request` и `org.apache.coyote.Response`. Третья часть правила — обработчики Advice. Они определены во вложенном классе `Tomcat10ServerHandlerAdvice`. На слайде его имя сокращено.

Внутри этого класса аннотация `@Advice.OnMethodEnter` отмечает метод `onEnter`. Аннотация `@Advice.OnMethodExit(onThrowable = Throwable.class)` отмечает метод `stopSpan`. В стандартной конфигурации агента Byte Buddy встраивает тела обоих методов в `service()`.

Справа псевдокод. Значение `state` — результат `onEnter`, который Byte Buddy передаёт в `stopSpan` через `@Advice.Enter`. Значение `error` поступает через `@Advice.Thrown`. При обычном возврате оно равно `null`. Если спан не создавался, `state` равен `null`, и `stopSpan` ничего не завершает.

Как именно трансформер переносит код этих методов в `service()`? [Как трансформер и Advice работают вместе](../03-http-sequences-with-bindings.md)

## Источники

- [Byte Buddy. Advice и его аннотации](https://javadoc.io/static/net.bytebuddy/byte-buddy/1.18.12/net/bytebuddy/asm/Advice.html)
- [OpenTelemetry. Правило выбора метода Tomcat](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-common-7.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/common/v7_0/TomcatServerHandlerInstrumentation.java)
- [OpenTelemetry. Обработчики модуля Tomcat](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-10.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/v10_0/Tomcat10InstrumentationModule.java)

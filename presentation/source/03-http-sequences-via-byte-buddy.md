---
role: "Три части правила Byte Buddy и их применение внутри transform()"
slide: "03c.1a"
section: "Сигналы"
show_section: false
layout: "byte-buddy"
duration_seconds: 18
message: "Внутри transform() Byte Buddy проверяет имя класса и сигнатуру метода. Если оба условия выполнены, в метод встраивается код Advice."
---

# Три части правила Byte Buddy

## Резюме

Byte Buddy — библиотека для изменения Java-байткода. В нашем правиле `classMatcher` проверяет имя класса, `methodMatcher` — сигнатуру метода, а Advice задаёт действия на входе и выходе.

## Слайд

Transformer получает байткод и должен его изменить.\
Byte Buddy встраивает методы в байт-код

![Внутри transform() Byte Buddy проверяет полное имя класса, затем имя метода, типы и порядок параметров. Если оба условия выполнены, библиотека встраивает код Advice. Он открывает и завершает HTTP-спан при вызове инструментированного метода.](./03-http-sequences-via-byte-buddy.drawio.png)

## Заметки докладчика

Мы уже видели вызов `inst.addTransformer(transformer)`. К этому моменту агент задал трансформеру правило. Когда JVM передаёт байткод класса в `transform()`, библиотека Byte Buddy применяет это правило. Пройдём по трём стрелкам.

Сначала `classMatcher` сравнивает полное имя загружаемого класса с именем в правиле. Если оно совпало, `methodMatcher` проверяет имя метода, типы параметров и их порядок. Так можно различить методы с одинаковым именем.

Третья часть правила, Advice, задаёт код обработчиков. При загрузке класса Byte Buddy встраивает код этих обработчиков в найденный метод. Позже при обработке HTTP-запроса код входа открывает спан, а код выхода завершает его.

Как выглядят эти три части правила для Tomcat? [Как трансформер меняет CoyoteAdapter.service()](03-http-sequences-with-agent.md)

## Источники

- [OpenTelemetry 2.31.1. Связь метода с обработчиками Advice](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/javaagent-tooling/src/main/java/io/opentelemetry/javaagent/tooling/instrumentation/TypeTransformerImpl.java#L35-L52)

- [OpenTelemetry. Сборка и регистрация трансформера в AgentInstaller](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/javaagent-tooling/src/main/java/io/opentelemetry/javaagent/tooling/AgentInstaller.java)

- [Byte Buddy. Advice и его аннотации](https://javadoc.io/static/net.bytebuddy/byte-buddy/1.18.12/net/bytebuddy/asm/Advice.html)
- [OpenTelemetry Java Agent. Структура модуля инструментации](https://opentelemetry.io/docs/zero-code/java/agent/extensions/)
- [OpenTelemetry. Правило выбора метода Tomcat](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-common-7.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/common/v7_0/TomcatServerHandlerInstrumentation.java)
- [OpenTelemetry. Обработчики модуля Tomcat](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-10.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/v10_0/Tomcat10InstrumentationModule.java)
- [OpenTelemetry 2.31.1. Отбор правил по имени класса и супертипам](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/javaagent-tooling/src/main/java/net/bytebuddy/agent/builder/AgentBuilderUtil.java#L76-L136)
- [OpenTelemetry 2.31.1. Служебные трансформеры](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/javaagent-tooling/src/main/java/io/opentelemetry/javaagent/tooling/AgentStarterImpl.java#L123-L137)

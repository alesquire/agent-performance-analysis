---
role: "Связь правил Byte Buddy с регистрацией и вызовом ClassFileTransformer"
slide: "03c.1a"
section: "Сигналы"
duration_seconds: 18
message: "В AgentBuilder агент задаёт правила для классов и методов. installOn(inst) регистрирует трансформер. При загрузке класса его transform() применяет подходящие правила."
---

# Как Byte Buddy собирает трансформер из правил

## Резюме

Byte Buddy — библиотека для изменения Java-байткода. Правило связывает условие выбора класса, условие выбора метода и обработчики входа и выхода. Агент добавляет правила в `AgentBuilder`, а затем регистрирует собранный трансформер через `Instrumentation`.

## Слайд

![Слева агент задаёт условия выбора класса и метода и указывает класс обработчиков Advice. Вызов builder.installOn(inst) регистрирует трансформер t2. Справа при вызове t2.transform() Byte Buddy проверяет условия, находит методы и изменяет байткод. Если класс не подходит, t2 возвращает null.](./03-http-sequences-via-byte-buddy.drawio.png)

## Заметки докладчика

Продолжим обход списка из прошлого примера. Первый трансформер вернул `null`. Пусть второй, `t2`, — основной трансформер OpenTelemetry. Как он узнал, что искать? На левой половине вернёмся к моменту настройки агента.

В Byte Buddy объект `AgentBuilder` собирает правила. Вызов `.type(classMatcher)` задаёт условие для класса. Следующий вызов `.transform(...)` описывает изменение. В нашем случае `.advice(methodMatcher, adviceClassName)` связывает выбранные методы с классом, в котором написаны обработчики входа и выхода. В Byte Buddy их называют Advice.

Агент может повторить эту настройку для многих библиотек. Затем `builder.installOn(inst)` создаёт и регистрирует трансформер через уже знакомый `Instrumentation`. На слайде код сокращён. Опущены создание объекта, параметры регистрации и настройка загрузчиков.

Справа другой момент времени. При загрузке класса механизм `Instrumentation` вызывает `t2.transform(...)` и передаёт байткод. Метод `transform` у сборщика описывал изменение, а метод `transform` у зарегистрированного объекта теперь его выполняет. Вызовы обработчиков появятся в байткоде выбранных методов.

Как заполнить три части правила для знакомого метода Tomcat? [Как трансформер меняет CoyoteAdapter.service()](03-http-sequences-with-agent.md)

## Технические подробности

В версии OpenTelemetry Java Agent 2.31.1 из нашего стенда есть и отдельные служебные трансформеры. Два объекта на предыдущей схеме — учебный пример. Число зарегистрированных объектов нельзя получить подсчётом модулей инструментации.

Внутри основного трансформера агент предварительно проверяет имя и супертипы класса. Если удаётся исключить правила с известными именами, остаются проверки, которые нельзя было упростить. При совпадении имени или нехватке сведений о супертипах агент может передать Byte Buddy полный список правил для проверки. Для CoyoteAdapter есть правило с точным именем. Совпадение имени открывает полный список для проверки, а в байткод попадают только подходящие изменения.

## Источники

- [OpenTelemetry 2.31.1. Настройка ForAdvice в Byte Buddy](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/javaagent-tooling/src/main/java/io/opentelemetry/javaagent/tooling/instrumentation/TypeTransformerImpl.java#L35-L52)

- [OpenTelemetry. Сборка и регистрация трансформера в AgentInstaller](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/javaagent-tooling/src/main/java/io/opentelemetry/javaagent/tooling/AgentInstaller.java)

- [Byte Buddy. Advice и его аннотации](https://javadoc.io/static/net.bytebuddy/byte-buddy/1.18.12/net/bytebuddy/asm/Advice.html)
- [OpenTelemetry Java Agent. Структура модуля инструментации](https://opentelemetry.io/docs/zero-code/java/agent/extensions/)
- [OpenTelemetry. Правило выбора метода Tomcat](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-common-7.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/common/v7_0/TomcatServerHandlerInstrumentation.java)
- [OpenTelemetry. Обработчики модуля Tomcat](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-10.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/v10_0/Tomcat10InstrumentationModule.java)
- [OpenTelemetry 2.31.1. Отбор правил по имени класса и супертипам](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/javaagent-tooling/src/main/java/net/bytebuddy/agent/builder/AgentBuilderUtil.java#L76-L136)
- [OpenTelemetry 2.31.1. Служебные трансформеры](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/javaagent-tooling/src/main/java/io/opentelemetry/javaagent/tooling/AgentStarterImpl.java#L123-L137)

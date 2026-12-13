---
role: "Механика запуска OpenTelemetry Java Agent, трансформации байткода и вызова Advice"
slide: "03c.2"
section: "Сигналы"
duration_seconds: 18
message: "При запуске JVM агент получает Instrumentation и регистрирует трансформер. Byte Buddy применяет правило при загрузке класса. Advice выполняется на входе и выходе метода."
---

# Как JVM подключает агент и выполняет Advice

## Резюме

Опция `-javaagent` указывает JVM на JAR агента. JVM вызывает `premain` до `main` приложения и передаёт объект `Instrumentation`. Агент регистрирует трансформер. При загрузке `CoyoteAdapter` Byte Buddy применяет правило для его метода `service(Request, Response)`. С этого момента обработчики Advice получают аргументы метода, состояние спана и возможное исключение.

## Слайд

![Слева механизм запуска JVM с Java Agent. JVM вызывает premain, агент регистрирует трансформер, Byte Buddy меняет байткод при совпадении сигнатуры. Справа сокращённый Advice с аннотациями входа, выхода, доступа к аргументам, состоянию и исключению.](./03-http-sequences-with-agent.drawio.png)

## Заметки докладчика

- **Что означает запуск с агентом.** В манифесте JAR агента указан `Premain-Class`. Перед вызовом `main` JVM вызывает `premain(String args, Instrumentation inst)`. Объект `Instrumentation` позволяет агенту зарегистрировать трансформер классов. Команда на слайде предполагает, что приложение лежит в `visits.jar`.
- **Что делает Byte Buddy.** Эта Java-библиотека описывает и применяет преобразования байткода. OpenTelemetry поставляет правило выбора класса и метода, а Byte Buddy применяет его при загрузке подходящего класса. Код перехвата встраивается или вызывается в зависимости от конфигурации Advice. В модуле Tomcat обработчики вызываются с `inline = false`.
- **Что такое Advice.** Это Java-обработчики, которые Byte Buddy связывает с входом и выходом метода. `@Advice.Argument(0)` и `@Advice.Argument(1)` дают аргументы целевого вызова. Входной обработчик открывает спан и сохраняет состояние. `@Advice.Enter` передаёт это состояние обработчику выхода, а `@Advice.Thrown` даёт исключение, если оно вышло из метода. На слайде сокращены имена и вспомогательные операции модуля Tomcat.

Покажите на следующей диаграмме тот же HTTP-запрос через перехваченный метод. [Что происходит на входе и выходе CoyoteAdapter.service()](03-http-server-agent.md)

## Источники

- [Java Instrumentation. Запуск агента из командной строки](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [Byte Buddy. Advice и его аннотации](https://javadoc.io/static/net.bytebuddy/byte-buddy/1.17.8/net/bytebuddy/asm/Advice.html)
- [OpenTelemetry Java Agent. Структура модуля инструментации](https://opentelemetry.io/docs/zero-code/java/agent/extensions/)
- [OpenTelemetry. Обработчики модуля Tomcat](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/tomcat/tomcat-10.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/v10_0/Tomcat10InstrumentationModule.java)

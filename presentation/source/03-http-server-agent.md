---
role: "Последовательность HTTP-запроса с OpenTelemetry Java Agent и Byte Buddy"
slide: "03d"
section: "Сигналы"
duration_seconds: 18
message: "В Tomcat 10 агент встраивает вызовы onEnter() и stopSpan() в метод CoyoteAdapter.service()."
---

# Как Java Agent меняет байткод Tomcat

## Резюме

В Tomcat 10 агент встраивает вызовы `onEnter()` и `stopSpan()` в метод `CoyoteAdapter.service()`.

## Слайд

![Слева вызовы Advice. Справа в псевдокоде CoyoteAdapter.service добавлены onEnter и stopSpan вокруг вызова цепочки Tomcat. Исходный read() остаётся прежним.](./03-http-server-agent.drawio.png)

## Заметки докладчика

При запуске с `-javaagent` агент регистрирует трансформер. При загрузке класса правило выбирает `org.apache.catalina.connector.CoyoteAdapter` и публичный метод `service(Request, Response)`. Byte Buddy добавляет вызовы Advice. Исходники Tomcat и PetClinic остаются прежними.

При каждом подходящем запросе `onEnter` проверяет `shouldStart`. Если спан нужен, код агента открывает его и сохраняет контекст и область действия в `AdviceScope`. Белая строка передаёт управление цепочке Tomcat. Зелёным раскрыт вызов `read()` глубже в стеке. При выходе Byte Buddy передаёт сохранённое состояние и возможное исключение в `stopSpan`. Справа псевдокод синхронного пути. Дорожка Advice обозначает вызовы внутри Tomcat.

Это альтернативы для одного HTTP-спана. Свой фильтр мы регистрировали сами, фильтр Spring подключила автоконфигурация, а агент изменил байткод контейнера. Как этот спан связывается с Gateway? [Посмотрим на контекст](04-context.md).

## Источники

- [OpenTelemetry Java Agent. Поддерживаемые серверы и фреймворки](https://opentelemetry.io/docs/zero-code/java/agent/supported-libraries/)
- [OpenTelemetry Java Agent. Byte Buddy Advice](https://opentelemetry.io/docs/zero-code/java/agent/extensions/)
- [OpenTelemetry. Instrumenter API](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/docs/contributing/using-instrumenter-api.md)
- [Правила выбора класса и метода Tomcat](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/tomcat/tomcat-common-7.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/common/v7_0/TomcatServerHandlerInstrumentation.java)
- [Tomcat 10. Реализация Advice](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/tomcat/tomcat-10.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/v10_0/Tomcat10InstrumentationModule.java)

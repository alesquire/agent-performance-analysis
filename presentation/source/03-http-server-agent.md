---
role: "Переход от ручной HTTP-обёртки к правилу OpenTelemetry Java Agent для Tomcat"
slide: "03d"
section: "Сигналы"
duration_seconds: 18
message: "Повторяемую обёртку выносим в модуль агента. Правило находит общий метод Tomcat по сигнатуре, а Advice получает его аргументы на входе и выходе."
---

# Как агент находит метод для обёртки

## Резюме

Для разных HTTP-маршрутов Tomcat вызывает один `CoyoteAdapter.service(Request, Response)`. В библиотеке инструментаций OpenTelemetry модуль Tomcat хранит правило выбора этого класса и метода и код перехвата. При загрузке подходящего класса Byte Buddy добавляет вызовы Advice. Перехватчик получает запрос и ответ через аргументы метода.

## Слайд

![Слева последовательность HTTP-вызова после установки Advice. Справа правило агента выбирает CoyoteAdapter.service(Request, Response), а псевдокод показывает, где добавляются onEnter и stopSpan и какие аргументы они получают.](./03-http-server-agent.drawio.png)

## Заметки докладчика

В ручном фильтре мы сами выбрали момент до и после `chain.doFilter()`. Автоматизация начинается с повторяемой точки вызова. В этом примере разные контроллеры вызываются глубже в стеке, а общий вход Tomcat уже получает `Request` и `Response`. Для этого входа авторы модуля один раз описали, какой метод искать и что извлекать из его аргументов. Аналогичные правила и перехватчики собираются в библиотеке инструментирования для поддерживаемых серверов и фреймворков.

При запуске с `-javaagent` агент регистрирует трансформер. Когда JVM загружает `org.apache.catalina.connector.CoyoteAdapter`, правило проверяет публичный `service` и типы двух аргументов `org.apache.coyote.Request` и `org.apache.coyote.Response`. Byte Buddy добавляет вызовы Advice. У других контейнеров и версий правила могут выбирать другие точки.

На каждом запросе `onEnter` получает оба аргумента, проверяет `shouldStart` и при необходимости открывает спан. Код Tomcat запускает цепочку, внутри которой Spring MVC вызывает `read()`. На выходе `stopSpan` получает ответ, сохранённый контекст и возможное исключение. Для синхронного запроса этот путь даёт HTTP-метод, входной контекст и статус ответа. Конкретный маршрут дополняет отдельная интеграция со Spring MVC. [Как спан связывается с Gateway](04-context.md)

## Источники

- [OpenTelemetry Java Agent. Поддерживаемые серверы и фреймворки](https://opentelemetry.io/docs/zero-code/java/agent/supported-libraries/)
- [OpenTelemetry Java Agent. Byte Buddy Advice](https://opentelemetry.io/docs/zero-code/java/agent/extensions/)
- [OpenTelemetry. Instrumenter API](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/docs/contributing/using-instrumenter-api.md)
- [Правила выбора класса и метода Tomcat](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/tomcat/tomcat-common-7.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/common/v7_0/TomcatServerHandlerInstrumentation.java)
- [Tomcat 10. Реализация Advice](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/tomcat/tomcat-10.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/v10_0/Tomcat10InstrumentationModule.java)

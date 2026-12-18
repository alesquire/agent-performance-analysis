---
role: "Связь трансформера и класса Tomcat10ServerHandlerAdvice"
slide: "03c.2a"
section: "Сигналы"
duration_seconds: 18
message: "Трансформер связывает service() с Tomcat10ServerHandlerAdvice. Byte Buddy переносит инструкции из onEnter() и stopSpan() в service(). Встроенный код обращается к OpenTelemetry при HTTP-запросе."
---

# Как трансформер и Advice работают вместе

## Резюме

Правило связывает метод `CoyoteAdapter.service()` с классом `Tomcat10ServerHandlerAdvice`. Трансформер использует Byte Buddy, чтобы разместить код `onEnter()` до исходного тела `service()`, а код `stopSpan()` — при выходе. При HTTP-запросе этот код вызывает OpenTelemetry через `AdviceScope` и `TomcatHelper`.

## Слайд

![Слева правило applyAdviceToMethod связывает выбранный метод с классом Advice. Стрелки показывают, как тела onEnter() и stopSpan() из класса справа попадают в service(). Встроенный код вызывает AdviceScope.start() на входе и state.end() при выходе.](./03-http-sequences-with-bindings.drawio.png)

## Заметки докладчика

Вверху слева правило модуля Tomcat. Вызов `applyAdviceToMethod` связывает уже знакомый `methodMatcher` с именем класса обработчиков. Первое условие правила выбирает класс `CoyoteAdapter`, второе выбирает его `service()`. Аргументы правила записаны в упрощённом виде.

Справа два статических метода класса `Tomcat10ServerHandlerAdvice`. `@Advice.OnMethodEnter` отмечает `onEnter()`, а `@Advice.OnMethodExit` — `stopSpan()`. `onThrowable` включает выполнение кода выхода при исключении. Параметры `@Advice.Argument(0)` и `@Advice.Argument(1)` получают те же запрос и ответ, с которыми работает `service()`.

При стандартном запуске агента 2.31.1 его адаптер Byte Buddy принудительно включает встраивание Advice. При загрузке класса Byte Buddy копирует инструкции из тел обработчиков в `service()`. В байткоде остаются вызовы `AdviceScope.start()` и `state.end()`. Аннотации справа показаны с параметрами, нужными для этого разбора. Слева структура байткода передана в виде Java-псевдокода, где `error` обозначает исключение из тела метода или `null`.

Один вызов `service()` хранит своё состояние `state`. Byte Buddy сохраняет результат кода входа в локальной переменной и подставляет его вместо аргумента `@Advice.Enter` в код выхода. `@Advice.Thrown` даёт коду выхода исключение. `AdviceScope.start()` и `state.end()` передают работу с HTTP-спаном в OpenTelemetry через `TomcatHelper`.

Какие методы OpenTelemetry вызываются при входе и выходе? [Как Advice открывает и завершает HTTP-спан](backup/03-http-sequences-with-bytecode.md)

## Источники

- [OpenTelemetry 2.31.1. Привязка service() к Advice](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-common-7.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/common/v7_0/TomcatServerHandlerInstrumentation.java#L29-L40)
- [OpenTelemetry 2.31.1. Классы обработчиков для Tomcat 10](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-10.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/v10_0/Tomcat10InstrumentationModule.java#L47-L117)
- [OpenTelemetry 2.31.1. Настройка встраивания Advice](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/javaagent-tooling/src/main/java/io/opentelemetry/javaagent/tooling/instrumentation/TypeTransformerImpl.java#L35-L50)

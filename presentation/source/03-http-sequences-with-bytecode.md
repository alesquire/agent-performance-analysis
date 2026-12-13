---
role: "Связь Advice в Tomcat 10 с OpenTelemetry Instrumenter на входе и выходе service()"
slide: "03c.3"
section: "Сигналы"
duration_seconds: 18
message: "Встроенный код Advice вызывает instrumenter.start() и instrumenter.end() через AdviceScope и TomcatHelper."
---

# Как Advice открывает и завершает HTTP-спан

## Резюме

Byte Buddy встраивает код двух методов Advice в байткод `service()`. На входе агент начинает спан и делает контекст текущим. На выходе агент восстанавливает прежний контекст и завершает спан с данными ответа и возможной ошибкой. Показан синхронный запрос.

## Слайд

![Слева код onEnter и stopSpan с аннотациями Byte Buddy. Стрелки ведут от AdviceScope.start и state.end к сокращённой логике помощников справа. На входе вызываются instrumenter.shouldStart, instrumenter.start и makeCurrent. На выходе вызываются scope.close и instrumenter.end.](./03-http-sequences-with-bytecode.drawio.png)

## Заметки докладчика

Класс `Tomcat10ServerHandlerAdvice` связывает аргументы Tomcat с вызовами OpenTelemetry. Методы `onEnter()` и `stopSpan()` передают работу вложенному классу `AdviceScope`. При изменении байткода Byte Buddy читает аннотации. Первые два аргумента `service()` поступают в них через `@Advice.Argument(0)` и `@Advice.Argument(1)`. Результат `onEnter()` сохраняется для `@Advice.Enter`. При исключении Byte Buddy передаёт его в `@Advice.Thrown` и выполняет код выхода благодаря `onThrowable = Throwable.class`.

Внутри `AdviceScope.start()` агент берёт текущий контекст через `Context.current()` и обращается к `TomcatHelper`. Именно в `TomcatHelper` хранится объект OpenTelemetry `Instrumenter<Request, Response>` с именем `instrumenter`. Он отвечает за создание и завершение спана и сбор HTTP-атрибутов. На входе `shouldStart()` проверяет, нужен ли новый спан. Если да, `start()` возвращает контекст со спаном. Вызов `makeCurrent()` делает его доступным внутри обработки запроса. Объект `AdviceScope` хранит этот контекст и область его действия.

При выходе `stopSpan()` проверяет сохранённое состояние. Если оно есть, `state.end()` через помощник закрывает область действия и передаёт в `instrumenter.end()` контекст, запрос, ответ и исключение. Для асинхронного запроса завершение может быть отложено.

Теперь проследим эти вызовы во время одного запроса. [Как встроенный код обрабатывает один запрос](03-http-server-agent.md)

## Источники

- [OpenTelemetry 2.31.1. Tomcat10ServerHandlerAdvice и AdviceScope](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-10.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/v10_0/Tomcat10InstrumentationModule.java#L65-L117)
- [OpenTelemetry 2.31.1. Вызовы Instrumenter в TomcatHelper](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-common-7.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/common/v7_0/TomcatHelper.java#L32-L54)

---
role: "Передача SQL от prepareStatement() к executeQuery() и вызовы OpenTelemetry Instrumenter"
slide: "03e.2"
section: "Сигналы"
show_section: false
duration_seconds: 18
message: "PrepareAdvice сохраняет SQL за объектом PreparedStatement. PreparedStatementAdvice читает его при выполнении и передаёт в Instrumenter."
---

# Как JDBC Advice получает SQL и создаёт спан

## Резюме

На выходе из `prepareStatement(sql)` агент связывает SQL с возвращённым JDBC-объектом. Позже при вызове `executeQuery()` агент находит SQL по этому объекту и использует для спана.

## Слайд

![PrepareAdvice сохраняет SQL при получении PreparedStatement. Hibernate привязывает параметры и вызывает executeQuery(). PreparedStatementAdvice получает тот же объект и использует сохранённый SQL для instrumenter.start() и instrumenter.end().](./03-jdbc-span-lifecycle.drawio.png)

## Заметки докладчика

Hibernate вызывает `Connection.prepareStatement(sql)`, устанавливает параметры и выполняет SELECT. На выходе из подготовки `PrepareAdvice` связывает исходный SQL с возвращённым объектом в `JdbcData.PREPARED_STATEMENT`. Фактические значения аргументов запроса по умолчанию не записываются.

`PreparedStatementAdvice.onEnter()` получает объект statement через `@Advice.This`. Если SQL найден, а объект подходит, `JdbcAdviceScope` собирает данные операции, проверяет `shouldStart()` и вызывает `instrumenter.start()`. Проверки пропускают обёртки и вложенные повторные вызовы.

При выходе `stopSpan()` получает состояние и исключение, если оно возникло. `JdbcAdviceScope.end()` закрывает область действия контекста и вызывает `instrumenter.end()`. В примере третий аргумент равен `null`. JDBC-инструментация не передаёт `ResultSet` обработчику спана.

[Какие вызовы JDBC видит агент](backup/03-jdbc-which-methods.md)

## Источники

- [OpenTelemetry 2.31.1. PrepareAdvice](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/jdbc/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/jdbc/ConnectionInstrumentation.java)
- [OpenTelemetry 2.31.1. PreparedStatementAdvice](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/jdbc/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/jdbc/PreparedStatementInstrumentation.java)
- [OpenTelemetry 2.31.1. Начало и завершение спана в JdbcAdviceScope](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/jdbc/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/jdbc/JdbcAdviceScope.java)

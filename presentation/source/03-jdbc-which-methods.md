---
role: "Границы покрытия JDBC в OpenTelemetry Agent 2.31.1"
slide: "03e.3"
section: "Сигналы"
duration_seconds: 18
message: "Выполнение SQL и пакетов даёт спаны. Подготовка SQL и часть служебных вызовов собирают данные для них. Проход по ResultSet вне этих правил."
---

# Какие вызовы JDBC видит агент

## Резюме

Обычное выполнение запроса и пакетное выполнение имеют свои обработчики. Подготовка запроса и часть служебных методов сохраняют состояние. JDBC-модуль также поддерживает опциональные спаны для транзакций и получения соединения.

## Слайд

![Методы JDBC сгруппированы по результату. executeQuery и executeUpdate создают спан запроса, executeBatch и executeLargeBatch создают спан пакета. prepareStatement, addBatch и похожие методы меняют состояние. commit, rollback и getConnection дают опциональные спаны. Методы ResultSet вне показанных правил.](./03-jdbc-which-methods.drawio.png)

## Заметки докладчика

- **Запрос.** У `PreparedStatement` проверяются публичные `execute*()` без аргументов. У обычного `Statement` SQL приходит первым аргументом, поэтому правило выбирает публичные `execute*`, у которых первый аргумент имеет тип `String`. Дополнительные параметры в перегрузках могут различаться.
- **Пакет.** `executeBatch()` и `executeLargeBatch()` оборачивает `ExecuteBatchAdvice`. Вызовы `addBatch()` и `clearBatch()` меняют состояние пакета без отдельного спана.
- **Состояние.** `Driver.connect(url, properties)` запоминает сведения о соединении. `prepareStatement()` и `prepareCall()` связывают SQL с JDBC-объектом. У поддержанных перегрузок `setInt()`, `setString()` и других методов сбор значений зависит от настройки захвата параметров. Её значение по умолчанию выключено. `clearParameters()` и `Statement.close()` очищают состояние.
- **Опциональные спаны.** `Connection.commit()` и `rollback()` требуют включения спанов транзакций. Для `DataSource.getConnection()` есть отдельный модуль `jdbc-datasource`, по умолчанию выключенный. Даже после включения он создаёт спан только при действующем родительском контексте и прохождении проверки `shouldStart()`.
- **Вне этих правил.** `ResultSet.next()`, `getString()` и `ResultSet.close()` не получают собственных спанов от этих JDBC-правил. Методы драйвера вне совпадающих сигнатур, например `setBinaryStream()`, также не получают показанный Advice.

## Источники

- [OpenTelemetry 2.31.1. Statement и пакетные операции](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/jdbc/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/jdbc/StatementInstrumentation.java)
- [OpenTelemetry 2.31.1. PreparedStatement и привязка параметров](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/jdbc/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/jdbc/PreparedStatementInstrumentation.java)
- [OpenTelemetry 2.31.1. Настройки JDBC по умолчанию](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/jdbc/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/jdbc/JdbcSingletons.java)
- [OpenTelemetry 2.31.1. Модуль jdbc-datasource](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/jdbc/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/jdbc/datasource/DataSourceInstrumentationModule.java)

---
role: "Выбор JDBC-реализации и метода в OpenTelemetry Agent для MySQL, PostgreSQL и Oracle"
slide: "03e.1"
section: "Сигналы"
show_section: false
duration_seconds: 18
message: "Агент использует одно правило для реализаций PreparedStatement. PreparedStatementAdvice применяется к подходящим методам разных JDBC-драйверов."
---

# Одно правило для разных JDBC-драйверов

## Резюме

JDBC-модуль OpenTelemetry Agent выбирает классы, реализующие `java.sql.PreparedStatement`. Это позволяет применять `PreparedStatementAdvice` к стандартным JDBC-вызовам драйверов MySQL, PostgreSQL и Oracle.

## Слайд

![Три JDBC-драйвера связаны общим интерфейсом PreparedStatement. Для подходящих реализаций публичных методов execute без аргументов применяется PreparedStatementAdvice. Пакетные методы обрабатываются отдельно.](./03-jdbc-rules.drawio.png)

## Заметки докладчика

В HTTP-примере агент искал класс по имени `CoyoteAdapter`. Здесь правило выбирает реализацию по интерфейсу. `ClientPreparedStatement` у MySQL и `PgPreparedStatement` у PostgreSQL подходят. У Oracle `OraclePreparedStatement` расширяет стандартный JDBC-интерфейс, а правило применяется к подходящим методам его реализации.

`methodMatcher` выбирает публичный метод без аргументов, имя которого начинается с `execute`. Включены, например, `executeQuery()`, `executeUpdate()`, `executeLargeUpdate()` и `execute()`. Для `executeBatch()` и `executeLargeBatch()` действует отдельное правило. Byte Buddy добавляет код общего обработчика в байткод конкретного класса драйвера.

В коде этого же правила отдельно учтён класс SQLite, на котором объявлены некоторые JDBC-методы. У агента также бывают отдельные интеграции с компонентами конкретного производителя, например метрики Oracle UCP. Для стандартного JDBC-спана запроса используется общий Advice.

Откуда обработчик берёт SQL, если `executeQuery()` вызывается без аргументов? [Как JDBC Advice получает SQL и создаёт спан](03-jdbc-span-lifecycle.md)

## Источники

- [OpenTelemetry 2.31.1. Правило PreparedStatementInstrumentation](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/jdbc/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/jdbc/PreparedStatementInstrumentation.java)
- [MySQL Connector/J. ClientPreparedStatement](https://github.com/mysql/mysql-connector-j/blob/release/9.x/src/main/user-impl/java/com/mysql/cj/jdbc/ClientPreparedStatement.java)
- [PostgreSQL JDBC. PgPreparedStatement](https://github.com/pgjdbc/pgjdbc/blob/master/pgjdbc/src/main/java/org/postgresql/jdbc/PgPreparedStatement.java)
- [Oracle JDBC. OraclePreparedStatement](https://docs.oracle.com/en/database/oracle/oracle-database/21/jajdb/oracle/jdbc/OraclePreparedStatement.html)

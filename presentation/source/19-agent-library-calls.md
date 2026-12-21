---
role: "Сценарии, в которых Java Agent трассирует непосредственный вызов библиотеки вне автоконфигурации Spring"
slide: "03c-library-calls"
section: "Сигналы"
duration_seconds: 18
message: "Java Agent создаёт спаны прямых вызовов Kafka, Apache HttpClient, gRPC и MongoDB, когда конфигурация Spring не управляет созданием клиента."
---

# Какие вызовы видит агент

## Резюме

Сравниваем приложение с подключёнными интеграциями Spring и то же приложение с Java Agent. В указанных сценариях сторонний код создаёт клиент напрямую. Конфигурация Spring на этот экземпляр не распространяется. Java Agent инструментирует классы клиента и создаёт спан операции.

## Слайд

![Три колонки: Сценарий, Spring, Агент. Для напрямую созданных клиентов Kafka, Apache HttpClient 5, gRPC и MongoDB у Spring нет спана операции. Агент создаёт соответствующий спан отправки, HTTP, RPC или команды MongoDB.](./03-http-sequences-01-agent-library-calls.drawio.png)

## Заметки докладчика

Зависимости и конфигурацию можно менять. Java-код сохраняем. Рассматриваем конкретный экземпляр клиента внутри сторонней библиотеки. Он создаётся без участия Spring, и библиотека не даёт настроить трассировочный перехватчик через конфигурацию. Проверяем, появится ли спан именно этого вызова.

- **Kafka.** Наблюдения Spring Kafka работают для `KafkaTemplate` и контейнеров слушателей после включения. Автоконфигурация стартера OpenTelemetry для Spring тоже работает с компонентами Spring. Код библиотеки вызывает `KafkaProducer.send(record, callback)` на собственном экземпляре. Агент 2.31.1 ставит Advice на эту перегрузку и создаёт спан отправки.
- **Apache HttpClient 5.** Библиотека создаёт клиент через `HttpClients.createDefault()` и сама вызывает `execute()`. Наблюдения настроенных клиентов Spring `RestClient` и `WebClient` остаются в пределах этих клиентов. Агент инструментирует поддерживаемые перегрузки `execute()` реализации Apache HttpClient 5 и создаёт клиентский HTTP-спан.
- **gRPC.** Библиотека вызывает RPC по каналу, который создала стандартным `ManagedChannelBuilder`. Клиентские перехватчики Spring gRPC применяются при создании канала через его фабрику. Агент добавляет клиентский перехватчик в поддерживаемую реализацию gRPC-строителя на `build()`. Спан создаётся при вызове RPC.
- **MongoDB.** Библиотека вызывает `MongoClients.create(uri)` напрямую. Настройщик стартера OpenTelemetry для Spring добавляет слушатель команд в строителе клиента, который настраивает Boot. Для клиента, созданного напрямую, агент добавляет слушатель в строителе самого драйвера. `collection.find().first()` выполняет запрос и даёт спан команды `find`.

Сравнение относится к указанным путям вызова и поддерживаемым версиям библиотек. Для клиента, созданного и настроенного Spring, результат может быть другим. Следующий шаг — разобрать, как агент добавляет перехватчики. [Переход к Java Agent](backup/03-http-sequences-auto-instrumentation.md)

## Источники

- [Spring Kafka. Micrometer Observation](https://docs.spring.io/spring-kafka/reference/kafka/micrometer.html)
- [Spring Boot. Трассировка исходящих HTTP-запросов](https://docs.spring.io/spring-boot/4.0/reference/actuator/tracing.html)
- [Spring gRPC. Перехватчики клиентских каналов](https://docs.spring.io/spring-grpc/reference/client.html#_client_interceptors)
- [Spring Boot. Автоконфигурация MongoClient](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [OpenTelemetry Spring Boot Starter. Автоконфигурация Kafka и MongoDB](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/out-of-the-box-instrumentation/)
- [OpenTelemetry Java Agent 2.31.1. Поддерживаемые библиотеки и сигналы](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/docs/supported-libraries.md)

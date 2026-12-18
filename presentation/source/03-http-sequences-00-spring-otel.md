---
role: "Подключение HTTP- и JDBC-трассировки средствами Spring Boot 4 с экспортом OpenTelemetry"
slide: "03c-setup"
section: "Сигналы"
show_section: false
duration_seconds: 18
message: "Добавляем стартер Spring Boot для OpenTelemetry, задаём адрес OTLP и пересобираем приложение. HTTP-спаны создаются через Micrometer Tracing и мост OpenTelemetry."
---

# В Spring это сделать проще простого!

## Резюме

В Spring Boot 4 добавляем `spring-boot-starter-opentelemetry`, настраиваем OTLP-экспорт и пересобираем приложение. Spring создаёт HTTP-наблюдение, Micrometer Tracing преобразует его в спан OpenTelemetry, а экспортёр отправляет спан в Collector.

## Слайд

![Слева зависимость Spring Boot OpenTelemetry и дополнение для спанов JDBC. Справа настройка адреса Collector и семплирования. Внизу путь спана от Spring MVC через Micrometer Tracing и OpenTelemetry до Collector.](./03-http-sequences-00-spring-otel.drawio.png)

## Заметки докладчика

Берём готовое Spring MVC-приложение до подключения трассировки. В `pom.xml` добавляем `org.springframework.boot:spring-boot-starter-opentelemetry`. Стартер включает мост Micrometer Tracing к OpenTelemetry, SDK и OTLP-экспортёр. Версию стартера задаёт управление зависимостями Spring Boot 4.

Указываем адрес работающего Collector. На слайде используется OTLP/HTTP, поэтому endpoint включает `/v1/traces`. Для демонстрации задаём `management.tracing.sampling.probability=1.0`, чтобы записывать все новые трейсы. Имя сервиса можно взять из существующей настройки `spring.application.name`.

Пересобираем проект и запускаем приложение. Отправляем запрос к HTTP-обработчику. Spring запускает наблюдение в `ServerHttpObservationFilter`, а Micrometer Tracing через мост вызывает OpenTelemetry API. Код контроллера остаётся обычным кодом приложения. В Collector проверяем серверный HTTP-спан.

Чтобы в том же трейсе видеть отдельный спан выполнения SQL, добавляем интеграцию `net.ttddyy.observation:datasource-micrometer-spring-boot`. Она создаёт наблюдения на вызовах JDBC через прокси `DataSource`. Дальше их обрабатывает тот же Micrometer Tracing. Пример HTTP- и JDBC-спанов проверяем по одному `traceId`.

**Что сравниваем с агентом.** Spring Boot 4 уже умеет собирать HTTP-метрики и метрики HikariCP автоматически. Стартер из примера включает OTLP-реестр Micrometer. Чтобы отправить метрики в наш Collector, указываем `management.otlp.metrics.export.url=http://otel-collector:4318/v1/metrics`. Для диагностики пула доступны число занятых и свободных соединений, очередь и время получения соединения. Java Agent даёт данные для той же диагностики при подключении к готовому JAR. Сравнение времени настройки требует отдельного замера.

**Где шире применимость агента.** Инструментации JDBC, HTTP и других поддерживаемых библиотек работают на уровне этих библиотек. Это позволяет применять один способ подключения и настройки OTLP к сервисам на разных версиях Spring Boot и к Java-приложениям на других фреймворках. Для конкретного сервиса сверяем версии JVM и библиотек с матрицей агента.

**Если спросят про старые версии.** В Spring Boot 2.7 уже есть метрики пула через Actuator, а типичная трассировка этой эпохи — Spring Cloud Sleuth с Brave и Zipkin. Для OTLP можно рассмотреть стартер OpenTelemetry, который поддерживает Boot 2.6 и 2.7. В Boot 3 используется Micrometer Tracing, а в 3.1 и более поздних версиях 3.x есть автоконфигурация экспорта трейсов по OTLP с мостом OpenTelemetry.

Покажем, где фильтр и JDBC-прокси срабатывают на нашем запросе. [Что Spring добавляет в цепочку вызовов](03-http-sequences-00-spring-tracing-flow.md)

## Источники

- [Spring Boot 4. Трассировка с OpenTelemetry и OTLP](https://docs.spring.io/spring-boot/4.0/reference/actuator/tracing.html#actuator.micrometer-tracing.tracer-implementations.opentelemetry-with-otlp)
- [Зависимости встроенного стартера Spring Boot](https://github.com/spring-projects/spring-boot/blob/v4.0.0/starter/spring-boot-starter-opentelemetry/build.gradle#L21-L31)
- [Spring Boot 4. Наблюдения JDBC через Datasource Micrometer](https://docs.spring.io/spring-boot/4.0/reference/actuator/observability.html)
- [Spring Boot 4. Метрики пула и экспорт метрик по OTLP](https://docs.spring.io/spring-boot/4.0/reference/actuator/metrics.html)
- [Spring Boot 2.7. Метрики DataSource и HikariCP](https://docs.spring.io/spring-boot/docs/2.7.18/reference/html/actuator.html#actuator.metrics.supported.datasource)
- [Spring Cloud Sleuth. Поддержка Spring Boot 2.x](https://docs.spring.io/spring-cloud-sleuth/docs/current/reference/htmlsingle/)
- [OpenTelemetry Spring Boot Starter. Поддерживаемые версии](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/getting-started/)
- [Spring Boot 3.1. OpenTelemetry и OTLP](https://docs.spring.io/spring-boot/docs/3.1.12/reference/html/actuator.html#actuator.micrometer-tracing.tracer-implementations.opentelemetry-otlp)
- [OpenTelemetry Java Agent. Покрытие библиотек](https://opentelemetry.io/docs/zero-code/java/agent/supported-libraries/)

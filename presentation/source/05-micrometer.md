---
role: "Черновик слайда доклада о наблюдаемости Java"
slide: "05"
section: "Сигналы"
duration_seconds: 85
message: "Micrometer регистрирует измерения, а реестр определяет способ их выдачи."
---

# Как Spring собирает метрики

## Резюме

Micrometer регистрирует измерения, а реестр определяет способ их выдачи.

## Слайд

- Actuator настраивает Micrometer и `MeterRegistry`.
- Биндеры дают метрики JVM, а `Observation` может давать HTTP-таймеры.
- Prometheus читает scrape endpoint. OTLP-реестр отправляет метрики по расписанию.
- JVM MXBeans служат источником части показателей. `JmxMeterRegistry` может представлять meter как MBean.

## Заметки докладчика

Показать маршрут запроса до `http.server.requests` и отдельно показать память JVM. Различить чтение JVM MXBeans и публикацию прикладной метрики через JMX.

## Визуал

![HTTP Observation и JVM binders передают измерения в MeterRegistry, откуда они доступны через Prometheus, OTLP или JMX.](./05-micrometer.drawio.png)

## Источники

- [Spring Boot Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)

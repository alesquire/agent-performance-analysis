---
role: "Архитектура сбора метрик в Java через OpenTelemetry SDK и Collector"
slide: "05-overview"
section: "Сигналы"
duration_seconds: 18
message: "Источники передают измерения в OpenTelemetry SDK. SDK хранит агрегаты в памяти. PeriodicMetricReader собирает точки и передаёт их OTLP-экспортёру."
---

# Как устроен сбор метрик в Java-приложении

## Резюме

Внутри приложения OpenTelemetry SDK хранит агрегаты метрик в памяти. Агент и код приложения записывают измерения. Часть показателей JVM поступает из MXBeans при сборе. `PeriodicMetricReader` забирает точки и передаёт их экспортёру, который отправляет их по OTLP в OpenTelemetry Collector.

## Слайд

![Слева три источника метрик: Java Agent, код приложения и JVM через JMX. В центре хранилище агрегатов OpenTelemetry SDK. Справа PeriodicMetricReader собирает точки, а OTLP-экспортёр отправляет их за пределы процесса в OpenTelemetry Collector.](./05-metrics-architecture.drawio.png)

## Заметки докладчика

В центре схемы SDK, который хранит состояние в памяти процесса. Для счётчика это накопленное значение, для гистограммы — число измерений, сумма и распределение по диапазонам. Состояние ведётся отдельно для каждого набора атрибутов.

Слева три источника. Код агента записывает длительности HTTP- и JDBC-вызовов при их завершении. Код приложения может получить `Meter` из того же OpenTelemetry и записать собственное измерение, например увеличить счётчик обработанных визитов.

Для части показателей JVM, например числа потоков, агент регистрирует функцию чтения. Когда SDK собирает метрики, функция читает локальный `ThreadMXBean` через интерфейс управления JVM и отдаёт текущее значение. Такую метрику можно получить и между HTTP-запросами.

Справа `PeriodicMetricReader` запускает сбор по расписанию. SDK вызывает зарегистрированные функции чтения и формирует точки из состояния инструментов. OTLP-экспортёр отправляет точки в Collector за пределами процесса. [Как измерения Java превращаются в метрики](05-micrometer.md)

## Источники

- [OpenTelemetry Metrics SDK. Сбор точек и вызов функций наблюдения](https://opentelemetry.io/docs/specs/otel/metrics/sdk/#metricreader)
- [OpenTelemetry Java SDK. PeriodicMetricReader и экспортёр](https://opentelemetry.io/docs/languages/java/sdk/#metricreader)
- [OpenTelemetry Agent 2.31.1. Чтение потоков через ThreadMXBean](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/runtime-telemetry/library/src/main/java/io/opentelemetry/instrumentation/runtimetelemetry/internal/Threads.java)

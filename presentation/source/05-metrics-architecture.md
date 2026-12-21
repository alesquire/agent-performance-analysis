---
role: "Путь измерения в OpenTelemetry Java от Meter и инструмента до MetricStorage и экспорта по таймеру"
slide: "05-overview"
section: "Сигналы"
show_section: false
duration_seconds: 18
message: "Через Meter создаём инструменты. Код приложения записывает приращения по событиям, а функции опроса сообщают значения при сборе. SDK хранит данные по наборам атрибутов и передаёт их экспортёру."
---

# Как Java SDK записывает и читает метрики

## Резюме

Через `Meter` создаём счётчик запросов и наблюдатели для JVM и HikariCP. Счётчик получает приращение после каждого запроса. Наблюдатели получают значения при сборе. SDK читает данные из хранилищ `MetricStorage` и передаёт их экспортёру.

## Слайд

![Агент приносит MetricStorage и PeriodicMetricReader. После каждого HTTP-запроса приложение увеличивает счётчик. Раз в 30 секунд PeriodicMetricReader запускает сбор. SDK вызывает функции опроса JVM и HikariCP, затем читает MetricStorage через collect(). Стрелка вызова идёт от сборщика к хранилищу. Экспортёр отправляет точки в Collector.](./05-metrics-architecture.drawio.png)

## Заметки докладчика

**1. Получаем Meter.** При инициализации приложения вызываем `openTelemetry.getMeter("petclinic")` и повторно используем полученный объект. Имя `petclinic` обозначает источник инструментации. В одном процессе может быть несколько `Meter`. Например, библиотеки агента получают их под собственными именами.

**2. Создаём инструменты.** Через `Meter` задаём имя метрики и тип инструмента. Объект, который возвращается в Java, зависит от способа записи.

- Для HTTP метод `counterBuilder(...).build()` возвращает счётчик `LongCounter`. Его сохраняем в переменной `requests`.
- Для CPU и пула `buildObserver()` возвращает объект для записи наблюдений. В примерах это `ObservableDoubleMeasurement` для `cpu` и `ObservableLongMeasurement` для `connections`. Через `meter.batchCallback()` регистрируем функцию, которая при сборе передаст наблюдения этим объектам.

**3. Приложение записывает измерение по событию.** После каждого HTTP-запроса приложение вызывает `requests.add(1, attrs)`. В `attrs` входят метод и маршрут. SDK сразу обновляет сумму для этого набора атрибутов. После одного запроса к `GET /pets/visits` было 12 000, стало 12 001. После 20 запросов получим 12 020, как на [предыдущем слайде](05-metric-model.md). Такие записи повторяются независимо от таймера.

**4. Срабатывает таймер.** В примере `OTEL_METRIC_EXPORT_INTERVAL=30000` задаёт интервал в миллисекундах. Раз в 30 секунд `PeriodicMetricReader` запускает сбор. SDK определяет время точек. Для каждого `SdkMeter` выполняются шаги 5 и 6.

**5. SDK вызывает функции опроса.** Пунктирная стрелка показывает вызов функций агента, зарегистрированных при создании инструментов. Агент получает загрузку CPU через JMX и читает состояние HikariCP. Внутри этих функций `record()` передаёт текущие значения в SDK. Для CPU это 0,25, то есть 25 %. Для пула `visits` получаем два ряда по атрибуту состояния — 10 занятых и 0 свободных соединения.

**6. SDK читает хранилища.** Стрелка `collect()` направлена от сборщика к `MetricStorage` и показывает направление вызова. Внутри SDK метод `SdkMeter.collectAll()` вызывает `collect()` у каждого хранилища после возврата функций опроса. Хранилище возвращает данные сборщику. В них уже учтены накопленные приращения HTTP-счётчика и свежие наблюдения JVM и пула.

**7. Экспортёр отправляет точки.** `PeriodicMetricReader` передаёт собранные данные экспортёру. Тот отправляет их в OpenTelemetry Collector по OTLP/HTTP.

Для сравнения CPU и пула на слайде показан общий вариант Java API с `buildObserver()` и `batchCallback()`. Модуль CPU в Java Agent 2.31.1 объединяет создание инструмента и регистрацию функции в одном вызове `buildWithCallback()`. Загрузку процесса он получает через `OperatingSystemMXBean.getProcessCpuLoad()`.

[Как агент подключает запись метрик в HikariCP и Tomcat](06-metrics-pool.md)

## Источники

- [OpenTelemetry Java API. Получение Meter по имени источника инструментации](https://github.com/open-telemetry/opentelemetry-java/blob/v1.65.0/api/all/src/main/java/io/opentelemetry/api/OpenTelemetry.java#L92)
- [Meter. Создание инструментов и регистрация batchCallback](https://github.com/open-telemetry/opentelemetry-java/blob/v1.65.0/api/all/src/main/java/io/opentelemetry/api/metrics/Meter.java)
- [DoubleGaugeBuilder. Варианты buildWithCallback и buildObserver](https://github.com/open-telemetry/opentelemetry-java/blob/v1.65.0/api/all/src/main/java/io/opentelemetry/api/metrics/DoubleGaugeBuilder.java)
- [OpenTelemetry Metrics SDK. Сбор точек и вызов функций наблюдения](https://opentelemetry.io/docs/specs/otel/metrics/sdk/#metricreader)
- [Java SDK 1.65.0. Когда SdkMeterProvider получает время сбора](https://github.com/open-telemetry/opentelemetry-java/blob/v1.65.0/sdk/metrics/src/main/java/io/opentelemetry/sdk/metrics/SdkMeterProvider.java#L210-L219)
- [OpenTelemetry Java SDK. PeriodicMetricReader и экспортёр](https://opentelemetry.io/docs/languages/java/sdk/#metricreader)
- [OpenTelemetry Java Agent 2.31.1. Регистрация Gauge и вызов record()](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/runtime-telemetry/library/src/main/java/io/opentelemetry/instrumentation/runtimetelemetry/internal/Cpu.java#L76-L88)
- [Чтение getProcessCpuLoad() через OperatingSystemMXBean](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/runtime-telemetry/library/src/main/java/io/opentelemetry/instrumentation/runtimetelemetry/internal/CpuMethods.java#L32-L52)
- [OpenTelemetry Java SDK 1.65.0. Интерфейс MetricStorage](https://github.com/open-telemetry/opentelemetry-java/blob/v1.65.0/sdk/metrics/src/main/java/io/opentelemetry/sdk/metrics/internal/state/MetricStorage.java)
- [Интерфейс синхронной записи WriteableMetricStorage](https://github.com/open-telemetry/opentelemetry-java/blob/v1.65.0/sdk/metrics/src/main/java/io/opentelemetry/sdk/metrics/internal/state/WriteableMetricStorage.java)
- [SdkLongCounter.add() передаёт приращение в WriteableMetricStorage.recordLong()](https://github.com/open-telemetry/opentelemetry-java/blob/v1.65.0/sdk/metrics/src/main/java/io/opentelemetry/sdk/metrics/SdkLongCounter.java#L25-L53)
- [Запись значения из функции наблюдения в AsynchronousMetricStorage](https://github.com/open-telemetry/opentelemetry-java/blob/v1.65.0/sdk/metrics/src/main/java/io/opentelemetry/sdk/metrics/internal/state/AsynchronousMetricStorage.java#L133-L142)
- [Порядок вызовов в SdkMeter.collectAll()](https://github.com/open-telemetry/opentelemetry-java/blob/v1.65.0/sdk/metrics/src/main/java/io/opentelemetry/sdk/metrics/SdkMeter.java#L115-L150)
- [Вызов экспортёра в PeriodicMetricReader](https://github.com/open-telemetry/opentelemetry-java/blob/v1.65.0/sdk/metrics/src/main/java/io/opentelemetry/sdk/metrics/export/PeriodicMetricReader.java#L199-L209)
- [Java Agent 2.31.1. Создание инструмента пула](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation-api-incubator/src/main/java/io/opentelemetry/instrumentation/api/incubator/semconv/db/DbConnectionPoolMetrics.java)
- [Java Agent 2.31.1. Опрос HikariCP](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/hikaricp-3.0/library/src/main/java/io/opentelemetry/instrumentation/hikaricp/v3_0/OpenTelemetryMetricsTrackerFactory.java)

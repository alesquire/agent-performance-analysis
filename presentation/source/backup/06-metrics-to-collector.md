---
role: "Отправка метрик OpenTelemetry Java SDK по OTLP/HTTP в OpenTelemetry Collector"
slide: "06c"
section: "Автоинструментация"
duration_seconds: 18
message: "OTLP-экспортёр Java SDK отправляет агрегированные точки метрик в metrics pipeline Collector."
---

# Как отправить метрики в OpenTelemetry Collector

## Резюме

Java SDK периодически отправляет агрегированные метрики по OTLP/HTTP. Collector принимает их в отдельном конвейере `metrics` и отдаёт настроенному экспортёру.

## Слайд

![Java SDK раз в 30 секунд отправляет HTTP POST на /v1/metrics. Показаны переменные приложения и путь через otlp receiver, batch и debug exporter Collector.](06-metrics-to-collector.drawio.png)

## Заметки докладчика

Запускаем приложение с `-javaagent`. Передаём четыре переменные слайда в окружение процесса. `otel-collector` — имя Collector, доступное приложению. Адрес указан для сигнала `metrics`, поэтому URL содержит `/v1/metrics`. В примере каждые 30 секунд SDK собирает значение счётчика HTTP-запросов и текущее состояние пула HikariCP. Экспортёр отправляет точки в Collector.

Минимальная конфигурация Collector для проверки доставки в отдельном окружении. `debug` выводит принятые точки в лог. При штатном развёртывании выбираем экспортёр для целевого хранилища.

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

[Как внедрить Java Agent в Kubernetes](../14-operator.md)

## Источники

- [OpenTelemetry Java. Настройки экспортёра и интервала метрик](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Collector. Настройка конвейеров](https://opentelemetry.io/docs/collector/configuration/)

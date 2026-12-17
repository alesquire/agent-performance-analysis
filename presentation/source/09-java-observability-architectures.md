---
role: "Сопоставление архитектур OpenTelemetry Java Agent и Beyla для отправки спанов и метрик через Collector"
slide: "09-observability-architectures"
section: "Автоинструментация"
layout: "sequence"
duration_seconds: 45
message: "Java Agent наблюдает вызовы в JVM, Beyla наблюдает сетевые события через eBPF. В обоих случаях спаны и метрики формируются локально и поступают по OTLP в Collector."
---

# Как агент и eBPF собирают телеметрию

## Резюме

Обе архитектуры используют один путь доставки. Инструментация наблюдает события, локальный компонент формирует спаны и метрики, а OpenTelemetry Collector направляет сигналы в Jaeger и VictoriaMetrics. У Java Agent наблюдение и сбор происходят в JVM. У Beyla сетевые события наблюдают программы eBPF в ядре, а спаны и метрики формирует отдельный процесс на том же узле.

## Слайд

В обоих случаях спаны и метрики формируются локально и уходят по OTLP.

![Две схемы одного сервиса. Слева вызовы Java перехватывает Advice, Java SDK собирает телеметрию в JVM, ядро обслуживает сокеты. Справа ввод-вывод приложения наблюдают пробы eBPF в ядре, события через кольцевой буфер читает процесс Beyla. В обоих вариантах OpenTelemetry Collector направляет трейсы в Jaeger, метрики в VictoriaMetrics.](./09-java-observability-architectures.drawio.png)

## Заметки докладчика

- **Java Agent.** Advice на входе и выходе из выбранных методов Tomcat и JDBC передаёт контекст и атрибуты в инструментацию. Java SDK внутри JVM обрабатывает спаны, агрегирует метрики и экспортирует сигналы по OTLP. Ядро Linux выполняет обычный ввод-вывод через сокеты.
- **Beyla.** Для рассмотренного HTTP без TLS пробы eBPF срабатывают на путях чтения и записи сокета. Они передают записи о сетевом обмене через кольцевой буфер. Процесс Beyla на том же узле формирует спаны и метрики и отправляет их по OTLP. [Для TLS внутри JVM](09-java-beyla-tls.md) открытые байты в этот тракт может передавать языковой агент Beyla.
- **Доставка.** Collector принимает оба сигнала по OTLP. Конвейер `traces` экспортирует трейсы в Jaeger, конвейер `metrics` отправляет метрики в VictoriaMetrics. Оба варианта могут использовать один экземпляр Collector. Точки наблюдения и наборы атрибутов разобраны на [слайде сравнения](09-java-agent-vs-ebpf.md).

## Источники

- [OpenTelemetry Java Agent](https://opentelemetry.io/docs/zero-code/java/agent/)
- [Grafana Beyla. Пробы, обработка событий и экспорт](https://grafana.com/docs/beyla/latest/introduction/how-beyla-works/)
- [OpenTelemetry Collector. Конвейеры сигналов](https://opentelemetry.io/docs/collector/configuration/)
- [Jaeger. Приём трейсов по OTLP](https://www.jaegertracing.io/docs/latest/apis/)
- [VictoriaMetrics. Приём метрик по OTLP](https://docs.victoriametrics.com/victoriametrics/integrations/opentelemetry/)

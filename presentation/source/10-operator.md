---
role: "Черновик слайда доклада о наблюдаемости Java"
slide: "10"
section: "Подключение"
duration_seconds: 105
message: "Operator внедряет Java Agent при создании pod. Collector принимает и направляет сигналы."
---

# Как внедрить Java Agent в Kubernetes

## Резюме

Operator внедряет Java Agent при создании pod. Collector принимает и направляет сигналы.

## Слайд

- Задать CR `Instrumentation` с образом агента, OTLP endpoint и sampling.
- Добавить `instrumentation.opentelemetry.io/inject-java: "true"` в шаблон pod.
- Выпустить новые pod и проверить инъекцию, OTLP и появление сервиса в Jaeger и метрик в Grafana.

## Заметки докладчика

В примере Operator меняет pod при создании, доставляет агент через init container и добавляет параметры JVM. Для локального объяснения показать эквивалент `-javaagent`. Collector принимает данные и маршрутизирует их в отдельные хранилища трейсов и метрик.

## Визуал

![Ресурс Instrumentation и аннотация шаблона pod передаются Operator. После rollout Java Agent отправляет OTLP в Collector.](./10-operator.drawio.png)

## Источники

- [OpenTelemetry Operator](https://opentelemetry.io/docs/platforms/kubernetes/operator/automatic/)

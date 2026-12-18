---
role: "Замеры дополнительных затрат Java-сервиса при экспорте метрик по OTLP в OpenTelemetry Collector"
slide: "14"
section: "Замеры"
duration_seconds: 100
message: "При отправке метрик по OTLP в Collector агент добавил 35,4 мкс CPU на запрос, Beyla — 37,4 мкс по всей цепочке."
---

# Сколько CPU стоит сбор метрик через Collector

## Резюме

В опыте с PetClinic при 3 440 запросах в секунду OpenTelemetry Java Agent и Beyla отправляли метрики по OTLP/HTTP в Collector раз в 30 секунд. Добавка CPU по всей цепочке составила 35,4 мкс на запрос у агента и 37,4 мкс у Beyla.

## Слайд

![PetClinic при 3 440 запросах в секунду и экспорте раз в 30 секунд. Добавка CPU всей цепочки на запрос 35,4 микросекунды у OpenTelemetry Agent и 37,4 у Beyla. Оба источника используют OTLP и OpenTelemetry Collector.](14-metrics-cost.drawio.png)

## Заметки докладчика

Средние по трём прогонам, добавка относительно запуска Java-сервиса без инструментации из той же серии. У Java Agent основная добавка приходится на процесс сервиса. В варианте с Beyla она распределяется между сервисом и процессом Beyla. Цифры относятся только к метрикам и к указанной нагрузке.

## Источники

- [Сбор метрик Java, раздел 2.4. Строки Collector, push](../../../results/09-metrics-capturing/results.md#24-push-against-pull-of-the-collector-taskmd-item-5-java-metrics-only)

---
role: "Черновик слайда доклада о наблюдаемости Java"
slide: "09"
section: "Автоинструментация"
show_section: false
duration_seconds: 105
message: "В Java качество eBPF-трейса зависит от протокола, runtime и способа передачи контекста."
---

# Что проверить у Beyla на Java

## Резюме

В Java качество eBPF-трейса зависит от протокола, runtime и способа передачи контекста.

## Слайд

- Реактивный Java-код меняет потоки, а HTTP/2 и gRPC мультиплексируют запросы. Проверяем целостность трейса.
- Для TLS и переноса контекста Beyla может использовать языковой агент Java.
- Отдельно проверяем Kafka producer → consumer, доступность группы и полноту атрибутов.

## Заметки докладчика

Для HTTPS объяснить, где доступны данные до шифрования, и почему TCP options относятся к HTTP/1 и требуют проверки на конкретном пути через балансировщик. Разделить распознавание протокола и инъекцию контекста. Проверить покрытие RabbitMQ, VictoriaMetrics, Cassandra и Redis по версии и способу сбора. На слайде 16 вернуться к `Exception`, MDC, фоновым задачам, бизнес-атрибутам и эвристикам HTTP/SQL.

## Визуал

![Матрица проверок для HTTP/1.1, HTTP/2, gRPC и Kafka. Строки формулируют критерии, которые нужно подтвердить экспериментом.](./09-ebpf-java.drawio.png)

## Источники

- [Ограничения Beyla](https://grafana.com/docs/beyla/latest/requirements-and-security/requirements/)
- [Языковые агенты](https://grafana.com/docs/beyla/latest/configure/language-agents/)
- [Передача контекста](https://grafana.com/docs/beyla/latest/traces/)

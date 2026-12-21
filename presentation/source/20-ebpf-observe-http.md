---
role: "Наблюдение входящего HTTP-запроса PetClinic с Beyla при сохранении цепочки до MySQL"
slide: "08-http"
layout: "sequence"
section: "Автоинструментация"
show_section: false
duration_seconds: 35
message: "Beyla выделяет входящий HTTP-обмен по чтению запроса и записи ответа на сокете Tomcat. Ожидание HikariCP входит в этот интервал."
---

# Где Beyla видит входящий HTTP

## Резюме

Пробы ядра видят входящий запрос и исходящий ответ на сокете Tomcat. Между этими событиями проходит вся цепочка Spring MVC, HikariCP и MySQL. Beyla превращает наблюдаемый обмен в HTTP-спан и метрики.

## Слайд

HTTP/1.1 без TLS. В HTTP-спан входит ожидание свободного соединения.

![Полная цепочка Gateway, eth0, ядро Linux, Tomcat, Spring MVC, HikariCP, JDBC и MySQL. На HTTP-сокете выделены чтение запроса и запись ответа. Событие уходит через кольцевой буфер в Beyla и по OTLP в OpenTelemetry Collector.](./08-ebpf-observe-http.drawio.png)

## Заметки докладчика

- Beyla заранее подключает eBPF-пробы. На пути чтения TCP-сокета, например `tcp_recvmsg`, проба получает данные для распознавания метода и пути запроса. На пути записи, например `tcp_sendmsg`, наблюдает HTTP-ответ и его статус. Состояние запроса в BPF maps помогает связать две точки и получить длительность.
- Ожидание соединения, работа обработчика и обмен с MySQL проходят между двумя отмеченными точками. На одной HTTP-гистограмме видно общую задержку. Отдельная метрика пула показывает состояние HikariCP.
- Beyla читает событие из кольцевого буфера, добавляет метаданные и экспортирует HTTP-спан `SERVER` и метрики в OpenTelemetry Collector. Экспорт идёт асинхронно.

## Источники

- [Как работает Beyla](https://grafana.com/docs/beyla/latest/introduction/how-beyla-works/)
- [OBI. Точки наблюдения HTTP](https://github.com/open-telemetry/opentelemetry-ebpf-instrumentation/blob/main/devdocs/context-propagation.md)
- [Linux. Кольцевой буфер BPF](https://docs.kernel.org/bpf/ringbuf.html)

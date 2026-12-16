---
role: "Последовательность HTTP-запроса PetClinic через сетевой стек Linux и пробы Beyla"
slide: "08"
section: "Автоинструментация"
duration_seconds: 100
message: "Пробы eBPF наблюдают чтение и запись TCP-сокета. Beyla читает события из кольцевого буфера и отправляет спаны и метрики в OpenTelemetry Collector."
---

# Как Beyla получает сигналы через eBPF

## Резюме

Прослеживаем тот же `GET /pets/visits?petId=8`, что и в диаграмме пути до JDBC. Tomcat читает запрос и пишет ответ через сокет Linux. Пробы eBPF сопоставляют чтение запроса и запись ответа по состоянию в BPF maps. Процесс Beyla читает готовое событие из кольцевого буфера и экспортирует телеметрию.

## Слайд

Один запрос HTTP/1.1 по открытому TCP-соединению без TLS.

![Диаграмма последовательности показывает запрос Gateway к TCP/IP Linux, чтение сокета Tomcat, вызов CoyoteAdapter.service и VisitResource.read, запись HTTP-ответа в сокет. Пробы eBPF на путях tcp_recvmsg и tcp_sendmsg сопоставляют запрос и ответ через BPF maps. Beyla читает HTTP-событие из кольцевого буфера и экспортирует спан и метрики по OTLP.](./08-ebpf-mechanics.drawio.png)

## Заметки докладчика

- **Начало запроса.** Beyla загружает eBPF-программы и подключает пробы при запуске. Gateway отправляет TCP-данные. Сетевой стек Linux помещает их в буфер сокета. Когда Tomcat читает сокет, срабатывают пробы на пути `tcp_recvmsg`. Они распознают начало HTTP-запроса и сохраняют метод, путь и время начала в состоянии запроса.
- **Ответ.** Tomcat вызывает `CoyoteAdapter.service()`, а Spring MVC доводит вызов до `VisitResource.read()`. При записи ответа в сокет срабатывают пробы на пути `tcp_sendmsg`. По сохранённому состоянию eBPF связывает запрос с ответом и получает статус и длительность.
- **Экспорт.** eBPF записывает готовое событие в кольцевой буфер ядра. Beyla читает его в отдельном процессе, добавляет метаданные и отправляет спан и HTTP-метрики в OpenTelemetry Collector по OTLP. Чтение буфера и экспорт происходят асинхронно относительно сетевых вызовов.

Программа eBPF работает в ядре. Когда проба срабатывает на сетевом вызове JVM, часть её работы может учитываться как системное CPU этого потока. Память BPF maps тоже выделяет ядро.

## Источники

- [Как работает Beyla](https://grafana.com/docs/beyla/latest/introduction/how-beyla-works/)
- [OpenTelemetry eBPF Instrumentation. Пробы на путях чтения и записи TCP](https://github.com/open-telemetry/opentelemetry-ebpf-instrumentation/blob/main/devdocs/context-propagation.md)
- [Linux. Кольцевой буфер BPF](https://docs.kernel.org/bpf/ringbuf.html)

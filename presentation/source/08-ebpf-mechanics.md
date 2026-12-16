---
role: "Последовательность HTTP-запроса PetClinic и вызова MySQL через сетевой интерфейс и ядро Linux"
slide: "08"
layout: "sequence"
section: "Автоинструментация"
duration_seconds: 30
message: "Linux обслуживает два TCP-соединения visits-service. Пока поток ждёт свободное соединение HikariCP, запрос к MySQL ещё не отправлен."
---

# Как запрос проходит через Linux до MySQL

## Резюме

Tomcat читает HTTP-запрос из TCP-сокета. Обработчик `VisitResource.read()` ждёт соединение из HikariCP, затем JDBC-драйвер отправляет запрос к MySQL через другой сокет. Ответы MySQL и Tomcat проходят через тот же сетевой интерфейс.

## Слайд

Обработка `GET /pets/visits?petId=8` использует два TCP-соединения.

![Gateway → сетевой интерфейс → ядро Linux → Tomcat → Spring MVC. Обработчик получает соединение у HikariCP. Connector/J отправляет SQL через ядро и сетевой интерфейс в MySQL. Строки идут обратно в JDBC, после чего Tomcat отправляет Gateway HTTP 200.](./08-ebpf-mechanics.drawio.png)

## Заметки докладчика

- `eth0` обозначает сетевой интерфейс со стороны `visits-service`. Ядро разбирает TCP/IP и помещает входящие байты в буфер сокета Tomcat. В обратном направлении ядро формирует сетевые пакеты из байтов, записанных в сокет. Стрелки объединяют обмен пакетами на каждом шаге.
- Tomcat входит в `CoyoteAdapter.service(req, res)`. Spring MVC вызывает `VisitResource.read(petId)`. При занятом пуле поток ждёт на `getConnection()`. Обмен с MySQL начинается только после получения соединения и выполнения `executeQuery()`.
- В примере оба соединения уже открыты и работают без TLS. MySQL Connector/J подготавливает оператор на стороне клиента при `useServerPrepStmts=false` и посылает SQL командой `COM_QUERY`. После чтения строк `close()` возвращает соединение в пул, а Tomcat отправляет HTTP 200.

## Источники

- [MySQL Connector/J. Подготовленные операторы](https://dev.mysql.com/doc/connector-j/en/connector-j-reference-implementation-notes.html)
- [Linux. Сокеты TCP](https://man7.org/linux/man-pages/man7/tcp.7.html)

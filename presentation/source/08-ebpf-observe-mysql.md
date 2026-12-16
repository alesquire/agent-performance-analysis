---
role: "Наблюдение исходящего MySQL-обмена PetClinic с Beyla при сохранении полной HTTP-цепочки"
slide: "08-mysql"
layout: "sequence"
section: "Автоинструментация"
duration_seconds: 35
message: "Beyla видит команду и ответ протокола MySQL на TCP-сокете JDBC-драйвера. Ожидание HikariCP происходит раньше."
---

# Где Beyla видит запрос к MySQL

## Резюме

На стороне `visits-service` Beyla наблюдает исходящую команду MySQL и входящий ответ. Они образуют клиентскую SQL-операцию. Ожидание свободного соединения находится перед отправкой команды.

## Слайд

MySQL без TLS. Отправка SQL начинается после получения соединения.

![Полная цепочка Gateway, eth0, ядро Linux, Tomcat, Spring MVC, HikariCP, JDBC и MySQL. На сокете Connector/J выделены отправка команды COM_QUERY и чтение ответа MySQL. Beyla экспортирует клиентский SQL-спан и метрики по OTLP.](./08-ebpf-observe-mysql.drawio.png)

## Заметки докладчика

- Java-метод `executeQuery()` приводит к отправке `COM_QUERY` на уже открытом соединении. При клиентской подготовке оператора команда содержит SQL. Beyla распознаёт протокол MySQL по данным TCP-обмена в ядре и сопоставляет наблюдаемые запрос и ответ. Точка наблюдения находится на сокете, поэтому ожидание в `getConnection()` остаётся за пределами SQL-интервала.
- Из события Beyla формирует клиентский спан и метрику `db.client.operation.duration`. Эта длительность отражает обмен с точки зрения клиента, включая сетевую задержку. Текст SQL в атрибутах зависит от настройки экспорта.

## Источники

- [Beyla. Распознавание протокола MySQL](https://grafana.com/docs/beyla/latest/configure/controlling-instrumentation/)
- [Beyla. SQL-спаны и экспорт метрик](https://grafana.com/docs/beyla/latest/configure/export-data/)
- [Beyla. Экспортируемые метрики](https://grafana.com/docs/beyla/latest/metrics/)

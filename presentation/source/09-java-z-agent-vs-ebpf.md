---
role: "Функциональное сравнение OpenTelemetry Java Agent и сетевой инструментации Grafana Beyla для Java HTTP и JDBC"
slide: "09-agent-vs-ebpf"
section: "Автоинструментация"
show_section: false
layout: "comparison"
duration_seconds: 90
message: "Java Agent измеряет вызовы внутри JVM, Beyla реконструирует обмен по наблюдаемым событиям. Границы измерения определяют доступные атрибуты и задержки."
---

# Что видят Java Agent и Beyla

## Резюме

Для того же запроса в PetClinic Java Agent и Beyla видят разные события. Оба измеряют прошедшее время между своими точками наблюдения. Доступ к библиотекам JVM даёт агенту детали запроса и состояние пула. Наблюдение в ядре даёт Beyla отдельную телеметрию TCP.

## Слайд

| Аспект | OpenTelemetry Java Agent | Beyla / eBPF на сокете |
| --- | --- | --- |
| **TLS в JVM** | Видит HTTP и SQL. Вход после расшифровки, выход до шифрования. | В TCP шифротекст. Видны IP-адреса и порты источника и назначения. |
| **Границы спана** | В Tomcat — обработка HTTP. В JDBC — вызов `executeQuery()`. | Интервал между наблюдаемыми событиями запроса и ответа HTTP или MySQL. |
| **Задержки JVM и ОС** | GC, ожидание планировщика и I/O входят в длительность в пределах спана. | Те же паузы учитываются, если произошли между точками наблюдения. |
| **Маршрут и ошибки** | Шаблон маршрута из Spring MVC. Исключение Java из JDBC Advice. | На открытом HTTP видны путь URL и статус. Шаблон можно вывести из пути. |
| **Контекст при смене потока** | Передаёт контекст через поддерживаемые Reactor и Java Executors. | Связывает сетевые операции. В реактивной Java возможны разрывы трейса. |
| **Состояние HikariCP** | Видит занятые и свободные соединения, очередь и время ожидания. | Ожидание пула удлиняет HTTP-спан. Состояние пула требует отдельного источника. |
| **Телеметрия TCP** | Измеряет время и ошибки HTTP- и JDBC-вызовов на уровне библиотек. | RTT, ретрансляции и сбои подключения при включённых TCP-метриках. |
| **Покрытие** | Модуль для Java API и версии. Спан JDBC возможен и у встроенной БД. | Видимость протокола. Обмен MySQL виден у клиентов на разных языках. |

## Заметки докладчика

- **Граница TLS.** Агент OpenTelemetry использует объекты HTTP и JDBC на уровне API. Если TLS завершается в JVM, сетевые пробы на этом сокете получают зашифрованные записи. IP-адреса и порты обеих сторон доступны на уровне IP/TCP. Чтобы прочитать путь URL и HTTP-статус на сокете, нужен открытый HTTP, например на участке между прокси с завершением TLS и приложением.
- **Что означает длительность.** Для синхронного HTTP-примера агент начинает спан при входе в `CoyoteAdapter.service()`. Beyla связывает события чтения HTTP и записи ответа. Обе длительности включают прошедшее время, поэтому пауза GC или ожидание выполнения в ОС может попасть в обе, в одну или остаться за границами обеих. По одной длительности нельзя определить долю CPU, GC или ожидания планировщика. К примеру, задержка до первого наблюдаемого события находится вне соответствующего спана.
- **Запрос к БД.** В этом примере ожидание `getConnection()` входит в обе длительности HTTP и предшествует спану JDBC и SQL-обмену Beyla. Агентный JDBC-спан охватывает работу драйвера внутри `executeQuery()`, включая сетевое ожидание внутри вызова. Beyla измеряет наблюдаемый обмен MySQL со стороны клиента. Для потоковой выдачи границу получения набора строк нужно разбирать отдельно. Число ожидающих потоков и время выдачи соединения приходят из HikariCP. TCP RTT измеряет оборот TCP и не равен длительности SQL.
- **Контекст и атрибуты.** На входе Spring MVC знает фактически выбранный маршрут, например `/owners/{id}`. В открытом HTTP видно конкретный путь `/owners/42`. Beyla может вывести шаблон из правил, эвристик или собрать сведения о маршрутах поддерживаемого приложения. Перенос контекста между задачами в JVM и передача `traceparent` по сети — разные шаги. Для Java с реактивным выполнением Grafana отмечает риск разрывов трейса.

## Источники

- [RFC 8446. Шифрование прикладных данных в TLS](https://www.rfc-editor.org/rfc/rfc8446.html#section-5.2)
- [Grafana Beyla. Сетевые атрибуты источника и назначения](https://grafana.com/docs/beyla/latest/network/)
- [OBI. Точки наблюдения HTTP на чтении и записи в TCP-сокет](https://github.com/open-telemetry/opentelemetry-ebpf-instrumentation/blob/main/devdocs/context-propagation.md)
- [OpenTelemetry Java Agent 2.31.1. Границы спана Tomcat](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/tomcat/tomcat-10.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/v10_0/Tomcat10InstrumentationModule.java)
- [OpenTelemetry Java Agent 2.31.1. Вход и выход Advice для JDBC](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/jdbc/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/jdbc/PreparedStatementInstrumentation.java)
- [OpenTelemetry Java Agent 2.31.1. Метрики пула HikariCP](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.31.1/instrumentation/hikaricp-3.0/library/src/main/java/io/opentelemetry/instrumentation/hikaricp/v3_0/OpenTelemetryMetricsTrackerFactory.java)
- [OpenTelemetry. Инструментация Spring MVC, Reactor, JDBC и Java Executors](https://opentelemetry.io/docs/zero-code/java/agent/supported-libraries/)
- [Grafana Beyla. Ограничения трассировки в реактивной Java](https://grafana.com/docs/beyla/latest/introduction/beyla-and-opentelemetry-sdks/)
- [Grafana Beyla. Вывод и сбор шаблонов маршрутов](https://grafana.com/docs/beyla/latest/configure/service-discovery/#route-harvesting)
- [Grafana Beyla. Распознавание протокола MySQL](https://grafana.com/docs/beyla/latest/configure/controlling-instrumentation/)
- [Grafana Beyla. Метрики TCP RTT, ретрансляций и неудачных соединений](https://grafana.com/docs/beyla/latest/configure/export-data/)

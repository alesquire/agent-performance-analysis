---
role: "Статус подготовки 30-минутного доклада"
task: 12-presentation
---

# Статус подготовки

## Резюме

Подготовлен первый проход по структуре и тезисам. Сценарий рассчитан на 30 минут. Задача в статусе In Progress.

- [x] Сверить задание с форматом русскоязычных слайдов RCA и исходными отчётами.
- [x] Разложить сюжет на Markdown-слайды, добавить заметки и ссылки на замеры.
- [x] Зафиксировать ограничение на Java и [план дозамеров Beyla на PetClinic](../../results/12-presentation/tests.md#план-дозамеров-java). Запуск ожидает отдельного подтверждения.
- [ ] Отработать тезисы, подготовить примеры кода и уточнить матрицу покрытия eBPF для конкретных версий и конфигураций.
- [ ] Собрать схемы, адаптировать графики и подготовить демонстрационные скриншоты Jaeger и Grafana.
- [x] Собрать HTML-слайды 16:9 и проверить навигацию, графики и вёрстку. [Открыть обложку](../../presentation/source/00-cover.html).
- [x] Показать на слайде 01 медленное открытие карточки и путь запроса до БД. На слайде 02 разместить таймлайн Jaeger слева и две карточки `visits-service` справа для `GET /pets/visits` и JDBC-вызова из `findByPetIdIn(petIds)`. [Слайд 01](../../presentation/source/01-signals.html) · [Слайд 02](../../presentation/source/02-span.html).
- [x] Показать исходный обработчик PetClinic слева и отдельные фрагменты создания и завершения спана справа. [Слайд в архиве](../../presentation/source/backup/03-http-code.html)
- [x] Сопоставить HTTP-последовательности и код на четырёх слайдах. [Без трассировки](../../presentation/source/03-http-flow.html) · [Ручной фильтр в архиве](../../presentation/source/backup/03-http-manual-sequence.html) · [Spring Boot в архиве](../../presentation/source/backup/03-http-sequence.html) · [Java Agent и Byte Buddy в архиве](../../presentation/source/backup/03-http-server-agent.html).
- [x] Продолжить [диаграмму без трассировки](../../presentation/source/03-http-flow.html) до получения соединения и выполнения JDBC-запроса по примеру `read()` с предыдущего слайда.
- [x] На копии диаграммы выделить [операции для HTTP- и JDBC-спанов](../../presentation/source/03-http-jdbc-span-boundaries.html), общие для Spring и Java-агента.
- [x] Показать подключение трассировки средствами Spring Boot 4 через OpenTelemetry. На [слайде](../../presentation/source/03-http-sequences-00-spring-otel.html) указать Maven-зависимость, настройки OTLP, шаг пересборки и отдельную интеграцию для JDBC.
- [x] После настройки Spring Boot показать [диаграмму запроса с добавленными вызовами фильтра и JDBC-прокси](../../presentation/source/03-http-sequences-00-spring-tracing-flow.html).
- [x] После примера Spring добавить [переход к автоинструментации](../../presentation/source/03-http-sequences-00-zero-code.html) с эмблемами и секретным гостем.
- [x] Показать [конкретные вызовы библиотек](../../presentation/source/19-agent-library-calls.html), которые видит агент при прямом создании клиента вне автоконфигурации Spring. В таблице оставить сценарии, где дополнительные спаны даёт агент.
- [x] Зафиксировать формат схем доклада по примерам из `D:\Puzzle\rca-engine\article\assets`. Каждый файл `.drawio.png` содержит векторную схему для редактирования и PNG для слайда. [Экспорт схем](../../presentation/renderer/README.md#векторные-схемы)
- [x] Увеличить площадь под контент в кадре 16:9 и дополнить слайд 02 полями спанов и общим ресурсом экземпляра, процесса и JVM. [Слайд 02](../../presentation/source/02-span.html)
- [x] Добавить редактируемые иллюстрации ко всем 23 слайдам и проверить XML внутри каждого файла `.drawio.png`.
- [x] На слайдах 03–03d показать границы HTTP-спана, связь Observation с Micrometer Tracing и вставку вызовов Advice в CoyoteAdapter.service() для Tomcat 10.
- [x] Синхронизировать диаграммы последовательности слева с кодом справа на 03a–03d. Сохранить исходный read() на одном месте и отметить добавленные строки знаком +.
- [x] На слайде 03 показать источники имени трейсера, метода, маршрута, статуса ответа, длительности и идентификаторов HTTP-спана. На разбор выделено 45 секунд из времени слайдов 02 и 03.
- [x] Перестроить начало разбора на одном HTTP-спане. На слайде 02 показать его в OTLP JSON и связать стрелками поля с источниками. На слайде 03 показать сбор тех же данных в Java и перейти к способам инструментации.
- [x] Восстановить слайд 02 со структурой трейса и вынести OTLP JSON на отдельный слайд 02a.
- [x] Перенести [слайд об OTLP JSON](../../presentation/source/backup/02-trace-otlp.html) в архив и обновить нумерацию и навигацию активных слайдов.
- [x] Добавить перед блоком про Java-агент слайд с вопросом об автоматической обёртке вызовов. [Переходный слайд](../../presentation/source/03-http-sequences-auto-instrumentation.html)
- [x] Сопоставить ручную обёртку, прокси Spring Boot и Advice агента для JDBC-вызова PetClinic. [Инструментация JDBC](../../presentation/source/03-jdbc-instrumentation.html)
- [x] Отдельно разобрать общее правило для JDBC-драйверов, передачу SQL между обработчиками и покрытие методов агентом. [Правило JDBC](../../presentation/source/03-jdbc-rules.html) · [Покрытие методов](../../presentation/source/backup/03-jdbc-which-methods.html)
- [x] Показать [метрики HTTP и пула JDBC](../../presentation/source/05-metric-model.html) в текстовом формате Prometheus. Сохранить отправку по OTLP в OpenTelemetry Collector. По просьбе автора убрать прежние слайды 24–26. После схемы SDK перейти к [инструментации HikariCP](../../presentation/source/06-metrics-pool.html).
- [x] На слайде [Физика метрики](../../presentation/source/05-metric-model.html) сопоставить HTTP и JDBC в таблице и показать один пример строки Prometheus для HTTP-счётчика. Связать поля с вызовами на [схеме Java SDK](../../presentation/source/05-metrics-architecture.html).
- [x] Сохранить расположение и связи блоков [слайда 23](../../presentation/source/05-metrics-architecture.html). Слева три источника, в центре `MetricStorage`, справа сбор и экспорт. Править структуру блоков только по указанию автора. В тексте различить создание инструмента, запись по событию и опрос при сборе.
- [x] Собрать и проверить [PowerPoint](../../presentation/distribution/java-observability.pptx) с редактируемыми объектами диаграмм и встроенными исходниками Draw.io.
- [x] Экспортировать подписи фигур в собственные текстовые поля PowerPoint. Сохранить форматирование строк и привязки соединителей. Проверить рендер всех 39 слайдов.
- [x] Показать [последовательность HTTP-запроса через TCP/IP Linux и пробы Beyla](../../presentation/source/08-ebpf-mechanics.html).
- [x] Разделить последовательность на три слайда с полным обменом Gateway → visits-service → MySQL. Выделить [путь через ядро Linux](../../presentation/source/08-ebpf-mechanics.html), [наблюдение HTTP](../../presentation/source/08-ebpf-observe-http.html) и [наблюдение MySQL](../../presentation/source/08-ebpf-observe-mysql.html).
- [x] После пути через ядро Linux сначала показать [компоненты eBPF](../../presentation/source/08-ebpf-network-runtime.html), затем [путь события от сокета до Beyla и Collector](../../presentation/source/08-ebpf-network-watch.html). Пронумеровать этапы на обеих схемах. [Слайд про gRPC в архиве](../../presentation/source/backup/08-ebpf-network-grpc.html).
- [x] На [схеме eBPF](../../presentation/source/08-ebpf-network-runtime.html) показать отправку TCP через границу процесса и ядра Linux, точки `uprobe` и `kprobe` и запуск обработчиков.
- [x] Поставить после слайда про Beyla на Java [функциональное сравнение Java Agent и Beyla](../../presentation/source/09-java-agent-vs-ebpf.html) с границами измерения, TLS и отдельными показателями JVM и TCP.
- [x] В сравнении показать пределы сетевых проб при TLS. Следом разобрать [подключение Java-агента Beyla и путь открытых TLS-буферов](../../presentation/source/09-java-beyla-tls.html).
- [x] Сопоставить на одном слайде [архитектуры сбора Java Agent и Beyla](../../presentation/source/09-java-observability-architectures.html) от приложения и точки перехвата до Collector, Jaeger и VictoriaMetrics.

Слайды удаляем только по прямому распоряжению автора.

Во всех примерах Java явно указываем типы переменных. Объявления через `var` запрещены.

Не добавляем на слайды служебные подписи о сокращении кода и расположении элементов. Новые понятия объясняем при первом появлении, если они нужны для следующего шага рассказа.

Все диаграммы для этой презентации создаём и храним только в редактируемом формате `.drawio.png`. PlantUML в задаче 12 не используем.

Концы стрелок привязываем к фигурам, а подписи внутри блоков храним вместе с блоками. Проверяем это перемещением фигуры в Draw.io перед экспортом. [Правила редактирования схем](../../presentation/renderer/README.md#векторные-схемы)

Тайминг и ссылки собраны в [сценарии](../../results/12-presentation/results.md). Редактируемые слайды находятся в [presentation/source](../../presentation/source).

### Синхронизация после ручной правки PowerPoint

- [x] Перенести новую последовательность из 44 слайдов в Markdown и HTML. Семь новых слайдов добавлены, девять отсутствующих сохранены в архиве, таблица вызовов библиотек перенесена в конец.
- [x] Синхронизировать правки подписей и фигур с редактируемыми диаграммами Draw.io.

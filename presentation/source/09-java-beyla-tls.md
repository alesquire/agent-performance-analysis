---
role: "Java-агент Beyla для наблюдения HTTPS в JVM и передача открытых TLS-буферов в eBPF"
slide: "09-beyla-java-tls"
section: "Автоинструментация"
show_section: false
layout: "sequence"
duration_seconds: 45
message: "Beyla обнаруживает работающую JVM и загружает свой Java-агент через Dynamic Attach. JVM вызывает agentmain, а агент перехватывает открытые TLS-буферы."
---

# Трюк для проблемы TLS

## Резюме

У Beyla есть Java-агент, который можно динамически подключить к работающей JVM. Агент получает открытые байты на границе TLS в JVM, связывает их с TCP-соединением и передаёт в тракт eBPF. Beyla обрабатывает события и экспортирует телеметрию.

## Слайд

**Внедряем JVM агента, который будет расшифровывать TLS**

**Beyla находит работающую JVM** · Dynamic Attach → `agentmain()`

![Beyla загружает Java-агент в JVM. Агент с Byte Buddy перехватывает открытые данные на входе wrap и на выходе unwrap в SSLEngine. Шифрованные TLS-записи по-прежнему идут через TCP-сокет. Открытые байты и адреса соединения передаются через ioctl в пробу eBPF. Beyla читает события и строит телеметрию.](./09-java-beyla-tls.drawio.png)

## Заметки докладчика

1. **Подключение.** В [начале доклада](03-http-sequences-java-agent.md) запускали JVM с `-javaagent`. Она читает `Premain-Class` из манифеста JAR и вызывает `premain()` до `main()` приложения. Beyla работает отдельным процессом и обнаруживает уже запущенную JVM. Через Dynamic Attach она просит эту JVM загрузить JAR без перезапуска. JVM читает `Agent-Class` из манифеста и вызывает `agentmain()`. Обе точки входа могут получить объект `Instrumentation`. Для динамического подключения нужны поддерживаемая JVM, разрешённая загрузка агентов и путь, куда можно записать файлы агента.
2. **Точки наблюдения.** Через `Instrumentation` и Byte Buddy агент добавляет перехват в поддерживаемые TLS- и сокетные классы. К моменту подключения часть классов уже загружена. Агент запрашивает повторную трансформацию тех из них, которые поддерживают это изменение. На схеме JSSE — библиотека TLS в Java. Для `SSLEngine` открытые байты находятся на входе в `wrap()` и на выходе из `unwrap()`. Для `SSLSocket` агент перехватывает чтение и запись на уровне TLS-сокета.
3. **Привязка к сокету.** При работе с `SSLEngine` шифрование и сетевой вызов могут идти на разных потоках. В реализации OBI агент использует ключ из зашифрованного буфера, чтобы связать открытые байты с данными TCP-соединения. Затем он передаёт байты и данные соединения через `ioctl()`, который перехватывает проба eBPF. Это локальный обмен на узле. По сети приложение отправляет TLS-записи.
4. **Телеметрия.** Beyla читает события, распознаёт HTTP-обмен и формирует спаны и метрики для Collector. Языковой агент также может помогать с переносом контекста и собирать часть метрик JVM. Здесь показана его роль в наблюдении TLS.

## Источники

- [Grafana Beyla. Динамическое подключение и функции Java-агента](https://grafana.com/docs/beyla/latest/configure/language-agents/)
- [Документация JVM. Premain-Class, Agent-Class и точки входа](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html#starting-an-agent)
- [OBI. Повторная трансформация классов при динамическом подключении](https://github.com/open-telemetry/opentelemetry-ebpf-instrumentation/blob/main/devdocs/java-agent-design.md#implementation-and-validation)
- [Beyla и OpenTelemetry eBPF Instrumentation. Общая реализация](https://grafana.com/docs/beyla/latest/beyla-and-obi/)
- [Исходники OBI. Java-агент, SSLEngine, связь с сокетом и передача через ioctl](https://github.com/open-telemetry/opentelemetry-ebpf-instrumentation/tree/main/pkg/internal/java)
- [Oracle. Java Secure Socket Extension и SSLEngine](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html)

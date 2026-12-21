---
role: "Инъекция OpenTelemetry Java Agent и Collector sidecar через Kubernetes Operator"
slide: "10"
section: "Подключение"
show_section: false
duration_seconds: 105
message: "OpenTelemetry Operator через admission webhook изменяет PodSpec при создании Pod: добавляет init-контейнер и общий том с Java Agent, выставляет переменные приложения и при отдельной аннотации добавляет Collector sidecar."
---

# Как внедрить Java Agent в Kubernetes

## Резюме

OpenTelemetry Operator изменяет конфигурацию Pod до его запуска. Init-контейнер записывает JAR агента в общий том. JVM загружает агент из этого тома благодаря `JAVA_TOOL_OPTIONS`. Operator передаёт настройки OpenTelemetry через переменные окружения контейнера приложения и может добавить Collector sidecar.

## Слайд

![Deployment задаёт аннотации инструментации. Kubernetes API server вызывает OpenTelemetry Operator через admission webhook и применяет JSON Patch. В Pod init-контейнер копирует JAR агента в общий том, который монтируется в контейнер приложения. Показаны JAVA_TOOL_OPTIONS, имя сервиса и ресурсные атрибуты. Контейнер приложения отправляет телеметрию в OpenTelemetry Collector.](./10-operator.drawio.png)

## Заметки докладчика

1. В шаблоне Pod Deployment указываем две аннотации. `instrumentation.opentelemetry.io/inject-java: "true"` включает автоинструментацию Java, `sidecar.opentelemetry.io/inject: "true"` включает отдельный контейнер Collector. В примере в namespace создан по одному ресурсу `Instrumentation` и `OpenTelemetryCollector` с `spec.mode: sidecar`. Можно указать имя конкретного CR в аннотации.
2. При создании Pod Kubernetes API server передаёт его описание в mutating admission webhook OpenTelemetry Operator. Webhook читает конфигурацию из CR и возвращает JSON Patch. API server применяет patch до сохранения PodSpec.
3. Operator добавляет `initContainers`, том `emptyDir` и `volumeMounts` приложения. Init-контейнер из образа Java-инструментации копирует `/javaagent.jar` в общий том и завершается. Контейнер приложения монтирует этот том по пути `/otel-auto-instrumentation-java`.
4. Operator добавляет в `containers[].env` переменную `JAVA_TOOL_OPTIONS=-javaagent:/otel-auto-instrumentation-java/javaagent.jar`. JVM считывает её при запуске. Настройки `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_PROTOCOL`, `OTEL_SERVICE_NAME`, `OTEL_RESOURCE_ATTRIBUTES` определяют экспорт, имя сервиса и ресурсные атрибуты. Атрибуты Kubernetes могут рассчитываться из метаданных Pod, дополнительные атрибуты задаются в Instrumentation CR или аннотациях.
5. Operator добавляет контейнер Collector sidecar на основании отдельной аннотации и CR. В этом варианте агент отправляет OTLP/HTTP на `http://localhost:4318`, указанный в Instrumentation CR. Collector принимает сигналы через OTLP HTTP receiver на порту 4318 и далее экспортирует их в настроенные получатели. Контейнеры одного Pod используют общее сетевое пространство имён.

Для примера используется стандартный общий том emptyDir. Init-контейнер запускается до приложения. Collector sidecar работает рядом с приложением в течение жизни Pod. При добавлении аннотаций к Deployment потребуется создание новых Pod. Если Collector уже развёрнут отдельным сервисом, можно направить экспорт агента в его адрес и использовать только инъекцию Java.

## Источники

- [OpenTelemetry Operator. Инъекция автоинструментации и ресурсные атрибуты](https://opentelemetry.io/docs/platforms/kubernetes/operator/automatic/)
- [OpenTelemetry Operator. Подключение Collector sidecar](https://github.com/open-telemetry/opentelemetry-operator/blob/main/docs/collector/sidecar-injection.md)
- [OpenTelemetry Operator. Диагностика автоинструментации](https://opentelemetry.io/docs/platforms/kubernetes/operator/troubleshooting/automatic/)
- [Grafana Labs. Доставка Java Agent через init container и JAVA_TOOL_OPTIONS](https://grafana.com/blog/demystifying-the-opentelemetry-operator-observing-kubernetes-applications-without-writing-code/)

# Kubernetes-метрики: Datadog, Dynatrace, New Relic и Splunk

**Дата:** 2026-10-22

## Что именно сравниваем

«Лейбл метрики» у четырёх платформ означает разные вещи. Datadog называет метаданные *тегами*, Splunk — *измерениями* и атрибутами OpenTelemetry, Dynatrace — *измерениями* и полями сущностей. New Relic использует *атрибуты*, причём имена полей штатной Kubernetes-интеграции и данных OpenTelemetry различаются.

Поэтому одинаковое имя поля нельзя ожидать от всех источников. Нельзя также считать, что каждый атрибут есть у каждой метрики: набор зависит от объекта Kubernetes, способа сбора и настроек обогащения. Для Sage полезнее сравнивать **смысл и область действия поля**, а затем приводить его к единому контракту.

## 1. Атрибуты Kubernetes

| Смысл | Datadog | Dynatrace | New Relic | Splunk Observability Cloud |
| --- | --- | --- | --- | --- |
| Кластер | `kube_cluster_name` | `k8s.cluster.name`, идентификатор сущности `dt.entity.kubernetes_cluster` | `clusterName` в штатных `K8s*Sample`; `k8s.cluster.name` в OpenTelemetry | `k8s.cluster.name` |
| Пространство имён | `kube_namespace` | `k8s.namespace.name` | `namespaceName` в штатной интеграции; `k8s.namespace.name` в OpenTelemetry | `k8s.namespace.name` |
| Узел | `kube_node` | `k8s.node.name` и поля сущности узла | `nodeName` в штатной интеграции; `k8s.node.name` в OpenTelemetry | `k8s.node.name` |
| Pod | `pod_name` | `k8s.pod.name` | `podName` в штатной интеграции; `k8s.pod.name` в OpenTelemetry | `k8s.pod.name` |
| UID Pod | Не следует считать обязательным тегом любой метрики | `k8s.pod.uid` присутствует в обогащённых данных, в том числе журналах | Зависит от источника и схемы данных | `k8s.pod.uid` извлекается процессором Kubernetes Attributes по умолчанию |
| Workload | Например, `kube_deployment`, `kube_daemon_set`, `kube_job`; набор зависит от объекта | `k8s.workload.name`, `k8s.workload.kind` в соответствующих данных Grail | Например, `deploymentName` и атрибуты отдельных типов `K8s*Sample` | Например, `k8s.deployment.name`; набор зависит от приёмника и обогащения |
| Контейнер | `container_id`, имя контейнера и другие теги с учётом настроенной кардинальности | `k8s.container.name` и идентификаторы сущностей в соответствующих сигналах | `containerName` в штатной интеграции; атрибуты OpenTelemetry в OTel-потоке | `container.id`, `k8s.container.name`, когда их удалось определить |
| Сервис и выпуск приложения | `env`, `service`, `version` при Unified Service Tagging | Поля сервиса и выпуска зависят от сигнала и режима мониторинга | Атрибуты APM или OpenTelemetry, в том числе `service.name` | `service.name`; окружение и версия зависят от инструментирования |

Datadog автоматически добавляет часть Kubernetes-тегов и позволяет извлекать дополнительные теги из меток и аннотаций. Их состав зависит от настройки кардинальности. Метки Deployment не переходят автоматически на журналы дочерних Pod: если тег нужен на уровне Pod, правило извлечения надо настроить для Pod. [Теги Kubernetes в Datadog](https://docs.datadoghq.com/containers/kubernetes/tag/), [Kubernetes Explorer](https://docs.datadoghq.com/containers/monitoring/kubernetes_explorer/).

Dynatrace сочетает поля Kubernetes с идентификаторами собственных сущностей. При чтении метрик важно различать Classic Metrics и Grail: для них документация описывает разные ключи метрик и способы запроса измерений. [Встроенные метрики Grail](https://docs.dynatrace.com/docs/analyze-explore-automate/metrics/built-in-metrics-on-grail), [переход Kubernetes-метрик на Grail](https://docs.dynatrace.com/docs/analyze-explore-automate/metrics/upgrade/kubernetes-metric-migration).

У New Relic штатная интеграция пишет данные в события вроде `K8sPodSample` и `K8sContainerSample`. Например, в них используется `clusterName`. Для APM связь с Kubernetes может опираться на поля вида `k8s.clusterName`, а при сборе через OpenTelemetry — на `k8s.cluster.name`. Это три схемы, которые нельзя смешивать без явного преобразования. [Данные Kubernetes в New Relic](https://docs.newrelic.com/docs/kubernetes-pixie/kubernetes-integration/understand-use-data/find-use-your-kubernetes-data/), [страница Kubernetes в APM](https://docs.newrelic.com/docs/apm/apm-ui-pages/monitoring/kubernetes-summary-page/).

Splunk использует атрибуты OpenTelemetry как измерения метрик и поля других сигналов. Процессор Kubernetes Attributes по умолчанию извлекает, среди прочего, `k8s.namespace.name`, `k8s.pod.name`, `k8s.pod.uid`, `k8s.deployment.name` и `k8s.node.name`. [Процессор Kubernetes Attributes в Splunk](https://help.splunk.com/en/splunk-observability-cloud/manage-data/splunk-distribution-of-the-opentelemetry-collector/get-started-with-the-splunk-distribution-of-the-opentelemetry-collector/collector-components/processors/kubernetes-attributes-processor).

## 2. Как собирают метрики

| Платформа | Компоненты в кластере | Откуда берут данные | Что настраивают отдельно |
| --- | --- | --- | --- |
| **Datadog** | Node Agent на узлах и Cluster Agent для задач уровня кластера | Kubelet и локальные данные узла; Kubernetes API и данные состояния объектов через кластерные проверки | Извлечение пользовательских меток, правила кардинальности, журналы, трассировки и дополнительные интеграции |
| **Dynatrace** | Dynatrace Operator управляет развёртыванием; ActiveGate наблюдает Kubernetes API; OneAgent собирает данные узлов и приложений согласно выбранному режиму | Kubernetes API даёт объекты и связи; OneAgent — метрики хоста, контейнеров, процессов и приложений там, где включён | Режим мониторинга, внедрение в приложения, дополнительные источники метрик и журналы |
| **New Relic** | Штатная интеграция включает `nrk8s-ksm`, `nrk8s-kubelet` и компонент наблюдения control plane; пакет `nri-bundle` объединяет сопутствующие чарты | `kube-state-metrics` даёт состояние объектов; Kubelet — потребление ресурсов Pod и контейнеров; компоненты control plane — свои метрики | Kubernetes-события, Prometheus-метрики приложений, журналы и внедрение метаданных в APM |
| **Splunk** | Helm-чарт Splunk Distribution of OpenTelemetry Collector: агент как DaemonSet, приёмник данных кластера и необязательный gateway | Приёмники Collector собирают метрики Kubelet, узлов и объектов кластера; процессоры добавляют метаданные; экспортёры отправляют данные в Splunk | Состав приёмников и экспортёров, сбор журналов и событий, правила обогащения |

Источники: [Datadog Cluster Agent](https://docs.datadoghq.com/containers/cluster_agent/), [Kubernetes API Monitoring в Dynatrace](https://docs.dynatrace.com/docs/ingest-from/setup-on-k8s/guides/deployment-and-configuration/monitoring-and-instrumentation/k8s-api-monitoring), [компоненты интеграции New Relic](https://docs.newrelic.com/docs/kubernetes-pixie/kubernetes-integration/get-started/kubernetes-components/), [архитектура Helm-чарта Splunk](https://help.splunk.com/en/splunk-observability-cloud/manage-data/splunk-distribution-of-the-opentelemetry-collector/get-started-with-the-splunk-distribution-of-the-opentelemetry-collector/collector-for-kubernetes/helm-components).

**Что проверить при сравнении числа метрик.** Получить значение от Kubelet и отправить его в платформу — разные шаги. Например, документация Splunk отдельно показывает, какие метрики проходят через стандартный конвейер и какие после обработки не экспортируются. Сравнивать каталоги приёмников без проверки итогового экспорта некорректно. [Список стандартных Kubernetes-метрик Splunk](https://help.splunk.com/en/splunk-observability-cloud/manage-data/splunk-distribution-of-the-opentelemetry-collector/get-started-with-the-splunk-distribution-of-the-opentelemetry-collector/collector-for-kubernetes/default-kubernetes-metrics).

## 3. Как связывают метрики с другими сигналами

| Платформа | Основной механизм | Что нужно для надёжной связи |
| --- | --- | --- |
| **Datadog** | Общие теги `env`, `service`, `version` связывают метрики, трассировки, журналы и контейнерные данные. Идентификаторы трассы и span связывают запись журнала с запросом. | Одинаковые значения тегов во всех нужных сигналах; настройка Unified Service Tagging и передачи идентификаторов трасс в журналы. |
| **Dynatrace** | Kubernetes API даёт топологию объектов; Dynatrace связывает её с сущностями приложения. Kubernetes-метаданные добавляются к сигналам, журналы можно обогатить `dt.trace_id` и `dt.span_id`. | Согласованные идентификаторы Kubernetes-сущностей, включённое обогащение и режим мониторинга, который собирает нужные сигналы. |
| **New Relic** | Внедрение Kubernetes-метаданных добавляет контекст к APM и распределённым трассировкам. Для приложений OpenTelemetry ту же задачу решает процессор `k8sattributes`. | В штатном APM-сценарии — поля `k8s.clusterName`, `k8s.namespaceName`, `k8s.deploymentName`; в OTel-сценарии — соответствующие поля `k8s.*`. |
| **Splunk** | Related Content переходит между APM, инфраструктурой и журналами по общим атрибутам Kubernetes, `service.name`, `trace_id` и `span_id`. | Совпадающие имена и значения полей. Для перехода к конкретному Pod нужны как минимум кластер и имя Pod: имя Pod само по себе не уникально между кластерами. |

Источники: [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/), [связь журналов и трасс в Datadog](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/), [обогащение Kubernetes-данных в Dynatrace](https://docs.dynatrace.com/docs/ingest-from/setup-on-k8s/guides/metadata-automation/k8s-metadata-telemetry-enrichment), [связь журналов и трасс в Dynatrace](https://docs.dynatrace.com/docs/analyze-explore-automate/logs/lma-log-enrichment), [Kubernetes и APM в New Relic](https://docs.newrelic.com/docs/apm/apm-ui-pages/monitoring/kubernetes-summary-page/), [Related Content в Splunk](https://help.splunk.com/en/splunk-observability-cloud/data-tools/related-content).

Корреляция здесь не означает, что идентификатор трассы надо добавлять к каждой временной серии. Связь «метрика — Pod — сервис — трасса — журнал» строится через общую идентичность ресурса, отношения между сущностями и время наблюдения. `trace_id` и `span_id` нужны прежде всего для перехода между трассой и конкретной записью журнала.

## 4. Предлагаемый контракт для Sage

Это **предложение для Sage**, а не утверждение о том, что Sage уже хранит данные именно так. В качестве внешней схемы удобно взять имена ресурсов OpenTelemetry и сохранять исходные поля вендора для диагностики преобразования. [Соглашения OpenTelemetry для Kubernetes-ресурсов](https://opentelemetry.io/docs/specs/semconv/resource/k8s/), [соглашения для Kubernetes-метрик](https://opentelemetry.io/docs/specs/semconv/system/k8s-metrics/).

| Область | Поля Sage | Правило |
| --- | --- | --- |
| Кластер | `k8s.cluster.name`; по возможности `k8s.cluster.uid` | Каждая Kubernetes-метрика должна указывать кластер. UID надёжнее имени при переименовании и повторном создании кластера. |
| Пространство имён | `k8s.namespace.name` | Обязательно для объектов, ограниченных пространством имён. |
| Pod | `k8s.pod.name`, `k8s.pod.uid` | Для метрик Pod и контейнера сохранять оба поля. UID служит идентификатором; имя удобно человеку. |
| Узел | `k8s.node.name` | Требовать для метрик узла; добавлять к данным Pod, когда источник знает узел. |
| Workload | `k8s.workload.name`, `k8s.workload.kind` либо конкретные атрибуты типа `k8s.deployment.name` | Сохранять тип и имя контроллера. Не выводить Deployment только из похожего имени Pod. |
| Контейнер | `k8s.container.name`; при наличии `container.id` | Имя определяет контейнер внутри Pod; ID позволяет различать экземпляры после перезапуска. |
| Приложение | `service.name`, при необходимости `service.namespace`, `service.version`, `deployment.environment.name` | Использовать для связи с приложением, если они известны. Не выдумывать `service.name` из имени Pod без явного правила. |
| Происхождение | Идентификатор источника и исходное имя поля | Хранить, откуда пришла метрика и каким правилом преобразована. Это помогает разбирать спорные соответствия. |

### Правила преобразования

| Вход | Пример преобразования в Sage |
| --- | --- |
| Datadog | `kube_cluster_name` → `k8s.cluster.name`; `kube_namespace` → `k8s.namespace.name`; `pod_name` → `k8s.pod.name`; `kube_deployment` → `k8s.deployment.name`. |
| Dynatrace | Поля `k8s.*` сохранять; идентификаторы `dt.entity.*` удерживать как ссылки на сущности Dynatrace. |
| New Relic, штатная интеграция | `clusterName` → `k8s.cluster.name`; `namespaceName` → `k8s.namespace.name`; `podName` → `k8s.pod.name`; `deploymentName` → `k8s.deployment.name`. |
| New Relic, OpenTelemetry | Поля `k8s.*` сохранять; не применять к ним повторно правила для `K8s*Sample`. |
| Splunk | Поля `k8s.*` сохранять; проверять, какие измерения действительно присутствуют у экспортированной серии. |

Если источник не даёт UID Pod, Sage может связать данные по кластеру, пространству имён, имени Pod и времени его существования. Такую связь следует помечать как менее точную. Kubernetes допускает повторное использование имени объекта; UID отличает экземпляры. [Идентичность объектов Kubernetes в OpenTelemetry](https://opentelemetry.io/docs/specs/semconv/resource/k8s/).

### Правила связи сигналов

1. Приводить метрики, журналы и span к одним и тем же атрибутам Kubernetes **до** построения ссылок между ними.
2. Связывать Pod прежде всего по UID и кластеру. Если UID отсутствует, использовать кластер, пространство имён, имя Pod и ограниченный интервал времени. Одного `pod.name` недостаточно.
3. Связывать сервис с Pod по метаданным развёртывания и времени: за одним сервисом могут стоять несколько Pod, а состав Pod меняется.
4. Сохранять `trace_id` и `span_id` в журналах для перехода к запросу. Не превращать их в измерения инфраструктурных метрик.
5. Извлекать пользовательские метки и аннотации по разрешённому списку. Иначе число временных рядов растёт вместе с количеством уникальных значений. Datadog прямо связывает настройку кардинальности тегов с числом отправляемых метрик; в Splunk набор измерений участвует в определении временного ряда. [Кардинальность тегов Datadog](https://docs.datadoghq.com/containers/kubernetes/tag/), [измерения Splunk](https://help.splunk.com/en/splunk-observability-cloud/manage-data/metrics-metadata-and-events/metrics-events-and-metadata/get-started-with-metadata).

Минимальная проверка контракта: создать в тестовых данных два кластера с одинаковым именем Pod, затем пересоздать Pod с тем же именем в одном кластере. Sage должен показывать три разные сущности и связывать каждую метрику, трассу и запись журнала только с нужным экземпляром.

## 5. Выводы для Sage

1. **Нормализовать на входе.** Вендорские имена полезны для импорта, но запросы Sage должны работать с единой схемой Kubernetes-атрибутов.
2. **Разделить имя и идентичность.** Имя удобно для поиска; UID Pod и кластера точнее для связи сигналов. Если UID не пришёл, учитывать время жизни объекта.
3. **Не обещать одинаковый набор полей у всех метрик.** Состав зависит от уровня объекта и конвейера сбора. Контракт должен задавать обязательные поля отдельно для метрик кластера, узла, Pod и контейнера.
4. **Проверять конечный поток.** Наличие приёмника или атрибута в конфигурации ещё не доказывает, что нужная серия дошла до хранилища.
5. **Связывать сигналы через ресурс и время.** Для перехода от инфраструктурной метрики к трассе сначала находить Pod и сервис, затем трассы этого сервиса в нужном интервале. Для перехода от журнала к трассе использовать её идентификатор.
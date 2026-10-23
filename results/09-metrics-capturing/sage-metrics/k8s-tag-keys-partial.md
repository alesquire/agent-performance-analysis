# Ключи тегов Kubernetes — выборочная проверка

Этот файл сохранён как история выборочной проверки. Полный обход всех 76 метрик завершён; актуальные результаты находятся в `k8s-metric-tags.md`, `k8s-metric-tags.csv` и `k8s-metric-tags.json`. У этих 76 метрик 48 уникальных ключей; ещё один ключ `runtime` подтверждён отдельно у `container.cpu.usage`.

Источник: Datadog Metrics Summary, 22 октября 2026, Past 4 Hours. Сохранены только ключи, без значений. Обход выборочный: базовая метрика каждой группы, дополнительно состояния, ошибки, requests/limits. Полнота по всем 76 найденным метрикам не заявляется.

Итог: 49 уникальных ключей из 44 полностью прочитанных метрик (41 из текущей выборки Kubernetes/CoreDNS и 3 ранее прочитанные метрики container/system и перезапусков). Общий список без повторов: `k8s-tag-keys.txt`. Выборочная проверка завершена; следующие промежуточные числа показывают, как список пополнялся.

Ключ `runtime` подтверждён у `container.cpu.usage`; в 41 метрике текущей выборки встретились остальные 48 ключей. Список объединяет теги на уровне узла, pod, контейнера и отдельных интеграций; наличие ключа в карточке не означает, что он заполнен у каждого временного ряда.

## kubernetes.containers.restarts

Все 33 ключа прочитаны на трёх страницах Tags; число совпадает со счётчиком интерфейса.

```text
cluster_name
env
git.commit.sha
git.repository_url
host
image_id
image_name
image_tag
kube_app_component
kube_app_instance
kube_app_managed_by
kube_app_name
kube_app_part_of
kube_app_version
kube_cluster_name
kube_container_name
kube_daemon_set
kube_deployment
kube_job
kube_namespace
kube_ownerref_kind
kube_ownerref_name
kube_priority_class
kube_qos
kube_replica_set
kube_service
kube_stateful_set
persistentvolumeclaim
pod_name
pod_phase
service
short_image
version
```

## container.cpu.usage

Все 36 ключей прочитаны ранее в этой сессии на трёх страницах Tags.

```text
cluster_name
container_id
container_name
display_container_name
env
git.commit.sha
git.repository_url
host
image_id
image_name
image_tag
kube_app_component
kube_app_instance
kube_app_managed_by
kube_app_name
kube_app_part_of
kube_app_version
kube_cluster_name
kube_container_name
kube_daemon_set
kube_deployment
kube_namespace
kube_ownerref_kind
kube_ownerref_name
kube_priority_class
kube_qos
kube_replica_set
kube_service
kube_stateful_set
persistentvolumeclaim
pod_name
pod_phase
runtime
service
short_image
version
```

## system.cpu.user

Все 4 ключа прочитаны ранее в этой сессии.

```text
cluster_name
env
host
kube_cluster_name
```

В первых трёх полностью прочитанных метриках суммарно 37 уникальных ключей. Это нижняя граница, а не полный список для кластера. Ключи из container.cpu.usage и kubernetes.containers.restarts различаются: у перезапусков дополнительно есть kube_job; у CPU контейнера — container_id, container_name, display_container_name, runtime.

## kubernetes.containers.last_state.terminated

Все 29 ключей прочитаны на двух страницах Tags; число совпадает со счётчиком интерфейса. Новый ключ относительно первых трёх метрик — `reason`; общий подтверждённый список теперь содержит 38 уникальных ключей.

```text
cluster_name
env
git.commit.sha
git.repository_url
host
image_id
image_name
image_tag
kube_app_component
kube_app_instance
kube_app_name
kube_app_part_of
kube_app_version
kube_cluster_name
kube_container_name
kube_deployment
kube_job
kube_namespace
kube_ownerref_kind
kube_ownerref_name
kube_qos
kube_replica_set
kube_service
pod_name
pod_phase
reason
service
short_image
version
```

## kubernetes.apiserver.certificate.expiration.count

Все 5 ключей прочитаны; число совпадает со счётчиком интерфейса. Новый ключ — `upper_bound`. Итого для пяти полностью прочитанных метрик подтверждены 39 уникальных ключей.

```text
cluster_name
env
host
kube_cluster_name
upper_bound
```

## kubernetes.containers.running

Все 30 ключей прочитаны на двух страницах Tags; число совпадает со счётчиком интерфейса.

```text
cluster_name
env
git.commit.sha
git.repository_url
host
image_id
image_name
image_tag
kube_app_component
kube_app_instance
kube_app_managed_by
kube_app_name
kube_app_part_of
kube_app_version
kube_cluster_name
kube_container_name
kube_daemon_set
kube_deployment
kube_namespace
kube_ownerref_kind
kube_priority_class
kube_qos
kube_replica_set
kube_service
kube_stateful_set
persistentvolumeclaim
pod_phase
service
short_image
version
```

## kubernetes.containers.state.terminated

Все 29 ключей прочитаны и сверены со счётчиком. Набор полностью совпадает с приведённым выше набором `kubernetes.containers.last_state.terminated`.

## kubernetes.containers.state.waiting

Все 29 ключей прочитаны и сверены со счётчиком. Набор полностью совпадает с приведённым выше набором `kubernetes.containers.last_state.terminated`.

## kubernetes.cpu.cfs.periods

Все 25 ключей прочитаны на двух страницах Tags; число совпадает со счётчиком интерфейса.

```text
cluster_name
container_id
container_name
display_container_name
env
git.commit.sha
git.repository_url
host
image_id
image_name
image_tag
kube_cluster_name
kube_container_name
kube_deployment
kube_namespace
kube_ownerref_kind
kube_ownerref_name
kube_qos
kube_replica_set
kube_service
pod_name
pod_phase
service
short_image
version
```

## Другие полностью проверенные метрики CPU

Для каждой из следующих метрик прочитаны все 25 ключей и проверено совпадение со счётчиком. Каждый набор полностью совпал с набором `kubernetes.cpu.cfs.periods`, приведённым выше:

- `kubernetes.cpu.cfs.throttled.periods`
- `kubernetes.cpu.cfs.throttled.seconds`
- `kubernetes.cpu.limits`

## kubernetes.cpu.usage.total, kubernetes.cpu.system.total, kubernetes.cpu.load.10s.avg

У каждой метрики прочитаны все 35 ключей; наборы совпадают. Метрика usage.total проверена повторно, её полный список восстановлен.

```text
cluster_name,container_id,container_name,display_container_name,env,git.commit.sha,git.repository_url,host,image_id,image_name,image_tag,kube_app_component,kube_app_instance,kube_app_managed_by,kube_app_name,kube_app_part_of,kube_app_version,kube_cluster_name,kube_container_name,kube_daemon_set,kube_deployment,kube_namespace,kube_ownerref_kind,kube_ownerref_name,kube_priority_class,kube_qos,kube_replica_set,kube_service,kube_stateful_set,persistentvolumeclaim,pod_name,pod_phase,service,short_image,version
```

## kubernetes.cpu.requests

Все 31 ключ прочитаны и сверены со счётчиком.

```text
cluster_name,container_id,container_name,display_container_name,env,git.commit.sha,git.repository_url,host,image_id,image_name,image_tag,kube_app_component,kube_app_instance,kube_app_name,kube_app_part_of,kube_app_version,kube_cluster_name,kube_container_name,kube_deployment,kube_namespace,kube_ownerref_kind,kube_ownerref_name,kube_priority_class,kube_qos,kube_replica_set,kube_service,pod_name,pod_phase,service,short_image,version
```

## kubernetes.ephemeral_storage.usage

Все 25 ключей прочитаны и сверены со счётчиком.

```text
cluster_name,env,host,kube_app_component,kube_app_instance,kube_app_managed_by,kube_app_name,kube_app_part_of,kube_app_version,kube_cluster_name,kube_daemon_set,kube_deployment,kube_namespace,kube_ownerref_kind,kube_ownerref_name,kube_priority_class,kube_qos,kube_replica_set,kube_service,kube_stateful_set,persistentvolumeclaim,pod_name,pod_phase,service,version
```

## kubernetes.io.read_bytes

Все 36 ключей прочитаны. Набор совпадает с `kubernetes.cpu.usage.total` плюс ключ `device`. Общий подтверждённый список вырос до 40 ключей.

## kubernetes.kubelet.cpu.usage и kubernetes.kubelet.cpu_manager.pinning_errors_total

У каждой метрики прочитаны все 4 ключа: `cluster_name`, `env`, `host`, `kube_cluster_name`.

## Дополнительные проверенные группы

- `kubernetes.kubelet.pleg.discard_events`, `kubernetes.go_threads`: по 4 ключа, набор совпал с `kubernetes.kubelet.cpu.usage`.
- `kubernetes.kubelet.pod.start.duration.count`: 5 ключей, набор совпал с `kubernetes.apiserver.certificate.expiration.count`.
- `kubernetes.kubelet.runtime.errors`, `kubernetes.kubelet.runtime.operations`: по 5 ключей — `cluster_name`, `env`, `host`, `kube_cluster_name`, `operation_type`. Новый ключ `operation_type` увеличил общий список до 41.
- `kubernetes.memory.cache`, `kubernetes.memory.limits`, `kubernetes.kubelet.container.log_filesystem.used_bytes`: по 35 ключей, наборы совпали с `kubernetes.cpu.usage.total`.
- `kubernetes.memory.requests`: 31 ключ, набор совпал с `kubernetes.cpu.requests`.

## kubernetes.liveness_probe.failure.total

Все 31 ключ прочитаны и сверены со счётчиком.

```text
cluster_name,container_id,container_name,display_container_name,env,git.commit.sha,git.repository_url,host,image_id,image_name,image_tag,kube_app_component,kube_app_instance,kube_app_managed_by,kube_app_name,kube_app_part_of,kube_cluster_name,kube_container_name,kube_daemon_set,kube_deployment,kube_namespace,kube_ownerref_kind,kube_ownerref_name,kube_priority_class,kube_qos,kube_replica_set,kube_service,pod_name,pod_phase,service,short_image
```

## coredns.kubernetes.dns_programming_duration.count

Все 21 ключ прочитаны. Новые ключи — `dns-pod`, `service_kind`; общий подтверждённый список содержит 43 уникальных ключа.

```text
cluster_name,dns-pod,env,host,image_id,image_name,image_tag,kube_cluster_name,kube_container_name,kube_deployment,kube_namespace,kube_ownerref_kind,kube_priority_class,kube_qos,kube_replica_set,kube_service,pod_phase,service,service_kind,short_image,upper_bound
```

## kubernetes.network.rx_bytes

Все 27 ключей прочитаны. Новый ключ `interface` увеличил общий подтверждённый список до 44.

```text
cluster_name,env,host,interface,kube_app_component,kube_app_instance,kube_app_managed_by,kube_app_name,kube_app_part_of,kube_app_version,kube_cluster_name,kube_daemon_set,kube_deployment,kube_job,kube_namespace,kube_ownerref_kind,kube_ownerref_name,kube_priority_class,kube_qos,kube_replica_set,kube_service,kube_stateful_set,persistentvolumeclaim,pod_name,pod_phase,service,version
```

## kubernetes.node.filesystem.usage и kubernetes.pods.expired

У каждой метрики прочитаны все 4 ключа: `cluster_name`, `env`, `host`, `kube_cluster_name`.

## kubernetes.pods.running

Все 23 ключа прочитаны.

```text
cluster_name,env,host,kube_app_component,kube_app_instance,kube_app_managed_by,kube_app_name,kube_app_part_of,kube_app_version,kube_cluster_name,kube_daemon_set,kube_deployment,kube_namespace,kube_ownerref_kind,kube_priority_class,kube_qos,kube_replica_set,kube_service,kube_stateful_set,persistentvolumeclaim,pod_phase,service,version
```

## Ошибки сети и readiness-проба

- `kubernetes.network.rx_errors`: все 27 ключей прочитаны; набор совпал с `kubernetes.network.rx_bytes`.
- `kubernetes.readiness_probe.failure.total`: все 31 ключ прочитаны; набор совпал с `kubernetes.liveness_probe.failure.total`.

## kubernetes.rest.client.requests

Все 6 ключей: `cluster_name`, `code`, `env`, `host`, `kube_cluster_name`, `method`.

## kubernetes.slis.kubernetes_healthcheck

Все 5 ключей: `cluster_name`, `env`, `host`, `kube_cluster_name`, `sli_name`.

Ключи `code`, `method`, `sli_name` увеличили общий подтверждённый список до 47.

## Последние проверенные метрики

- `kubernetes.rest.client.latency.count`: все 6 ключей — `cluster_name`, `env`, `host`, `kube_cluster_name`, `upper_bound`, `verb`.
- `kubernetes.slis.kubernetes_healthchecks_total`: все 6 ключей — `cluster_name`, `env`, `host`, `kube_cluster_name`, `sli_name`, `status`.
- `kubernetes.startup_probe.success.total`: все 31 ключ прочитаны, набор совпал с `kubernetes.liveness_probe.failure.total`.
- `kubernetes.memory.usage`: все 35 ключей прочитаны, набор совпал с `kubernetes.cpu.usage.total`.
- `kubernetes.node.image.filesystem.usage`: все 4 ключа — `cluster_name`, `env`, `host`, `kube_cluster_name`.

Последние новые ключи — `verb` и `status`. Итого 49 ключей с учётом ранее проверенного `runtime`.

## Границы проверки

Для групп containers, CPU, memory, ephemeral storage, IO, Go, kubelet, network, node filesystem, pods, probes, REST, SLI и CoreDNS прочитаны выбранные карточки целиком и сверены числа ключей. Для kubelet отдельно проверены CPU manager, PLEG, запуск pod, log filesystem и runtime errors/operations. API server представлен метрикой срока сертификата.

Остальные метрики из первоначального списка намеренно не обходились согласно согласованной выборочной стратегии. Отсутствие ключа в итоговом списке не доказывает его отсутствия в непроверенных метриках или за другим периодом. Данные `kubernetes_state.*` и иных интеграций, не попавших в поиск `kubernetes.`, отдельно не исследовались.

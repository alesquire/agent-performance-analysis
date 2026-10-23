# Теги каждой метрики JVM в Datadog

Проверено 23 октября 2026 в Metrics Summary, поиск `jvm`, период **Past 1 Week**, аккаунт `quick-fox-enkavcnktu`.

Прочитаны таблицы Tags всех **28 метрик**. У каждой число уникальных ключей сверено со счётчиком интерфейса. Сохранены только ключи, без значений.

Всего **11 уникальных ключей**. У 14 метрик по 10 ключей, у остальных 14 по 11: дополнительный ключ `name` есть у метрик буферов и GC. Ключ `runtime-id` записан с дефисом, как в Datadog.

## Уникальные ключи

```text
cluster_name
env
host
instance
jmx_domain
kube_cluster_name
name
runtime-id
service
type
version
```

## Ключи каждой метрики

| Метрика | Число ключей | Ключи |
|---|---:|---|
| `jvm.buffer_pool.direct.capacity` | 11 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.buffer_pool.direct.count` | 11 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.buffer_pool.direct.used` | 11 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.buffer_pool.mapped.capacity` | 11 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.buffer_pool.mapped.count` | 11 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.buffer_pool.mapped.used` | 11 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.cpu_load.process` | 10 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.cpu_load.system` | 10 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.gc.eden_size` | 11 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.gc.major_collection_count` | 11 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.gc.major_collection_time` | 11 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.gc.metaspace_size` | 11 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.gc.minor_collection_count` | 11 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.gc.minor_collection_time` | 11 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.gc.old_gen_size` | 11 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.gc.survivor_size` | 11 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.heap_memory` | 10 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.heap_memory_committed` | 10 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.heap_memory_init` | 10 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.heap_memory_max` | 10 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.loaded_classes` | 10 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.non_heap_memory` | 10 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.non_heap_memory_committed` | 10 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.non_heap_memory_init` | 10 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.non_heap_memory_max` | 10 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.os.open_file_descriptors` | 10 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.thread_count` | 10 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `runtime-id`, `service`, `type`, `version` |
| `jvm.unloaded_classes` | 10 | `cluster_name`, `env`, `host`, `instance`, `jmx_domain`, `kube_cluster_name`, `runtime-id`, `service`, `type`, `version` |

Список относится к указанному периоду и набору метрик. Значения тегов и временные ряды не выгружались.

# Метрики Java и Go в Datadog

Проверено 23 октября 2026 в Metrics Summary, аккаунт `quick-fox-enkavcnktu`.

## Результаты по периодам

| Период | Проверка | Результат |
|---|---|---|
| Последние 4 часа | `java`, `jvm`, `go`, `runtime` | При первоначальной проверке 0 результатов |
| Последняя неделя | Без фильтра | 1 317 метрик |
| Последняя неделя | `jvm` | 28 метрик, полный список ниже |
| Последняя неделя | `runtime` | 59 результатов, включая метрики Node.js, Kubernetes и Datadog Operator; это не число runtime-метрик приложений |
| Последняя неделя | `runtime.go` | После запуска Go-приложения найдены 94 метрики; у каждой проверены все 27 ключей тегов |
| Последние сутки | JVM и Go | Не проверено |
| Последние две недели | JVM и Go | Не проверено |

Пустой результат за четыре часа не означает отсутствия runtime-метрик в лаборатории: за неделю найдены метрики JVM и Node.js. Текущий поток данных и время последней точки не проверены. Поле First Submitted у найденных метрик JVM показывало «17 hours ago»; это время первого поступления, а не последней точки.

## Java / JVM: 28 метрик за неделю

Источник: https://app.datadoghq.com/metric/summary?filter=jvm&window=604800

```text
jvm.buffer_pool.direct.capacity
jvm.buffer_pool.direct.count
jvm.buffer_pool.direct.used
jvm.buffer_pool.mapped.capacity
jvm.buffer_pool.mapped.count
jvm.buffer_pool.mapped.used
jvm.cpu_load.process
jvm.cpu_load.system
jvm.gc.eden_size
jvm.gc.major_collection_count
jvm.gc.major_collection_time
jvm.gc.metaspace_size
jvm.gc.minor_collection_count
jvm.gc.minor_collection_time
jvm.gc.old_gen_size
jvm.gc.survivor_size
jvm.heap_memory
jvm.heap_memory_committed
jvm.heap_memory_init
jvm.heap_memory_max
jvm.loaded_classes
jvm.non_heap_memory
jvm.non_heap_memory_committed
jvm.non_heap_memory_init
jvm.non_heap_memory_max
jvm.os.open_file_descriptors
jvm.thread_count
jvm.unloaded_classes
```

## Что осталось собрать

- Периоды сутки и две недели не проверены. Go за неделю: 94 метрики, сбор завершён.
- JVM: ключи Tags всех 28 метрик собраны в [jvm-metric-tags.md](jvm-metric-tags.md); также сохранены CSV и JSON. Go: все 94 метрики и ключи тегов собраны в [go-metric-tags.md](go-metric-tags.md), CSV и JSON.

Проверка прерывалась при смене активной вкладки Chrome. Go: найдены 94 метрики и прочитаны теги каждой. Ключи тегов JVM собраны для всех 28 метрик.

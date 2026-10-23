# Метрики Kubernetes в Datadog

Дата проверки: 22 октября 2026. Источник: Metrics Summary, поиск `kubernetes.`, период Past 4 Hours.

Найдено 76 метрик: 74 с префиксом `kubernetes.` и 2 CoreDNS. Ниже названия, прочитанные с обеих страниц интерфейса. Теги пока не собраны: карточка `kubernetes.cpu.usage.total` остаётся в состоянии Loading. Этот файл не является завершённым каталогом тегов.

```text
coredns.kubernetes.dns_programming_duration.count
coredns.kubernetes.dns_programming_duration.sum
kubernetes.apiserver.certificate.expiration.count
kubernetes.apiserver.certificate.expiration.sum
kubernetes.containers.last_state.terminated
kubernetes.containers.restarts
kubernetes.containers.running
kubernetes.containers.state.terminated
kubernetes.containers.state.waiting
kubernetes.cpu.cfs.periods
kubernetes.cpu.cfs.throttled.periods
kubernetes.cpu.cfs.throttled.seconds
kubernetes.cpu.limits
kubernetes.cpu.load.10s.avg
kubernetes.cpu.requests
kubernetes.cpu.system.total
kubernetes.cpu.usage.total
kubernetes.cpu.user.total
kubernetes.ephemeral_storage.usage
kubernetes.go_goroutines
kubernetes.go_threads
kubernetes.io.read_bytes
kubernetes.io.write_bytes
kubernetes.kubelet.container.log_filesystem.used_bytes
kubernetes.kubelet.cpu.usage
kubernetes.kubelet.cpu_manager.pinning_errors_total
kubernetes.kubelet.cpu_manager.pinning_requests_total
kubernetes.kubelet.memory.rss
kubernetes.kubelet.memory.usage
kubernetes.kubelet.pleg.discard_events
kubernetes.kubelet.pleg.last_seen
kubernetes.kubelet.pleg.relist_duration.count
kubernetes.kubelet.pleg.relist_duration.sum
kubernetes.kubelet.pleg.relist_interval.count
kubernetes.kubelet.pleg.relist_interval.sum
kubernetes.kubelet.pod.start.duration.count
kubernetes.kubelet.pod.start.duration.sum
kubernetes.kubelet.pod.worker.duration.count
kubernetes.kubelet.pod.worker.duration.sum
kubernetes.kubelet.pod.worker.start.duration.count
kubernetes.kubelet.pod.worker.start.duration.sum
kubernetes.kubelet.runtime.errors
kubernetes.kubelet.runtime.operations
kubernetes.kubelet.runtime.operations.duration.count
kubernetes.kubelet.runtime.operations.duration.sum
kubernetes.liveness_probe.failure.total
kubernetes.liveness_probe.success.total
kubernetes.memory.cache
kubernetes.memory.limits
kubernetes.memory.requests
kubernetes.memory.rss
kubernetes.memory.sw_limit
kubernetes.memory.swap
kubernetes.memory.usage
kubernetes.memory.usage_pct
kubernetes.memory.working_set
kubernetes.network.rx_bytes
kubernetes.network.rx_dropped
kubernetes.network.rx_errors
kubernetes.network.tx_bytes
kubernetes.network.tx_dropped
kubernetes.network.tx_errors
kubernetes.node.filesystem.usage
kubernetes.node.filesystem.usage_pct
kubernetes.node.image.filesystem.usage
kubernetes.node.image.filesystem.usage_pct
kubernetes.pods.expired
kubernetes.pods.running
kubernetes.readiness_probe.failure.total
kubernetes.readiness_probe.success.total
kubernetes.rest.client.latency.count
kubernetes.rest.client.latency.sum
kubernetes.rest.client.requests
kubernetes.slis.kubernetes_healthcheck
kubernetes.slis.kubernetes_healthchecks_total
kubernetes.startup_probe.success.total
```

Область этого списка: результаты поиска по имени `kubernetes.`. Метрики `container.*`, `containerd.*`, `system.*` и другие метрики кластера, не содержащие `kubernetes.`, сюда не включены.

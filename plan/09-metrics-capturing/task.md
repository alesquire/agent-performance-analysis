### Context
In this task we should focus on metrics capturing. Our target architecture will be VictoriaMetrics + OTEL. 
From VictoriaMetrics we'll take VMAgent, VMInsert, VMStore and VMSelect. And we'll work with VM using Prometheus protocol. 

We need to extend our Java test application with everything related to a metrics capturing. OTEL agents should start exposing metrics, these metrics should be scraped via VMAgent and stored to VM. We should focus on:
* Understand which metrics are captured and how these metrics are described by OTEL semconv standard (1.44 or similar)
* Understand the performance impact of metrics capturing and split this impact on parts as we did for traces. Compare it for agent and native modes
* For GoLang we should compare two means of metrics capturing-via a library and via eBPF. I have a guess that eBPF could be useful, if is used for both traces and metrics capturing at a time as if we already read core signals for tracing- it wolud be easier to capture metrics out of them. 
* Again, it is important to compare metrics produced by agent and eBPF in terms of their contracts. 
* We should compare metrics capturing via gent + vmagent versus eBPF if eBPF can replace VMagent, otherwise we should prove that VMAgent is an essential item and is not replaced with eBPF.
* If there are already some embedded metrics capturing in the sample application (Micrometer)- they should be removed from code base. But we can make a comparison of agent, native and Micrometer modes

We'll start from the survey step-try to capture all the low-hanging fruits, then analyze the results and decide where to go next.
Start with Java. Prepare a Sample app + VM stack. We need to understand how to switch off metrics storage in the same manner we did for traces collector. We collect traces and send them to /dev/null. The same here - metrics themselves are required only to capture the contract.

For all our measurements and comparisons we assume that Beyla doesn't inject its own Java agent. It acts only as an eBPF filter. 

Talking about eBPF as an technological approach we should deeply research its side effects and roles, how it is used in the industry. For example:
* For some security checks (DataDog)
* For low-level network monitoring, not seen from process level
* some other functions 

### Tasks
1. compare metric contracts. I expect at least the following table:
  * every row is a metric name
  * there are columns: agent (assume that in terms of a contract agent and native are equivalent), Micrometer, eBPF 
  * every column should also contain:
    * name
    * version of library/ebpf
    * version of OTEL contract this particular library follows
2. We need to get a clear picture of the architecture positioning of eBPF vs. VMagent/agent. according to `results/09-metrics-capturing/ebpf-positioning.md` it looks like industry recommends using both at the same time: agent + eBPF. I need more proofs. Compare DataDog, Dynatrace, GrafanaLabs and OTEL to capture how they recommend agent and eBPF to coexist in metrics domain (first) and other domains at a time (logs+ metrics + traces). Place the takeaways to this document. 
3. we need to capture metrics volumetrics-size (throughput)
4. We need to compare all means of metrics capturing in terms of HW as we did for tracing
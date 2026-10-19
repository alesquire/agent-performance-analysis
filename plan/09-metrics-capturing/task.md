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
5. We need to perform a dedicated HW (and network traffic) comparison of scraping mode with otel-collector: push and pull mode. It should be tested on java with metrics-only mode.
6. In all our previous experiments there was a huge rate of requests, so huge traces flow- 15k RPS. So metrics amount is negligible. So we got a results that metrics cost almost nothing compared to traces. While in some cases there are almost idle services that serve 1, 10, 100 rps. Traces traffic is a function of traffic, while metrics traffic is near-constant. We should compare traces and metrics balance for such small traffic values. 
   * For metrics there are two logical blocks during collection - collect primary data by the listening method calls and responding /metrics API called by scraper. We need to split CPU time by these categories 
   * For the metrics it is useful to collect data also at 0 rps to understand what the impact from pure scraping is
7. We should compare agent mode for metrics with Micrometer. Scenario 4, but Micrometer instead on agent on 0,1,10,100,1000 rps. We should compare:
    * HW: Micrometer to Agent
    * Captured metrics and attributes. Three columns in a table: 
      * metric (attribute) 
      * if is captured by the agent 
      * if is captured by Micrometer
    * Finally-total value of overlap
8. The same for GoLang-we should take the most common in a Go metrics framework and compare it against agent. 

Finally, in terms of performance and captured data, we need to compare the following scenarios (note that if there is only eBPF in scenario-no agent should be injected. In all modes metrics should be captured by vmagent and otel-collector by scraping mode. Microservice shouldn't push metrics to collector :

| #  | Java | Go  | Merics captured by | Metrics collected by | Traces captured By | Traces captured by |
|----|------|-----|--------------------|----------------------|--------------------|--------------------|
| 1  | yes  | yes | none               | none                 | none               | none               |
| 2  | yes  | yes | none               | none                 | agent              | otel-collector     |
| 3  | no   | yes | none               | none                 | eBPF               | otel-collector     |
| 4  | yes  | yes | agent              | vmagent              | none               | none               |
| 5  | yes  | yes | agent              | otel-collector       | none               | none               |
| 6  | yes  | yes | eBPF               | otel-collector       | none               | none               |
| 7  | yes  | yes | eBPF               | vmagent              | none               | none               |
| 8  | yes  | yes | agent              | otel-collector       | agent              | otel-collector     |
| 9  | yes  | yes | agent              | vmagent              | agent              | otel-collector     |
| 10 | yes  | yes | eBPF               | otel-collector       | agent              | otel-collector     |
| 11 | yes  | yes | eBPF               | vmagent              | agent              | otel-collector     |
| 12 | no   | yes | agent              | vmagent              | eBPF               | otel-collector     |
| 13 | no   | yes | agent              | otel-collector       | eBPF               | otel-collector     |
| 14 | no   | yes | eBPF               | vmagent              | eBPF               | otel-collector     |
| 15 | no   | yes | eBPF               | otel-collector       | eBPF               | otel-collector     |
| 16 | yes  | yes | agent+ebpf         | vmagent              | none               | none               |
| 17 | no   | yes | agent+ebpf         | vmagent              | agent              | otel-collector     |
| 18 | no   | yes | agent+ebpf         | vmagent              | eBPF               | otel-collector     |

Additional questions to be answered:
1. Why does metrics throughput differ between vmagent and otel-collector? service exposes the same metrics between measurements. Ensure that the collection configuration is identical.
2. On histograms where we have both agent and eBPF working with the process - there is no split between CPU caused by agent and by eBPF (kernel)
3. Even if there os near-zero CPU spent on vmagent/collector-it should be shown on histogram as a highlight
4. Talking about eBPF as a technological approach, we should deeply research its side effects and roles, how it is used in the industry. For example:
    * For some security checks (DataDog)
    * For low-level network monitoring, not seen from the process level
    * some other functions

### Summary
We should prepare a chapter in the summary document – the most essential outcomes. 
Document should contain architecture that contains three layers and data flow between them: 
* extractors (agent, eBPF, micrometer)
* collector (vmagent, otel-collector)
* storage (metrics storage, traces storage)
In different scenarios some units will be absent, but it is a good illustration of the architecture as a whole. 

Summary should be based on what we called Main Diagrams [results.md](../../results/09-metrics-capturing/results.md). 
In answer (with graphs and diagrams) the following questions:
* How differs in the case of HW resources (on otel-collector for traces and vmagent for metrics):
  * baseline
  * metrics only
  * traces only
  * metrics + traces
* For Go we add to the comparison traces captured by
  * agent
  * eBPF
* How differ in terms of captured metrics agent vs. eBPF for Go and Java (disclaimer — only for measured metrics)
* VMAgent and otel-collector comparison

Document should also contain major narratives. I see the following (needs to be verified):
1. For agents if you collect traces-you can get metrics for free
    * in range 1...10k rps metrics collection by agent costs almost the same (~50% difference) as traces 
2. Traces traffic is much higher than metrics traffic
3. Collector (VMAgent) overhead is negligible compared to agent overhead, while otel-agent is ~4 times more expensive than VMAgent
4. eBPF:
   * doubles CPU overhead while used for metrics together with agent, gives not very useful results.  
   * can capture traces only for Go, but metrics could be captured everywhere
   * If the agent captures metrics and traces-eBPF is almost useless
6. Where eBPF is useful as an addition to agent:
   * eBPF can help to prepare a service graph by metrics only (if no traces)
   * eBPF enforces network connectivity detection (for example, to Kafka) even if it is missing in traces
   * RED metrics captured by eBPF are more precise when the host is overloaded (includes kernel time)
   * Enables trace head-sampling, as RED metrics are calculated by eBPF agent
7. Most CPU during the metrics collection is spent on internal methods calls (80%). Scraping itself takes ~5% of time. So the scraping interval (almost) doesn't matter, while RPS matters the most.
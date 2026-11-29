<!-- TOC -->
  * [Project goal](#project-goal)
  * [Definition](#definition)
    * [Results of the previous researches](#results-of-the-previous-researches)
    * [Task Details](#task-details)
    * [Measurement approach](#measurement-approach)
  * [Results](#results)
    * [Thesis](#thesis)
    * [Detailed results](#detailed-results)
<!-- TOC -->

## Project goal
Observability is a cornerstone item required to guarantee solution high availability, reliability and to reduce Mean Time to Recovery. Meanwhile, observability tools onboarding in complex solutions that contain multiple systems and microservices could be quite expensive and take several days of code development to integrate observability libraries.
A modern industry trend (used in observability market leaders such as Dynatrace, DataDog, Opentelemetry) is to use code autoinstrumentation, when observability is plugged in to the existing binary/docker image without any code changes.
This approach takes minutes of development and configuration per service instead of hours. So we can dramatically reduce observability onboarding time by using these approaches, but we need to understand performance and functional aspects.

Opentelemetry and Grafana Labs offer Opensource implementation for several languages, so the license fee is not a concern if other aspects do match.

The main question to answer: how many HW resources will it take compared to telemetry captured manually?


## Definition

### Results of the previous researches
There are several approaches:
* **Autoinstrumentation agent** approach. Promoted by Opentelemetry. In this approach a special code is injected into the executable, wraps known method calls (DB driver, HTTP socket handler, etc.) and collects traces (spans) and metrics.
* **eBPF filter** approach. Promoted by Grafana Labs. In this approach kernel and network calls are being intercepted on the Linux kernel level, and metrics and spans are produced from them.
* **Combined approach**. Promoted by DataDog and Dynatrace. Both variants are used at a time.

![overview.drawio.png](overview.drawio.png)

Earlier we did a functional survey of these approaches and did the following findings:
* Autoinstrumentatoin is applicable for languages that use virtual machine (CLR, JVM) approach: Java, .NET, Python, JS
* Golang requires recompilation of binary-agent is injected on compilation time
* eBPF 
  * works on the network protocol layer, so it has limited applicability for TLS encrypted traffic
  * can intercept GoLang kernel calls (internal spans capturing), but can't do the same for Java/.NET/Python/JS

### Task Details
In this research we should compare both autoinstrumentation approaches against observability introduced manually (via code modification) and answer the following key questions:
* How much will it cost in terms of Hardware compared to manual code modification?
* Are opensource solutions concurrent with proprietary ones (DataDog, Dynatrace) in terms of HW resources?
* Which metrics collector and metrics capturing approach to use from HW and functional perspective: 
  * otel-collector with push approach
  * VictoriaMetrics vmagent with pull approach
* Do autoinstrumentation and bBPF approach produce similar metrics set, and is this set compliant with SpringBoot metrics? 

Scope limitations:
* Telemetry types. We are focusing on traces and metrics only. Logs capturing is out of scope.
* Target Languages: 
  * Primary: Java, .NET 
  * Secondary: Python, JS

### Measurement approach
Research is performed by ClaudeCode/Codex. We should use a sample PetClinic application. It was initially implemented on Spring (Java) but ported to different languages. A special test harness should be implemented to run the tests and should include:
* Load generator
* Testing application
* Telemetry collectors
* Dummy telemetry storage. Telemetry storage is not a research target.

During the research we should not only capture particular volumetrics but should explain why the figures are such and what influences them. 

A detailed scope of work is defined in [plan.md](plan/plan.md)

## Results

### Thesis
To solve the key project goal-reduce telemetry onboarding complexity (time and HW):
1. Autoinstrumentation is recommended for both traces and metrics in all four explored stacks.
2. eBPF approach is recommended only for cases where source code modification is not applicable, and for GoLang only. 

Detailed results are gatered in the documents
* [The Price of a Span.html](The%20Price%20of%20a%20Span.html)
* [The Price of a Metric.html](The%20Price%20of%20a%20Metric.html)
* [summary-metrics-and-traces.md](summary-metrics-and-traces.md)

Major outcomes:
1. Autoinstrumentation HW overhead is +10% CPU for Java and .NET
   * The same as for manual instrumentation
   * Almost the same as DataDog and Dynatrace have
2. For agents if you collect traces-you can get metrics for free
    * in range 1...10k rps metrics collection by agent costs almost the same (~50% difference) as traces
3. Traces traffic is much higher than metrics traffic
4. Collector (VMAgent) overhead is negligible compared to agent overhead, while otel-collector is ~4 times more expensive than VMAgent
5. eBPF:
    * doubles CPU overhead while used for metrics together with agent, gives not very useful results.
    * can capture traces only for Go, but metrics could be captured everywhere
    * eBPF produces a specific set of metrics, mostly RED ones, so it can't replace metrics captured by the service itself and should be treated as additional metrics, not the primary ones. 
    * If the agent captures metrics and traces-eBPF is almost useless
6. Where eBPF is useful as an addition to agent:
    * eBPF can help to prepare a service graph by metrics only (if no traces)
    * eBPF enforces network connectivity detection (for example, to Kafka) even if it is missing in traces
    * RED metrics captured by eBPF are more precise when the host is overloaded (includes kernel time)
    * Enables trace head-sampling, as RED metrics are calculated by eBPF agent
7. Most CPU during the metrics collection is spent on internal methods calls (80%). Scraping itself takes ~5% of time. So the scraping interval (almost) doesn't matter, while RPS matters the most.

### Detailed results

| Research                                                             | Link                                                                                           |
|----------------------------------------------------------------------|------------------------------------------------------------------------------------------------|
| Traces capturing by autoinstrumentation agent in Java                | [results.md](results/01-java-agent/results.md)                                                 |
| Traces capturing by autoinstrumentation agent in .NET                | [results.md](results/02-dontet/results.md)                                                     |
| Traces capturing in Java by code manual instrumentation              | [results.md](results/03-java-native/results.md)                                                |
| Traces capturing by autoinstrumentation agent in GoLang              | [results.md](results/04-golang/results.md)                                                     | 
| Traces capturing by autoinstrumentation agent in Python              | [results.md](results/05-python/results.md)                                                     |
| Traces capturing in GoLang via eBPF                                  | [results.md](results/06-golang-ebpf/results.md)                                                |
| Traces collector features performance measurement                    | [results.md](results/07-collector/results.md), [features.md](results/07-collector/features.md) |
| Traces collection by DataDog and Dynatrace                           | [results.md](results/08-datadog/results.md), [features.md](results/08-datadog/features.md)     |
| Metrics capturing in GoLang in Java via eBPF and autoinstrumentation | [results.md](results/09-metrics-capturing/results.md)                                          |
| eBPF correct positioning- where to use , where to avoid              | [ebpf-positioning.md](results/09-metrics-capturing/ebpf-positioning.md)                        |

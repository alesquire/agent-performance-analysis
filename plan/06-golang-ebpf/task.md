### Context
Earlier in task [04-golang](../04-golang) , results in [04-golang](../../results/04-golang) we compared native and agent instrumentation modes for Go. The trick is that executable writes telemetry itself. 
But in Golang world this approach is not the only option. The second option is to use eBPF filter implemented in Grafana Beyla.
eBPF intercepts traffic on Linux kernel level and writes telemetry: traces, metrics. 
Now we are interested in traces only. We need to compare performance metrics of agent and eBPF instrumentation modes. Earlier we have measured that agent and native are near-identical, so native mode shouldn't be re-measured. But we should perform the following measurements:
* `baseline`. Exactly the same that we did earlier. We just repeat previous measurements for justification. No eBPF filter appears here. 
* `agent`. We apply agent instrumentation, but without code modification. The same measurement we did before-just repeatability test. 
* `transparent` On this step we apply eBPF filter (install anr turn on Grafana Beyla), it captures the traffic, but doesn't write any telemetry. We just measure overhead being applied by eBPF filter. 
* `eBPF`. In this mode - Beyla should capture the same traces as agent does. The same similarity criteria we used always - 90% on attributes set and 80% on attributes values. 

In all eBPF-related measurements we should measure HW overheads on both tested microservice and Beyla itself. We should measure it in idle mode and being under load. 

### Tasks
#### Step 1 - initial measurements
1. Prepare a dedicated WSL VM for this measurement
2. Prepare deployment architecture with Beyla installed and configured for traces capturing according to our required tests. It should support switching on and off, work in idle mode etc. 
3. Setup all measurement means to track required Beyla metrics. 
4. Verify and configure traces production to reach desired traces similarity targets. 
5. Perform tests. baseline and agent tests could be performed in reduced scope as measurements were already done. If preliminary figures will be the same as before - no need in the full-scale tests of baseline and agent modes. While transparent and eBPF measurements should be performed at full scale 

#### Step 2 - detailed analysis
We should continue the investigation to get more details and answers - why Beyla influences CPU and Latency so much and is there any optimizaion path. My thoughts are:
* Maybe this is a reason of scale. I.e. one microservice has to pay all the taxes. If there are, for example, 3 microservices at a time-CPU will be split with them
* There is no latency split between app and beyla. It is hidden, who causes the biggest delay
* I see that on p99 Beyla doubles response time even in transparent mode. 
  * First of all- we a lacking p90/p95 measurement, 
  * the second - maybe it is a static addition (lime +1ms) rather than add in percents. We should try longer HTTP requests and measure how beyla influentes them.
  * we should check how traffic influentes this overhead. Compare requests with simple HTTP 200 answers and requests that return 200 byte and 4kb of data (example).

#### Step 3 - extra questions
* RAM overhead. In agent mode every process has its own dedicated agent RAM, while in Beyla RAM is shared, so, while the number of the monitored processes grows, per-process RAM overhead should decrease, and at some process count-Beyla's overhead should be less.
* I need an analysis to understand factors that influence HW overhead (CUP, RAM, latency) and which do not. Enlist all factors (method duration, request and response body, troughput, number of processes, etc.), and perform and estimation-how strongly do they influence performance factors in agent and ebpf mode. 
* GoLang measurements show that CPU graphs are flat while we are still having 15m warmup + 15m measurement. Analyze profiles and propose optimization to reduce GoLang measurements duration and interval taken into analysis. Also check that this interval doesn't include the last 5 seconds before experiment completion to be sure it is really flat (without end-of-run fall)
* Section 12.1 H3 - extremely hard to understand. Some figures go below zero, where they cannot.
* Extra CPU per request decreases!!! as HTTP response body grows. Impossible!
* I recommend rewriting section 12 in [results.md](../../results/06-golang-ebpf/results.md) completely. Now it is a mess of facts and numbers. I expect EXPLANATION. While the questions are unchanged. Check all facts, results should be intuitive. If they are not-it could be a measurement artifact.

Extra rules:
* [summary.md](../../summary.md) - is for real summaries, it shouldn't contain lots of details. It should be sharp and short and should comply with project goal- HW overhead comparison
* Throughput on the horizontal axis should increase left to right. Some charts are inverted. 
* H1/H2 etc.- all these abbreviations are to be avoided. Extremely hard to learn your own in-article DSL

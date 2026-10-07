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
5. Perform tests. baseline and agent tests could be performed in reduced scope as measurements were already done. If preliminary figures will be the same as before - no need in full scale tests of baseline and agent modes. While transparent and eBPF measurements should be performed at full scale 

#### Step 2 - detailed analysis
We should continue the investigation to get more details and answers - why Beyla influences CPU and Latency so much and is there any optimizaion path. My thoughts are:
* Maybe this is a reason of scale. I.e. one microservice has to pay all the taxes. If there are, for example, 3 microservices at a time-CPU will be split with them
* There is no latency split between app and beyla. It is hidden, who causes the biggest delay
* I see that on p99 Beyla doubles response time even in transparent mode. 
  * First of all- we a lacking p90/p95 measurement, 
  * the second - maybe it is a static addition (lime +1ms) rather than add in percents. We should try longer HTTP requests and measure how beyla influentes them.
  * we should check how traffic influentes this overhead. Compare requests with simple HTTP 200 answers and requests that return 200 byte and 4kb of data (example). 

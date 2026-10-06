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
1. Prepare a dedicated WSL VM for this measurement
2. Prepare deployment architecture with Beyla installed and configured for traces capturing according to our required tests. It should support switching on and off, work in idle mode etc. 
3. Setup all measurement means to track required Beyla metrics. 
4. Verify and configure traces production to reach desired traces similarity targets. 
5. Perform tests. baseline and agent tests could be performed in reduced scope as measurements were already done. If preliminary figures will be the same as before - no need in full scale tests of baseline and agent modes. While transparent and eBPF measurements should be performed at full scale 

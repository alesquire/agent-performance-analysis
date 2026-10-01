### Context
We are making performance research to compare HW metrics of [opentelemetry-java-instrumentation](../../opentelemetry-java-instrumentation). I need to compare CPU, RAM and Latency impact that this instrumentation apply on existing java (mostly SpringBoot-based) application. This instrumentation enables an existing compiled application (jar) to produce telemetry (traces). Traces themselves are not a reserach target, so we don't need to capture the traces, but we need to be sure that instrumentation is performed and traces are written (to /dev/null or similar dummy collector). 

I have an idea that such a comparison could be measured using [JMH](../../jmh).

I have a local Windows PC with 16-core CPU and 32GB RAM., half of this capacity can be used for the application under test. 

A suggested approach is to use:
* WSL2 to setup a test environment and to perform tests.
* collect JFR data from the application under test.
* produce a report similar to the one we did earlier [results.md](../../jfr-analysis-sample.md)

As a result, I expect to get a report with the following metrics compared sample java application and the same application with instrumentation applied:
- CPU usage increase
- RAM usage increase
- Latency increase

Results should be stored to:
* setup.md - contains information about the test environment (VM, software)- how it was prepared and configured
* tests.md - should contain a description of performed tests
* results.md - should contain results of the tests

Create (find) a convenient skill to work with WSL2 and JMH.

This document is for manual update only. You shouldn't tocuh it. I will update this document to provide updates. Track status in a dedicated document status.md in the same folder. 

### Tasks
- [ ] Analyze provided goal to check if JMH is suitable for our needs
- [ ] Setup WSL2
- [ ] Setup JMH
- [ ] Setup application under test
- [ ] Setup JFR
- [ ] Perform test
- [ ] Generate report
### Context
Previously we used some dummy traces collector that didn't do anything with the traces.
In general-traces collector is an almost transparent entity, it collects traces and transports them to traces storage. 
Typical problem in the telemetry world is contract transformation. There are plenty of instrumentation libraries (and eBPf filter) , that follow different Open Telemetry SemConv standards, thus-having the same attributes having different names oe even semantics. For example there are a lot of changes between 1.41 and 1.27 semconv versions.  

There is an idea that we can neglect contract differences by performing a collector-side contract transformation. We can take opentelemetry-collector, add rules that will rename attributes, change semantics, etc.

Now we need to research and define-what is possible and what is not and perform measurements to understand how these rules influence HW (CPU, RAM, throughput). 

### Steps
1. Get https://github.com/open-telemetry/opentelemetry-collector and research its features-what is possible in terms of contract transformation. Describe major transformation features in the document `features.md`
2. Prepare test cases (test data) on top of java microservice. It produces traces, we'll try to transform its attrubutes-names, semantics. All according to collector functional features
3. Setup environment for measurements- a well-known WSL-based VM, but now with collector added. We should not store traces, but we should test that transformation is performed correctly
4. Perform a list of measurement criteria (different aspects that should be measured) - number of rules, rules complexity, transformation function etc.
5. Perform performance tests
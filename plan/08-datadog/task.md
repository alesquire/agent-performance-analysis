### Context
Earlier in researches [01-java-agent](../01-java-agent), [02-dontet](../02-dontet),[05-python](../05-python) , [04-golang](../04-golang) we compared different OTEL libraries. But OTEL is not the only vendor who provides autoinstrumentation libraries. There also are DataDog, Dynatrace. Vendors are ordered by the importance order. So DataDog is a must, Dynatrace is nice to have, if it is technically feasible.
We should make a comparison of these vendors with OTEL libraries. 
Only `agent` injection mode will be tested, even is it is technically feasible to do manual instrumentation for particular lib. So finally, we should have a comparison of:
* baseline
* otel native
* otel agent
* DataDog
* Dynatrace

Important nodes: 
* GoLang agent mode on OTEL is done in compile time. It should be researched how it is done (if done) in DataDog and Dynatrace.
* dummy collector should be used as we did on earlier tasks ([01-java-agent](../01-java-agent)), no attribute renames etc. testing is required. 
* The same WSL VMs could be reused as before.
* target languages (ordered by importance)
  * java
  * go
  * .NET
  * Python
* The same measurement targets are interesting (CPU, RAM, latency, start time)
* DataDog and Dynatrace have different trace contracts, not compatible with OTEL. So we should decide how to equalize attribute set and content

### Tasks
1. Do research to understand how DataDog and Dynatrace agents are injected in target languages, and are our test applications suitable
2. For every language sequentially. DataDog first, Dynatrace second (if not disqualified on the previous step):
  * Prepare the test environment
  * compare trace formats, try to equalize it with OTEL. prepare `model.md` document with chapter for each language that contains comparison attributes and span structre for every language
  * Perform performance tests
  * If there is a significant difference (>25% in CPU, RAM and Latency)-need to explore-why. 
  
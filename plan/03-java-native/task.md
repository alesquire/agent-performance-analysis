### Context
Earlier we researched HW overhead being applied by autoinstrumentation on Java microservice.
* Task definition [01-java-agent](../01-java-agent)
* Results [01-java-agent](../../results/01-java-agent)

In this task we have compared autoinstrumented application with baseline (without tracing at all). Application was taken as JAR.

The same opentelemetry-java library that is used for autoinstrumentation should be used for native tracing via code. Earlier I made the research that shows that the same OTEL library can be injected to code in two manners:
* via Spring Boot annotations and manual code wrapping
* as a java agent (autoinstrumentation)

Now we should introduce the third option-when tracing was added explicitly to source code and compare three options:
* `baseline` - test microservice as is
* `native` - traces introduced to source code as for typical Spring applications
* `agent` - autoinstrumented with java agent

### Task
* We work in our previously prepared and saved WSL environment for Java. Other WSL environments should be shutdown
* Test application source is available in [spring-petclinic](../../spring-petclinic). It should be compiled from sources. Compiled version (jar) should be used for all tests, including `baseline` and `agent`.
* You should guarantee that native and agent modes write the same traces, i.e. scope of methods coverage by tests is identical. It could require traces scope research. Proof is required-two traces being compared to check out similarity. It is possible, that traces will not be 100% identical in terms of attributes and their values. Let's set a threshold of 90% similarity in terms of attributes set and 80% similarity in attributes values as acceptance level.   

### Steps
* Compile test application for agent test
* Do a research-how to apply a Spring Boot native tracing coverage via OTEL lib-the same that is used in agent mode. A dedicated chapter in setup.md is required to show and compare two instrumentation approaches-agent mode and native source code. It should contain an architecture diagram that shows:
  * OTEL teacing lib
  * test application
  * two injection approaches
* Prepare native tracing coverage via OTEL lib
* Do a functional comparison between tracing contents (attributes) between agent and native modes, tune it until acceptance criteria is met. When ready- take a traces snapshots between agent and native modes and put them to `setup.md` with differences highlighted. 
* Do performance measurements as we did earlier on the same throughputs to compare three modes, analyze the results. 
### Context

Earlier we did measurements for a Java (SpringBoot) based application
* [task.md](../01-java-agent/task.md) - task definition
* [01-java-agent](../../results/01-java-agent) - results

You should redo the same for DotNet - based application:
* Find a target sample microservice-one of PetClinic ones
* Use dotnet-specific autoinstrumentation agent
* Prepare the test environment with dontet-specific tools
* Re-run the same tests and measure the same characteristics. Note that all test parameters (workloads, durations) will differ, so you should re-run preliminary pre-qualification tests first.
* You should prepare the same document set. At least setup.md, tests.md and results.md
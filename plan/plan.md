### Rules
* Tasks are stored in folders in this directory
* Every folder contains files:
  * task.md. My file. Task definition. Human manageable. You cannot edit it.Task could be updated even if already started to include new inputs
  * status.md. Your file. You should track the status of the task here. detailed plan items and status. Also, this file contains results of user interviewing
* Tasks are enlisted in this file in the [tasks](#tasks) section.
  * Task is stored as [status][link to folder]. Status can be `Done`, `Not Started`, `Suspended`,  or `In Progress`.
  * `Done`, `Suspended` and `Not Started` are my statuses - only I set them 
  * You set `In Progress` when you start working on the task.
* Every task should be performed in a dedicated folder under [results](../results). This folder contains at least three important documents? you can refer to them in every task to make a comparison and to perform similar researches:
  * setup.md. Describes environment preparation and architecture
  * tests.md describes tests that are performed
  * results.md. Measurements analysis
  * all images used in setup.md, tests.md, results.md should be stored to dedicated filder `images`, images could be copied if needed. The final image versions should be used.

### Tasks
* [Done] [01-java-agent](01-java-agent)
* [Done] [02-dontet](02-dontet)
* [Done] [03-java-native](03-java-native)
* [Done] [04-golang](04-golang)
* [Done] [05-python](05-python)
* [Done] [06-golang-ebpf](06-golang-ebpf)
* [Done] [07-collector](07-collector)
* [Done] [08-datadog](08-datadog)
* [In Progress] [09-metrics-capturing](09-metrics-capturing)
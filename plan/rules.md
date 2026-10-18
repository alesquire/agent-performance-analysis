> This file describes rules for AI agent, how to work with the plan and how to execute tasks 

### Rules
* Tasks are stored in folders in this directory
* Every folder contains files:
    * task.md. My file. Task definition. Human manageable. You cannot edit it.Task could be updated even if already started to include new inputs
    * status.md. Your file. You should track the status of the task here. detailed plan items and status. Also, this file contains results of user interviewing
    * changelog.md. Your file. You should track changes caprured from `task.md` here. Date and summary of change. You should analyze the difference of the current file with the latest git revision and track it here. Changes should have sequence numbering in the first column. 
* Tasks are enlisted in this file in the [tasks](#tasks) section.
    * Task is stored as [status][link to folder]. Status can be `Done`, `Not Started`, `Suspended`,  or `In Progress`.
    * `Done`, `Suspended` and `Not Started` are my statuses - only I set them
    * You set `In Progress` when you start working on the task.
* Every task should be performed in a dedicated folder under [results](../results). This folder contains at least three important documents? you can refer to them in every task to make a comparison and to perform similar researches:
    * setup.md. Describes environment preparation and architecture
    * tests.md describes tests that are performed
    * results.md. Measurements analysis
    * all images used in setup.md, tests.md, results.md should be stored to dedicated filder `images`, images could be copied if needed. The final image versions should be used.

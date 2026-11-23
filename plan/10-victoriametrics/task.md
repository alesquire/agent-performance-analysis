### Context
We should make a deeper dive on VictoriaMetrics to understand its performance concerns. VictoriaMetrics is used to store metric we captured earlier in [09-metrics-capturing](../09-metrics-capturing), so the general data profile will be identical.
During the task I'll add questions sequentially, and we'll make a test of VM (short name of VictoriaMetrics we'll use during the task) instance. The goal is to find the best practices for how to deal with attributes, metrics and indexes. 
We should prepare a harness that will contain:
* VictoriaMetrics
* load generator
* measurement tools to measure CPU, RAM and Latency and storage space usage. Note that we should measure not only physical space on disk, but also internal consumed storage, captured via API.

One of the main data characteristics:
* cardinality, so during giving a task (question), I'll give a data cardinality estimation.
* metric retention time - how long a metric will be stored after it is discontinued

Prior to doing the measurement, you should read documentation. Maybe the answer is already given

Check if you need a new WSL instance to be created, or you'll reuse Java one.

Volumetrics:
* assume we have 10Gb metrics DB-generate such value
* use Micrometer profile of metrics (number of metrics and attributes)
* target number of services - 10k (but you should align this value to target DB size)


### Questions
1. I have a metric with attribute A. Now I add attribute B with value strictly equal to A (alias attribute). How will it influence the storage and CPU/Latency on read? Assume this attribute is moderate cardinality. Measure 0.1%, 1%, 10% cardinality 
2. Need a formula to calculate storage increase (storage itself and index) when I add a new attribute X to metric. Check if this formula could be prepared at all. Use the following input values:
    * Number of metrics per day
    * Retention period (how long metrics are stored)
    * Attribute X size in bytes
    * Number of unique values of attribute X per day
3. Compute the following examples of added attribute B has the same value as A). An all scenarios there are two cases. Retention time 15 days with 30 seconds interval and retention time 1 year with interval 5 minutes:
   1. OTEL attribute `deployment.environment.name`. Three fixed values that don't change during the retention period. Value length - 5 bytes. 100k metrics per day in timeseries
   2. `k8s.pod.name`. 50k unique values per day. Value length - 30 bytes. 100k metrics per day in timeseries
   3. `k8s.deployment.name` 1000 unique attributes per day. Length 15 bytes. 100k metrics per day in timeseries
4. Need to perform estimation of disk space, CPU and RAM increase on the following DB structure:
   * new attribute 'client_id=<10-20 letter value>'. Value cardinality is 285 values, with linear distribution. The first client is added to 50% of values, while the last is added to 0.01% 
   * typical metric contains 7-20 attributes with median value 15 attributes
   * median metric name (with all attributes) length is 450 bytes, while range is 
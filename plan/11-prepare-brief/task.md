### Overview
Need to prepare a summary site that will act as a mart to research we have performed in tasks 01-09 (excluding VictoriaMetrics research).
THis summary should be in Russian. It should be a document that gives an architect a clear view of the project:
* Goal
  * We know how to make telemetry onboarding cheaper, but we don't know the price in terms of HW
  * There are several technical ways: autoinstrumentation, eBPF, various collector options.  
* Outcome
  * We have compared various variants and made a summary message as in [README.md](../../README.md)
  * Architects should have an easy answer why a particular decision was made 
  * There are a lot of measurements (CPU, RAM, Latency, different kinds of breakdown) that are not primary but should give a good impression from the result

As an input we have:
* one-pager [brief](../../brief) that contains a PDF generator. Format is almost ideal, but it doesn't contain CPU/RAM/Latency comparison graphs. 
* [README.md](../../README.md) that contains project summary
* [The Price of a Metric.html](../../The%20Price%20of%20a%20Metric.html) and [The Price of a Span.html](../../The%20Price%20of%20a%20Span.html). These pages contain RAM/CPU/Latency comparison graphs, that should be included to the resulting document  

As an output we should have:
* source where I can modify text
* both PDF and HTML-based site with navigation. navigation should include left-side menu that will cover major questions and naviate me to the particular section. 
* current [index.html](../../brief/index.html) has a lot of inaccuracies, that we'll modify in step-by-step and regenerate the result
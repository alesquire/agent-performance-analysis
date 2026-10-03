# Test environment setup: baseline vs native OpenTelemetry vs agent

Task: [plan/03-java-native/task.md](../../plan/03-java-native/task.md). Status: [plan/03-java-native/status.md](../../plan/03-java-native/status.md).
Earlier studies: [01-java-agent](../01-java-agent/setup.md) (same app, agent only), [02-dontet](../02-dontet/setup.md) (.NET).

This task compares three ways of running the same Spring PetClinic build:

| Variant | Jar | Tracing |
|---|---|---|
| `baseline` | `app03-base`: unmodified source | none |
| `native` | `app03-native`: branch `native-otel` | OpenTelemetry built into the application: OTel Spring Boot starter plus hand-written spans |
| `agent` | `app03-base`: **the same jar as baseline** | OpenTelemetry Java agent (`-javaagent`) |

`native` and `agent` use the same OpenTelemetry library versions (instrumentation 2.31.1, SDK 1.65.0), the same `otel.*` settings and produce **the same traces** (§2). They differ only in how the library is brought into the application.

The test environment (hardware, WSL VM, host tuning, isolation, samplers, trace sink) is **unchanged from task 01**. §4–§6 list it briefly and link to the full description.

## 0. Architecture

### 0.1 Two ways to inject the OpenTelemetry library

```plantuml
@startuml
skinparam defaultFontName Segoe UI
skinparam defaultFontSize 12
skinparam shadowing false
skinparam ArrowColor #52514e
skinparam ArrowFontSize 11
skinparam ComponentBorderColor #52514e
skinparam RectangleBorderColor #52514e
skinparam PackageBorderColor #52514e
skinparam ArtifactBorderColor #52514e
skinparam ComponentBackgroundColor #ffffff
skinparam ArtifactBackgroundColor #ffffff

package "OpenTelemetry Java library (Maven Central, same versions in both injections)" as lib #f7f6f3 {
  component "OTel API 1.65.0\nTracer, Span, Context" as api
  component "OTel SDK 1.65.0\nSdkTracerProvider · BatchSpanProcessor\nResource detectors" as sdk
  component "OTLP exporter 1.65.0\nhttp/protobuf" as otlp
  component "Instrumentation API 2.31.1\nInstrumenter · semconv extractors\n(HTTP, DB, code.*) · SQL analyzer" as iapi
  component "Instrumentations 2.31.1\nSpring MVC · JDBC · Tomcat\nHibernate · Spring Data · ..." as instr
}

rectangle "Injection A — agent (variant `agent`)" as A #fdeee6 {
  artifact "opentelemetry-javaagent.jar 2.31.1\n= API + SDK + exporter + instrumentation API\n+ ~250 instrumentations as ByteBuddy advices\n(shaded, own class loader)" as agentjar
  component "JVM option\n-javaagent:opentelemetry-javaagent.jar\n+ -Dotel.* properties" as jvmopt
}

rectangle "Injection B — native (variant `native`)" as B #e6f6ef {
  artifact "pom.xml dependency\nopentelemetry-spring-boot-starter 2.31.1\n(+ instrumentation-api-incubator)" as starter
  component "Spring Boot auto-configuration\nOpenTelemetry bean, SDK from otel.* properties\nSpring MVC filter · DataSource wrapper\nthread-details span processor" as autoconf
  component "Hand-written tracing (package ...petclinic.tracing)\nrepository interceptor · EntityManager/Query proxy\nJpaTransactionManager.doCommit" as handcode
}

rectangle "Spring PetClinic (built from ../spring-petclinic)" as app #e8f1fb {
  component "Tomcat → DispatcherServlet\n→ Controllers → Thymeleaf" as web
  component "Spring Data JPA repositories\n→ Hibernate 7.4 → JDBC → H2" as data
}

component "OTel Collector\nOTLP :4318" as col

agentjar ..> lib : bundles (shaded)
jvmopt --> agentjar
agentjar ==> web : bytecode rewriting at class load\n(Tomcat, Spring MVC)
agentjar ==> data : bytecode rewriting at class load\n(Spring Data, Hibernate, JDBC)

starter ..> lib : depends on (plain jars in BOOT-INF/lib)
starter --> autoconf
autoconf ==> web : servlet Filter bean
autoconf ==> data : DataSource BeanPostProcessor (JDBC)
handcode ==> data : Spring AOP advice, JPA proxies,\ntransaction manager subclass
handcode ..> iapi : same Instrumenters / extractors\nthe agent uses

agentjar --> col : OTLP/HTTP
autoconf --> col : OTLP/HTTP
@enduml
```

### 0.2 Test environment (as task 01, three variants)

```plantuml
@startuml
skinparam defaultFontName Segoe UI
skinparam defaultFontSize 12
skinparam shadowing false
skinparam ArrowColor #52514e
skinparam ArrowFontSize 11
skinparam NodeBorderColor #52514e
skinparam RectangleBorderColor #52514e
skinparam ComponentBorderColor #52514e
skinparam DatabaseBorderColor #52514e
skinparam ArtifactBorderColor #52514e
skinparam FolderBorderColor #52514e
skinparam ComponentBackgroundColor #ffffff
skinparam ArtifactBackgroundColor #ffffff
skinparam DatabaseBackgroundColor #ffffff

node "Windows 11 host — AMD Ryzen 9 9950X, 32 GB\nHigh performance plan · vmmemWSL affinity 0x55555555" as host #f7f6f3 {
  folder "D:\\Puzzle\\jfr\\JFR" as repo {
    folder "spring-petclinic (git)\nmain @500158f · branch native-otel" as src
    folder "results/03-java-native\nsetup/tests/results.md · scripts · raw" as res
  }
  node "WSL2 VM — 16 vCPUs, 16 GB, swap 0, NAT\ndistro Ubuntu-24.04 (Java), systemd, cgroup v2" as vm #eef4fc {
    artifact "/opt/perf/app03-base\n(baseline, agent)" as basejar
    artifact "/opt/perf/app03-native\n(native)" as nativejar
    rectangle "bench-app.service — vCPUs 0–3, 4G" as appunit #e8f1fb {
      node "JVM — OpenJDK 25, -Xms1g -Xmx1g, G1, AlwaysPreTouch\nTomcat pool fixed at 200" as jvm #ffffff {
        component "PetClinic\n(one of the two jars)" as app
        database "H2 in-memory" as h2
        component "javaagent 2.31.1\n<i>variant agent</i>" as agent #fdeee6
        component "starter + tracing code\n<i>variant native</i>" as native #e6f6ef
      }
    }
    rectangle "bench-col.service — vCPUs 4–5" as colunit #f2f2f0 {
      component "OTel Collector 0.162.0\nOTLP → batch → nop" as col
    }
    rectangle "bench-k6.service — vCPUs 6–11" as k6unit #fdf3dc {
      component "k6 v2.3.0, open model\nread-only 6-page mix" as k6
    }
    rectangle "orchestration — vCPUs 12–15" as orch #f2f2f0 {
      component "final.sh → campaign.sh\n→ run-matrix.sh → run-one.sh" as runner
      component "sampler.py · jstat\nanalyze/flatness/plots" as sampler
    }
  }
}
src --> basejar : 01-build-app.sh base\n(git clone, mvnw package, extract)
src --> nativejar : 01-build-app.sh native
k6 --> app : HTTP :8080
app --> h2 : JDBC
agent --> col : OTLP/HTTP :4318
native --> col : OTLP/HTTP :4318
runner --> appunit : systemd-run, AllowedCPUs
sampler ..> appunit : cgroup, /proc
@enduml
```

## 1. Instrumentation approaches: agent vs native

### 1.1 The library

The OpenTelemetry Java project ships one code base, [`opentelemetry-java-instrumentation`](https://github.com/open-telemetry/opentelemetry-java-instrumentation), in several forms:
- the **Java agent**, one jar with the API, SDK, exporters, the instrumentation API and ~250 instrumentations applied as bytecode advices;
- **library instrumentations**, plain jars an application adds as dependencies (`opentelemetry-spring-webmvc-6.0`, `opentelemetry-jdbc`, ...);
- the **Spring Boot starter** `opentelemetry-spring-boot-starter`, which wires the SDK and a set of library instrumentations into a Spring Boot application by auto-configuration.

All three share the **instrumentation API** (`Instrumenter`, the semantic-convention attribute extractors, span-name extractors, the SQL analyzer) and the **SDK**. The agent and the starter at version 2.31.1 therefore produce spans with the same names and attributes wherever both cover an operation.

Spring Boot 4 also has its own observability stack (Micrometer Observation with an OpenTelemetry bridge). It was **not** used: its spans follow Micrometer's conventions, not the agent's, and it is a different library from the one the agent uses.

### 1.2 How each approach is applied

| Aspect | Agent (`agent`) | Native (`native`) |
|---|---|---|
| Delivery | One jar outside the application, `-javaagent:` JVM option | One jar inside the application (`lib/petclinic-otel-bundle-2.31.1.jar`): the starter and its OTel dependencies merged by the shade plugin, not relocated (§1.5 step 1b) |
| Build | Application jar unchanged; the same bytes as baseline | Rebuild with the starter and the tracing code (branch `native-otel`) |
| Versions | Fixed by the agent jar: instrumentation 2.31.1, SDK 1.65.0 | Same: `opentelemetry-instrumentation-bom` 2.31.1; `opentelemetry.version=1.65.0` overrides the 1.62.0 Spring Boot 4.1 manages |
| How code is instrumented | Bytecode rewriting at class load (ByteBuddy advices) | Spring beans: a servlet `Filter`, a `DataSource` wrapper, AOP advice, JDK proxies, a subclass |
| Configuration | `-Dotel.*` system properties | The same `-Dotel.*` system properties (the starter reads Spring's `Environment`), plus one property in `application.properties` |
| Class loading | Agent class loader, shaded classes | Application class path (94 jars: the application's 93 + the OTel bundle) |
| Startup work | Scans and transforms every loaded class | Only Spring bean creation for the tracing beans |
| Changing coverage | Configuration (`otel.instrumentation.<name>.enabled`) | Code |

### 1.3 Span coverage: what the agent traces and how native matches it

The agent's traces were captured first (§2). For this application and request mix, the agent traces 6.15 spans per request, from five instrumentations:

| Span (kind, name) | Agent instrumentation | Native source | Native mechanism |
|---|---|---|---|
| `SERVER GET <route>` | `tomcat-10.0` (+ `spring-webmvc` for the route) | Starter: `spring-webmvc-6.0` library instrumentation | Servlet `Filter` registered by the starter |
| `INTERNAL <Repository>.<method>` (`code.namespace`, `code.function`) | `spring-data-1.8`: interceptor added to every `RepositoryFactorySupport` | Hand-written: [`RepositoryTracingPostProcessor`](../../spring-petclinic/src/main/java/org/springframework/samples/petclinic/tracing/RepositoryTracingPostProcessor.java) | `RepositoryFactoryCustomizer` adds the same outermost `MethodInterceptor` with the same `Instrumenter` (`CodeSpanNameExtractor`, `CodeAttributesExtractor`) |
| `INTERNAL Session.find <entity>` | `hibernate-6.0`: advice on `Session.find(Class, …)` | Hand-written: [`TracingEntityManager`](../../spring-petclinic/src/main/java/org/springframework/samples/petclinic/tracing/TracingEntityManager.java) | JDK proxy around the repositories' shared `EntityManager`; `find(Class, …)` gets a span |
| `INTERNAL SELECT <entity>` | `hibernate-6.0`: advice on query execution (`getResultList`, `list`, …) | Hand-written: same class | Proxy around every query the `EntityManager` creates; span name from the HQL with the agent's analyzer (`SqlQueryAnalyzer`, old DB semconv) |
| `INTERNAL Transaction.commit` | `hibernate-6.0`: advice on `org.hibernate.Transaction.commit()` | Hand-written: [`TracingJpaTransactionManager`](../../spring-petclinic/src/main/java/org/springframework/samples/petclinic/tracing/TracingJpaTransactionManager.java) | `JpaTransactionManager` subclass, span around `doCommit` (which calls `Transaction.commit()`) |
| `CLIENT SELECT <db>.<table>` | `jdbc`: advices on `Statement`/`Connection` | Starter: `jdbc` library instrumentation | `DataSource` wrapped by a starter `BeanPostProcessor` |
| `thread.id`, `thread.name` on every span | Agent default (`AddThreadDetailsSpanProcessor`) | Starter, off by default | `otel.instrumentation.common.thread-details.enabled=true` in `application.properties` |

Wiring: [`TracingConfiguration`](../../spring-petclinic/src/main/java/org/springframework/samples/petclinic/tracing/TracingConfiguration.java). The `OpenTelemetry` instance is the starter's bean; the hand-written spans use it through [`TracingInstrumenters`](../../spring-petclinic/src/main/java/org/springframework/samples/petclinic/tracing/TracingInstrumenters.java).

Not covered by either (agent defaults, kept as is): controller spans, Thymeleaf view rendering (both experimental and off by default in the agent), the Caffeine cache.

Why hand-written code instead of `@WithSpan`: `@WithSpan` (supported by the starter through Spring AOP) puts the span on the *implementation* method, so `code.namespace` would be `SimpleJpaRepository` rather than `OwnerRepository`, and inherited methods such as `findById` would need to be redeclared. Hibernate and transaction internals cannot be annotated at all. The interceptor/proxy approach is what the agent itself does, without bytecode rewriting.

### 1.4 The native code

Branch `native-otel` of the local repository `../spring-petclinic` (main = commit `500158f`, the baseline):

| Commit | Change |
|---|---|
| `bfb800f` | `pom.xml`: `opentelemetry-spring-boot-starter` (BOM 2.31.1, SDK 1.65.0) |
| `bcc8d5f` | Package `org.springframework.samples.petclinic.tracing` (5 classes, ~460 lines); `otel.instrumentation.common.thread-details.enabled=true` |
| `67ca3df`, `2556a4e` | `pom.xml`: compile dependency on `opentelemetry-instrumentation-api-incubator` 2.31.1-alpha (code/SQL extractors; the starter has it only at runtime) |

No application class was changed. Show the full diff with `git -C spring-petclinic diff main native-otel`.


### 1.5 How the native instrumentation is done, step by step

Native tracing is built in five steps. Each one corresponds to a part of the agent, and the snippets are excerpts from branch `native-otel` (comments shortened).

#### Step 1: add the library (pom.xml)

The starter brings the OTel API, SDK, OTLP exporter, the instrumentation API and the Spring library instrumentations. The versions are pinned to the agent's: Spring Boot 4.1 itself manages OTel SDK 1.62.0, so `opentelemetry.version` overrides it.

```xml
<properties>
  <opentelemetry-instrumentation.version>2.31.1</opentelemetry-instrumentation.version>
  <opentelemetry.version>1.65.0</opentelemetry.version>
</properties>

<dependencies>
  <!-- SDK, OTLP exporter and library instrumentations (Spring MVC, JDBC) -->
  <dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-spring-boot-starter</artifactId>
  </dependency>
  <!-- extractors used by the hand-written spans (code.*, SQL analyzer); runtime-only in the starter -->
  <dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-instrumentation-api-incubator</artifactId>
    <version>${opentelemetry-instrumentation.version}-alpha</version>
  </dependency>
</dependencies>

<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry.instrumentation</groupId>
      <artifactId>opentelemetry-instrumentation-bom</artifactId>
      <version>${opentelemetry-instrumentation.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

That alone gives the HTTP server spans and the JDBC spans: the starter's auto-configuration creates the `OpenTelemetry` bean from the `otel.*` properties, registers a servlet `Filter` for Spring MVC, and wraps every `DataSource` bean. No code is needed.

#### Step 1b: package the library as one jar (measured build)

With the dependencies above as separate jars, the application's class path grew from 93 to **152 jars**. PetClinic does a classpath resource lookup for every link on every rendered page, and a lookup that misses walks every jar ([01 tests.md §9.3](../01-java-agent/tests.md#93-why-petclinic-hits-it-on-every-request)). That alone cost **+19.5% CPU per request without any tracing**, and the native app saturated at 60% load ([tests.md](tests.md) §6.3, D8). Excluding the starter modules PetClinic does not use (Kafka, Mongo, WebFlux/Reactor, Log4j, Micrometer, contrib resource detectors; 134 jars, D9) was not enough.

The measured `native` build therefore packages the same dependency set (the starter without those modules, plus `instrumentation-api-incubator`) as **one jar**, in a separate module [`otel-bundle/pom.xml`](../../spring-petclinic/otel-bundle/pom.xml) (branch `native-otel`, commits `83f840d`–`d9ea833`). The shade plugin merges the jars **without relocating packages**, so the code and the configuration are unchanged. It also merges the service-loader files, Spring's `AutoConfiguration.imports` and `spring.factories`, and keeps the multi-release layout. The application depends on the bundle instead of on the starter:

```xml
<dependency>
  <groupId>org.springframework.samples</groupId>
  <artifactId>petclinic-otel-bundle</artifactId>
  <version>${opentelemetry-instrumentation.version}</version>
</dependency>
```

The class path is then 94 jars, as small as the agent variant's (93 + the agent jar, which is outside the application class path). The traces were re-checked on this build and are unchanged (§2.2, [`raw/traces-bundle/`](raw/traces-bundle/compare.md)). In a real application, the lesson is that the number of jars on the class path can cost more CPU than the tracing itself if the application does uncached resource lookups at request time (results.md §6).

#### Step 2: configuration (application.properties)

Exporter, endpoint, service name and batch settings come from the same `-Dotel.*` system properties as the agent (§5). One setting differs between the two distributions by default, so it is set in the application:

```properties
# Thread attributes (thread.id, thread.name) on every span: on by default in the agent, off in the starter.
otel.instrumentation.common.thread-details.enabled=true
```

#### Step 3: Spring Data repository spans (agent: `spring-data-1.8`)

The agent adds a `MethodInterceptor` as the **first** advice of every repository proxy by rewriting the constructor of `RepositoryFactorySupport`. Spring Data offers the same hook as public API (`RepositoryFactoryCustomizer`), so the native code registers an identical interceptor from a `BeanPostProcessor`:

```java
// RepositoryTracingPostProcessor.java
public Object postProcessBeforeInitialization(Object bean, String beanName) {
  if (bean instanceof RepositoryFactoryBeanSupport<?, ?, ?> factoryBean) {
    factoryBean.addRepositoryFactoryCustomizer(factory -> factory.addRepositoryProxyPostProcessor(
        (proxyFactory, info) -> proxyFactory.addAdvice(0,                 // outermost, as in the agent
            new RepositoryInterceptor(info.getRepositoryInterface(), this.instrumenters))));
  }
  ...
}

private record RepositoryInterceptor(Class<?> repositoryInterface, TracingInstrumenters instrumenters)
    implements MethodInterceptor {
  public Object invoke(MethodInvocation invocation) throws Throwable {
    Method method = invocation.getMethod();
    if (Object.class.equals(method.getDeclaringClass())) {   // toString, equals, ...
      return invocation.proceed();
    }
    return TracingInstrumenters.traced(this.instrumenters.repository(),
        ClassAndMethod.create(this.repositoryInterface, method.getName()), invocation::proceed);
  }
}
```

The span is built by an `Instrumenter` assembled exactly like the agent's `SpringDataSingletons`. It uses the same name extractor (`OwnerRepository.findById`) and the same attribute extractor (`code.namespace`, `code.function`):

```java
// TracingInstrumenters.java
var getter = ClassAndMethod.codeAttributesGetter();
Instrumenter.<ClassAndMethod, Void>builder(openTelemetry, SCOPE_SPRING_DATA, CodeSpanNameExtractor.create(getter))
    .addAttributesExtractor(CodeAttributesExtractor.create(getter))
    .buildInstrumenter();
```

All hand-written spans go through one helper. It does what the agent's enter/exit advices do: start a span as a child of the current context, make it current for the duration of the call so nested spans (Hibernate, JDBC) attach to it, and record an exception if one is thrown.

```java
// TracingInstrumenters.java
static <REQ, T> T traced(Instrumenter<REQ, Void> instrumenter, REQ request, ThrowingSupplier<T> call) throws Throwable {
  Context parent = Context.current();
  if (!instrumenter.shouldStart(parent, request)) {
    return call.get();
  }
  Context context = instrumenter.start(parent, request);
  T result;
  try (Scope ignored = context.makeCurrent()) {
    result = call.get();
  } catch (Throwable t) {
    instrumenter.end(context, request, null, t);
    throw t;
  }
  instrumenter.end(context, request, null, null);
  return result;
}
```

#### Step 4: Hibernate operation spans (agent: `hibernate-6.0`)

The agent rewrites Hibernate's `Session` and `Query` classes. Native code cannot change Hibernate. Instead it wraps the JPA `EntityManager` that the repositories use, which is the only way Spring Data reaches Hibernate. The same `BeanPostProcessor` gives every JPA repository a traced copy of the transaction-aware shared entity manager that Spring Data would otherwise inject:

```java
// RepositoryTracingPostProcessor.java (continued)
if (bean instanceof JpaRepositoryFactoryBean<?, ?, ?> jpaFactoryBean) {
  var shared = SharedEntityManagerCreator.createSharedEntityManager(this.entityManagerFactory.getObject());
  jpaFactoryBean.setEntityManager(TracingEntityManager.wrap(shared, this.instrumenters));
}
```

`TracingEntityManager` is a JDK dynamic proxy. It intercepts `find(Class, id, …)` (the agent's `Session.find <entity>`), wraps every query the entity manager creates, and passes every other call through unchanged:

```java
// TracingEntityManager.java: EntityManager proxy
public Object invoke(Object proxy, Method method, Object[] args) throws Throwable {
  String name = method.getName();
  if (name.equals("find") && args != null && args.length > 0 && args[0] instanceof Class<?> type) {
    return TracingInstrumenters.traced(instrumenters.hibernate(), "Session.find " + type.getName(),
        () -> invoke(target, method, args));
  }
  Object result = invoke(target, method, args);
  if (result == target) return proxy;
  if (name.startsWith("create") && name.contains("Query") && result != null) {
    return proxy(result, new QueryHandler(result, instrumenters));        // createQuery, createNamedQuery, ...
  }
  return result;
}

// TracingEntityManager.java: Query proxy
private static final Set<String> QUERY_EXECUTION = Set.of("list", "getResultList", "stream", "getResultStream",
    "uniqueResult", "getSingleResult", "getSingleResultOrNull", "uniqueResultOptional", "executeUpdate", "scroll");

public Object invoke(Object proxy, Method method, Object[] args) throws Throwable {
  if (QUERY_EXECUTION.contains(method.getName())) {
    return TracingInstrumenters.traced(instrumenters.hibernate(), operationNameForQuery(target),
        () -> invoke(target, method, args));
  }
  Object result = invoke(target, method, args);
  return (result == target) ? proxy : result;   // fluent setters (setParameter, setMaxResults) keep the proxy
}
```

The query span name is derived exactly as in the agent's `QueryInstrumentation` and `OperationNameUtil`. The HQL text of the query (Spring Data's derived queries are criteria queries, rendered back to HQL) goes through the same `SqlQueryAnalyzer`:

```java
// TracingEntityManager.java
static String operationNameForQuery(Object query) {
  String queryString = null;
  if (query instanceof Query<?> q) queryString = q.getQueryString();
  if (query instanceof SqmQuery sqm) {
    try { queryString = sqm.getSqmStatement().toHqlString(); } catch (RuntimeException ignored) { }
  }
  String operation = "Hibernate Query";
  SqlQuery info = ANALYZER.analyze(queryString, SqlDialect.DOUBLE_QUOTES_ARE_STRING_LITERALS);
  if (info.getOperationName() != null) {
    operation = info.getOperationName();                       // SELECT
    if (info.getCollectionName() != null) {
      operation += " " + info.getCollectionName();             // org.springframework.samples.petclinic.owner.Owner
    }
  }
  return operation;
}
```

The Hibernate instrumenter has no attribute extractors, like the agent's (its experimental `hibernate.session_id` attribute is off by default):

```java
Instrumenter.<String, Void>builder(openTelemetry, SCOPE_HIBERNATE, name -> name).buildInstrumenter();
```

#### Step 5: transaction commit span (agent: `hibernate-6.0`, `Transaction.commit`)

Spring commits a JPA transaction in `JpaTransactionManager.doCommit`, which calls `org.hibernate.Transaction.commit()`. The application declares its own transaction manager, which replaces Spring Boot's default (`@ConditionalOnMissingBean`). It is the same class with a span around the commit:

```java
// TracingJpaTransactionManager.java
class TracingJpaTransactionManager extends JpaTransactionManager {
  @Override
  protected void doCommit(DefaultTransactionStatus status) {
    TracingInstrumenters.traced(instrumenters.hibernate(), "Transaction.commit", () -> {
      super.doCommit(status);
      return null;
    });   // (checked-exception handling omitted)
  }
}
```

Only `SimpleJpaRepository` methods such as `findById` are transactional (`@Transactional(readOnly = true)`). Derived query methods such as `findByLastNameStartingWith` are not. So `Transaction.commit` appears under `OwnerRepository.findById` and not under the owner search, in both variants.

#### Wiring

```java
// TracingConfiguration.java
@Configuration(proxyBeanMethods = false)
class TracingConfiguration {
  @Bean
  static TracingInstrumenters tracingInstrumenters(ObjectProvider<OpenTelemetry> openTelemetry) {
    return new TracingInstrumenters(openTelemetry);          // the starter's OpenTelemetry bean, resolved lazily
  }
  @Bean
  static RepositoryTracingPostProcessor repositoryTracingPostProcessor(TracingInstrumenters instrumenters,
      ObjectProvider<EntityManagerFactory> entityManagerFactory) {
    return new RepositoryTracingPostProcessor(instrumenters, entityManagerFactory);
  }
  @Bean
  TracingJpaTransactionManager transactionManager(EntityManagerFactory emf, TracingInstrumenters instrumenters) {
    return new TracingJpaTransactionManager(emf, instrumenters);
  }
}
```

The post-processor beans are `static` and receive the `OpenTelemetry` bean through an `ObjectProvider`. A `BeanPostProcessor` is created before ordinary beans, and resolving the starter's beans that early would exclude them from post-processing.

#### What a developer of a typical Spring application would write

Steps 1 and 2 are the typical Spring Boot setup. Steps 3–5 are needed only because the comparison requires the agent's span set: in a typical application, data-access spans would come from the JDBC instrumentation alone, or from `@WithSpan` on chosen service methods. Matching the agent costs ~460 lines in 5 classes, and none of the application's own classes changed.

## 2. Trace equivalence: agent vs native

### 2.1 Method

1. **Capture** ([`scripts/traces/capture.sh`](scripts/traces/capture.sh)): start the variant with exactly the benchmark's JVM and `otel.*` options. The collector forwards OTLP as JSON to a small sink ([`sink.py`](scripts/traces/sink.py)) instead of discarding. Warm up with 3 rounds of all pages, then send each page of the k6 mix once with `User-Agent: trace-capture`. Pages: `/`, `/owners/find`, `/owners?lastName=`, `/owners?lastName=Davis`, `/owners/1`, `/owners/7`, `/vets.html`.
2. **Compare** ([`scripts/traces/tracetool.py`](scripts/traces/tracetool.py)), with the metric agreed in the interview:
   - spans of the same request are matched by **tree position + kind + name**; an unmatched span scores 0;
   - each matched span is scored on **all its attributes: span attributes + resource attributes**;
   - **key similarity** = Jaccard index of the attribute keys (|common| / |union|);
   - **value similarity** = share of common keys with equal values. Values that differ between any two processes by nature are not compared: `process.pid`, `process.command_args`, `service.instance.id`, `thread.id`, `thread.name`, `network.peer.port`;
   - H2's database name is a random UUID per process; it appears in JDBC span names and in `db.name` and is replaced by `<uuid>` on both sides;
   - per request = mean over its spans. **Acceptance: every request ≥ 90% key similarity and ≥ 80% value similarity.**

Captured data: [`raw/traces/`](raw/traces/) (`agent/traces.jsonl`, `native/traces.jsonl`, `compare.txt`, `compare.json`).

### 2.2 Result: accepted

| Request | Spans (agent = native) | Key similarity | Value similarity | Verdict |
|---|---|---|---|---|
| `/` | 1 | 100.0% | 96.3% | ✅ |
| `/owners/find` | 1 | 100.0% | 96.3% | ✅ |
| `/owners?lastName=` | 8 | 98.2% | 95.0% | ✅ |
| `/owners?lastName=Davis` | 6 | 98.2% | 95.1% | ✅ |
| `/owners/1` | 11 | 98.7% | 94.7% | ✅ |
| `/owners/7` | 11 | 98.7% | 94.7% | ✅ |
| `/vets.html` | 1 | 100.0% | 96.3% | ✅ |

**The span trees are identical** for every request: same spans, same names, same kinds, same nesting. Under load both variants export the same number of spans per request (smoke test at 1,720 req/s: agent 6.158, native 6.150).

The two remaining differences:

| Difference | Where | Cause | Fixable? |
|---|---|---|---|
| `telemetry.distro.name`: `opentelemetry-java-instrumentation` vs `opentelemetry-spring-boot-starter` | resource, every span | Each distribution names itself | Yes (override the resource attribute), but it is **kept**: it truthfully says which injection produced the trace |
| `db.user` = `sa` only in the agent | JDBC spans | The agent reads the user from `Driver.connect(url, properties)`; the starter's `DataSource` wrapper sees only the connection URL, which has no user | Not without replacing the starter's JDBC instrumentation |

Also different, but not attributes and therefore not scored: the **instrumentation scope** of each span (agent `io.opentelemetry.tomcat-10.0`, `io.opentelemetry.spring-data-1.8`, `io.opentelemetry.hibernate-6.0`; native `io.opentelemetry.spring-webmvc-6.0` and the application's own scopes `org.springframework.samples.petclinic.tracing.*`). `io.opentelemetry.jdbc` is the same in both.

### 2.3 Trace snapshots with differences highlighted

The deepest trace of the mix, `GET /owners/1` (11 spans), is shown below with every attribute side by side. `GET /owners?lastName=Davis`, the query path, is in [`raw/traces/snapshot-owners-davis.md`](raw/traces/snapshot-owners-davis.md). Legend: ✅ same · ➖ volatile, value not compared · ⚠️ **different value** · ❌ **present on one side only**.

#### Request `GET /owners/1`: key similarity 98.7%, value similarity 94.7%

| # | Span (kind, name) | Agent | Native | Keys | Values |
|---|---|---|---|---|---|
| 1 | SERVER GET /owners/{ownerId} | ✅ | ✅ | 100% | 96% |
| 2 | &nbsp;&nbsp;&nbsp;&nbsp;INTERNAL OwnerRepository.findById | ✅ | ✅ | 100% | 94% |
| 3 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;INTERNAL Session.find org.springframework.samples.petclinic.owner.Owner | ✅ | ✅ | 100% | 94% |
| 4 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT <uuid> | ✅ | ✅ | 96% | 95% |
| 5 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT <uuid>.visits | ✅ | ✅ | 96% | 95% |
| 6 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;INTERNAL Transaction.commit | ✅ | ✅ | 100% | 94% |
| 7 | &nbsp;&nbsp;&nbsp;&nbsp;INTERNAL OwnerRepository.findById | ✅ | ✅ | 100% | 94% |
| 8 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;INTERNAL Session.find org.springframework.samples.petclinic.owner.Owner | ✅ | ✅ | 100% | 94% |
| 9 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT <uuid> | ✅ | ✅ | 96% | 95% |
| 10 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT <uuid>.visits | ✅ | ✅ | 96% | 95% |
| 11 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;INTERNAL Transaction.commit | ✅ | ✅ | 100% | 94% |

**Resource attributes** (identical on every span of the process):

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `host.arch` | `amd64` | `amd64` | ✅ same |
| `host.name` | `main-pc` | `main-pc` | ✅ same |
| `os.description` | `Linux 6.6.87.2-microsoft-standard-WSL2` | `Linux 6.6.87.2-microsoft-standard-WSL2` | ✅ same |
| `os.type` | `linux` | `linux` | ✅ same |
| `os.version` | `6.6.87.2-microsoft-standard-WSL2` | `6.6.87.2-microsoft-standard-WSL2` | ✅ same |
| `process.command_args` | `/usr/lib/jvm/java-25-openjdk-amd64/bin/java -Xms1g -Xmx1g -Dserver.…` | `/usr/lib/jvm/java-25-openjdk-amd64/bin/java -Xms1g -Xmx1g -Dserver.…` | ➖ volatile (value not compared) |
| `process.executable.path` | `/usr/lib/jvm/java-25-openjdk-amd64/bin/java` | `/usr/lib/jvm/java-25-openjdk-amd64/bin/java` | ✅ same |
| `process.pid` | `384` | `1558` | ➖ volatile (value not compared) |
| `process.runtime.description` | `Ubuntu OpenJDK 64-Bit Server VM 25.0.4.1+1-1-24.04.4-Ubuntu` | `Ubuntu OpenJDK 64-Bit Server VM 25.0.4.1+1-1-24.04.4-Ubuntu` | ✅ same |
| `process.runtime.name` | `OpenJDK Runtime Environment` | `OpenJDK Runtime Environment` | ✅ same |
| `process.runtime.version` | `25.0.4.1+1-1-24.04.4-Ubuntu` | `25.0.4.1+1-1-24.04.4-Ubuntu` | ✅ same |
| `service.instance.id` | `<uuid>` | `<uuid>` | ➖ volatile (value not compared) |
| `service.name` | `petclinic` | `petclinic` | ✅ same |
| `service.version` | `4.0.0-SNAPSHOT` | `4.0.0-SNAPSHOT` | ✅ same |
| `telemetry.distro.name` | `opentelemetry-java-instrumentation` | `opentelemetry-spring-boot-starter` | ⚠️ **different value** |
| `telemetry.distro.version` | `2.31.1` | `2.31.1` | ✅ same |
| `telemetry.sdk.language` | `java` | `java` | ✅ same |
| `telemetry.sdk.name` | `opentelemetry` | `opentelemetry` | ✅ same |
| `telemetry.sdk.version` | `1.65.0` | `1.65.0` | ✅ same |

**Span 1: SERVER GET /owners/{ownerId}**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `client.address` | `127.0.0.1` | `127.0.0.1` | ✅ same |
| `http.request.method` | `GET` | `GET` | ✅ same |
| `http.response.status_code` | `200` | `200` | ✅ same |
| `http.route` | `/owners/{ownerId}` | `/owners/{ownerId}` | ✅ same |
| `network.peer.address` | `127.0.0.1` | `127.0.0.1` | ✅ same |
| `network.peer.port` | `45184` | `47846` | ➖ volatile (value not compared) |
| `network.protocol.version` | `1.1` | `1.1` | ✅ same |
| `server.address` | `127.0.0.1` | `127.0.0.1` | ✅ same |
| `server.port` | `8080` | `8080` | ✅ same |
| `thread.id` | `111` | `114` | ➖ volatile (value not compared) |
| `thread.name` | `http-nio-8080-exec-46` | `http-nio-8080-exec-51` | ➖ volatile (value not compared) |
| `url.path` | `/owners/1` | `/owners/1` | ✅ same |
| `url.scheme` | `http` | `http` | ✅ same |
| `user_agent.original` | `trace-capture` | `trace-capture` | ✅ same |

**Span 2: INTERNAL OwnerRepository.findById**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `code.function` | `findById` | `findById` | ✅ same |
| `code.namespace` | `org.springframework.samples.petclinic.owner.OwnerRepository` | `org.springframework.samples.petclinic.owner.OwnerRepository` | ✅ same |
| `thread.id` | `111` | `114` | ➖ volatile (value not compared) |
| `thread.name` | `http-nio-8080-exec-46` | `http-nio-8080-exec-51` | ➖ volatile (value not compared) |

**Span 3: INTERNAL Session.find org.springframework.samples.petclinic.owner.Owner**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `thread.id` | `111` | `114` | ➖ volatile (value not compared) |
| `thread.name` | `http-nio-8080-exec-46` | `http-nio-8080-exec-51` | ➖ volatile (value not compared) |

**Span 4: CLIENT SELECT <uuid>**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `db.connection_string` | `h2:mem:` | `h2:mem:` | ✅ same |
| `db.name` | `<uuid>` | `<uuid>` | ✅ same |
| `db.operation` | `SELECT` | `SELECT` | ✅ same |
| `db.statement` | `select o1_0.id,o1_0.address,o1_0.city,o1_0.first_name,o1_0.last_nam…` | `select o1_0.id,o1_0.address,o1_0.city,o1_0.first_name,o1_0.last_nam…` | ✅ same |
| `db.system` | `h2` | `h2` | ✅ same |
| `db.user` | `sa` |  | ❌ **agent only** |
| `thread.id` | `111` | `114` | ➖ volatile (value not compared) |
| `thread.name` | `http-nio-8080-exec-46` | `http-nio-8080-exec-51` | ➖ volatile (value not compared) |

**Span 5: CLIENT SELECT <uuid>.visits**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `db.connection_string` | `h2:mem:` | `h2:mem:` | ✅ same |
| `db.name` | `<uuid>` | `<uuid>` | ✅ same |
| `db.operation` | `SELECT` | `SELECT` | ✅ same |
| `db.sql.table` | `visits` | `visits` | ✅ same |
| `db.statement` | `select v1_0.pet_id,v1_0.id,v1_0.visit_date,v1_0.description from vi…` | `select v1_0.pet_id,v1_0.id,v1_0.visit_date,v1_0.description from vi…` | ✅ same |
| `db.system` | `h2` | `h2` | ✅ same |
| `db.user` | `sa` |  | ❌ **agent only** |
| `thread.id` | `111` | `114` | ➖ volatile (value not compared) |
| `thread.name` | `http-nio-8080-exec-46` | `http-nio-8080-exec-51` | ➖ volatile (value not compared) |

**Span 6: INTERNAL Transaction.commit**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `thread.id` | `111` | `114` | ➖ volatile (value not compared) |
| `thread.name` | `http-nio-8080-exec-46` | `http-nio-8080-exec-51` | ➖ volatile (value not compared) |

## 3. Application builds

Both jars are built from the **local** repository `D:\Puzzle\jfr\JFR\spring-petclinic` by [`scripts/01-build-app.sh`](scripts/01-build-app.sh) (`base`, `native` or `all`), as user `al` inside WSL:
1. `git clone` the local repository into `/opt/perf/src03` and check out the ref. For the native build, the `otel-bundle` module is packaged first and copied into `~/.m2`. Only committed content is built, so the Windows working tree (CRLF line endings, uncommitted edits) cannot leak in.
2. `./mvnw -B package -DskipTests -Dcheckstyle.skip -Dspring-javaformat.skip=true`.
3. Extract with `java -Djarmode=tools -jar <fat jar> extract`, as in task 01 (the fat jar has a global nested-jar lock, [01 tests.md §9](../01-java-agent/tests.md#9-the-spring-boot-nested-jar-lock-explained)). The commit is written to `GIT_COMMIT` next to the jar and recorded in every `run.json`.

| Jar | Ref | Path | Libraries |
|---|---|---|---|
| base | `500158f` (main) | `/opt/perf/app03-base` | 93 jars, no OpenTelemetry |
| native (measured) | `native-otel` (`d9ea833`) | `/opt/perf/app03-native` | 94 jars: the 93 of base + `petclinic-otel-bundle-2.31.1.jar` (the OTel library as one jar, §1.5 step 1b) |
| native-full (diagnostic) | `2556a4e` | `/opt/perf/app03-native-full` | 152 jars, 59 more than base (51 OpenTelemetry, incl. unused Kafka/WebFlux/RestTemplate modules). Used in P1 and D8 |
| native-trim (diagnostic) | `6810a07` | `/opt/perf/app03-native-trim` | 134 jars: unused starter modules excluded. Used in D9 |

Maven needs internet for the first native build (WSL mirrored mode, see the `wsl-bench-env` skill).

## 4. Hardware, host, WSL VM, software

Unchanged from task 01: see [01 setup.md §1–§3](../01-java-agent/setup.md#1-hardware-and-host-os). In short:
- AMD Ryzen 9 9950X, 32 GB, Windows 11 Pro; High performance power plan; WSL VM restricted to one logical CPU per physical core (`vmmemWSL` affinity `0x55555555`);
- WSL 2 VM: 16 vCPUs, 16 GB, no swap, **NAT** networking during measurements, `systemd-timesyncd` masked, keep-alive unit;
- distro **`Ubuntu-24.04`**, the Java distro of task 01. The .NET distro of task 02 is shut down during this task (only one distro may run during measurements);
- OpenJDK 25.0.4.1, OTel Java agent 2.31.1, OTel Collector 0.162.0, k6 v2.3.0, Python 3 + matplotlib.

Restore/verify procedure: [`.claude/skills/wsl-bench-env/SKILL.md`](../../.claude/skills/wsl-bench-env/SKILL.md).

## 5. Runtime configuration

JVM options, identical for all variants (as task 01): `-Xms1g -Xmx1g -XX:+AlwaysPreTouch -Xlog:gc*,safepoint:file=gc.log`, G1, `-Dserver.tomcat.threads.min-spare=200 -Dserver.tomcat.threads.max=200`.

OpenTelemetry options, **identical for `agent` and `native`** ([`bench.env`](scripts/bench.env) `OTEL_COMMON` + `AGENT_PROPS`):

```
-Dotel.service.name=petclinic
-Dotel.exporter.otlp.protocol=http/protobuf -Dotel.exporter.otlp.endpoint=http://127.0.0.1:4318
-Dotel.metrics.exporter=none -Dotel.logs.exporter=none
-Dotel.bsp.max.queue.size=65536 -Dotel.bsp.max.export.batch.size=4096 -Dotel.bsp.schedule.delay=200
```

`agent` adds `-javaagent:/opt/perf/agents/opentelemetry-javaagent.jar`. `native` adds nothing at the command line. Its jar carries `otel.instrumentation.common.thread-details.enabled=true` (to match the agent's default).

Default sampler (`parentbased_always_on`): every request is traced. The batch settings make the exporter deliver every span at 60% load. With the defaults the agent dropped spans above ~12,300 spans/s ([01 results.md §7](../01-java-agent/results.md#7-trace-export-the-agents-default-exporter-limit)); the starter uses the same `BatchSpanProcessor`.

## 6. Trace sink, isolation, metrics

Unchanged from task 01 ([01 setup.md §5–§6](../01-java-agent/setup.md#5-trace-sink)): OTel Collector with an OTLP receiver, `batch` and a `nop` exporter, running in every variant. The app, collector and k6 run as separate systemd units pinned to vCPUs 0–3 / 4–5 / 6–11; the samplers run on 12–15. Per run: 1 Hz cgroup/proc samples, the Windows host sampler, `jstat -compiler`, GC log, `jcmd` heap/metaspace/code cache, `smaps_rollup`, and the collector's accepted-span count.

## 7. Scripts

Task 01's scripts, copied and made variant-aware: a variant is `baseline`, `native` or `agent`, not an agent/JFR flag pair.

| Script | Purpose |
|---|---|
| [`01-build-app.sh`](scripts/01-build-app.sh) | Builds the base and native jars from the local repository (§3) |
| [`bench.env`](scripts/bench.env) | Paths, CPU sets, JVM and OTel settings; `app_jar <variant>`, `otel_props <variant>`; runs go to `/opt/perf/runs/t03/` |
| [`run-one.sh`](scripts/run-one.sh) | One run: `run-one.sh <variant> <jfr> <rate> <warmup> <measure> <outdir>`. `run.json` records `variant`, jar, git commit and OTel arguments |
| [`run-matrix.sh`](scripts/run-matrix.sh) | Variants × levels × repetitions, interleaved (`VARIANTS="baseline;native;agent"`) |
| [`campaign.sh`](scripts/campaign.sh) | Matrix + analysis + copy to `raw/<name>/` |
| [`final.sh`](scripts/final.sh) | The final campaign (task 01 schedule, three variants) |
| [`probe-then-final.sh`](scripts/probe-then-final.sh) | P1 native probe; starts `final.sh` only if P1 is flat (tests.md §6.3) |
| [`smoke.sh`](scripts/smoke.sh) | 30 s + 30 s pipeline check of all three variants ([`raw/smoke/`](raw/smoke/), not a result) |
| [`analyze.py`](scripts/analyze.py) | Summary and comparison tables, with Δ native, Δ agent and Δ agent vs native, and spans per request |
| [`plots.py`](scripts/plots.py), [`timeline.py`](scripts/timeline.py), [`flatness.py`](scripts/flatness.py) | Charts (variant colours: baseline blue, native green, agent orange) and the flatness check |
| [`progress.sh`](scripts/progress.sh) | Live progress of a running campaign |
| [`traces/capture.sh`](scripts/traces/capture.sh), [`sink.py`](scripts/traces/sink.py), [`otelcol-capture.yaml`](scripts/traces/otelcol-capture.yaml) | Trace capture for the equivalence check |
| [`traces/tracetool.py`](scripts/traces/tracetool.py) | `tree`, `compare` (acceptance check), `snapshot` (side-by-side tables in §2.3) |
| [`traces/check.sh`](scripts/traces/check.sh) | Capture + compare in one step |

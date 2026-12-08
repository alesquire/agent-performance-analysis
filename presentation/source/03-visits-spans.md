---
role: "Учебный слайд о ручной инструментации HTTP и JDBC в Java-сервисе PetClinic"
slide: "03"
section: "Сигналы"
duration_seconds: 90
message: "Инструментируем вызов метода. На входе открываем спан и берём атрибуты из входных данных. На выходе дописываем результат или ошибку и завершаем спан."
---

# Как из вызова метода получается спан

## Резюме

В `visits-service` добавляем SDK с OTLP-экспортом, Servlet-фильтр и обёртку `DataSource`. Фильтр заводит HTTP-спан до вызова `chain.doFilter()`. Метод HTTP известен сразу, шаблон маршрута сообщает Spring MVC, код ответа даёт Servlet-контейнер. JDBC-обёртка повторяет этот приём вокруг `executeQuery()` и получает родителя из текущего контекста.

## Слайд

![Ручная инструментация в visits-service. Слева код фильтра извлекает родителя из traceparent, записывает HTTP-метод, открывает спан и оборачивает chain.doFilter(). Справа код finishHttp() берёт маршрут из атрибута Spring MVC и код из Servlet-ответа. Внизу показано подключение JDBC-инструментации к DataSource.](./03-visits-spans.drawio.png)

## Заметки докладчика

Возвращаемся к [двум строкам `visits-service` на таймлайне](02-span.md). Разбираем синхронный `GET /pets/visits`. Фильтр ниже охватывает проход Servlet-цепочки через Spring MVC. `DispatcherServlet` находит контроллер, тот вызывает репозиторий, и Hibernate обращается к JDBC.

### Что добавили в приложение

В зависимости добавляем `io.opentelemetry:opentelemetry-sdk-extension-autoconfigure` и `io.opentelemetry:opentelemetry-exporter-otlp` версии `1.68.0`, а также `io.opentelemetry.instrumentation:opentelemetry-jdbc:2.34.0-alpha`. В демонстрационной конфигурации Servlet-фильтр и JDBC-обёртка отвечают за эти два вида спанов.

```dotenv
OTEL_SERVICE_NAME=visits-service
OTEL_PROPAGATORS=tracecontext
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_METRICS_EXPORTER=none
OTEL_LOGS_EXPORTER=none
```

Публикуем SDK как Spring-бин и отдаём Hibernate обёрнутый `DataSource`. В примере `visitsPool` — бин пула, который строим из настроек `spring.datasource`. Тот же экземпляр SDK передаём фильтру и JDBC-библиотеке.

```java
@Configuration(proxyBeanMethods = false)
class VisitsTracingConfig {
    @Bean(destroyMethod = "close")
    OpenTelemetrySdk openTelemetry() {
        return AutoConfiguredOpenTelemetrySdk.initialize()
                .getOpenTelemetrySdk();
    }

    @Bean(destroyMethod = "close")
    @ConfigurationProperties("spring.datasource.hikari")
    HikariDataSource visitsPool(DataSourceProperties settings) {
        return settings.initializeDataSourceBuilder()
                .type(HikariDataSource.class).build();
    }

    @Bean
    @Primary
    DataSource dataSource(OpenTelemetrySdk otel,
                          @Qualifier("visitsPool") DataSource pool) {
        return JdbcTelemetry.create(otel).wrap(pool);
    }
}
```

### HTTP SERVER вокруг `FilterChain.doFilter()`

Класс фильтра — новый компонент Spring Boot. При `startSpan()` SDK назначает `spanId` и фиксирует время начала. `traceId` наследуется от Gateway, если `traceparent` валиден. `makeCurrent()` связывает работу внутри `doFilter()` с этим HTTP-спаном. `end()` фиксирует время окончания и передаёт записанный спан процессору SDK для экспорта.

```java
@Component
final class VisitsTraceFilter extends OncePerRequestFilter {
    private static final TextMapGetter<HttpServletRequest> HEADERS =
            new TextMapGetter<>() {
                @Override
                public Iterable<String> keys(HttpServletRequest req) {
                    var names = req.getHeaderNames();
                    return names == null ? List.of() : Collections.list(names);
                }

                @Override
                public String get(HttpServletRequest req, String key) {
                    return req == null ? null : req.getHeader(key);
                }
            };

    private final Tracer tracer;
    private final TextMapPropagator propagator;

    VisitsTraceFilter(OpenTelemetrySdk otel) {
        tracer = otel.getTracer("petclinic.visits.http");
        propagator = otel.getPropagators().getTextMapPropagator();
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest req) {
        return !"GET".equals(req.getMethod())
                || !(req.getContextPath() + "/pets/visits").equals(req.getRequestURI());
    }

    @Override
    protected void doFilterInternal(HttpServletRequest req, HttpServletResponse res,
                                    FilterChain chain) throws ServletException, IOException {
        Context parent = propagator.extract(Context.current(), req, HEADERS);
        Span span = tracer.spanBuilder(req.getMethod())
                .setParent(parent)
                .setSpanKind(SpanKind.SERVER)
                .setAttribute("http.request.method", req.getMethod())
                .startSpan();

        boolean failed = false;
        try (Scope scope = span.makeCurrent()) {
            chain.doFilter(req, res);
        } catch (ServletException | IOException | RuntimeException | Error error) {
            failed = true;
            span.recordException(error);
            span.setAttribute("error.type", error.getClass().getName());
            span.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            try {
                finishHttp(span, req, res, failed);
            } finally {
                span.end();
            }
        }
    }

    private static void finishHttp(Span span, HttpServletRequest req,
                                   HttpServletResponse res, boolean failed) {
        Object match = req.getAttribute(HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
        if (match instanceof String route) {
            span.setAttribute("http.route", route);
            span.updateName(req.getMethod() + " " + route);
        }

        if (!failed || res.isCommitted()) {
            int status = res.getStatus();
            span.setAttribute("http.response.status_code", (long) status);
            if (status >= 500 && !failed) {
                span.setAttribute("error.type", Integer.toString(status));
                span.setStatus(StatusCode.ERROR);
            }
        }
    }
}
```

На входе покажите `req.getMethod()` и заголовок `traceparent`. Заголовок задаёт родителя, метод становится атрибутом. После вызова раскройте `finishHttp()`. Spring MVC уже положил сопоставленный шаблон в атрибут запроса, а Servlet-ответ содержит код, например `200`. При исключении фильтр пишет событие и тип ошибки. Если формирование ответа перешло к контейнеру после выхода из фильтра, окончательный код потребует хука контейнера.

### JDBC CLIENT вокруг `PreparedStatement.executeQuery()`

`JdbcTelemetry.create(otel).wrap(pool)` подменяет `DataSource`, который получает Hibernate. При подготовке `PreparedStatement` JDBC-обёртка запоминает SQL. При `executeQuery()` она берёт родителя из `Context.current()`, открывает спан `CLIENT` и извлекает сведения об операции и БД из SQL и метаданных соединения. Возврат драйвера или исключение завершает этот спан. У HTTP и JDBC остаются разные `spanId` и общий `traceId`.

Спросить зал, что нужно знать, чтобы обернуть следующий метод. Нужны точка входа, точка выхода и источники атрибутов. [На слайде про Java Agent](06-java-agent.md) возвращаемся к этому приёму и показываем, как агент встраивает такие обработчики на входе и выходе поддерживаемого метода.

## Источники

- [Spring. OncePerRequestFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/OncePerRequestFilter.html)
- [Spring MVC. Источник шаблона маршрута](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/servlet/HandlerMapping.html#BEST_MATCHING_PATTERN_ATTRIBUTE)
- [OpenTelemetry. Java API и контекст](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry. Конфигурация Java SDK](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry. Атрибуты HTTP-спанов](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)
- [OpenTelemetry. JDBC-библиотека 2.34.0](https://github.com/open-telemetry/opentelemetry-java-instrumentation/tree/v2.34.0/instrumentation/jdbc/library)

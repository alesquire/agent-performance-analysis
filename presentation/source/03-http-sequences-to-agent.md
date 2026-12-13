---
role: "Вопрос и ответ о переходе от ручной обёртки к OpenTelemetry Java Agent"
slide: "03c.1"
section: "Сигналы"
duration_seconds: 18
message: "Зная методы инфраструктуры и их аргументы, описываем сигнатуры и перехватчики в библиотеке правил. Java Agent с Byte Buddy применяет эти правила при загрузке классов."
---

# Как поставить одну обёртку в разных сервисах?

## Резюме

Мы знаем, какие вызовы оборачивать для HTTP-спана. Например, Tomcat принимает разные маршруты через `CoyoteAdapter.service(Request, Response)`, где доступны запрос и ответ. Соберём библиотеку правил, в которой для каждого поддерживаемого метода есть признаки для поиска и код перехвата. JVM запускает Java Agent через `-javaagent`. При загрузке подходящего класса Byte Buddy добавляет вызовы Advice вокруг метода.

## Слайд

![Ответ на вопрос об общей обёртке. Библиотека правил описывает сигнатуру метода и Advice. JVM запускает Java Agent через -javaagent. При загрузке класса Byte Buddy добавляет вызовы Advice. На каждом HTTP-запросе Advice открывает и завершает спан.](./03-http-sequences-to-agent.drawio.png)

## Заметки докладчика

Начните с вопроса из заголовка. В ручном фильтре мы сами добавили код до и после вызова. Вернитесь к общей для предыдущих диаграмм стрелке `Http11Processor → CoyoteAdapter.service(req, res)`. Здесь уже есть нужные аргументы. Можно один раз описать, как узнать этот метод и что сделать на его входе и выходе.

- **Библиотека правил.** В OpenTelemetry Java Agent это модули инструментации для поддерживаемых библиотек и версий. Правило выбирает класс, имя метода и типы аргументов. Связанный с ним `Advice` получает нужные аргументы и вызывает код трассировки.
- **Java Agent.** Опция запуска поручает JVM загрузить JAR агента и вызвать его `premain` до старта приложения. Агент регистрирует трансформер классов. Пример команды, если оба JAR лежат в текущей папке.

  ```powershell
  java -javaagent:opentelemetry-javaagent.jar -jar petclinic-visits-service.jar
  ```

- **Byte Buddy.** Библиотека работает с байткодом класса. При совпадении с правилом она добавляет вызовы Advice в метод. На запросе входной Advice извлекает контекст и открывает спан. При выходе Advice читает результат обработки и завершает спан.

Теперь разделим два момента. Сначала JVM запускает агент и Byte Buddy добавляет перехватчик при загрузке класса. Затем этот Advice выполняется при каждом вызове метода. [Что происходит при запуске JVM и при вызове метода](03-http-sequences-with-agent.md)

## Источники

- [OpenTelemetry Java Agent. Модули, правила сопоставления и Advice](https://opentelemetry.io/docs/zero-code/java/agent/extensions/)
- [Java Instrumentation. Запуск агента из командной строки](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [OpenTelemetry. Правило выбора метода Tomcat](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/tomcat/tomcat-common-7.0/javaagent/src/main/java/io/opentelemetry/javaagent/instrumentation/tomcat/common/v7_0/TomcatServerHandlerInstrumentation.java)

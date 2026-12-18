---
role: "Переход от инструментации средствами Spring к автоматическому сбору телеметрии"
slide: "03c-zero-code"
section: "Сигналы"
show_section: false
layout: "emblems"
duration_seconds: 18
message: "А если мы не хотим или не можем менять код приложения? Хотим, чтобы телеметрия собиралась автоматически."
---

# А если код менять нельзя или не хочется?

## Резюме

Автоинструментация позволяет подключить сбор телеметрии к готовому приложению. На слайде показаны OpenTelemetry, DataDog, Dynatrace, Splunk и секретный гость.

## Слайд

Индустрия идёт другим путём.

![Четыре эмблемы и знак вопроса](./03-http-sequences-00-zero-code.drawio.png)

- OpenTelemetry
- DataDog
- Dynatrace
- Splunk
- Секретный игрок

Автоинструментация – пусть оно заработает САМО!

## Заметки докладчика

Есть и другой распространённый запрос. Мы не хотим или не можем менять код сервиса. Например, приложение уже собрано, и у нас есть только JAR. Хотим подключить сбор телеметрии к этой сборке. Посмотрим на примере OpenTelemetry, какие вызовы агент может инструментировать автоматически.

## Источники эмблем

- [OpenTelemetry. Эмблема из репозитория CNCF](https://github.com/cncf/artwork/blob/main/projects/opentelemetry/icon/color/opentelemetry-icon-color.svg)
- [Datadog. Logos & Press Kit](https://www.datadoghq.com/about/resources/)
- [Dynatrace. Эмблема из Devicon](https://plainicons.com/icons/devicon/dynatrace)
- [Splunk. Бренд-материалы Cisco](https://brand-assets.security.cisco.com/)

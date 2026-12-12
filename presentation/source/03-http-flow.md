---
role: "Исходная последовательность HTTP-запроса без трассировки в visits-service"
slide: "03a"
section: "Сигналы"
duration_seconds: 18
message: "Показываем исходный HTTP-запрос и метод VisitResource.read()."
---

# HTTP-запрос без трассировки

## Резюме

Tomcat передаёт запрос через цепочку фильтров в Spring MVC. `VisitResource.read()` вызывает репозиторий, а Spring MVC возвращает результат в JSON.

## Слайд

![Слева последовательность GET /pets/visits без трассировки. Tomcat передаёт запрос через Servlet-цепочку в Spring MVC, который вызывает VisitResource.read и возвращает JSON. Справа исходный метод VisitResource.read.](./03-http-flow.drawio.png)

## Заметки докладчика

Исходное состояние для сравнения. Трассировка внутри `visits-service` выключена. Дорожка Servlet-цепочки сворачивает обычные фильтры. Зелёная стрелка `read(petIds)` от Spring MVC к `VisitResource` — это вызов метода `public Visits read(...)`, объявленного в правой колонке. На [следующем слайде](03-http-manual-sequence.md) зарегистрируем фильтр для `/pets/visits`. Фильтр продолжит эту же цепочку вызовом `chain.doFilter(...)`.

## Источники

- [Spring PetClinic. Исходный метод VisitResource.read](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-visits-service/src/main/java/org/springframework/samples/petclinic/visits/web/VisitResource.java#L66-L70)

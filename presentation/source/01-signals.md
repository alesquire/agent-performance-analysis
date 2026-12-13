---
role: "Черновик слайда доклада о наблюдаемости Java"
slide: "01"
section: "Сигналы"
duration_seconds: 80
message: "Фронтенд начал медленно отвечать. Логи, трейсы и метрики помогут найти причину."
---

# Почему тормозит фронтенд?

## Резюме

Карточка питомца открывается медленно. На примере PetClinic разберём, как найти причину по логам, трейсам и метрикам.

## Слайд

Нужна наблюдаемость — **логи, трейсы и метрики**.

![В учебном примере фронтенд ждёт карточку питомца 750 мс. Он запрашивает её у Gateway, который вызывает Customers и Visits. Visits читает БД визитов.](./01-petclinic-calls.drawio.png)

## Заметки докладчика

В учебном примере карточка открывается за 750 мс. Таймлайн начинается на входе в Gateway. Внутри этого интервала вызов базы визитов занимает 700 мс. [Таймлайн запроса](02-span.md)

## Источники

- [PetClinic. Фронтенд и API Gateway](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/README.md#starting-services-locally-without-docker)
- [PetClinic. Контроллер API Gateway](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-api-gateway/src/main/java/org/springframework/samples/petclinic/api/boundary/web/ApiGatewayController.java)
- [PetClinic. Маршрут Customers Service](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-customers-service/src/main/java/org/springframework/samples/petclinic/customers/web/OwnerResource.java)
- [PetClinic. Запрос к Visits Service](https://github.com/spring-petclinic/spring-petclinic-microservices/blob/main/spring-petclinic-api-gateway/src/main/java/org/springframework/samples/petclinic/api/application/VisitsServiceClient.java)
- [Spring Boot Actuator. Метрики HTTP и JVM](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [OpenTelemetry. Клиентские спаны обращений к БД](https://opentelemetry.io/docs/specs/semconv/db/database-spans/#span-definition)

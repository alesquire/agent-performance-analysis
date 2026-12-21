---
role: "Редактируемый Java-пример HTTP-метода read() с прямым вызовом JDBC"
slide: "03-read-jdbc"
section: "Сигналы"
show_section: false
duration_seconds: 18
message: "В методе read() отдельно видны получение соединения, выполнение SQL и обработка результата."
---

# (почти) весь код сервиса

## Резюме

HTTP-обработчик получает идентификатор питомца, берёт соединение из пула, выполняет параметризованный SQL-запрос и возвращает список визитов.

## Слайд

```java
@GetMapping("pets/visits")
public Visits read(@RequestParam("petId") int petId) throws SQLException {
    String sql = "SELECT * FROM visits WHERE pet_id = ?";
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setInt(1, petId);
        List<Visit> visits = new ArrayList<>();
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                visits.add(mapVisit(rows));
            }
        }
        return new Visits(visits);
    }
}
```

## Заметки докладчика

Маршрут и имя метода взяты из PetClinic. В этом примере обрабатываем один `petId` и обращаемся к JDBC из контроллера. `dataSource` предоставляет соединения из пула, а `mapVisit()` преобразует строку результата в объект `Visit`. Ожидание соединения приходится на `getConnection()`, а выполнение SQL начинается в `executeQuery()`.

[Диаграмма последовательности от HTTP до JDBC](backup/03-http-flow.md)

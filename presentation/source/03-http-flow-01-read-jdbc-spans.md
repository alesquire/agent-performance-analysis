---
role: "Точки измерений в коде HTTP-обработчика"
slide: "03-http-flow-01-read-jdbc-spans"
section: "Сигналы"
show_section: false
layout: "annotated-code"
---

# (почти) весь код сервиса

## Резюме

Поверх Java-кода показаны точки сбора HTTP-спана, JDBC-спана и метрики свободных соединений.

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

## Визуал

![HTTP Span у входа в read(), JDBC Span у executeQuery() и Free connections metric возле получения соединения.](./03-http-flow-01-read-jdbc-spans.drawio.png)

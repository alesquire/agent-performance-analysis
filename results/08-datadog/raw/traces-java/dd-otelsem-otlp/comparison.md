| Request | OTel spans | Datadog spans | Keys (all) | Values (all) | Keys (w/o DD internal) | Values (w/o DD internal) |
|---|---|---|---|---|---|---|
| `/` | 1 | 3 | 4% | 20% | 4% | 20% |
| `/owners/find` | 1 | 3 | 4% | 20% | 4% | 20% |
| `/owners` | 8 | 8 | 1% | 4% | 1% | 4% |
| `/owners` | 6 | 7 | 1% | 5% | 1% | 5% |
| `/owners/1` | 11 | 9 | 1% | 3% | 1% | 3% |
| `/owners/7` | 11 | 9 | 1% | 3% | 1% | 3% |
| `/vets.html` | 1 | 3 | 4% | 20% | 4% | 20% |
| **mean** | 5.6 | 6.0 | **2%** | **11%** | **2%** | **11%** |

Roles per request (OTel → Datadog):

- `/`: {'server': 1} → {'controller': 1, 'server': 2}
- `/owners/find`: {'server': 1} → {'controller': 1, 'server': 2}
- `/owners`: {'hibernate': 2, 'jdbc': 4, 'repository': 1, 'server': 1} → {'controller': 1, 'other:OwnerRepository.findByLastNameStartingWith': 1, 'other:select count(o1_0.id) from owners o1_0 where o1_0.last_name like ? escape ?': 1, "other:select o1_0.id,o1_0.address,o1_0.city,o1_0.first_name,o1_0.last_name,o1_0.telephone from owners o1_0 where o1_0.last_name like ? escape '\\' fetch first ? rows only": 1, 'other:select p1_0.owner_id,p1_0.id,p1_0.birth_date,p1_0.name,t1_0.id,t1_0.name from pets p1_0 left join types t1_0 on t1_0.id=p1_0.type_id where p1_0.owner_id in (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) order by p1_0.name': 1, 'other:select v1_0.pet_id,v1_0.id,v1_0.visit_date,v1_0.description from visits v1_0 where v1_0.pet_id in (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) order by v1_0.visit_date': 1, 'server': 2}
- `/owners`: {'hibernate': 1, 'jdbc': 3, 'repository': 1, 'server': 1} → {'controller': 1, 'other:OwnerRepository.findByLastNameStartingWith': 1, "other:select o1_0.id,o1_0.address,o1_0.city,o1_0.first_name,o1_0.last_name,o1_0.telephone from owners o1_0 where o1_0.last_name like ? escape '\\' fetch first ? rows only": 1, 'other:select p1_0.owner_id,p1_0.id,p1_0.birth_date,p1_0.name,t1_0.id,t1_0.name from pets p1_0 left join types t1_0 on t1_0.id=p1_0.type_id where p1_0.owner_id in (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) order by p1_0.name': 1, 'other:select v1_0.pet_id,v1_0.id,v1_0.visit_date,v1_0.description from visits v1_0 where v1_0.pet_id in (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) order by v1_0.visit_date': 1, 'server': 2}
- `/owners/1`: {'hibernate': 4, 'jdbc': 4, 'repository': 2, 'server': 1} → {'controller': 1, 'other:OwnerRepository.findById': 2, 'other:select o1_0.id,o1_0.address,o1_0.city,o1_0.first_name,o1_0.last_name,o1_0.telephone,p1_0.owner_id,p1_0.id,p1_0.birth_date,p1_0.name,t1_0.id,t1_0.name from owners o1_0 left join pets p1_0 on o1_0.id=p1_0.owner_id left join types t1_0 on t1_0.id=p1_0.type_id where o1_0.id=? order by p1_0.name': 2, 'other:select v1_0.pet_id,v1_0.id,v1_0.visit_date,v1_0.description from visits v1_0 where v1_0.pet_id=? order by v1_0.visit_date': 2, 'server': 2}
- `/owners/7`: {'hibernate': 4, 'jdbc': 4, 'repository': 2, 'server': 1} → {'controller': 1, 'other:OwnerRepository.findById': 2, 'other:select o1_0.id,o1_0.address,o1_0.city,o1_0.first_name,o1_0.last_name,o1_0.telephone,p1_0.owner_id,p1_0.id,p1_0.birth_date,p1_0.name,t1_0.id,t1_0.name from owners o1_0 left join pets p1_0 on o1_0.id=p1_0.owner_id left join types t1_0 on t1_0.id=p1_0.type_id where o1_0.id=? order by p1_0.name': 2, 'other:select v1_0.pet_id,v1_0.id,v1_0.visit_date,v1_0.description from visits v1_0 where v1_0.pet_id=? order by v1_0.visit_date': 2, 'server': 2}
- `/vets.html`: {'server': 1} → {'controller': 1, 'server': 2}

Common keys per matched role (w/o DD internal), times seen:

- server: `http.route`, `service.name`, `telemetry.sdk.language`, `telemetry.sdk.name`, `telemetry.sdk.version`, `thread.id`, `thread.name`

#!/usr/bin/env bash
# Clones, builds and extracts Spring PetClinic. Run as the benchmark user (al) inside WSL:
#   wsl -d Ubuntu-24.04 -- bash /mnt/d/Puzzle/jfr/JFR/results/01-java-agent/scripts/01-build-app.sh
#
# The app is run from the *extracted* layout (plain jar + lib/), not the executable fat jar:
# in the fat jar every classpath resource lookup goes through Spring Boot's nested-jar handler,
# whose UrlJarFiles$Cache is a global lock. PetClinic resolves every page link as a potential static
# resource (uncached misses), so near saturation that lock dominates the results (see tests.md).
set -euo pipefail

PETCLINIC_COMMIT="${PETCLINIC_COMMIT:-500158f732419217507c7656904b8e6aa1bcc0d6}"
SRC=/opt/perf/spring-petclinic
DEST=/opt/perf/app

[[ -d $SRC ]] || git clone -q https://github.com/spring-projects/spring-petclinic.git "$SRC"
cd "$SRC"
git fetch -q origin || true
git checkout -q "$PETCLINIC_COMMIT"
./mvnw -q -B package -DskipTests -Dcheckstyle.skip -Dspring-javaformat.skip=true

fatjar=$(ls target/spring-petclinic-*.jar | grep -v plain | head -1)
rm -rf "$DEST"
java -Djarmode=tools -jar "$fatjar" extract --destination "$DEST"
ls "$DEST"
echo "app jar: $(ls "$DEST"/*.jar)  libs: $(ls "$DEST"/lib | wc -l)"

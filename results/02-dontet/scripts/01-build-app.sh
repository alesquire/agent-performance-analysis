#!/usr/bin/env bash
# Clones the IntentArchitect PetClinic sample, applies the .NET 10 benchmark port and publishes it.
# Run as the benchmark user (al) inside WSL; the first run needs internet (NuGet), later runs use the
# NuGet cache in ~/.nuget/packages:
#   wsl -d Ubuntu-24.04-dotnet -u al -- bash /mnt/d/Puzzle/jfr/JFR/results/02-dontet/scripts/01-build-app.sh
#
# petclinic-net10.patch (see setup.md "Application under test"):
#   - net7.0 -> net10.0; EF Core / Microsoft.Extensions 7.0.x -> 10.0.12
#   - EF Core InMemory/SqlServer providers -> SQLite in-memory (shared cache), schema + Spring PetClinic seed data
#   - implements GET /api/owners/*/lastname/{lastName} (upstream threw NotImplementedException)
#   - fixes upstream Startup.cs, which did not compile against the generated code
# Published framework-dependent, Release, JIT (no ReadyToRun / NativeAOT), like a typical deployment.
set -euo pipefail
. /etc/profile.d/dotnet.sh

REPO=https://github.com/IntentArchitect/Samples.PetClinic.git
COMMIT="${PETCLINIC_NET_COMMIT:-7ef7d123175a941e1a8d86d6a889cc7d265d673a}"
SRC=/opt/perf/petclinic-net-src
DEST=/opt/perf/app-net
HERE=$(cd "$(dirname "$0")" && pwd)

[[ -d $SRC/.git ]] || git clone -q "$REPO" "$SRC"
cd "$SRC"
# fetch only if the pinned commit is missing (NAT mode has no internet: a fetch would hang ~2 min)
git cat-file -e "$COMMIT^{commit}" 2>/dev/null || git fetch -q origin
git checkout -q -f "$COMMIT"
git clean -qfdx
git apply --whitespace=nowarn "$HERE/petclinic-net10.patch"

cd source/dotnet-petclinic-rest
rm -rf "$DEST"
# NuGetAudit=false: the audit queries nuget.org, which hangs offline (NAT mode); the advisory is noted below.
# NU1903: AutoMapper 12.0.1 advisory (DoS via deep object graphs); irrelevant for a local benchmark, and
# AutoMapper >= 15 needs a commercial license key, so the sample's version is kept.
dotnet publish PetClinic.Api/PetClinic.Api.csproj -c Release -o "$DEST" "-p:NoWarn=NU1903%3BCS8632" -p:NuGetAudit=false -nologo -v q
echo "app: $DEST/PetClinic.Api.dll ($(ls "$DEST"/*.dll | wc -l) dlls, $(du -sh "$DEST" | cut -f1))"

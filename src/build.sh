#!/bin/bash
# Compiles S282AuxTender.dll against the installed game.  build.sh <output folder>
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GAME="${DV_GAME:-/b/SteamLibrary/steamapps/common/Derail Valley}"; M="$(cygpath -m "$GAME/DerailValley_Data/Managed")"
NET="/c/Program Files/dotnet"; CSC="$(ls -d "$NET/sdk/"*/Roslyn/bincore/csc.dll | sort -V | tail -1)"; refs=()
for f in mscorlib netstandard System System.Core Assembly-CSharp DV.ThingTypes DV.Utils DV.Simulation DV.BrakeSystem UnityEngine UnityEngine.CoreModule \
         UnityModManager/UnityModManager UnityModManager/0Harmony; do refs+=("-r:$M/$f.dll"); done
for f in DVCarChanger/CarChanger.Common DVCarChanger/CarChanger.Game DVLangHelper/DVLangHelper.Data SkinManagerMod/SkinManagerMod; do
  refs+=("-r:$(cygpath -m "$GAME/Mods/$f.dll")"); done
mkdir -p "$1" && "$NET/dotnet.exe" "$(cygpath -m "$CSC")" -nologo -nostdlib -noconfig -target:library -optimize+ -deterministic+ -langversion:9 \
  "-out:$(cygpath -m "$1")/S282AuxTender.dll" "${refs[@]}" "$(cygpath -m "$HERE/AuxTender.cs")" && ls -la "$1/S282AuxTender.dll"

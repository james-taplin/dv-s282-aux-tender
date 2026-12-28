#!/bin/bash
# Builds the whole mod into build/S282_AuxTender and checks it.
# Needs Unity 2019.4.40f1, the .NET SDK, and Python with UnityPy, numpy and Pillow.
# work/stock (the game's own tender, from tools/extract.py) must exist already.
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
UNITY="${UNITY:-/b/Games/Unity 2019.4.40f1/Editor/Unity.exe}"
PY="${PY:-/c/Users/james/Desktop/Derail Valley Mods/Claudes Place/.venv312/Scripts/python.exe}"
OUT=build/S282_AuxTender; mkdir -p "$OUT"
"$PY" -W ignore tools/model.py > build/model.log && "$PY" tools/unity_input.py || exit 1
bash src/build.sh build/dll & dll=$!
"$UNITY" -batchmode -quit -projectPath "$(cygpath -w "$PWD/UnityProject")" -executeMethod AuxTenderBuild.Run -logFile "$(cygpath -w "$PWD/build/unity.log")"
unity=$?
grep -aE "AUX TENDER EXPORTED|error CS|^[A-Za-z]*Exception|No valid Unity|^Front rig" build/unity.log | sort -u
wait $dll && [ $unity = 0 ] || exit 1
cp build/pack/ccl_bundle build/dll/S282AuxTender.dll mod/Info.json "$OUT/" && "$PY" tools/check.py "$OUT"

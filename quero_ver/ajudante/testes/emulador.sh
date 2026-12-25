#!/bin/bash
# Liga um Android emulado, sem tela, e espera ele acabar de ligar. As imagens já têm de estar instaladas.
# Uso: bash emulador.sh NOME IMAGEM MODELO PORTA [opções do emulador]
set -euo pipefail
NOME="$1" IMAGEM="$2" MODELO="$3" PORTA="$4"
shift 4
# Sem dizer a pasta, um programa guarda o aparelho numa e o outro o procura noutra.
export ANDROID_AVD_HOME="$HOME/avd"
mkdir -p "$ANDROID_AVD_HOME"
echo no | "$ANDROID_HOME/cmdline-tools/latest/bin/avdmanager" create avd -n "$NOME" -k "$IMAGEM" -d "$MODELO" > "$NOME.criou.txt" 2>&1 || { cat "$NOME.criou.txt"; exit 1; }
nohup "$ANDROID_HOME/emulator/emulator" -avd "$NOME" -port "$PORTA" -no-window -no-audio -no-boot-anim -gpu swiftshader_indirect -no-snapshot "$@" > "$NOME.txt" 2>&1 &
EMULADOR=$!
adb() { "$ANDROID_HOME/platform-tools/adb" -s "emulator-$PORTA" "$@"; }
for _ in $(seq 1 120); do
  [ "$(adb shell getprop sys.boot_completed 2> /dev/null | tr -d '\r')" = 1 ] && { echo "$NOME ligou: Android $(adb shell getprop ro.build.version.release)"; exit 0; }
  kill -0 "$EMULADOR" 2> /dev/null || break
  sleep 3
done
tail -40 "$NOME.txt"
exit 1

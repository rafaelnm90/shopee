#!/bin/bash
# Deixa uma máquina do GitHub pronta para emular aparelhos com estas imagens: bash preparar.sh IMAGEM...
set -euo pipefail
echo 'KERNEL=="kvm", GROUP="kvm", MODE="0666", OPTIONS+="static_node=kvm"' | sudo tee /etc/udev/rules.d/99-kvm.rules > /dev/null
sudo udevadm control --reload-rules
sudo udevadm trigger --name-match=kvm
sudo apt-get install -y -qq libpulse0 imagemagick > /dev/null 2>&1
# O yes acaba com erro quando o sdkmanager para de ler.
yes 2> /dev/null | "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" "$@" emulator platform-tools > instalou.txt 2>&1 || tail -20 instalou.txt
"$ANDROID_HOME/platform-tools/adb" start-server
echo "$ANDROID_HOME/platform-tools" >> "$GITHUB_PATH"

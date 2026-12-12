#!/bin/bash
# Constrói o ajudante do celular do robô (P383 1) sem Gradle, com as ferramentas do Android SDK que o runner do GitHub
# já tem: aapt2 (o manifesto), javac, d8 (o código do Android), zipalign e apksigner. Cada construção assina com uma
# chave nova, de senha sorteada: o servidor, que instala, tira a versão de antes quando a assinatura não bate
# (celular_robo.instalar_o_ajudante). Uso: bash ajudante_celular/construir.sh SAIDA.apk
set -euo pipefail
SAIDA="$(realpath -m "${1:-ajudante_celular.apk}")"
PASTA="$(cd "$(dirname "$0")" && pwd)"
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-/usr/local/lib/android/sdk}}"
FERRAMENTAS="$(ls -d "$SDK"/build-tools/* | sort -V | tail -1)"
PLATAFORMA="$(ls -d "$SDK"/platforms/android-* | sort -V | tail -1)/android.jar"
TRABALHO="$(mktemp -d)"
trap 'rm -rf "$TRABALHO"' EXIT

"$FERRAMENTAS/aapt2" link -o "$TRABALHO/base.apk" --manifest "$PASTA/AndroidManifest.xml" -I "$PLATAFORMA" \
    --min-sdk-version 30 --target-sdk-version 34 --version-code 1 --version-name 1.0
mkdir -p "$TRABALHO/classes"
javac -source 8 -target 8 -bootclasspath "$PLATAFORMA" -Xlint:-options -d "$TRABALHO/classes" \
    $(find "$PASTA/src" -name '*.java')
"$FERRAMENTAS/d8" --release --min-api 30 --lib "$PLATAFORMA" --output "$TRABALHO" \
    $(find "$TRABALHO/classes" -name '*.class')
(cd "$TRABALHO" && zip -q base.apk classes.dex)
"$FERRAMENTAS/zipalign" -f -p 4 "$TRABALHO/base.apk" "$TRABALHO/alinhado.apk"
SENHA="$(openssl rand -hex 16)"
keytool -genkeypair -keystore "$TRABALHO/chave.jks" -storepass "$SENHA" -keypass "$SENHA" -alias ajudante \
    -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Ajudante do robo" -noprompt >/dev/null 2>&1
"$FERRAMENTAS/apksigner" sign --ks "$TRABALHO/chave.jks" --ks-pass "pass:$SENHA" --key-pass "pass:$SENHA" \
    --out "$SAIDA" "$TRABALHO/alinhado.apk"
"$FERRAMENTAS/apksigner" verify "$SAIDA"
echo "ajudante do celular: $(stat -c %s "$SAIDA") bytes"

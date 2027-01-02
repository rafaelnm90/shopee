#!/bin/bash
# Monta um aplicativo de Android sem Gradle, com as ferramentas do Android SDK: o ajudante, desta pasta, ou o tocador e o leitor
# dos testes. Uso: bash montar.sh PASTA SAIDA.apk [VERSAO]
#
# No GitHub, as ferramentas são as do SDK que já vem na máquina. Fora dele, as do apt (aapt2, apksigner, zipalign), com o
# android.jar em ANDROID_JAR, o framework-res.apk do pacote android-framework-res em ANDROID_RES e o r8.jar, que tem o d8, em
# R8_JAR.
#
# Assina com a chave de CHAVE (um .p12) e a senha de SENHA_DA_CHAVE. O celular só troca um aplicativo pela versão nova quando
# as duas têm a mesma assinatura. Sem a chave, faz uma na hora, que só serve para os testes, e deixa o aplicativo falar com o
# servidor de mentira, sem https. Em CHAVE_DE_TESTE, essa fica guardada, para montar depois a versão que vai no lugar desta.
set -euo pipefail
PASTA="$(realpath "$1")"
SAIDA="$(realpath -m "$2")"
VERSAO="${3:-1}"
TRABALHO="$(mktemp -d)"
trap 'rm -rf "$TRABALHO"' EXIT

SDK="${ANDROID_HOME:-}"
if [ -d "$SDK/build-tools" ]; then
  PATH="$(ls -d "$SDK"/build-tools/* | sort -V | tail -1):$PATH"
  : "${ANDROID_JAR:=$(ls -d "$SDK"/platforms/android-3[4-9]* | sort -V | head -1)/android.jar}"
fi
d8() { if [ -n "${R8_JAR:-}" ]; then java -cp "$R8_JAR" com.android.tools.r8.D8 "$@"; else command d8 "$@"; fi; }

cp "$PASTA/AndroidManifest.xml" "$TRABALHO/AndroidManifest.xml"
TESTE=()
if [ -z "${CHAVE:-}" ]; then
  SENHA_DA_CHAVE="so-para-testes"
  CHAVE="${CHAVE_DE_TESTE:-$TRABALHO/chave.p12}"
  [ -f "$CHAVE" ] || keytool -genkeypair -storetype PKCS12 -keystore "$CHAVE" -storepass "$SENHA_DA_CHAVE" -alias ajudante -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Teste" > /dev/null 2>&1
  sed -i 's/<application/<application android:usesCleartextTraffic="true"/' "$TRABALHO/AndroidManifest.xml"
  TESTE=(--debug-mode)
fi

RECURSOS=()
if [ -d "$PASTA/res" ]; then
  aapt2 compile --dir "$PASTA/res" -o "$TRABALHO/recursos.zip"
  RECURSOS=("$TRABALHO/recursos.zip" --java "$TRABALHO/gerado")
fi
mkdir -p "$TRABALHO/gerado" "$TRABALHO/classes" "$TRABALHO/dex"
aapt2 link -o "$TRABALHO/base.apk" --manifest "$TRABALHO/AndroidManifest.xml" -I "${ANDROID_RES:-$ANDROID_JAR}" "${TESTE[@]}" \
  --min-sdk-version 26 --target-sdk-version 34 --version-code "$VERSAO" --version-name "$VERSAO" "${RECURSOS[@]}"
find "$PASTA/src" "$TRABALHO/gerado" -name '*.java' > "$TRABALHO/fontes.txt"
javac --release 17 -Xlint:all,-serial,-options,-classfile -XDstringConcat=inline -encoding UTF-8 -cp "$ANDROID_JAR" -d "$TRABALHO/classes" "@$TRABALHO/fontes.txt"
find "$TRABALHO/classes" -name '*.class' > "$TRABALHO/classes.txt"
d8 --release --min-api 26 --lib "$ANDROID_JAR" --output "$TRABALHO/dex" "@$TRABALHO/classes.txt"
(cd "$TRABALHO/dex" && zip -q -X "$TRABALHO/base.apk" classes*.dex)
zipalign -f -p 4 "$TRABALHO/base.apk" "$TRABALHO/alinhado.apk"
SENHA_DA_CHAVE="$SENHA_DA_CHAVE" apksigner sign --ks "$CHAVE" --ks-pass env:SENHA_DA_CHAVE --v4-signing-enabled false --out "$SAIDA" "$TRABALHO/alinhado.apk"
apksigner verify "$SAIDA"
echo "$(basename "$SAIDA"): $(stat -c %s "$SAIDA") bytes"

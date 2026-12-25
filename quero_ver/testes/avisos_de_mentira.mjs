/**
 * O serviço de avisos do navegador, de mentira. Dá a inscrição de um celular e abre, com a chave dele, o que o servidor manda.
 * As contas daqui são as do outro lado, as do celular (RFC 8291), feitas com o node:crypto.
 */

import assert from "node:assert/strict";
import { createDecipheriv, createECDH, createPublicKey, hkdfSync, randomBytes, verify } from "node:crypto";

export function aparelhoDeMentira(endpoint) {
  const par = createECDH("prime256v1");
  par.generateKeys();
  const auth = randomBytes(16);
  const derivar = (material, sal, info, quantos) => Buffer.from(hkdfSync("sha256", material, sal, info, quantos));
  return {
    inscricao: { endpoint, keys: { p256dh: par.getPublicKey("base64url"), auth: auth.toString("base64url") } },
    abrir(corpo) {
      const [sal, dele, cifrada] = [corpo.subarray(0, 16), corpo.subarray(21, 86), corpo.subarray(86)];
      const raiz = derivar(par.computeSecret(dele), auth, Buffer.concat([Buffer.from("WebPush: info\0"), par.getPublicKey(), dele]), 32);
      const abridor = createDecipheriv("aes-128-gcm", derivar(raiz, sal, "Content-Encoding: aes128gcm\0", 16), derivar(raiz, sal, "Content-Encoding: nonce\0", 12));
      abridor.setAuthTag(cifrada.subarray(-16));
      const aberta = Buffer.concat([abridor.update(cifrada.subarray(0, -16)), abridor.final()]);
      assert.equal(aberta.at(-1), 2, "a mensagem vai num pedaço só");
      return JSON.parse(aberta.subarray(0, -1));
    },
  };
}

/** Confere a assinatura do app e devolve o que ela diz, {aud, exp, sub}, e a chave pública. */
export function conferirAssinatura(authorization) {
  const [, passe, chave] = authorization.match(/^vapid t=(\S+), k=(\S+)$/);
  const [cabeca, corpo, assinatura] = passe.split(".");
  const publica = Buffer.from(chave, "base64url");
  const key = createPublicKey({ format: "jwk", key: { kty: "EC", crv: "P-256", x: publica.toString("base64url", 1, 33), y: publica.toString("base64url", 33) } });
  assert.ok(verify("sha256", Buffer.from(`${cabeca}.${corpo}`), { key, dsaEncoding: "ieee-p1363" }, Buffer.from(assinatura, "base64url")), "a assinatura não confere");
  return { ...JSON.parse(Buffer.from(corpo, "base64url")), chave };
}

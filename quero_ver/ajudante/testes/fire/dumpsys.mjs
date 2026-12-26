/** O dumpsys da Fire TV de mentira: escreve como o de um Android 9, com o que está no FORCA, no NA_FRENTE e no SESSAO. */
import { readFileSync } from "node:fs";

const { FORCA, NA_FRENTE, SESSAO } = process.env;
const ligadaHa = Math.round(readFileSync("/proc/uptime", "utf8").split(" ")[0] * 1000);
const sessao = ({ app, tocando, posicao, ha, titulo }) => `    Sessão ${app}/Sessão (userId=0)
      ownerPid=4242, ownerUid=10057, userId=0
      package=${app}
      launchIntent=null
      mediaButtonReceiver=null
      active=true
      flags=3
      rating type=0
      controllers: 2
      state=PlaybackState {state=${tocando ? 3 : 2}, position=${posicao}, buffered position=0, speed=${tocando ? "1.0" : "0.0"}, updated=${ligadaHa - ha}, actions=823, custom actions=[], active item id=-1, error=null}
      audioAttrs=AudioAttributes: usage=USAGE_MEDIA content=CONTENT_TYPE_MOVIE flags=0x0 tags= bundle=null
      volumeType=1, controlType=2, max=0, current=0
      metadata:size=5, description=${titulo}
      queueTitle=null, size=0
`;
const partes = {
  power: () => `POWER MANAGER (dumpsys power)

Power Manager State:
  mDirty=0x0
  mWakefulness=${FORCA}
  mWakefulnessChanging=false
  mIsPowered=true
`,
  window: () => `WINDOW MANAGER WINDOWS (dumpsys window windows)
  Window #1 Window{8ff5e9d u0 com.amazon.tv.launcher/com.amazon.tv.launcher.ui.HomeActivity_vNext}:
    mDisplayId=0 stackId=0 mSession=Session{1 2:u0a10003} mClient=android.os.BinderProxy@1
  mCurrentFocus=Window{d2a4c3f u0 ${NA_FRENTE}/${NA_FRENTE}.TelaPrincipal}
  mFocusedApp=AppWindowToken{11da138 token=Token{19ea99b ActivityRecord{c4d9aa u0 ${NA_FRENTE}/.TelaPrincipal t2424}}}
  mInputMethodTarget=null
`,
  media_session: () => `MEDIA SESSION SERVICE (dumpsys media_session)

3 sessions listeners.
Global priority session is null
User Records:
Record for full_user=0
  Volume key long-press listener: null
  Media key listener: null
  Last MediaButtonReceiver: com.amazon.outra/.Receptor
  Sessions Stack - have ${SESSAO ? 2 : 0} sessions:
${SESSAO ? sessao({ app: "com.outra.musica", tocando: true, posicao: 10, ha: 0, titulo: "Outra coisa, null, null" }) + sessao(JSON.parse(SESSAO)) : ""}Audio playback (lastly played comes first)
`,
};
process.stdout.write(partes[process.argv[2]]?.() || "");

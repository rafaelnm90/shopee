/**
 * O dumpsys da Fire TV de mentira: escreve como o de um Android 9, com o que está em FORCA, NA_FRENTE, SESSAO, SOM, SAIDA, ABRE, WIFI, o
 * nome do Wi-Fi em cada lugar em que ele aparece: {info, rede, salvo, trafego, agente, sinal}, e ENCAIXADA, o que ela sabe da TV do outro
 * lado do cabo, {imagem, tela, cec}. O que não vier neles não aparece.
 */
import { readFileSync } from "node:fs";

const { ABRE, FORCA, NA_FRENTE, SAIDA, SESSAO, SOM } = process.env;
const wifi = JSON.parse(process.env.WIFI);
const { imagem, tela, cec } = JSON.parse(process.env.ENCAIXADA);
/** A rede como ela mesma se escreve. Fora de um Wi-Fi, vem sem o nome. */
const redeDoWifi = (extra) => `[type: WIFI[], state: ${extra ? "CONNECTED/CONNECTED" : "DISCONNECTED/DISCONNECTED"}, reason: (unspecified), extra: ${extra || "(none)"}, failover: false, available: true, roaming: false]`;
const ligadaHa = Math.round(readFileSync("/proc/uptime", "utf8").split(" ")[0] * 1000);
/** O `estado` e a `velocidade` são os da que corre para a frente ou para trás. */
const sessao = ({ app, tocando, posicao, ha, titulo, estado = tocando ? 3 : 2, velocidade = tocando ? "1.0" : "0.0" }) => `    Sessão ${app}/Sessão (userId=0)
      ownerPid=4242, ownerUid=10057, userId=0
      package=${app}
      launchIntent=null
      mediaButtonReceiver=null
      active=true
      flags=3
      rating type=0
      controllers: 2
      state=PlaybackState {state=${estado}, position=${posicao}, buffered position=0, speed=${velocidade}, updated=${ligadaHa - ha}, actions=823, custom actions=[], active item id=-1, error=null}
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
  audio: () => `${SAIDA ? ["RING", "MUSIC", "ALARM"].map((qual) => `- STREAM_${qual}:
   Muted: false
   Min: 0
   Max: 15
   Current: 2 (speaker): 15, 400 (hdmi): 15, 40000000 (default): 15
   Devices: ${qual === "MUSIC" ? SAIDA : "speaker"}
`).join("") : ""}
PlaybackActivityMonitor dump time: 8:01:12 PM

  playback listeners:

  players:
  AudioPlaybackConfiguration piid:15 type:android.media.SoundPool u/pid:1000/1480 state:idle attr:AudioAttributes: usage=USAGE_ASSISTANCE_SONIFICATION content=CONTENT_TYPE_SONIFICATION flags=0x0 tags= bundle=null
${SOM ? `  AudioPlaybackConfiguration piid:127 type:android.media.AudioTrack u/pid:10057/4242 state:${SOM} attr:AudioAttributes: usage=USAGE_MEDIA content=CONTENT_TYPE_MOVIE flags=0x0 tags= bundle=null\n` : ""}
  ducked players piids:
`,
  SurfaceFlinger: () => `Display identification data:
${imagem ? `Display 1 (HWC display 0): port=0 pnpId=${imagem} displayName="TV"\n` : ""}
`,
  display: () => `DISPLAY MANAGER (dumpsys display)
  Display Devices: size=1
    DisplayDeviceInfo{"HDMI Screen": uniqueId="local:0", 1920 x 1080, modeId 1${tela ? `, deviceProductInfo DeviceProductInfo{name=TV, manufacturerPnpId=${tela}, productId=1, modelYear=null, manufactureDate=ManufactureDate{week=1, year=2020}, relativeAddress=null}` : ""}, state ON}
`,
  hdmi_control: () => `HDMI_CONTROL
  mHdmiControlEnabled: true
${cec ? `  CEC: logical_address: 0x00 device_type: 0 vendor_id: ${cec} display_name: TV power_status: 0 physical_address: 0x0000 port_id: 0\n` : ""}`,
  package: () => `Activity Resolver Table:
  Schemes:
${Object.entries(JSON.parse(ABRE || "{}")).filter(([, telas]) => telas.some((tela) => tela.startsWith(`${process.argv[4]}/`))).map(([comeco, [tela]]) => {
    const { protocol, host, pathname } = new URL(comeco);
    return `      ${protocol}
        5a1b2c3 ${tela} filter 9f8e7d6
          Action: "android.intent.action.VIEW"
          Category: "android.intent.category.BROWSABLE"
          Scheme: "${protocol.slice(0, -1)}"
          Authority: "${host}": -1
          Path: "PatternMatcher{PREFIX: ${pathname}}"
`;
  }).join("")}
Packages:
  Package [${process.argv[4]}] (1a2b3c4):
    userId=10057
`,
  wifi: () => `Wi-Fi is enabled
 rec[12]: time=12-27 18:31:03.904 processed=ConnectModeState org=DisconnectedState dest=<null> what=147462(0x24006) 0 0 SSID: Outro BSSID: 02:15:b2:00:01:00 nid: 0
mWifiInfo SSID: ${wifi.info || "<unknown ssid>"}, BSSID: 02:15:b2:00:01:00, MAC: 02:15:b2:00:00:00, Supplicant state: COMPLETED, RSSI: -50, Link speed: 58Mbps, Net ID: ${wifi.info ? 1 : -1}, score: 60
mNetworkInfo ${redeDoWifi(wifi.rede)}
WifiConfigManager - Configured networks Begin ----
ID: 0 SSID: "O de antes" PROVIDER-NAME: null BSSID: null FQDN: null PRIO: 0 HIDDEN: false
${wifi.salvo ? `ID: 1 SSID: ${wifi.salvo} PROVIDER-NAME: null BSSID: null FQDN: null PRIO: 0 HIDDEN: false` : ""}
WifiConfigManager - Configured networks End ----
`,
  netstats: () => `Active interfaces:
${wifi.trafego ? `  iface=wlan0 ident=[{type=WIFI, subType=COMBINED, networkId=${wifi.trafego}, metered=false, defaultNetwork=true}]` : "  iface=eth0 ident=[{type=ETHERNET, subType=COMBINED, metered=false, defaultNetwork=true}]"}
Dev stats:
  Pending bytes: 1798112
  History since boot:
  ident=[{type=WIFI, subType=COMBINED, networkId="O de antes", metered=false, defaultNetwork=true}] uid=-1 set=ALL tag=0x0
`,
  connectivity: () => `Active default network: 100

Current Networks:
${wifi.agente || wifi.sinal ? `  NetworkAgentInfo{ ni{${redeDoWifi(wifi.agente)}}  network{100}  nethandle{432902426637}  lp{{InterfaceName: wlan0 LinkAddresses: [192.168.0.7/24,]  Routes: [0.0.0.0/0 -> 192.168.0.1 wlan0,] DnsAddresses: [192.168.0.1,] Domains: null MTU: 0}}  nc{[ Transports: WIFI Capabilities: NOT_METERED&INTERNET&NOT_VPN&VALIDATED LinkUpBandwidth>=1048576Kbps LinkDnBandwidth>=1048576Kbps SignalStrength: -50 SSID: ${wifi.sinal}]}  Score{60}  everValidated{true} }` : ""}
`,
  activity: () => `TASK ${NA_FRENTE} id=2424 userId=0
  ACTIVITY ${process.argv[3]}/.TelaPrincipal c4d9aa pid=4242
    Local FragmentActivity 5d6e7f State:
      mCreated=true mResumed=true mStopped=false
      Active Fragments:
        Tocador{1b2c3d} (0b6c1f0e-7a52-4a3e-9d1c-3f2a1b0c9d8e id=0x7f0a0123)
          mFragmentId=#7f0a0123 mContainerId=#7f0a0123 mTag=null
          mArguments=Bundle[{titulo=Dark, chave=${"eyJhbGciOi".repeat(6)}, episodio=2}]
    View Hierarchy:
      DecorView@9a8b7c[TelaPrincipal]
        android.widget.FrameLayout{8c5f06 V.E...... ........ 0,0-1920,1080 #7f0a0123 app:id/tela}
          android.view.SurfaceView{7d6e5f V.E...... ........ 0,0-1920,1080 #7f0a0124 app:id/video}
          android.widget.LinearLayout{6c5b4a G.E...... ......I. 0,0-0,0 #7f0a0125 app:id/controles}
            android.widget.TextView{5b4a39 V.ED..... ......ID 0,0-0,0 #7f0a0126 app:id/nome}
          android.widget.TextView{4a3928 V.ED..... ........ 60,40-600,100 #7f0a0127 app:id/aviso}
    Looper (main, tid 2) {1f2e3d}
`,
};
process.stdout.write(partes[process.argv[2]]?.() || "");

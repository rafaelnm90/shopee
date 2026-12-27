/**
 * O window.claude de mentira, para abrir nos testes a versão que roda dentro do Claude. Entra na página antes do app.
 * O banco fica no localStorage, para a lista sobreviver ao recarregar; a pesquisa devolve fichas prontas, aos pedaços,
 * como a resposta de verdade vai chegando. O window.mentira deixa o teste mandar: demora, erro e o que foi pedido; o
 * demoraDoOnde e o erroDoOnde são só da metade da busca que pesquisa onde assistir, e a demoraDoBanco, da lista, ao
 * abrir. Com o semFim, o último pedaço nunca chega, e a pesquisa só acaba quando alguém a para. O que o app pergunta por
 * conta própria fica à parte dos `pedidos`: as páginas dos títulos em `procuras`, e o onde dos da lista em `ondes`.
 */

(() => {
  const mentira = (window.mentira = { pedidos: [], procuras: [], ondes: [], demoraDaPagina: 30, erro: null, razao: undefined, resposta: null, demora: 30, demoraDoOnde: null, erroDoOnde: null, demoraDoBanco: null, semFim: false, semBanco: false, semPesquisa: false });
  /** Quem para a pesquisa não espera o resto dela. */
  const esperar = (tempo, signal) => new Promise((pronto) => {
    setTimeout(pronto, tempo);
    signal?.addEventListener("abort", pronto);
  });
  const ler = () => JSON.parse(localStorage.getItem("banco-de-mentira") || "{}");
  const ouvintes = new Set();
  const gravar = (dados) => {
    localStorage.setItem("banco-de-mentira", JSON.stringify(dados));
    for (const ouvinte of ouvintes) setTimeout(ouvinte, 5);
  };
  const congelar = (v) => {
    if (v && typeof v === "object") Object.values(Object.freeze(v)).forEach(congelar);
    return v;
  };
  const foto = (caminho, dados) => ({ id: caminho.split("/").pop(), exists: caminho in dados, data: () => congelar(dados[caminho]), metadata: { fromCache: false, hasPendingWrites: false } });
  const assinar = (funcao) => {
    ouvintes.add(funcao);
    setTimeout(funcao, mentira.demoraDoBanco ?? mentira.demora);
    return () => ouvintes.delete(funcao);
  };
  const db = {
    doc: (caminho) => ({
      get: async () => foto(caminho, ler()),
      set: async (valor) => gravar({ ...ler(), [caminho]: valor }),
      delete: async () => {
        const dados = ler();
        delete dados[caminho];
        gravar(dados);
      },
      onSnapshot: (funcao) => assinar(() => funcao(foto(caminho, ler()))),
    }),
    collection: (nome) => {
      const todos = () => {
        const dados = ler();
        return { docs: Object.keys(dados).filter((c) => c.startsWith(`${nome}/`)).map((c) => foto(c, dados)), metadata: { fromCache: false } };
      };
      return { get: async () => todos(), onSnapshot: (funcao) => assinar(() => funcao(todos())) };
    },
  };

  const FICHAS = [
    { titulo: "Duna", original: "Dune", ano: 2021, tipo: "filme", duracao: 155, sinopse: "Uma família aceita cuidar do planeta mais perigoso do universo.", generos: ["Ficção científica", "Aventura"], classificacao: "14", nota: 8, direcao: ["Denis Villeneuve"], elenco: ["Timothée Chalamet", "Rebecca Ferguson"], assinatura: ["HBO Max"], gratis: [], aluguel: ["Apple TV"], link: "https://www.justwatch.com/br/filme/duna-2021" },
    { titulo: "O Auto da Compadecida", ano: 2000, tipo: "filme", duracao: 104, sinopse: "As trapaças de João Grilo e Chicó no sertão.", generos: ["Comédia"], nota: 8.6, assinatura: ["Globoplay"] },
    { titulo: "Dark", ano: 2017, tipo: "serie", duracao: 53, temporadas: 3, sinopse: "Crianças somem numa cidade alemã.", generos: ["Mistério", "Suspense"], nota: 8.7, assinatura: ["Netflix"] },
    { titulo: "Hereditário", ano: 2018, tipo: "filme", duracao: 127, sinopse: "Uma família descobre os segredos da avó.", generos: ["Terror"], nota: 7.3, assinatura: ["Prime Video"] },
    { titulo: "Ruptura", original: "Severance", ano: 2022, tipo: "serie", duracao: 50, temporadas: 2, sinopse: "Funcionários separam a memória do trabalho da vida.", generos: ["Suspense", "Drama"], nota: 8.7, assinatura: ["Apple TV"] },
    { titulo: "La La Land: Cantando Estações", ano: 2016, tipo: "filme", duracao: 129, sinopse: "Uma atriz e um pianista em Los Angeles.", generos: ["Romance", "Música"], nota: 8, assinatura: ["Netflix"] },
    { titulo: "Cidade de Deus", ano: 2002, tipo: "filme", duracao: 129, sinopse: "Dois meninos crescem no mesmo lugar.", generos: ["Crime", "Drama"], nota: 8.6, assinatura: ["Globoplay"] },
    { titulo: "A Viagem de Chihiro", ano: 2001, tipo: "filme", duracao: 125, sinopse: "Uma menina entra no mundo dos espíritos.", generos: ["Animação", "Fantasia"], nota: 8.6, assinatura: ["Netflix"] },
    { titulo: "Onde os Fracos Não Têm Vez", ano: 2007, tipo: "filme", duracao: 122, sinopse: "Um caçador acha uma mala de dinheiro.", generos: ["Faroeste", "Suspense"], nota: 8.2, assinatura: ["Paramount+"] },
    { titulo: "Planeta Terra", ano: 2006, tipo: "serie", duracao: 50, temporadas: 1, sinopse: "Os lugares mais selvagens do planeta.", generos: ["Documentário"], nota: 9.4, assinatura: ["Prime Video"] },
    { titulo: "Top Gun: Maverick", ano: 2022, tipo: "filme", duracao: 131, sinopse: "O piloto volta para treinar a turma nova.", generos: ["Ação"], nota: 8.2, assinatura: ["Paramount+"] },
    { titulo: "1917", ano: 2019, tipo: "filme", duracao: 119, sinopse: "Dois soldados precisam levar uma mensagem.", generos: ["Guerra"], nota: 8.2, assinatura: ["Prime Video"] },
  ];

  /** O que vem antes de cada continuação, para o pedido curto do sorteio. */
  const ANTES = {
    "Top Gun: Maverick": [{ titulo: "Top Gun: Ases Indomáveis", ano: 1986 }],
    "Rio 2": [{ titulo: "Rio", ano: 2011 }],
  };

  /** A página de cada título nos streamings, para o pedido do Abrir. A da Netflix não é de um título, e não pode passar. */
  const PAGINAS = {
    Hereditário: { "Prime Video": "https://www.primevideo.com/-/pt/detail/Hereditario/0MENTIRAMENTIRAMENTIRA0001/ref=x" },
    "Top Gun: Maverick": { "Paramount+": "https://www.paramountplus.com/br/movies/top-gun-maverick/" },
    "La La Land: Cantando Estações": { Netflix: "https://www.netflix.com/tudum/la-la-land" },
  };
  const paginas = (pedido) => [...pedido.matchAll(/^(\d+)\. "(.+?)" \(.*?\): (.+)$/gm)].flatMap(([, numero, nome, onde]) =>
    Object.entries(PAGINAS[nome] || {}).filter(([s]) => onde.split(", ").includes(s)).map(([streaming, endereco]) => ({ numero: Number(numero), streaming, endereco })));

  const sample = {
    limits: async () => ({ webSearch: !mentira.semPesquisa }),
    async json(pedido, { signal, onText, webSearch } = {}) {
      // A procura das páginas corre sozinha, por trás do que o teste está fazendo: fica na conta dela.
      if (pedido.includes("Ache a página da obra")) {
        mentira.procuras.push(pedido);
        await esperar(mentira.demoraDaPagina);
        if (mentira.erro) throw Object.assign(new Error("de mentira"), { code: mentira.erro, reason: mentira.razao });
        return { paginas: paginas(pedido) };
      }
      if (pedido.includes("Diga onde assistir cada obra")) {
        mentira.ondes.push(pedido);
        await esperar(mentira.demora);
        if (mentira.erro) throw Object.assign(new Error("de mentira"), { code: mentira.erro, reason: mentira.razao });
        return { lugares: [...pedido.matchAll(/^(\d+)\. "(.+?)"/gm)].flatMap(([, numero, nome]) => FICHAS.filter((f) => f.titulo === nome).map(({ assinatura, gratis, aluguel }) => ({ numero: Number(numero), assinatura, gratis, aluguel }))) };
      }
      mentira.pedidos.push({ pedido, webSearch });
      // A busca pelo nome são dois pedidos: as fichas, sem o onde, e o onde, sem o resto da ficha.
      const doOnde = pedido.includes("Diga onde assistir");
      const metade = ({ assinatura, gratis, aluguel, link, ...ficha }) => (doOnde ? { titulo: ficha.titulo, original: ficha.original, ano: ficha.ano, tipo: ficha.tipo, assinatura, gratis, aluguel, link } : ficha);
      const busca = pedido.match(/instrução para você:?\)?:?\n(.+)\n/)?.[1] || "";
      const limpo = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
      const comONome = () => FICHAS.filter((f) => limpo(busca).includes(limpo(f.titulo)) || limpo(f.titulo).includes(limpo(busca.replace(/"/g, ""))));
      const quais = pedido.includes("Monte uma parte do catálogo") ? FICHAS : pedido.includes("digitou na busca do app") ? comONome().map(metade) : comONome();
      const sequencias = [...pedido.matchAll(/^(\d+)\. "(.+?)"/gm)].filter(([, , nome]) => ANTES[nome]).map(([, numero, nome]) => ({ numero: Number(numero), antes: ANTES[nome] }));
      const texto = JSON.stringify(mentira.resposta || (pedido.includes("continuação de outro filme") ? { sequencias } : { titulos: quais }));
      for (let i = 0; i < texto.length; i += 700) {
        await esperar(mentira.semFim && i + 700 >= texto.length ? 3_600_000 : (doOnde && mentira.demoraDoOnde) || mentira.demora, signal);
        const erro = mentira.erro || (doOnde && mentira.erroDoOnde);
        if (signal?.aborted) throw Object.assign(new Error("parado"), { code: "cancelled", text: texto.slice(0, i) });
        if (erro) throw Object.assign(new Error("de mentira"), { code: erro, reason: mentira.razao, text: texto.slice(0, i) });
        onText?.({ text: texto.slice(0, i + 700), delta: texto.slice(i, i + 700) });
      }
      return JSON.parse(texto);
    },
  };

  // O hot leva o que a página guardou para a mesma página recarregada por uma versão nova.
  let guardar = () => ({});
  mentira.versaoNova = () => {
    sessionStorage.setItem("antes-da-versao-nova", JSON.stringify(guardar()));
    location.reload();
  };
  const hot = {
    snapshot: (funcao) => (guardar = funcao),
    ready(funcao) {
      const antes = JSON.parse(sessionStorage.getItem("antes-da-versao-nova") || "{}");
      sessionStorage.removeItem("antes-da-versao-nova");
      funcao(antes);
    },
  };

  window.claude = { hot, use: async (nome) => ({ db: mentira.semBanco ? null : db, sample }[nome] ?? null) };
})();

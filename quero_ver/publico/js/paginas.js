/**
 * As páginas que o app já sabe de cor: onde está cada título dentro do streaming, conferido um a um. Com elas o Abrir vai
 * direto, sem esperar nem gastar a pesquisa do Claude; as dos outros títulos quem acha é o nucleo.js.
 */

import { normalizar } from "./base.js";
import { paginaNoServico, quemAbre } from "./servicos.js";

/** De cada streaming, o começo dos endereços e os títulos: o nome original e, se for outro, o em português. */
const CONFERIDAS = {
  hbomax: {
    casa: "https://play.hbomax.com/",
    filme: {
      "movie/393610f8-0cdb-4de2-acd3-b3f602ad57eb": ["Cidade de Deus"],
      "movie/e7dc7b3a-a494-4ef1-8107-f4308aa6bbf7": ["Dune", "Duna"],
      "movie/f0a4f239-0b57-47e2-a39a-54fb96925e61": ["Dune: Part Two", "Duna: Parte Dois"],
      "movie/9b4dacba-2f80-4272-aac7-bb5e2ae91343": ["The Shawshank Redemption", "Um Sonho de Liberdade"],
      "movie/8cde025a-223d-4879-9336-3d5f6c9d0c55": ["Mad Max: Fury Road", "Mad Max: Estrada da Fúria"],
      "movie/bebe611d-8178-481a-a4f2-de743b5b135a": ["One Battle After Another", "Uma Batalha Após a Outra"],
      "movie/2a072173-2bac-43ba-9933-10eba021ed96": ["Sinners", "Pecadores"],
      "movie/bcbb6e0d-ca89-43e4-a9b1-2fc728145beb": ["Weapons", "A Hora do Mal"],
      "movie/e9bd3e1a-a482-4b5d-9402-13a9fd287faf": ["Bring Her Back", "Faça Ela Voltar"],
      "movie/aa5b9295-8f9c-44f5-809b-3f2b84badfbf": ["Interstellar", "Interestelar"],
      "movie/b2af0887-65de-4911-ba0d-b23d94dd37b7": ["Se7en", "Seven: Os Sete Crimes Capitais"],
      "movie/9370f169-89d8-48c6-912d-8b10590a4de2": ["The Shining", "O Iluminado"],
      "movie/27d940f6-a526-4f2b-b2ed-277defe8c818": ["Goodfellas", "Os Bons Companheiros"],
      "movie/ad704585-6774-4d37-8c61-1bd41154173f": ["The Lord of the Rings: The Return of the King", "O Senhor dos Anéis: O Retorno do Rei"],
      "movie/2d36a447-3586-40ab-a584-8309ef05dd38": ["Elf", "Um Duende em Nova York"],
      "movie/d8702a49-eced-457f-87b5-afe881ee72a0": ["Shrek"],
      "movie/70b04aa5-5a83-4236-8212-a8fedd40a909": ["Elvis"],
      "movie/b22d075e-d037-4c61-9b03-2e406f293b0e": ["Superman"],
      "movie/f7d05920-9127-4ed4-9a9a-ae1a09c88cbf": ["Conclave"],
      "movie/61979865-270b-460d-b209-915dd7706095": ["Tenet"],
      "movie/012cacbd-5893-4379-b7a6-d3737c61d4b5": ["The Matrix", "Matrix"],
    },
    serie: {
      "show/78e15665-f6c8-4b58-8786-e0d9e2b65ced": ["The Office"],
      "show/52dae4c7-2ab1-4bb9-ab1c-8100fd54e2f9": ["Friends"],
      "show/ab553cdc-e15d-4597-b65f-bec9201fd2dd": ["Rick and Morty"],
      "show/c8ea8e19-cae7-4683-9b62-cdbbed744784": ["The Big Bang Theory"],
      "show/396999a6-3fff-4af3-802b-10c46d10deff": ["Chernobyl"],
      "show/4ffd33c9-e0d6-4cd6-bd13-34c266c79be0": ["Euphoria"],
      "show/18a0993f-209a-4653-8f94-f3fb8422e678": ["Curb Your Enthusiasm", "Segura a Onda"],
      "show/f7ebcd02-6641-4ec5-a392-07e58196808f": ["Last Week Tonight with John Oliver"],
      "show/ec92dad5-265d-4b09-a27e-c7f7629cdfc3": ["Adventure Time: Fionna & Cake", "Adventure Time: Fionna and Cake", "Hora de Aventura com Fionna e Cake"],
      "show/67e940b7-aab2-46ce-a62b-c7308cde9de7": ["Hacks"],
      "show/37cb4217-c710-4166-8e9f-352a61f2cd3a": ["Veep"],
      "show/dc3552e4-32ed-4719-b3fb-7938b59b4658": ["Harley Quinn", "Arlequina"],
      "show/b1113b51-d27b-4941-a0d4-bc2826158464": ["The Sex Lives of College Girls", "A Vida Sexual das Universitárias"],
      "show/76b03b76-cee8-49f1-bcc5-32f315c5a227": ["Young Sheldon", "Jovem Sheldon"],
      "show/f4fa5b99-1ac7-4ef6-b837-cd78d7d4c91e": ["Two and a Half Men", "Dois Homens e Meio"],
      "show/e0d116d5-a26b-4dd4-9913-c53c60f38c44": ["The Middle"],
      "show/48ddf985-85d7-4f51-815a-fa9d12933773": ["El Chavo del Ocho", "El Chavo del 8", "Chaves"],
      "show/6237f381-2ab7-41ca-8e73-e177033de02f": ["SpongeBob SquarePants", "Bob Esponja", "Bob Esponja Calça Quadrada"],
      "show/609d8b4c-f0a6-4a5d-b9d3-bb0f2e207efb": ["The Rehearsal", "O Ensaio"],
      "show/86312320-8f2e-4b45-b06f-376224def821": ["Our Flag Means Death", "Nossa Bandeira É a Morte"],
      "show/d604df42-61ae-43a5-a5a7-068054d4b8f3": ["Irmão do Jorel"],
      "show/73367ee1-d451-4e15-9056-677a7e728a68": ["2 Broke Girls", "Duas Garotas em Apuros"],
    },
  },
  netflix: {
    casa: "https://www.netflix.com/",
    filme: {
      "title/81915934": ["Black Bag", "Código Preto"],
      "title/80996790": ["The Grinch", "Dr. Seuss' The Grinch", "O Grinch"],
      "title/70295666": ["Rio 2"],
      "title/81416774": ["PAW Patrol: The Movie", "Patrulha Canina: O Filme"],
    },
    serie: { "title/70136120": ["The Office"], "title/70153404": ["Friends"] },
  },
  prime: {
    casa: "https://www.primevideo.com/",
    filme: {
      "detail/0G4JBYQ82H862IY578HXH3DVSI": ["Hamnet", "Hamnet: A Vida Antes de Hamlet"],
      "detail/0J0SQMKFG51K9S3UTU9SDEMT7D": ["Project Hail Mary", "Devoradores de Estrelas"],
      "detail/0QLJ1B0T6XOGYYT0RNHWIPEKSY": ["Bugonia"],
      "detail/0NW4P371MNSJ4Q6JS5KVBIDW8Q": ["Dune: Part Two", "Duna: Parte Dois"],
    },
    serie: { "detail/0RMLEWROKWCLRYETGB757AYS4L": ["The Office"] },
  },
  disney: {
    casa: "https://www.disneyplus.com/pt-br/",
    filme: { "browse/entity-ec9f9fa3-fbae-4a25-b722-12c3b8ab0ef4": ["Inside Out 2", "Divertida Mente 2"] },
  },
  apple: {
    casa: "https://tv.apple.com/br/",
    filme: { "movie/umc.cmc.p2exlu4b39urhhyqwam13q4r": ["Hamnet", "Hamnet: A Vida Antes de Hamlet"] },
  },
};

const chaves = new Map();
for (const [s, { casa, ...tipos }] of Object.entries(CONFERIDAS))
  for (const [tipo, titulos] of Object.entries(tipos))
    for (const [final, nomes] of Object.entries(titulos))
      for (const nome of nomes) chaves.set(`${s}|${tipo}|${normalizar(nome)}`, casa + final);

/** A página conferida do título naquele streaming, ou null. */
export function paginaConferida(servico, t) {
  const achar = (nome) => nome && chaves.get(`${quemAbre(servico)}|${t.tipo}|${normalizar(nome)}`);
  return paginaNoServico(servico, achar(t.original) || achar(t.titulo));
}

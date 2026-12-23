// Regiões administrativas (RAs) do DF e identificação delas no texto das ementas.
//
// Cada RA: [nome, rótulo curto para o quadrado, coluna, linha, nomes procurados].
// Coluna/linha posicionam o quadrado num cartograma em grade: a posição é
// aproximada à geografia (oeste à esquerda, norte em cima), não é o limite real.
//
// Os nomes procurados são comparados sem acento, mas DIFERENCIANDO maiúsculas
// ("Gama" é a RA; "gama de serviços" não). Casos tratados:
//   - "Brasília" sozinho não conta (costuma ser genérico); contam Plano Piloto,
//     Asa Sul, Asa Norte, Vila Planalto e Setor Noroeste.
//   - "Lago Paranoá" é o lago, não a RA Paranoá.
//   - "Riacho Fundo II" e "Sobradinho II" não contam também para Riacho Fundo e Sobradinho.
//   - "Cruzeiro do Sul" não é o Cruzeiro.
const RAS = [
  ['Brazlândia', 'Brazlândia', 1, 1, ['Brazlandia']],
  ['Fercal', 'Fercal', 5, 1, ['Fercal']],
  ['Sobradinho II', 'Sobradinho II', 6, 1, ['Sobradinho II', 'Sobradinho 2']],
  ['Sobradinho', 'Sobradinho', 7, 1, ['Sobradinho(?! II| 2)']],
  ['Planaltina', 'Planaltina', 8, 1, ['Planaltina']],
  ['Arapoanga', 'Arapoanga', 9, 1, ['Arapoanga']],

  ['Sol Nascente/Pôr do Sol', 'Sol Nascente', 1, 2, ['Sol Nascente', 'Por do Sol']],
  ['Ceilândia', 'Ceilândia', 2, 2, ['Ceilandia']],
  ['Vicente Pires', 'Vicente Pires', 3, 2, ['Vicente Pires']],
  ['SCIA/Estrutural', 'Estrutural', 4, 2, ['SCIA', 'Estrutural']],
  ['Lago Norte', 'Lago Norte', 6, 2, ['Lago Norte']],
  ['Varjão', 'Varjão', 7, 2, ['Varjao']],
  ['Itapoã', 'Itapoã', 8, 2, ['Itapoa']],
  ['Paranoá', 'Paranoá', 9, 2, ['(?<!Lago )Paranoa']],

  ['Samambaia', 'Samambaia', 1, 3, ['Samambaia']],
  ['Taguatinga', 'Taguatinga', 2, 3, ['Taguatinga']],
  ['Águas Claras', 'Águas Claras', 3, 3, ['Aguas Claras']],
  ['SIA', 'SIA', 4, 3, ['SIA']],
  ['Cruzeiro', 'Cruzeiro', 5, 3, ['Cruzeiro(?! do Sul)']],
  ['Sudoeste/Octogonal', 'Sudoeste', 6, 3, ['Sudoeste', 'Octogonal']],
  ['Plano Piloto', 'Plano Piloto', 7, 3, ['Plano Piloto', 'Asa Sul', 'Asa Norte', 'Vila Planalto', 'Setor Noroeste']],

  ['Recanto das Emas', 'Recanto', 1, 4, ['Recanto das Emas']],
  ['Riacho Fundo II', 'Riacho F. II', 2, 4, ['Riacho Fundo II', 'Riacho Fundo 2']],
  ['Arniqueira', 'Arniqueira', 3, 4, ['Arniqueiras?']],
  ['Guará', 'Guará', 4, 4, ['Guara']],
  ['Núcleo Bandeirante', 'N. Bandeirante', 5, 4, ['Nucleo Bandeirante']],
  ['Candangolândia', 'Candangol.', 6, 4, ['Candangolandia']],
  ['Lago Sul', 'Lago Sul', 7, 4, ['Lago Sul']],
  ['Jardim Botânico', 'Jd. Botânico', 8, 4, ['Jardim Botanico']],
  ['São Sebastião', 'São Sebastião', 9, 4, ['Sao Sebastiao']],

  ['Água Quente', 'Água Quente', 1, 5, ['Agua Quente']],
  ['Riacho Fundo', 'Riacho Fundo', 2, 5, ['Riacho Fundo(?! II| 2)']],
  ['Gama', 'Gama', 3, 5, ['Gama']],
  ['Park Way', 'Park Way', 4, 5, ['Park Way']],
  ['Santa Maria', 'Santa Maria', 5, 5, ['Santa Maria']],
];

const semAcento = s => String(s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '');
const RAS_RE = RAS.map(([nome, , , , nomes]) =>
  [nome, new RegExp('(?<![\\p{L}\\d])(?:' + nomes.join('|') + ')(?![\\p{L}\\d])', 'u')]);

// Lista das RAs citadas na ementa (pode ser vazia ou ter mais de uma).
function rasDaEmenta(ementa) {
  const texto = semAcento(ementa);
  return RAS_RE.filter(([, re]) => re.test(texto)).map(([nome]) => nome);
}

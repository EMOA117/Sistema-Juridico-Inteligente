// Moderación de lenguaje en cliente para mantener la sala de mediación libre de violencia y agresiones.

export const MENSAJE_LENGUAJE_VIOLENTO =
  'Se detectó lenguaje violento, amenazante u ofensivo. La sala de mediación es un espacio pacífico y libre de agresiones; por favor reformula tu mensaje de manera respetuosa.';

const LEET: Record<string, string> = {
  '0': 'o', '1': 'i', '3': 'e', '4': 'a', '@': 'a', '5': 's', '7': 't', '$': 's', '*': 'u',
};

const PATRONES: RegExp[] = [
  /\b(?:(?:te|les)\s+)?(?:voy\s+a|vamos\s+a|juro\s+que\s+(?:te\s+)?voy\s+a)\s+(?:matar|golpear|pegar|madrear|partir|romper|destrozar|quebrar|quemar|apunalar|balear|hundir|arruinar|chingar|joder)\b/,
  /\b(?:matar(?:te|lo|la|los|las)?|golpear(?:te|lo|la)?|madrear(?:te|lo|la)?|apunalar(?:te)?|balear(?:te)?|linchar(?:te)?|ahorcar(?:te)?|estrangular(?:te)?|descuartizar(?:te)?)\b/,
  /\b(?:muerete|ojala\s+te\s+mueras|pudrete)\b/,
  /\b(?:partir(?:te)?|romper(?:te)?|quebrar(?:te)?|reventar(?:te)?)\s+(?:la\s+cara|la\s+madre|el\s+hocico|los\s+dientes|los\s+huesos|la\s+cabeza|el\s+alma)\b/,
  /\b(?:dar(?:te)?\s+una\s+(?:paliza|golpiza|putiza|madriza))\b/,
  /\b(?:hacerte\s+dano|te\s+va\s+a\s+pesar|te\s+vas\s+a\s+arrepentir|atente\s+a\s+las\s+consecuencias|se\s+donde\s+vives|ya\s+veras\s+lo\s+que\s+te\s+pasa)\b/,
  /\b(?:pendej[oa]s?|pendejad[oa]s?|idiot[oa]s?|imbecil(?:es)?|estupid[oa]s?|tarad[oa]s?|babos[oa]s?|cretin[oa]s?)\b/,
  /\b(?:chinga(?:r|da|do|s|n|te)?|chingadera(?:s)?|put[oa]s?|putear|puteria|zorra(?:s)?|prostituta(?:s)?)\b/,
  /\b(?:mierda(?:s)?|verga(?:s)?|vergazo(?:s)?|culer[oa]s?|cabron(?:a|es|as)?|pinche(?:s)?|mamada(?:s)?|no\s+mames|jodete|joder|carajo)\b/,
  /\b(?:maldit[oa]s?|desgraciad[oa]s?|miserable(?:s)?|asqueros[oa]s?|infeliz|inutil(?:es)?|cobarde(?:s)?|rater[oa]s?|sinverguenza(?:s)?)\b/,
  /\b(?:hij[oa]s?\s+de\s+(?:la\s+)?(?:puta|chingada)|hdp|ctm|vete\s+a\s+la\s+(?:mierda|verga|chingada)|eres\s+una?\s+(?:basura|rata|escoria|ladron|ladrona|parasito|estafador|estafadora))\b/,
];

function sinAcentos(texto: string): string {
  return texto
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/([a-z])\1{2,}/g, '$1');
}

function decodificarOfuscado(texto: string): string {
  return texto.replace(/[a-z0-9@$*]+/g, (palabra) => {
    if (/[a-z]/.test(palabra) && /[013457@$*]/.test(palabra)) {
      return palabra.replace(/[013457@$*]/g, (c) => LEET[c] ?? c).replace(/([a-z])\1{2,}/g, '$1');
    }
    return palabra;
  });
}

export function contieneLenguajeViolento(texto: string): boolean {
  if (!texto || !texto.trim()) return false;
  const base = sinAcentos(texto);
  const variantes = [
    base.replace(/[^a-z0-9\s]/g, ' '),
    decodificarOfuscado(base).replace(/[^a-z0-9\s]/g, ' '),
  ];
  return variantes.some((v) => PATRONES.some((p) => p.test(v)));
}

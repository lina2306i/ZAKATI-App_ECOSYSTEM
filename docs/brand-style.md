# Zakati : Guide d'identité visuelle (brand style)

> Version 1.0 · Fichier de référence pour le design et le code. Les règles courtes destinées à Cursor sont dans `.cursor/rules/brand.mdc`.

## 1. Positionnement

**Fintech éthique et épurée, avec une ossature architecturale.** Zakati doit paraître sobre et rassurant comme une banque éthique, rigoureux comme un plan d'architecte, et ancré dans le patrimoine tunisien sans folklore.

- **Priorité à la lisibilité des chiffres** : les montants, le nisab et les sources passent avant la décoration.
- **Angles nets, bordures fines, grille stricte** (côté brutaliste/architectural).
- **Motifs de zellige discrets**, jamais derrière un chiffre.

## 2. Logo

Logo retenu : emblème inspiré de la version 4 (badge octogonal/étoile avec monogramme Z/K et point doré), associé à un mot-symbole composé en **IBM Plex** dans le DOM (pas de texte arabe figé par auto-trace).
---
| Version | Cible / Usage | Source de référence |
|---|---|---|
| Principale | Page de connexion/inscription, écran d'accueil, en-tête de PDF, présentation | Emblème de `4.logo-primarybg2.2.jpg` (ou `4.0bg-logo-primarybg1.1.png`) + texte IBM Plex dans le DOM |
| Compacte & icônes | Barre de navigation, favicon, avatar, petits formats | Emblème seul simplifié (filet épaissi) |
| Mot-symbole | « Zakati » + « زكاتي » à côté de l'emblème | Composé typographiquement (IBM Plex Sans SemiBold / Arabic SemiBold) |

**Fichiers de production (`frontend/public/brand/`)** :
- `logo-primary.svg` (emblème + repli PNG transparent si nécessaire ; mot-symbole en IBM Plex dans l'UI)
- `logo-compact.svg` (emblème seul, simplifié, filet épaissi)
- `favicon.svg` (emblème seul, lisible à 16/32 px)
- `logo-mono-emerald.svg` (badge aplati en `#0E4C31` pour fonds clairs)
- `logo-mono-white.svg` (badge aplati en `#FFFFFF` pour fonds sombres / `currentColor`)
- `zellige-tile.svg` (motif vectoriel tuilable en `#0E4C31` à 4–6 % d'opacité, inspiré de `2Gemini_zellige-tile.jpeg` / `2zellige-tile2.jpg`)
- `olive-branch.svg` (ou repli PNG transparent, dérivé de `3.2olive-branch3.svg` / `3.2bg--olive-branch1.jpg` — sections éditoriales et PDF uniquement, hors navbar)
- `favicon.ico` (16/32/48), `apple-touch-icon.png` (180 px), `og-image.png` (1200 × 630)

**Archive / démonstration (hors `frontend/public/brand/` en production)** :
- `1.0logo_Zakati--demo-Photoroom.jpg` (aperçu de recherche/démo ; lettrage non retenu pour l'UI)
- `2.2bg.zellige-tile1.jpg` / `2.2.logo_Zakati--zellige-Illustration` (référence de composition / galerie, pas une tuile de fond répétitive)

**Règles d'usage**
- Zone de protection : au moins **2 fois le diamètre du point doré** autour du logo.
- Taille minimale : version principale **48 px**, version compacte **16 px**. En dessous de 32 px, utiliser la version compacte, avec un trait épaissi à 2 px.
- Deux couleurs maximum : émeraude (`#0E4C31`) pour les traits, or (`#C29827`) pour le point. En monochrome, le point devient plein.
- Interdits : dégradés, ombres, rotation, étirement, changement de couleur du point, ajout de texte dans l'emblème, pose directe de `.jpg` à fond noir/crème sans détourage.
- Sur fond émeraude, utiliser la version blanche avec le point or (ou `logo-mono-white.svg`).

**Checklist de validation (Sprint 1)**
- [ ] `favicon.svg` et `logo-compact.svg` chargés sans 404 dans `index.html` et `Layout.jsx`.
- [ ] `logo-primary` centré sur `/login` et `/register` avec texte en IBM Plex (pas de texte arabe erroné issu d'un auto-trace).
- [ ] `zellige-tile.svg` appliqué uniquement en filigrane discret (4–6 %) sur `#FAF7F0`.
- [ ] Parcours de démo Sprint 1 vérifié : compte créé, revenus saisis, 100 g d'or conservé ajouté, détail affiché avec mentions `to_validate` et source.
- [ ] Dossiers de démo (`1.0logo_Zakati--demo`, `2.2.logo_Zakati--zellige-Illustration`) sortis de la prod.

**Mot-symbole :** « Zakati » en IBM Plex Sans SemiBold, avec « زكاتي » en IBM Plex Sans Arabic SemiBold.
---

| Version | Fichier source | Usage |
|---|---|---|
| Principale | `logo-primary` | Page de connexion/inscription, écran d'accueil, en-tête de PDF, présentation |
| Compacte (octogone + balance) | `logo-compact` | Barre de navigation, favicon, avatar, petits formats |
| Mot-symbole | `wordmark` | « Zakati » + « زكاتي » à côté de l'emblème |

**Fichiers à produire** (dans `frontend/public/brand/`) :
`logo-primary.svg`, `logo-compact.svg`, `logo-mono-emerald.svg`, `logo-mono-white.svg` (fond sombre), `favicon.svg`, `favicon.ico` (16/32/48), `apple-touch-icon.png` (180 px), `og-image.png` (1200 × 630).

. dans frontend/public/brand/ :
 
logo-primary.  (emblème + mot-symbole en IBM Plex) ;
 logo-primary.svg	: Emblème de 4.logo-primarybg2.2.jpg (ou 4.0bg-logo-primarybg1.1.png) + texte IBM Plex dans le DOM
zellige-tile.  (4-6 % d'opacité) ; Motif de 2Gemini_zellige-tile.jpeg / 2zellige-tile2.jpg
olive-branch.  (illustration d'accueil). 3.2olive-branch3.svg (ou 3.2bg--olive-branch1.jpg en repli)
Démonstration / galerie (1.0logo_Zakati--demo-Photoroom.jpg, 2.2bg.zellige-tile1.jpg ) : conservé uniquement comme aperçu de recherche/démo


.Compact & icônes : 
logo-compact.svg & favicon.svg: 	4.logo-primarybg2.2.jpg (emblème seul, simplifié)
logo-mono-emerald.svg & logo-mono-white.svg ::Badge aplati dérivé de 4.0logo-primary1.svg / 4llogo-primarybg3_2.svg
.Filigrane : 
.Variantes monochromes

**Règles d'usage**
- Zone de protection : au moins **2 fois le diamètre du point doré** autour du logo.
- Taille minimale : version principale **48 px**, version compacte **16 px**. En dessous de 32 px, utiliser la version compacte, avec un trait épaissi à 2 px.
- Deux couleurs maximum : émeraude pour les traits, or pour le point. En monochrome, le point devient plein.
- Interdits : dégradés, ombres, rotation, étirement, changement de couleur du point, ajout de texte dans l'emblème.
- Sur fond émeraude, utiliser la version blanche avec le point or.

Checklist de validation 
[ ] favicon.svg et logo-compact.svg chargés sans 404 dans index.html et Layout.jsx.
[ ] logo-primary centré sur /login et /register avec texte en IBM Plex (pas de texte arabe erroné issu d’un auto-trace).[ ] zellige-tile.svg appliqué uniquement en filigrane discret (4–6 %) sur #FAF7F0.
[ ] Parcours de démo Sprint 1 vérifié : compte créé, revenus saisis, 100 g d’or conservé ajouté, détail affiché avec mentions to_validate et source.   
[ ] Dossiers de démo (1.0logo_Zakati--demo, 2.2.logo_Zakati--zellige-Illustration) sortis de la prod.

**Mot-symbole :** « Zakati » en IBM Plex Sans SemiBold, avec « زكاتي » en IBM Plex Sans Arabic SemiBold.

## 3. Couleurs

Les teintes de base viennent du logo ( #0E4C31 (vert) et #C29827 (or)).

| Jeton | Hex | Usage |
|---|---|---|
| `--z-primary` | `#0E4C31` | Boutons principaux, titres, logo |
| `--z-primary-hover` | `#0A3A25` | Survol et état pressé |
| `--z-active` | `#12805C` | États validés ou actifs, icônes de succès |
| `--z-gold` | `#C29827` | **Traits, icônes, repères du nisab, badges** (jamais en texte) |
| `--z-gold-text` | `#8A6A1C` | Texte doré sur fond clair |
| `--z-bg` | `#FAF7F0` | Fond de page (crème uni) |
| `--z-surface` | `#FFFFFF` | Cartes |
| `--z-border` | `#E4DFD3` | Filets de 1 px |
| `--z-ink` | `#14231F` | Texte principal |
| `--z-muted` | `#4A5A55` | Légendes, aides |
| `--z-warn` | `#B7791F` | Règle `to_validate`, attention |
| `--z-error` | `#B42318` | Erreurs de saisie |

**Règles**
- Fond de page **crème uni**, sans dégradé vert pâle.
- L'or **ne sert pas de texte** sur fond clair (contraste insuffisant) : utiliser `--z-gold-text`.
- Contraste **WCAG AA** minimum (4,5:1 pour le texte, 3:1 pour les icônes et bordures de composants). À vérifier à chaque nouvelle combinaison.
- Ne jamais exprimer un état uniquement par la couleur : ajouter une icône ou un libellé.

## 4. Typographie

Famille **IBM Plex** (gratuite, trois langues cohérentes), installée en local via `@fontsource` (pas de requête vers Google Fonts, meilleur pour le RGPD et les performances).

| Rôle | Police | Graisses |
|---|---|---|
| Titres et interface | IBM Plex Sans | 400, 500, 600 |
| Chiffres et calculs | IBM Plex Mono (ou Plex Sans avec `tabular-nums`) | 400, 500 |
| Arabe | IBM Plex Sans Arabic | 400, 500, 600 |

```bash
npm i @fontsource/ibm-plex-sans @fontsource/ibm-plex-mono @fontsource/ibm-plex-sans-arabic
```

**Échelle** (base 16 px) : 12 / 14 / 16 / 20 / 24 / 32 / 40. Interligne 1,5 pour le texte, 1,2 pour les titres.
**Chiffres :** toujours `font-variant-numeric: tabular-nums` pour que les colonnes de montants s'alignent.

## 5. Grille, formes et composants

- **Grille de 8 px** (espacements : 4, 8, 16, 24, 32, 48).
- **Rayon : 6 px maximum**. Pas d'ombres lourdes ; une ombre très légère est autorisée pour les menus déroulants.
- **Bordures de 1 px** en `--z-border`.
- **Cartes** (revenus, dépenses, actifs, dettes, bilan) : fond blanc, bordure fine, zellige discret en coin.
- **Boutons** : principal = fond `--z-primary`, texte blanc ; secondaire = bordure `--z-primary` ; hauteur 44 px minimum (cible tactile).
- **Focus visible** : anneau émeraude de 2 px avec décalage de 2 px, sur tous les éléments interactifs.
- **Bloc de résultat de calcul** : base, nisab (repère doré), déductions, taux, montant, source, date, avertissement.
- **Bloc d'avertissement légal** : fond crème, bordure dorée de 1 px, icône fine, texte `--z-ink`.

**Règles d'interface**
- **Cartes** : blanc ou crème, bordure fine, zellige en coin à 4 à 6 % d'opacité, jamais derrière un chiffre.
- **Icônes** : trait de 1,5 px. Émeraude pour valider, or pour les seuils et le nisab.
- **Animations** : 150 à 250 ms en ease-out, uniquement sur les jauges et les totaux, avec prefers-reduced-motion respecté.
- **Accessibilité** : contraste WCAG AA, anneau de focus émeraude de 2 px.
- **RTL** : utilisez les propriétés logiques (margin-inline-start) et les variantes rtl: de Tailwind, pour ne pas reprendre le CSS quand l'arabe arrivera.
- **Montants en TND** : le dinar a 3 décimales (millimes). Affichez par exemple 34 369,356 TND, et gardez les chiffres occidentaux (0-9) en arabe, comme le font la plupart des interfaces tunisiennes. 

### Pages d'authentification (exemple d'application)
Logo principal centré, titre, formulaire en carte blanche, fond crème, zellige à 4 % d'opacité dans un coin. Plus de dégradé vert pâle.

## 6. Motif zellige (filigrane)

- Étoile à 8 branches en trait fin, répétée, **opacité 4 à 6 %**.
- Autorisé : coin de carte, séparateur, arrière-plan d'en-tête, en-tête de PDF.
- **Interdit** : derrière un chiffre, un champ de formulaire ou un texte courant.

Point de départ (tuile SVG) :

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
  <g fill="none" stroke="#0E4C31" stroke-width="1">
    <rect x="14" y="14" width="36" height="36"/>
    <rect x="14" y="14" width="36" height="36" transform="rotate(45 32 32)"/>
  </g>
</svg>
```

## 7. Icônes

- Trait régulier de **1,5 px**, coins nets, grille 24 px.
- **Émeraude** (`--z-active`) pour valider et activer ; **or** (`--z-gold`) pour le nisab, les seuils, la conformité et la source officielle.
- Bibliothèque conseillée : Lucide (trait de 1,5 px réglable).

## 8. Animations

- Durée **150 à 250 ms**, `ease-out`.
- Uniquement sur : jauges d'approche du nisab, répartition des asnaf, actualisation des totaux.
- Jamais de mouvement continu ou décoratif.
- Respecter `prefers-reduced-motion` : désactiver les transitions.

## 9. Langues et sens d'écriture

- Langues prévues : **français (par défaut), arabe (RTL), anglais**.
- Utiliser les **propriétés CSS logiques** (`margin-inline-start`, `padding-inline-end`, `text-align: start`) et, avec Tailwind, `ms-*`, `me-*`, `ps-*`, `pe-*` et la variante `rtl:`.
- Basculer avec `<html lang="ar" dir="rtl">`. Les icônes directionnelles (flèches) sont inversées en RTL.
- Montants en **TND avec 3 décimales** (millimes), par exemple `34 369,356 TND`. Chiffres occidentaux (0-9) en arabe (usage tunisien courant, à confirmer).

```ts
new Intl.NumberFormat("fr-TN", { style: "currency", currency: "TND", minimumFractionDigits: 3 });
```

## 10. Ton de voix

**Pédagogue et accessible (dominant), précis (en appui), discret (alertes).**

| Situation | À écrire | À éviter |
|---|---|---|
| Résultat | « Votre zakat estimée : 2,5 g d'or. Voici comment nous l'avons calculée. » | « Résultat : 2,5 g. » |
| Règle non validée | « Cette règle est en cours de validation. Voici les deux scénarios. » | « Erreur de règle. » |
| Anomalie | « Un point à vérifier : le poids d'or semble élevé. » | « Anomalie détectée ! » |
| Source | « Source : Diwan de l'Ifta, 1448 H. » | (aucune source) |

**Avertissement légal (texte unique, à reprendre partout) :**
- FR : « Estimation d'aide à la décision. Elle ne remplace pas l'avis d'une institution de zakat ou d'un mufti. »
- EN : “Decision-support estimate. It does not replace the opinion of a zakat institution or a mufti.”

**Signature de marque (texte fixé par l'auteur, à reprendre tel quel)**
- FR : « Votre Zakat, sourcée et au juste seuil : De l'estimation rigoureuse à l'orientation éthique. »
- EN : “Your Zakat, sourced and at the exact threshold: from rigorous estimation to ethical guidance.”
- Version courte (EN) : “Sourced Zakat · Ethical guidance.”
- Il n'y a pas de version courte française fixée : ne pas en inventer.

## 11. Jetons de design

```css
:root {
  --z-primary: #0E4C31;  --z-primary-hover: #0A3A25;  --z-active: #12805C;
  --z-gold: #C29827;     --z-gold-text: #8A6A1C;
  --z-bg: #FAF7F0;       --z-surface: #FFFFFF;        --z-border: #E4DFD3;
  --z-ink: #14231F;      --z-muted: #4A5A55;
  --z-warn: #B7791F;     --z-error: #B42318;
  --z-radius: 6px;       --z-motion: 200ms ease-out;
}
```

`tailwind.config.ts` (extrait) :

```ts
export default {
  theme: {
    extend: {
      colors: {
        primary: { DEFAULT: "#0E4C31", hover: "#0A3A25" },
        active: "#12805C",
        gold: { DEFAULT: "#C29827", text: "#8A6A1C" },
        cream: "#FAF7F0", line: "#E4DFD3",
        ink: "#14231F", muted: "#4A5A55",
        warn: "#B7791F", danger: "#B42318",
      },
      borderRadius: { z: "6px" },
      fontFamily: {
        sans: ['"IBM Plex Sans"', '"IBM Plex Sans Arabic"', "system-ui", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "monospace"],
      },
      transitionDuration: { z: "200ms" },
    },
  },
};
```

## 12. Checklist avant de fusionner une page

- [ ] Fond crème, cartes blanches, bordure de 1 px, rayon de 6 px.
- [ ] Aucune couleur écrite en dur : uniquement les jetons.
- [ ] Chiffres en `tabular-nums`, montants en TND à 3 décimales.
- [ ] Zellige à 4 à 6 % d'opacité, jamais derrière un chiffre.
- [ ] Contraste AA vérifié, focus visible, cibles de 44 px.
- [ ] Propriétés logiques (RTL prêt), textes dans les fichiers de traduction.
- [ ] Avertissement légal présent sur toute page qui affiche un calcul.
- [ ] Animations de 150 à 250 ms, `prefers-reduced-motion` respecté.

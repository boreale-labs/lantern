<!--
Traduction française informative de SPEC.md (site/README.md, CONTRIBUTING.md).
Seul le texte anglais fait foi. Pour la mettre à jour : traduire ce qui a
changé dans SPEC.md depuis `commit`, puis donner ici le nouveau commit et la
somme SHA-256 de SPEC.md à ce commit (sha256sum SPEC.md).
language: fr
commit: 5f3e59f17bdab3fbcffbbba2a5b8267b3e4a3783
sha256: 26e79f54c4db6f5aa070188d34caff0d76acb1d432973b05a84fb7dbea974caa
banner: Traduction informative ; seul le texte anglais fait foi.
english: Lire le texte anglais, qui fait référence
source: SPEC.fr.md sur GitHub
-->
# Lantern — un protocole ouvert pour les serveurs de bibliothèques de jeux

Brouillon 0.12, 2026-12-31. Statut : **brouillon**, susceptible de changer jusqu'à la 1.0
(l'annexe C dit ce qu'elle attend).
Ce texte est publié sous licence [CC BY 4.0](LICENSES/CC-BY-4.0.txt).

**Traduction informative.** Ce texte traduit en français le brouillon 0.12
de la spécification. Seul le texte anglais fait foi : en cas de doute ou
d'écart, c'est lui qui s'applique. Les identifiants d'exigence
(`[L-5.2-3]`), le code, les noms de champs, les documents JSON et les mots
clés ci-dessous sont laissés tels qu'en anglais.

Lantern permet à un client (un homebrew sur une console, ou une application
sur un téléphone, un ordinateur ou dans un navigateur) de parcourir un
serveur de bibliothèque que l'utilisateur fait tourner pour ses propres
jeux, d'y télécharger jeux et homebrews avec contrôle d'intégrité, de lire
ce que le serveur sait de chaque jeu, et d'y conserver des sauvegardes et
des codes de triche. C'est un petit contrat REST/JSON, versionné pour qu'un
client et un serveur d'âges différents continuent de fonctionner ensemble.
Ses routes de lecture fonctionnent aussi sous forme de simples fichiers
(§ 21), chez un hébergeur web ou sur une clé USB. C'est un protocole à part
entière : il ne doit rien aux protocoles utilisés avant lui et ne garde rien
pour eux.

Son cœur ne connaît aucune plateforme : le listage, les téléchargements,
l'appairage et les erreurs fonctionnent de la même façon pour une Nintendo
Switch, un téléphone ou un ordinateur. Ce qui change d'une plateforme à
l'autre (la forme de l'identifiant d'un jeu, ses formats de paquet,
l'emplacement des codes de triche, des sauvegardes et des homebrews) figure
dans le profil de cette plateforme, à l'annexe A.

Les mots clés MUST, MUST NOT, REQUIRED, SHOULD, SHOULD NOT et MAY
s'entendent au sens de la RFC 2119 et de la RFC 8174 (BCP 14), uniquement
lorsqu'ils sont écrits en capitales. Cette traduction les laisse en
anglais, pour qu'une exigence se lise de la même façon dans les deux
langues : MUST (et REQUIRED) marque une obligation absolue, MUST NOT une
interdiction absolue ; SHOULD une recommandation, dont on ne s'écarte qu'en
connaissance de cause et pour une raison valable, SHOULD NOT l'inverse ; MAY
une possibilité laissée au choix de l'implémentation. Chaque exigence porte
un identifiant stable, écrit à côté d'elle entre crochets, comme
`[L-5.2-3]` : le § 3.5 dit comment les identifiants sont tenus, et la suite
de conformité (§ 17) nomme ceux que couvre chacun de ses contrôles.
L'annexe B donne des conseils aux auteurs de clients, sans exigences ; l'annexe D est un guide de lecture, un glossaire et une liste de contrôle, et l'annexe E la liste des documents sur lesquels le texte s'appuie, elles aussi sans exigences.

## 1. Principes

1. **Petit et figé.** Peu de routes, des formes fixes, aucun langage de
   requête. Un serveur s'écrit en un week-end ; un client en quelques
   centaines de lignes de C++.
2. **Versionné deux fois.** Une version majeure du protocole dans le chemin
   (`/v1/`) pour les ruptures ; un entier `schema` dans chaque document pour
   le reste (§ 3).
3. **Déclaré, jamais deviné.** Le serveur dit ce qu'il propose (`features`)
   et pour quelles plateformes ; le client dit qui il est (`User-Agent`) et
   sur quelle plateforme il tourne (`Lantern-Platform`). Aucune déduction à
   partir des en-têtes.
4. **Un cœur neutre, un profil par plateforme.** Chaque app indique sa
   `platform` ; ses identifiants, versions et formats suivent le profil de
   cette plateforme (annexe A). Rien d'autre dans le cœur ne dépend d'une
   plateforme.
5. **Une identité structurée, un contenu vérifié.** Chaque paquet a son
   identifiant de titre, son identifiant d'app, son type, sa version
   entière, sa taille, son format et son SHA-256, et chaque téléchargement
   est vérifié par rapport à eux. Les noms de fichiers ne portent aucun sens.
6. **Sûr par défaut.** HTTPS partout (HTTP en clair sur un réseau local seulement, quand la personne le
   demande, § 2.6), une clé épinglée à l'appairage sur le
   réseau local, un jeton révocable par appareil, lié à une clé que
   l'appareil a créée. Aucun mot de passe ne transite jamais par l'appareil.
   Un homebrew n'écrit que là où son manifeste le dit et où l'utilisateur
   l'autorise.
7. **HTTP tel qu'il est.** De vrais codes d'état, des erreurs
   `application/problem+json`, les plages, `ETag`, `Repr-Digest`,
   `Content-Digest`, les signatures de messages HTTP.
8. **Rien de caché, rien d'intrusif.** Aucun identifiant matériel, aucun
   chiffrement propriétaire, aucune modification des réglages du client
   décidée par le serveur.

## 2. Transport

- HTTPS (RFC 9110 § 4.2.2). TLS 1.2 et 1.3 (RFC 8446) sont les versions en
  usage, les plus anciennes étant retirées (RFC 8996), et la RFC 9325 dit
  comment les configurer. Un client MUST vérifier le certificat auprès de son
  magasin d'autorités de certification, ou par rapport à la clé qu'il a épinglée à
  l'appairage (§ 5.3), ou, pour un miroir que nomme son serveur, par rapport à
  l'empreinte que ce serveur donne (§ 19.7). [L-2-1]
- HTTP en clair sert aux adresses de bouclage (`127.0.0.0/8`, `::1`), pour les tests, et à un serveur d'un
  réseau local que son propriétaire et la personne qui utilise le client ont tous deux choisi de joindre ainsi
  (§ 2.6). Un client MUST NOT parler HTTP en clair à une autre adresse que le bouclage, sauf à un serveur comme le
  permet le § 2.6, ou pour récupérer un fichier par son SHA-256 auprès d'un miroir ou d'un pair sur un réseau
  privé, comme le permet le § 19. [L-2-2] Un serveur MUST NOT servir Lantern en HTTP en clair sur une autre
  adresse que le bouclage, sauf comme le permet le § 2.6. [L-2-3]
- Un client MUST NOT proposer de protocole plus ancien que TLS 1.2, [L-2-9]
  et un serveur MUST NOT en négocier un (RFC 8996). [L-2-10]
- Un client et un serveur SHOULD NOT restreindre les groupes d'échange de clés
  de leur bibliothèque TLS, ni sa version minimale, au point qu'un échange
  hybride post-quantique (`X25519MLKEM768`, ML-KEM de FIPS 203 avec X25519,
  `draft-ietf-tls-ecdhe-mlkem`) ne puisse pas être négocié quand la
  bibliothèque le propose : un attaquant qui enregistre le trafic aujourd'hui
  pourrait le lire si un ordinateur quantique arrive. [L-2-12] Ce texte ne
  nomme aucun groupe : les réglages par défaut de la bibliothèque sont le
  réglage, et un client dont la bibliothèque n'a pas d'échange de ce genre le
  dit dans sa documentation (ce n'est pas un manquement à ce texte). Épingler
  une clé (§ 5.3) authentifie le serveur, cela ne garde pas l'échange secret :
  ce ne sont pas les mêmes protections.
- Un serveur que des navigateurs atteignent en HTTPS depuis internet SHOULD
  envoyer `Strict-Transport-Security` (RFC 6797) avec un `max-age` de
  15552000 secondes (six mois) ou plus, pour qu'un navigateur ne l'essaie
  jamais en HTTP en clair. [L-2-11]
- Toutes les routes vivent sous un chemin de base que le serveur choisit
  (par défaut `/api/lantern`), annoncé par la découverte (§ 4.1) et la
  poignée de main (§ 4.2). Plus bas, les chemins sont relatifs à `<base>`.
- Les corps JSON (RFC 8259) MUST être en UTF-8 (RFC 3629), envoyés avec
  `Content-Type: application/json` (erreurs : `application/problem+json`,
  § 12). [L-2-4]
- Le client MUST envoyer `User-Agent: <Name>/<version>`, sauf un client
  dans un navigateur, dont le navigateur l'écrit (annexe A.7). [L-2-5] Il
  SHOULD envoyer `Accept-Language` (§ 2.2). [L-2-6] Il SHOULD envoyer
  `Lantern-Platform` (§ 4.3), sauf un client dans un navigateur, qui nomme
  à la place dans la requête la plateforme qu'il affiche (annexe A.7).
  [L-2-7]
- Un client MUST n'envoyer son jeton (§ 5) et ses signatures qu'à l'origine
  du serveur (schéma, hôte, port), jamais à un autre hôte vers lequel pointe
  un document. [L-2-8]

### 2.1 Compression et versions de HTTP

- Un serveur SHOULD proposer un `Content-Encoding` sur ses réponses JSON,
  selon ce que demande l'`Accept-Encoding` du client : `zstd` (RFC 8878) ou
  `br` (RFC 7932), et `gzip`. [L-2.1-1] Un client MAY les demander ; celui
  qui ne les demande pas reçoit le JSON tel quel.
- Un serveur MUST NOT appliquer de `Content-Encoding` à une réponse de
  fichier (§ 6.6), quoi que dise `Accept-Encoding` : les paquets sont déjà
  compressés par leurs propres formats, et les plages comme `Repr-Digest`
  portent sur les octets tels qu'ils sont stockés. [L-2.1-2]
- Une réponse qu'un serveur compresse MUST porter `Vary: Accept-Encoding`,
  et un `ETag` différent de celui de la version non compressée (RFC 9110
  § 8.8.3). [L-2.1-3]
- Un client envoie ses corps de requête sans `Content-Encoding`. Les limites
  du § 13 s'appliquent à un document une fois décompressé.
- Lantern fonctionne de la même façon en HTTP/1.1, en HTTP/2 (RFC 9113) et en HTTP/3 (RFC 9114) ;
  rien n'y dépend de la version. Un serveur MAY proposer HTTP/2 par ALPN et
  un client MAY l'utiliser : une seule connexion porte alors à la fois une
  page, ses titres et leurs images, et la compression des en-têtes rend peu
  coûteux ceux que répète chaque requête (`Authorization`,
  `Signature-Input`, `Lantern-Platform`). Une signature couvre
  `@target-uri` (§ 5.4), que les pseudo-en-têtes de HTTP/2 donnent comme le
  fait la ligne de requête de HTTP/1.1.

### 2.2 Langues

L'`Accept-Language` du client (RFC 9110 § 12.5.4) choisit la langue des
textes qu'un serveur écrit pour des personnes : le `summary`, la
`description` et les `hint` d'un titre et d'un homebrew (§ 7.1, § 8), le
`title` et le `detail` d'une erreur (§ 12), et le `motd` de la poignée de
main (§ 4.2).

- Un serveur SHOULD répondre dans la meilleure langue dont il dispose pour
  `Accept-Language`, et en anglais quand il n'en a aucune. [L-2.2-1]
- Un document qui contient de tels textes MUST indiquer leur langue dans son
  `language` (celui d'un titre, d'un homebrew, d'un problème, de la poignée
  de main). [L-2.2-2] Sa réponse SHOULD aussi porter `Content-Language`.
  [L-2.2-3]
- Les codes, les noms de champs et les valeurs énumérées (`code`, `kind`,
  `genres`, `state`) ne changent jamais avec la langue.

### 2.3 Valeurs

Les formes que partagent tous les documents et toutes les routes, pour que
deux lecteurs ne lisent jamais une même valeur de deux façons :

- **JSON.** Tout document est en I-JSON (RFC 7493) : UTF-8 sans marque
  d'ordre des octets, aucun nom de membre deux fois dans un même objet,
  aucun substitut (surrogate) isolé, et tout entier compris entre
  −(2^53 − 1) et 2^53 − 1, écrit sans partie décimale ni exposant (`size`
  et `version_code` compris). Un serveur MUST n'écrire que de tels
  documents, et répondre `400` à un document de requête qui n'en est pas
  un. [L-2.3-1]
- **Instants.** Un instant est un `date-time` de la RFC 3339 en UTC, avec
  `Z` et sans décalage : `2026-10-30T09:12:03Z`, ou avec une fraction de
  seconde, `2026-10-30T09:12:03.250Z`. Une date, comme la `release` d'un
  titre, s'écrit `2026-03-14`. Un serveur MUST écrire chaque instant et
  chaque date de ses documents sous ces formes. [L-2.3-2] Un lecteur MUST
  lire une fraction de 1 à 9 chiffres là où ce texte ne la borne pas (le
  `updated` d'un élément de synchronisation en a 3 au plus, § 20.2).
  [L-2.3-3]
- **Les empreintes en hexadécimal** sont en minuscules : `sha256`,
  `manifest_sha256`, `signer_sha256`, l'identifiant d'une clé de
  sauvegarde, et le `{hex}` d'un chemin (§ 19.3, § 19.4, § 21.1). Un
  serveur MUST les écrire en minuscules, et répondre `404` à une route dont
  le chemin contient un SHA-256 qui n'est pas fait de 64 chiffres
  hexadécimaux en minuscules. [L-2.3-4] Un lecteur les compare telles
  quelles, casse comprise. Une empreinte courte (§ 5.3), destinée aux
  personnes, est le seul hexadécimal en majuscules ; les identifiants d'une
  plateforme (annexe A) ont leurs propres formes.
- **Base64** est celui de la RFC 4648 § 4, avec son remplissage ;
  **base64url**, celui de son § 5, sans. Chaque champ dit lequel.
- **JSON canonique**, là où ce texte compare ou hache une valeur par ses
  octets (la valeur d'un élément de synchronisation, § 20.4 ; un index de
  morceaux, § 22.1) : c'est le JSON Canonicalization Scheme de la
  RFC 8785. Aucune espace ; les membres de chaque objet triés par leur nom,
  comparé en unités de code UTF-16 ; dans les chaînes, seuls `"`, `\` et
  les caractères de contrôle sont échappés (`\b`, `\t`, `\n`, `\f`, `\r`,
  les autres en `\u00xx`, en minuscules), tout autre caractère tel quel, en
  UTF-8 ; et les nombres tels que les écrit ECMAScript : un entier sans
  partie décimale ni exposant (`1.0` et `1` s'écrivent tous deux `1`, `-0`
  s'écrit `0`), tout autre nombre sous la forme la plus courte qui se relit
  en ce même nombre (`0.5`, `1e+21`, `1e-7`, mais `100000000000000000000`
  et `0.000001`). Un lecteur garde un nombre tel que le document l'a écrit
  jusqu'à ce qu'il l'écrive ainsi. Les formes canoniques des § 8.2, § 8.4
  et § 19.3, détaillées là où elles sont données, s'accordent avec elle.
  Vecteurs de test : `vectors/canonical-json.json`.
- **Les textes destinés aux personnes** (noms, résumés, notes) sont en
  Unicode. Un serveur SHOULD les écrire en forme normale NFC. [L-2.3-5] Là
  où ce texte compare ou cherche des noms (`q`, § 6.2 et § 8.5 ; les
  chemins d'un manifeste, § 8.2), il les compare selon la correspondance
  canonique sans casse d'Unicode (The Unicode Standard § 3.13, D145 : NFD,
  puis repli de casse par défaut, puis NFD), de sorte que `É` et `é`, ou
  `ß` et `ss`, sont identiques ; un serveur MUST les comparer ainsi.
  [L-2.3-6] Les identifiants, codes, jetons, clés et valeurs énumérées (une
  plateforme, un `kind`, un genre) se comparent exactement, octet par
  octet.
- **Rien** est une liste vide, jamais une erreur : un listage qui n'a rien
  pour son appelant et ses filtres MUST répondre `200` avec `"items": []`,
  `"next": null` et, quand il en donne un, `"total": 0`. [L-2.3-7] Un
  fichier peut être vide : sa `size` vaut 0, il a un SHA-256 comme tout
  autre (`e3b0c442…`), et toute `Range` sur lui donne `416` (RFC 9110
  § 14.1.1).

### 2.4 Routes et requêtes

- Le chemin d'une route est celui qu'écrit ce texte, sous `<base>`, ses
  segments encodés en pourcentage comme le dit la RFC 3986 (les
  identifiants de ce texte n'ont pas besoin d'encodage). Une `/` finale
  fait un autre chemin : `<base>/v1/apps/` n'est pas une route, et donne
  `404` ; `<base>/v1` et `<base>/v1/` sont tous deux la poignée de main. Un
  serveur MUST NOT répondre à une route de ce texte par une redirection
  (`3xx`). [L-2.4-1] Un client MUST NOT suivre la redirection d'une route,
  pour que son jeton et ses signatures n'aillent que là où il les a
  envoyés (§ 2). [L-2.4-2]
- Chaque paramètre de requête est donné une seule fois : un serveur MUST
  répondre `400` à une requête qui en donne un deux fois
  (`?type=base&type=dlc`). [L-2.4-3] Une liste est un seul paramètre, ses
  valeurs séparées par des virgules (`ids`, § 7.2).
- Un paramètre de valeur vide est absent : `?platform=&type=` demande
  toutes les plateformes et tous les types, pour qu'un client puisse
  remplir un modèle tel que ce texte l'écrit. Un serveur MUST le lire
  ainsi. [L-2.4-4] Il MUST ignorer un paramètre que ce texte ne donne pas
  pour cette route, pour qu'une version ultérieure puisse en ajouter un ;
  cette version dit comment un client apprend qu'un serveur le lit.
  [L-2.4-5]
- Toute route qui répond à `GET` MUST répondre à `HEAD` comme elle répond
  à `GET` : le même statut et les mêmes en-têtes, sans corps (RFC 9110
  § 9.3.2). [L-2.4-6] Toutefois, l'adresse d'interrogation d'un appairage
  (§ 5.2), dont un `HEAD` ne récupérerait pas le jeton, et le flux d'événements (§ 18.1), qui ne finit
  jamais, MAY répondre à `HEAD` par `405`.
- Un document de requête est envoyé avec `Content-Type: application/json`,
  un paramètre `charset=utf-8` étant admis. Un serveur MUST répondre `400`
  au document d'une route d'un autre type. [L-2.4-7]

### 2.5 Navigateurs

Un client dans un navigateur web (annexe A.7) ne lit un serveur d'une
autre origine que dans la mesure où les règles CORS du navigateur le lui
permettent (la norme Fetch du WHATWG) : le serveur nomme les origines dont
les pages peuvent lire ses réponses et, avant toute requête qui n'est pas
simple, le navigateur demande d'abord la permission par une **requête
préliminaire** (preflight), une requête `OPTIONS` qui ne porte aucun
jeton. Presque toute requête Lantern en demande une : une requête avec un
jeton, une signature, un corps JSON, `Lantern-Platform`, `Accept-Schema`,
`If-None-Match`, `If-Match` ou `Upload-Offset`, et tout `PUT`, `PATCH` et
`DELETE`. Seul un `GET` ou un `HEAD` qui n'en a aucun, avec au plus
`Accept`, `Accept-Language` et une seule `Range`, s'en passe.

- Un serveur SHOULD laisser son propriétaire nommer les origines dont les
  pages peuvent le lire (`https://app.example.org`), ou toutes (`*`), et
  n'en autoriser aucune tant qu'il ne l'a pas fait. [L-2.5-1]
- À une requête dont il autorise l'`Origin`, sur une route de ce texte
  (`/.well-known/lantern`, et toute route sous `<base>`), un serveur MUST
  répondre, erreurs comprises, avec `Access-Control-Allow-Origin`, cette
  origine (et alors `Vary: Origin`) ou `*`, et avec
  `Access-Control-Expose-Headers` qui nomme les en-têtes de ce texte qu'une
  page lit : `Date`, `ETag`, `Content-Range`, `Accept-Ranges`,
  `Repr-Digest`, `Retry-After`, `WWW-Authenticate`, `Accept-Signature`,
  `Upload-Offset`, `Upload-Length`, `Lantern-Chunk-Size`, `Allow`,
  `Deprecation`, `Sunset` et `Link`, [L-2.5-2] ainsi que `Lantern-Pace` là
  où il l'envoie (§ 6.7).
- À la requête préliminaire d'une telle requête (`OPTIONS` avec
  `Access-Control-Request-Method`), quelle que soit sa route, un serveur
  MUST répondre `204` sans demander de jeton, avec
  `Access-Control-Allow-Origin` comme ci-dessus,
  `Access-Control-Allow-Methods` qui nomme la méthode demandée (ou
  `GET, HEAD, POST, PUT, PATCH, DELETE`), et `Access-Control-Allow-Headers`
  qui nomme un par un chaque en-tête demandé que ce texte donne à un
  client : `Authorization`, `Content-Type`, `Content-Digest`, `Signature`,
  `Signature-Input`, `Accept-Schema`, `Lantern-Platform`, les en-têtes
  d'une sauvegarde (§ 9.2, § 9.4, § 9.5, § 9.6), `Upload-Offset`, `If-Match`,
  `If-None-Match`, `If-Range`, `Range` et `Last-Event-ID`, [L-2.5-3] et
  `Lantern-Queue` avec la famille `queue` (§ 25). Le
  `*` de la norme Fetch ne couvre pas `Authorization`, qui est donc nommé.
  Un serveur SHOULD donner `Access-Control-Max-Age`, de 600 secondes ou
  plus, pour qu'une page ne redemande pas avant chaque requête. [L-2.5-4]
- Les identifiants passent par `Authorization` seulement (§ 5.1). Un
  serveur MUST NOT envoyer `Access-Control-Allow-Credentials`, poser un
  cookie sur une route de ce texte, ni prendre un jeton ou un autre
  identifiant dans un cookie. [L-2.5-5] Une page n'envoie ainsi au serveur
  rien de ce que son navigateur garde pour elle, et une page d'une autre
  origine n'emprunte rien de ce qui appartient à l'utilisateur.
- À une origine qu'il n'autorise pas, un serveur n'envoie aucun de ces
  en-têtes : le navigateur cache sa réponse à la page. Il répond à la
  requête elle-même comme il le ferait sans `Origin`, et à un `OPTIONS` qui
  n'est pas la requête préliminaire d'une origine autorisée par `405`.
- Un serveur d'un réseau privé MAY répondre à une requête préliminaire qui
  porte `Access-Control-Request-Private-Network: true` par
  `Access-Control-Allow-Private-Network: true`, pour une origine qu'il
  autorise, car certains navigateurs le demandent avant qu'une page
  publique ne lise une adresse privée.

### 2.6 HTTP en clair sur un réseau local

Un serveur à la maison n'a souvent pas de certificat. Son propriétaire peut le laisser répondre en HTTP en clair
sur le réseau local, et une personne peut choisir de le joindre ainsi, en sachant ce que cela coûte. Qui est sur
ce réseau peut lire tout ce qui passe : le catalogue, les messages, les sauvegardes non chiffrées, un code
d'appairage, un jeton. Qui peut le modifier fait plus : les réponses ne sont pas signées, il choisit donc ce que
l'appareil télécharge et installe, empreintes comprises, et à l'appairage il peut mettre sa propre clé à la place
de celle de l'appareil. Aucun avertissement ne protège de cela : c'est le risque que la personne prend. HTTPS
reste ce qu'un serveur propose ; ceci est une exception, éteinte tant que personne ne la demande, et un client MAY
ne jamais la proposer.

**Une adresse du réseau local** est une de `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` (RFC 1918),
`100.64.0.0/10` (RFC 6598), `fc00::/7` (RFC 4193), `fe80::/10`, ou du bouclage. Une adresse IPv6 qui porte une
IPv4 (`::ffff:0:0/96`) se juge sur cette IPv4. Aucune autre n'en est une : ni une adresse publique, ni
`169.254.0.0/16` (une liaison entre deux appareils, § 19.8), ni l'adresse non précisée, de multidiffusion ou de
diffusion. Ce qui compte est l'adresse à laquelle la connexion est faite, jamais un nom : un nom en `.local`
(RFC 6762) ne prouve rien par sa forme, et un nom public qui désigne une adresse locale est local pour cette
connexion. Vecteurs de test : `vectors/server-addresses.json`.

**Le client.**

- Un client MUST NOT parler HTTP en clair à un serveur sans que la personne l'ait choisi pour ce serveur.
  [L-2.6-1] Avant le choix, il MUST avertir que d'autres sur le réseau peuvent lire ce qui passe et changer ce que
  l'appareil télécharge et installe. [L-2.6-2] La personne MUST pouvoir refuser, et le refus est ce qui arrive
  quand elle ne choisit rien. [L-2.6-3]
- Un choix vaut pour une connexion, ou est gardé pour un hôte et un port. Un client MUST NOT le reporter sur un
  autre hôte ou un autre port, qui redemande. [L-2.6-4] Il MUST permettre de retirer un choix gardé. [L-2.6-5] Il
  SHOULD montrer, partout où il montre ce serveur, que la connexion n'est pas chiffrée. [L-2.6-6]
- Un client MUST vérifier, à chaque connexion, l'adresse à laquelle il se connecte, et ne rien envoyer en HTTP en
  clair à une adresse qui n'est pas du réseau local, quoi qu'on ait choisi. [L-2.6-7] Il résout le nom, vérifie
  l'adresse, et se connecte à cette adresse même, pour qu'un nom qui change entre les deux n'y change rien.
- Un client MUST ne prendre l'adresse en HTTP en clair d'un serveur que de ce que la personne a tapé : jamais de
  la découverte, du lien ou du code QR d'une invitation, d'un compagnon, d'un document ou d'une redirection.
  [L-2.6-8]
- Un client MUST NOT suivre une redirection vers une adresse en HTTP en clair, quels que soient la requête et le
  schéma qu'elle quitte. [L-2.6-9]
- Un client MUST NOT essayer HTTP en clair de lui-même, parce que HTTPS a échoué ou ne répond pas. [L-2.6-10] Un
  jeton et une clé d'appareil obtenus en HTTPS MUST NOT servir en HTTP en clair. [L-2.6-11] Joindre en HTTP en
  clair un serveur appairé en HTTPS redemande tout ce qui précède : la personne tape l'adresse, est avertie,
  choisit, et appaire à nouveau, avec une nouvelle clé.
- En HTTP en clair, un client MUST s'appairer avec une clé d'appareil et signer ses requêtes (§ 5.4). [L-2.6-12]
  Il MUST NOT envoyer un jeton nu. [L-2.6-13] Il MUST NOT s'appairer avec un serveur dont `features.signatures`
  vaut 0. [L-2.6-14] À côté du code d'appairage, là où serait l'empreinte du serveur (§ 5.3, il n'y en a pas ici),
  il MUST montrer l'empreinte courte de sa propre clé, celle de la forme du § 5.3 sur ses 32 octets, pour que la
  personne la compare avec celle que montre le serveur. [L-2.6-15]

**Le serveur.**

- Un serveur MUST NOT servir Lantern en HTTP en clair sur un réseau local sans que son propriétaire l'ait allumé :
  c'est éteint par défaut. [L-2.6-16] Tant que c'est éteint, ou pour une adresse qui n'est pas du réseau local, il
  MUST répondre `403` `https_required` à une requête en HTTP en clair d'un autre appareil, appairage compris.
  [L-2.6-17]
- Derrière un proxy inverse, le schéma et l'adresse d'une requête sont ceux que son client a utilisés, que le
  serveur apprend d'un proxy que son propriétaire lui a dit de croire. Une requête en HTTP en clair qui porte
  `Forwarded` ou `X-Forwarded-For` venant de tout autre MUST être refusée de la même façon. [L-2.6-18]
- En HTTP en clair, un serveur MUST NOT délivrer un jeton sans clé d'appareil : `400` `key_required`. [L-2.6-19]
  Il MUST NOT accepter un jeton nu : `401` `signature_required`. [L-2.6-20] Il MUST NOT recevoir de mot de passe,
  sauf depuis le bouclage. [L-2.6-21] Sa page d'approbation montre l'empreinte courte de la clé de l'appareil,
  comme la liste des appairages (`key`, § 5.7), et cette page MUST la montrer avant que la personne n'approuve.
  [L-2.6-22]
- Un serveur dont le HTTP en clair est allumé SHOULD le dire à son propriétaire, là où celui-ci l'administre.
  [L-2.6-23]
- La découverte (§ 4.1) donne un port HTTPS : un serveur qui n'en a pas MUST NOT y répondre, ni s'annoncer par
  DNS-SD. [L-2.6-24]

Rien de cette section ne change ce qu'un miroir, un pair (§ 19) ou une bibliothèque statique (§ 21) peut faire,
ni un client dans un navigateur (annexe A.7).

## 3. Versions

### 3.1 Version du protocole

La version majeure figure dans le chemin : `<base>/v1/…`. Elle ne change que
pour une rupture que `schema` ne peut pas exprimer. Un serveur liste les
versions qu'il sert (`versions` au § 4.2) et SHOULD conserver une ancienne
version majeure tant que des clients l'appellent. [L-3.1-1]

### 3.2 Schéma des documents

Tout document JSON qu'un serveur renvoie, et tout document qu'un client
envoie, MUST avoir un entier `schema` à sa racine. [L-3.2-1]

- Ajouter un champ conserve `schema`. Un champ qui change de sens, d'unité
  ou de type, ou qui disparaît, le fait monter.
- Un lecteur MUST ignorer les champs qu'il ne connaît pas. [L-3.2-2]
- Un lecteur qui reçoit un `schema` plus élevé que ceux qu'il connaît MUST
  traiter le document comme absent (la fonctionnalité est indisponible), et
  non comme une erreur. [L-3.2-3] Il MUST NOT le réécrire. [L-3.2-4]
- Chaque document a un JSON Schema dans `schemas/v1/` (2020-12), avec un
  exemple dans `examples/v1/`. Les schémas décrivent le schema 1 et
  acceptent les champs qu'ils ne listent pas, comme doit le faire un
  lecteur. Les documents d'un serveur MUST être valides selon eux.
  [L-3.2-5]
- Le `$id` de chaque schéma est son adresse stable,
  `https://lantern.boreale.dev/schemas/v1/<name>.json` (`apps.json`,
  `common.json`…), où le site le sert : l'adresse d'un schéma de `/v1/` ne
  change jamais, et chaque version publiée de ce texte (§ 3.6) porte les
  mêmes fichiers.
- Un serveur MUST répondre à un document de requête d'un `schema` qu'il ne
  sait pas lire par `422` `unsupported_schema` (§ 12). [L-3.2-6]
- `features` (§ 4.2) donne, par famille, le `schema` qu'écrit le serveur ;
  un client MAY envoyer `Accept-Schema: <family>=<n>, …` pour en demander un
  plus ancien, ce qu'un serveur SHOULD honorer tant qu'il sait encore
  l'écrire. [L-3.2-7]

### 3.3 Extensions

Les champs et routes propres à un éditeur commencent par `x-<vendor>-`
(champ) ou vivent sous `<base>/x/<vendor>/` (routes). Les clients les
ignorent, sauf s'ils les connaissent.

### 3.4 Dépréciation et fin de service

Une route, un paramètre de requête ou un ancien `schema` d'une famille
appelé à disparaître est annoncé sur les réponses qui l'utilisent, par deux
en-têtes :

```http
Deprecation: @1793318400
Sunset: Sun, 01 Aug 2027 00:00:00 GMT
Link: <https://lantern.boreale.dev/spec/#34-deprecation-and-sunset>; rel="deprecation"
```

`Link` est celui de la RFC 8288.

- `Deprecation` (RFC 9745) : depuis quand l'élément est déprécié, une date
  au format Structured Fields (`@` suivi de secondes Unix). Un serveur MUST
  l'envoyer sur chaque réponse d'une route, ou dans un schéma, qu'il a
  dépréciés. [L-3.4-1]
- `Sunset` (RFC 8594) : la date HTTP après laquelle il peut cesser de
  répondre. Un serveur SHOULD l'envoyer dès qu'il connaît cette date.
  [L-3.4-2] Il MUST NOT arrêter une route ou un schéma dépréciés avant leur
  `Sunset`. [L-3.4-3]
- Un ancien schéma reste servi tant que des clients le lisent : un serveur
  MUST continuer de l'écrire pour les clients qui le demandent par
  `Accept-Schema` (§ 3.2) au moins jusqu'à son `Sunset`. [L-3.4-4]
- Un `Link` avec `rel="deprecation"` MAY pointer vers une page qui dit ce
  qui le remplace.
- Un client SHOULD consigner un `Deprecation` qu'il reçoit là où ses
  développeurs le verront (un journal, un rapport), et passer à ce qui le
  remplace avant le `Sunset`. [L-3.4-5]

### 3.5 Évolutions et propositions

Comment le texte évolue :

1. Une évolution commence par un ticket ouvert avec le modèle **Proposal**
   du dépôt : le problème, avec un cas réel ; l'évolution (routes, champs,
   codes, sections touchées) ; son effet sur `schema` ; comment la suite de
   conformité la vérifie ; et ce que fait un client ou un serveur qui
   l'ignore.
2. Une fois qu'elle est acceptée, une seule pull request modifie ensemble
   SPEC.md, les schémas et leurs exemples, `openapi.yaml`, les vecteurs de
   test (§ 17), la suite et le serveur de référence, pour que la suite ne
   soit jamais en retard sur le texte. La version et la date du texte
   montent, et sa section « Modifications » dit ce qui a changé.
3. Son effet sur les versions :
   - un ajout (un champ, une route, un code, une valeur d'une liste qu'un
     lecteur est invité à tolérer, comme un `kind` ou un genre) conserve
     `schema` et `/v1/` ;
   - un champ qui change de sens, d'unité ou de type, ou qui disparaît, fait
     monter le `schema` du document : le serveur écrit le nouveau, et
     l'ancien, marqué comme déprécié (§ 3.4), pour les clients qui le
     demandent ;
   - une rupture que `schema` ne peut pas exprimer (le sens d'une route,
     l'authentification) est une nouvelle version majeure, `/v2/`, servie à
     côté de `/v1/` (§ 3.1).
4. Identifiants d'exigence : `L-<section>-<n>`, attribués une seule fois.
   Une exigence garde son identifiant quand sa formulation ou sa place
   changent ; une nouvelle prend le prochain numéro libre de sa section ;
   l'identifiant d'une exigence supprimée n'est jamais réattribué.

Jusqu'à la 1.0, les brouillons gardent `/v1/` et le `schema` 1 : un
brouillon peut encore changer une forme qu'un autre brouillon a écrite, et
sa section « Modifications » le dit.

### 3.6 Versions publiées

Chaque version de ce texte est publiée sur le dépôt, par une étiquette
`spec-v<version>` (`spec-v0.9`) : sa release contient SPEC.md, les
schémas, leurs exemples, les vecteurs de test, `openapi.yaml` et la suite
de conformité, chacun comme un fichier à part et tous dans un zip, avec
leurs sommes SHA-256 dans `SHA256SUMS`. GitHub atteste que chaque fichier a
été produit à partir de cette étiquette par le workflow de publication du
dépôt (une attestation de provenance de build, SLSA). Pour vérifier un
fichier :

```sh
gh attestation verify lantern-0.9.zip --repo boreale-labs/lantern
sha256sum --check --ignore-missing SHA256SUMS
```

Une implémentation nomme la version qu'elle suit, et la suite de cette
version la vérifie (§ 17).

## 4. Découverte, poignée de main et plateformes

### 4.1 Sur le réseau local

Lantern a sa propre découverte, sur le port UDP **47115** :

- Le client envoie le datagramme `{"schema":1,"lantern":"discover"}` au port
  47115 en diffusion dirigée (l'adresse de diffusion du sous-réseau, comme
  `192.168.1.255` : certaines consoles ignorent `255.255.255.255`).
- Un serveur répond en unicast, à la source du datagramme, avec :

  ```json
  {"schema": 1, "lantern": "server", "uid": "6f1c2a8e-…",
   "name": "Living room shelf", "port": 443, "base": "/api/lantern",
   "versions": [1]}
  ```

- L'adresse du serveur est l'adresse source de la réponse ; `port` est son
  port HTTPS, `base` et `versions` comme dans la poignée de main (§ 4.2).
  La réponse d'un serveur MUST donner les `uid`, `base` et `versions` de sa
  poignée de main, et le port sur lequel il répond en HTTPS. [L-4.1-1]
- Chaque datagramme est du JSON UTF-8 d'au plus 1200 octets. Un serveur ne
  répond qu'à une requête qu'il sait lire (§ 3.2) et se tait sinon. Il
  SHOULD ne répondre qu'aux adresses de ses propres réseaux. [L-4.1-2] Il
  SHOULD répondre au plus 10 fois par seconde à une même adresse, et se
  taire au-delà. [L-4.1-3]
- Un serveur SHOULD aussi s'annoncer par DNS-SD (RFC 6763) sur DNS
  multicast (RFC 6762) sous `_lantern._tcp`, avec les clés TXT `uid=<uid>`,
  `path=<base>` et `v=1` (les versions, séparées par des virgules).
  [L-4.1-4] Le serveur de référence le fait, avec la seule bibliothèque
  standard ; un client qui ne sait pas lire le DNS multicast utilise le
  datagramme.
- Un datagramme avec `"peers": true` interroge aussi les consoles qui
  partagent des fichiers (§ 19.5) ; un serveur y répond comme à tout autre.
  La réponse d'un pair porte l'empreinte de son certificat, qu'un client
  épingle (§ 19.6).
- La découverte n'est qu'une indication : elle trouve une adresse et un nom,
  rien de plus. Une réponse ne prouve rien, et un client MUST n'accorder sa
  confiance à un serveur qu'au travers de TLS et de l'appairage (§ 5).
  [L-4.1-5]

### 4.2 Poignée de main

`GET /.well-known/lantern` (à la racine de l'origine, une URI bien connue,
RFC 8615) et `GET <base>/v1/`
MUST renvoyer le même document, à un `retry` tiré à chaque fois près (§ 4.4), avec ou
sans jeton. [L-4.2-1]

```json
{"schema": 1,
 "uid": "6f1c2a8e-…",
 "name": "Living room shelf",
 "software": {"name": "ExampleShelf", "version": "2.7.0"},
 "base": "/api/lantern",
 "versions": [1],
 "platforms": ["switch", "android"],
 "motd": "New this week: two co-op games.", "language": "en",
 "about": {"provider": "Camille", "text": "The family's game shelf.",
           "icon": {"url": "<base>/v1/server/icon/9f2c….png", "sha256": "9f2c…",
                    "type": "image/png", "width": 256, "size": 18234},
           "website": {"url": "https://games.example.org/", "external": true},
           "account_url": "https://shelf.example.org/account"},
 "account": {"name": "lea", "state": "active", "scopes": ["library", "saves", "account", "messages"],
             "bound": true, "rating_cap": {"age": 12}},
 "features": {"library": 1, "titles": 1, "changes": 1, "sections": 1,
              "homebrew": 1, "saves": 1, "cheats": 1, "requests": 0,
              "pairing": 1, "signatures": 1, "admin": 0, "events": 1,
              "peers": 1, "sync": 0, "encrypted_saves": 1, "deltas": 1,
              "account": 1, "messages": 1, "app_backups": 0,
              "telemetry": 0, "pickups": 0, "queue": 1, "offline": 1,
              "companions": 0, "groups": 0},
 "pages": ["title"],
 "auth": {"bearer_only": true, "skew": 300},
 "peers": {"key": "<base64 of 32 bytes>", "grant_lifetime": 600},
 "offline": {"lifetime": 604800, "peers": true},
 "limits": {"page_size": 500, "save_body": 8388608,
            "save_size": 1073741824, "saves_kept_per_title": 10, "save_lineage": true, "saves_total_size": 2147483648,
            "heartbeat": 15, "event_streams": 2, "wait": 60,
            "activity_days": 30, "message_size": 2048,
            "messages_per_minute": 10, "messages_per_day": 100,
            "messages_kept": 500, "message_days": 90}}
```

- `uid` : un UUID qui ne change jamais pour ce serveur. Un client s'en sert
  pour reconnaître le même serveur sur le réseau local et sur internet, et
  pour retrouver la clé qu'il a épinglée (§ 5.3). Un serveur MUST en faire
  un UUID aléatoire, de version 4 ou 7, écrit en minuscules comme le donne
  la RFC 9562 § 4, jamais un UUID tiré d'une adresse matérielle (versions 1
  et 6) : le § 1 tient les identifiants matériels à l'écart. [L-4.2-9]
- `platforms` : les plateformes pour lesquelles le serveur a quelque chose
  (§ 4.3). Il MUST lister toutes les plateformes des apps, homebrews ou lots
  de codes de triche qu'il sert, et être le même pour chaque appelant.
  [L-4.2-2]
- `motd`, facultatif : un message pour les personnes, dans la langue
  `language` (§ 2.2).
- `about`, facultatif : la façon dont le serveur se présente, ci-dessous.
- `maintenance`, facultatif : que le serveur est en maintenance, ou le sera bientôt
  (§ 4.4).
- `pages`, facultatif : les pages vers lesquelles un site web peut mener, `title` et
  `share` (§ 24). Il MUST être le même pour chaque appelant ; [L-4.2-18] un lecteur
  saute un nom qu'il ne connaît pas.
- `account.state` : `anonymous` (pas de jeton), `active`, ou `frozen` (cet
  accès est suspendu, § 5.11). Sans jeton,
  la poignée de main MUST répondre `200` avec `account.state` `anonymous`.
  [L-4.2-3]
- `account.suspension`, facultatif, avec `frozen` seulement : pourquoi l'accès
  est suspendu et jusqu'à quand (§ 5.11).
- `account.scopes` : ce que cet appelant peut faire : `library`, `saves`,
  `cheats`, `cheats.write`, `requests`, `admin`, `sync.read`, `sync.write`,
  `account`, `messages`, `app_backups`, `pickups`, `groups`. `library` couvre toutes les lectures
  du catalogue : apps, titres et homebrews. Une version ultérieure ajoute des
  portées : un lecteur MUST ignorer celle qu'il ne connaît pas, dans tout
  document qui en liste, et lire le reste. [L-4.2-10]
- `account.bound` : si le jeton de l'appelant est lié à une clé d'appareil
  (§ 5.4) ; `account.rating_cap` : le plafond de classification que porte
  son jeton, s'il y en a un (§ 5.6).
- `features.<family>` : le `schema` qu'écrit le serveur pour cette famille,
  ou `0` quand il ne la propose pas **à cet appelant**. [L-4.2-4] Une famille
  absente est à 0 : le serveur est plus ancien qu'elle. `pairing` et
  `signatures` MUST être les mêmes pour chaque appelant, anonyme
  compris : quiconque peut joindre le serveur peut demander un appairage.
  [L-4.2-5]
- `auth` (§ 5.4) : `bearer_only`, si le serveur émet et accepte encore des
  jetons qu'aucune clé ne lie ; `skew`, de combien de secondes le `created`
  d'une signature peut différer de l'horloge du serveur.
- `limits` : `page_size`, le nombre maximal d'éléments sur une page
  (§ 6.2), de 1 à 1000 ; avec `saves`, `save_body`, la plus grande sauvegarde qu'accepte
  une seule requête (§ 9.2), `save_size`, la plus grande sauvegarde tout
  court (§ 9.3), `saves_kept_per_title`, le nombre de sauvegardes que le
  serveur garde par titre, plateforme et compte avant de supprimer la plus
  ancienne (§ 9.1), `save_lineage`, `true` là où il garde de quoi chaque
  sauvegarde est partie (§ 9.6), et `saves_total_size`, le nombre maximal
  d'octets que prennent en tout les sauvegardes d'un compte ; avec `events`, `heartbeat`, `event_streams` et `wait`
  (§ 18.4) ; avec `sync`, `sync_items` (§ 20.5) ; avec `account`,
  `activity_days` (§ 5.8) ; avec `messages`, et pour un appelant qui a la
  portée `admin` quand le serveur a des messages, `message_size`,
  `messages_per_minute`, `messages_per_day`, `messages_kept` et
  `message_days`, ainsi que ce qu'un message peut contenir en plus d'un texte,
  là où le serveur l'accepte : `message_levels`, `message_displays`,
  `message_actions`, `message_rich`, `message_image` et `message_views`
  (§ 5.9) ; avec `app_backups`, `app_backup_size`, `app_backups_kept` et,
  quand il n'en accepte plus de nouvelle, `app_backups_new` à `false` et,
  quand il demande ce qu'elles contiennent, `app_backup_parts` (§ 9.5) ; avec `saves`,
  quand il n'en accepte plus de nouvelle, `saves_new` à `false` (§ 9.1) ; avec `groups`,
  quand il n'accepte plus de nouveau membre, `groups_new` à `false` (§ 28) ; avec `telemetry`, `telemetry_size`, `telemetry_days` et, quand un
  historique a une fin, `telemetry_history_days`, et avec l'usage `rankings`,
  `rankings_accounts` (§ 5.10) ; avec `pickups`, `pickup_days`,
  `pickups_per_console` et `pickups_per_account` (§ 23.3).
- `telemetry`, avec la famille `telemetry` : les sections que veut le serveur,
  et ce qu'il en fait (§ 5.10).
- `asks`, facultatif : ce que le serveur propose à chaque appareil, et ce qu'il
  exige de lui avant qu'il s'appaire (§ 5.10, § 5.12). Il MUST être le même pour
  chaque appelant, avec ou sans jeton. [L-4.2-19]
- `peers`, avec la famille `peers` : la clé publique des autorisations
  (grants) du serveur et leur durée de vie (§ 19.3). `offline`, avec la famille
  `offline` : combien de temps vaut un laissez-passer, et si les consoles les
  acceptent (§ 27). `static`, dans la
  poignée de main d'une bibliothèque statique uniquement (§ 21.2).
- Un appel sans jeton à un serveur privé renvoie le document avec
  `account.state` `anonymous` et toutes les fonctionnalités à 0 sauf
  `pairing` et `signatures`, pour qu'un client puisse afficher le nom du
  serveur et s'appairer. La poignée de main d'un compte gelé a toutes les
  fonctionnalités à 0 sauf ces deux-là, et `messages` là où le serveur les garde
  ouverts (§ 5.11). Un jeton erroné MUST donner `401`
  ici comme ailleurs (§ 5.1) : seule son absence donne ce document.
  [L-4.2-6]
- Une route d'une famille à 0 MUST répondre `404` (le serveur ne la propose
  pas) ou `401`/`403` (pas à cet appelant), jamais `2xx`, sauf pour la
  déconnexion de l'appareil d'un compte gelé (§ 5.8). [L-4.2-7] Une route
  d'une famille au-dessus de 0 MUST répondre comme le dit ce texte.
  [L-4.2-8]

**Ce qu'un serveur dit de lui-même.** `about` sert à l'écran où un
utilisateur se connecte et aux crédits d'un client (« Bibliothèque fournie par
Camille »). Chacun de ses champs est facultatif, comme l'ensemble :

- `provider` : qui fait tourner le serveur, un nom pour les personnes ;
  `text` : quelques mots sur lui, dans la langue `language` de la poignée de
  main (§ 2.2).
- `icon` : le logo du serveur : `url`, sur l'origine du serveur ; `sha256` et
  `size`, de ses octets ; `type`, `image/png` ou `image/jpeg` ; `width`, le
  côté du carré, en pixels.
- `website` : `{"url", "external": true}`, une page ailleurs ;
  `account_url` : la page où une personne se connecte à son compte sur ce
  serveur. Les deux sont en HTTPS.

Ses règles :

- `about` MUST être le même pour chaque appelant, à la langue de son `text`
  près, et avec ou sans jeton. [L-4.2-11] Quiconque atteint le serveur le lit
  donc : un serveur MUST n'y publier que ce que son propriétaire a choisi,
  jamais un nom ni une adresse qu'il a trouvés de lui-même (ceux d'un compte,
  du système). [L-4.2-12]
- L'icône MUST être un PNG ou un JPEG, non animé, carré, de 64 à 512 pixels
  de côté et de 256 Kio au plus, comme le disent ses `type`, `width`, `size`
  et `sha256`. [L-4.2-13] Le serveur MUST la servir sans demander de jeton, à
  une adresse de son origine qui contient son SHA-256, [L-4.2-14] pour
  qu'elle soit mise en cache comme le dit le § 14 (`L-14-5`).
- Un client qui affiche l'icône MUST ne pas lire plus de `size` octets,
  256 Kio au plus, et vérifier son SHA-256, son format réel et ses dimensions
  avant de la décoder. [L-4.2-15] Quand quelque chose diffère, ou que l'icône
  n'arrive pas, il affiche à la place quelque chose à lui, comme l'initiale
  du nom, et aucune erreur. Vecteurs de test : `vectors/server-icon.json`.
- Un nom et un logo ne prouvent rien : n'importe qui peut les copier. Un
  client MUST NOT les présenter comme une vérification du serveur, et garde
  l'empreinte affichée là où le § 5.3 la demande. [L-4.2-16]
- Un client MUST n'ouvrir `website` et `account_url` que lorsque son
  utilisateur le demande, et ne leur envoyer ni jeton ni signature.
  [L-4.2-17]
- La découverte (§ 4.1) ne porte rien de tout cela : un client lit la
  poignée de main.

### 4.3 Plateformes

Une plateforme est un nom en minuscules : 1 à 32 lettres, chiffres et `-`,
commençant par une lettre ou un chiffre. Les noms sont ceux
d'[Atlas](https://github.com/boreale-labs/Atlas) lorsqu'Atlas en a un
(`switch`, `steam`, `gog`, `xbox`) ; pour les autres, ce texte ajoute `3ds`
(la New Nintendo 3DS et la famille 3DS), `vita` (PlayStation Vita), `ps4`,
`android`, `ios` (iOS, iPadOS et tvOS), `windows`, `macos`, `linux` (tout
système Linux, ordinateur ou console portable, quelle que soit sa
distribution : il n'y a pas de nom par distribution) et `web` (un client
dans un navigateur web, qui n'installe rien : annexe A.7). Une version
ultérieure ajoute des noms à cette liste ; ceux propres à un éditeur commencent par `x-<vendor>-`.

- Chaque app (§ 6.1), titre (§ 7), homebrew (§ 8), sauvegarde (§ 9) et lot
  de codes de triche (§ 10) porte sa `platform`.
- Un client indique sa propre plateforme par l'en-tête
  `Lantern-Platform: <name>` à chaque appel, comme le demande le § 2
  (`L-2-7`).
- Avec cet en-tête, un serveur MUST répondre pour cette plateforme
  seulement : le listage des apps, ce qui manque (§ 6.3), les changements
  (§ 6.4), les sections, les titres, les homebrews, les sauvegardes et les
  codes de triche ne listent et ne lisent que ce qui relève de cette
  plateforme ; tout le reste est `404`. [L-4.3-1] Une plateforme que le
  serveur ne sert pas MUST donner des listes vides, pas une erreur.
  [L-4.3-2] Un nom qui n'est pas un nom de plateforme MUST donner `400`.
  [L-4.3-3]
- Sans l'en-tête, un serveur répond pour toutes les plateformes, sauf là où
  une route en exige une : `POST <base>/v1/apps/missing` (§ 6.3),
  `POST <base>/v1/homebrew/updates` (§ 8.5) et les routes qui écrivent une
  sauvegarde (§ 9) MUST donner `400` sans plateforme. [L-4.3-4] Une route
  qui nomme un `title_id` ou un `id` de homebrew connu sur plusieurs
  plateformes MUST aussi donner `400`, jusqu'à ce que le client nomme la
  plateforme. [L-4.3-8]
- `?platform=<name>` sur un listage (ou sur une route qui exige une
  plateforme) MUST l'emporter sur l'en-tête. [L-4.3-5]
- Les réponses qui dépendent de la plateforme SHOULD porter
  `Vary: Lantern-Platform` (§ 14). [L-4.3-6]
- Le profil d'une plateforme (annexe A) dit ce que le cœur laisse ouvert.
  Sur une plateforme qui n'a pas encore de profil (annexe A.8), un serveur
  MAY servir des apps et des homebrews selon les seules règles du cœur ; un
  client MUST NOT installer quoi que ce soit d'une plateforme pour laquelle
  il n'a pas de profil. [L-4.3-7] Il en va de même pour ce qu'un profil
  laisse de côté : celui de Linux n'a pas encore d'apps (annexe A.6), donc
  un client n'en installe aucune.

### 4.4 Maintenance

Un serveur sur lequel on travaille (déplacé, mis à jour, restauré) peut le dire, avant que
cela commence et tant que cela dure, pour qu'un client le dise à son utilisateur en mots
simples, garde ce qu'il détient, et reprenne de lui-même ensuite. La poignée de main
(§ 4.2) le dit, dans `maintenance`, qui est absent le reste du temps :

```json
"maintenance": {"active": true,
                "start": "2026-12-28T21:00:00Z", "end": "2026-12-28T22:30:00Z",
                "text": "The shelf moves to a larger disk tonight.",
                "open": ["events", "peers"], "retry": 412}
```

- `active` : `true` tant qu'elle dure ; `false` quand elle est seulement prévue.
- `start` : quand elle commence ou a commencé. Il MUST être là quand `active` est à
  `false`. [L-4.4-1]
- `end`, facultatif : quand le serveur pense être de retour. Ce n'est pas une promesse.
- `text`, facultatif : quelques mots pour les personnes, 512 octets au plus, dans la
  `language` de la poignée de main (§ 2.2).
- `open`, facultatif, avec `active` à `true` : les familles de `features` que cet appelant
  peut continuer d'utiliser. Sans lui, aucune.
- `retry`, avec `active` à `true` : dans combien de secondes le client redemande, de 1 à
  3600.

**Ce que fait un serveur.** Un serveur plus ancien n'envoie rien de tout cela.

- Pendant une maintenance, la poignée de main MUST encore répondre `200`, avec
  `maintenance`, et avec les `account`, `features` et `limits` qu'elle donnerait en dehors :
  une famille qui attend garde son numéro, pour qu'aucun client ne la lise comme disparue.
  [L-4.4-2]
- Une route d'une famille qui n'est pas dans `open` MUST répondre soit comme d'habitude,
  soit `503` `maintenance` (§ 12), avec `Retry-After` et, dans le document de problème, le
  membre `maintenance` tel que la poignée de main le donne à cet appelant, dont le `retry`
  est les secondes de `Retry-After`. [L-4.4-3] Un client qui ne sait rien de la maintenance
  rencontre ainsi un `503` comme un autre.
- Un appelant qui recevrait `401`, `403` ou `404` en dehors d'une maintenance SHOULD le
  recevoir pendant aussi. [L-4.4-4] Mais un serveur qui ne peut pas le savoir (ses comptes
  sont en cours de restauration) MUST répondre `503`, sur la poignée de main aussi, et jamais
  `401` : un client à qui l'on dit que son jeton ne vaut rien demande à son utilisateur de
  s'appairer de nouveau. [L-4.4-5]
- `text` et une maintenance prévue sont pour les personnes du serveur : il MUST ne les
  donner qu'à un appelant à qui il propose une famille au-delà de `pairing` et de
  `signatures`. [L-4.4-6] Un autre lit `active` et `retry` tout au plus.
- Un `end` MUST être après `start` et encore à venir quand il est envoyé : une maintenance
  qui dure plus que prévu donne un nouvel `end`, ou aucun. [L-4.4-7]
- `retry` MUST être de 1 à 3600, [L-4.4-8] et SHOULD être tiré au hasard pour chaque
  réponse, sur une minute au moins et plus avec beaucoup d'appareils ; quand `end` est
  proche, il tombe après lui. [L-4.4-9] Mille consoles reviennent alors l'une après l'autre,
  et trouvent assez tôt un serveur revenu en avance.
- Un serveur SHOULD NOT couper les fichiers qu'il envoie quand la maintenance commence : il
  les laisse finir, y compris les plages suivantes d'un fichier que l'appelant avait
  commencé, jusqu'à un moment que fixe son propriétaire. [L-4.4-10] Après, `503`.
- Une maintenance SHOULD NOT durer plus que l'attention de son propriétaire : elle finit
  d'elle-même, à son `end` ou après une durée que son propriétaire connaît, et un
  redémarrage du serveur ne la termine ni ne l'allonge. [L-4.4-11] Le moyen qu'a son
  propriétaire de la terminer MUST NOT avoir besoin d'une route que la maintenance ferme.
  [L-4.4-12] Un serveur MAY laisser tout `open` à la portée `admin`, pour que son
  propriétaire regarde avant que les autres reviennent.
- Avec `events`, il SHOULD envoyer l'événement `maintenance` (§ 18.2) quand une maintenance
  est prévue, changée, commencée, finie ou annulée. [L-4.4-13]

Avec `peers` dans `open`, le serveur donne encore des autorisations, et ses miroirs
(§ 19.7) servent les fichiers que le client connaît déjà. Un miroir ou un pair continue sans
son serveur aussi longtemps que dure une autorisation. Une bibliothèque statique (§ 21) n'a
pas de maintenance.

**Ce que fait un client.**

- Un client MUST lire comme absente une `maintenance` qui n'est pas un objet, dont
  l'`active` n'est pas un booléen, ou qui est prévue sans un `start` qu'il sache lire, et
  laisser de côté tout autre champ qui n'est pas de sa forme, y compris un `end` passé ou qui
  n'est pas après `start`. [L-4.4-14] Un `retry` absent d'une maintenance en cours se lit
  comme 600.
- Une maintenance n'est pas une panne : un client MUST NOT oublier, à cause d'elle, un
  jeton, une clé épinglée, sa file ou la bibliothèque qu'il garde, ni la présenter comme une
  erreur. [L-4.4-15] Il montre la bibliothèque qu'il garde, et dit jusqu'à quand.
- Tant que `active` est à `true`, il MUST NOT appeler une famille qui n'est pas dans `open`
  avant que `retry` secondes soient passées, sauf si son utilisateur demande de réessayer ;
  [L-4.4-16] ensuite il lit d'abord la poignée de main, une fois pour tout ce qui attend.
  [L-4.4-17] Un téléchargement en cours continue tant que le serveur y répond.
- Ce qui attend SHOULD reprendre de soi-même quand la maintenance est finie, les
  téléchargements là où ils s'étaient arrêtés (annexe B.4). [L-4.4-18]
- Il montre `text` comme un texte du serveur : borné, sans caractères de contrôle, et sans
  rien dedans qui s'ouvre.
- Un `503` avec le code `maintenance` et sans le membre se lit comme `active`, avec le
  `Retry-After` pour `retry`.

Conseils en annexe B.21. Vecteurs de test : `vectors/maintenance.json`.

## 5. Authentification et accès

### 5.1 Jetons

- Chaque appel authentifié envoie `Authorization: Bearer <token>` (RFC 6750),
  signé quand le jeton est lié à une clé (§ 5.4). Il n'existe pas d'autre
  schéma : un serveur MUST refuser un mot de passe et l'authentification
  HTTP Basic, sur toute route, et ne jamais les demander. [L-5.1-1]
- Un jeton est opaque pour le client et a au moins 128 bits d'entropie.
  [L-5.1-2] Le serveur MUST n'en conserver qu'une empreinte (hash).
  [L-5.1-3] Il en délivre un par appareil, avec les portées (scopes) que
  l'utilisateur a approuvées (§ 5.2), et MUST permettre à l'utilisateur de
  les lister et de les révoquer. [L-5.1-4] Un jeton MAY expirer.
- Un jeton manquant là où il en faut un, ou un jeton inconnu, révoqué ou
  expiré, MUST donner `401` avec `WWW-Authenticate: Bearer` (et
  `error="invalid_token"` quand un jeton a été envoyé). De même pour un
  `Authorization` d'un autre schéma. [L-5.1-5] Un jeton valide sans la
  portée requise MUST donner `403` `forbidden` ; celui d'un compte gelé,
  `403` `account_frozen`, sauf sur les routes que le § 5.11 laisse ouvertes. [L-5.1-6]
- Un jeton ne détient jamais une portée que son compte ne détient pas :
  quand les portées d'un compte sont réduites, celles de ses jetons le sont
  aussi.
- Un serveur public répond aux appels sans jeton, au titre du compte
  `anonymous` (§ 4.2), pour les portées qu'il accorde à tous.

### 5.2 Appairage (fonctionnalité `pairing`)

La façon dont un appareil obtient son jeton, sur le modèle du flux
d'autorisation des appareils d'OAuth (RFC 8628), sans les autres parties
d'OAuth. Un serveur privé MUST le proposer. [L-5.2-1] Un serveur public
MAY le proposer, pour ce qu'il accorde au-delà des appels anonymes.

1. `POST <base>/v1/pairing` `{"schema":1, "device":"Lea's Switch",
   "scopes":["library","saves"], "key":{"alg":"ed25519",
   "public_key":"<base64>"}}`, sans jeton → `200` `{"schema":1,
   "code":"KQ4M-7TXD", "verify":"https://shelf.example.org/pair",
   "verify_complete":"https://shelf.example.org/pair?code=KQ4M-7TXD",
   "poll":"<base>/v1/pairing/p_…", "interval":5, "expires":600}`. `key`
   est la clé publique de l'appareil (§ 5.4) ; `invitation`, le code d'une
   invitation (§ 5.5) ; `app`, le nom et la version du client lui-même,
   `{"name":"ExampleShelf", "version":"2.7.0"}` ; `agreed`, ce que son
   utilisateur a accepté de ce que le serveur exige (§ 5.10) ;
   `agreed_services`, les services exigés par son serveur qu'il a acceptés
   (§ 5.12). Les cinq derniers sont facultatifs.
2. L'appareil affiche le code, l'adresse `verify` et l'empreinte courte de
   la clé du serveur (§ 5.3). L'utilisateur ouvre `verify` sur un autre
   appareil, s'y connecte par les moyens propres du serveur, saisit le code,
   compare l'empreinte, puis approuve l'appareil et ses portées.
   L'approbation se fait uniquement du côté du serveur : sur sa page web, ou
   depuis l'appareil d'un administrateur par le § 5.7. Elle MUST NOT se
   faire depuis l'appareil qui s'appaire : aucun mot de passe n'y transite.
   [L-5.2-2]
3. L'appareil interroge `GET poll` toutes les `interval` secondes. Le
   serveur MUST répondre `202` pendant l'attente, puis `200` `{"schema":1,
   "token":"et_…", "scopes":[…], "bound":true}` une seule fois, et `410`
   en cas de refus, d'expiration, de jeton déjà récupéré ou d'appairage
   inconnu. [L-5.2-3] Les portées MUST être celles approuvées, au plus
   celles demandées et celles du compte. [L-5.2-4] `expires`, quand il est
   présent, est la durée de vie du jeton en secondes ; `rating_cap`, le
   plafond que porte le jeton (§ 5.6). Un appairage qui a envoyé une `key`
   interroge avec des requêtes signées (§ 5.4).
4. Les appels suivants envoient `Authorization: Bearer et_…` (§ 5.1),
   signés (§ 5.4).

- Le code MUST utiliser l'alphabet `23456789ABCDEFGHJKLMNPQRSTUVWXYZ` (sans
  `0`, `O`, `1` ni `I`), avoir 8 à 32 symboles (au moins 40 bits), et être
  affiché par groupes de 4 reliés par `-`. [L-5.2-5] Un serveur MUST lire
  un code que l'utilisateur saisit, sur sa page ou par le § 5.7, en
  ignorant la casse, les espaces et les tirets : `kq4m 7txd` est
  `KQ4M-7TXD`. [L-5.2-14]
- `interval` vaut de 1 à 60 secondes.
- Un code MUST expirer en 10 minutes au plus (`expires`, en secondes, au
  plus 600). [L-5.2-6] L'adresse d'interrogation MUST être impossible à
  deviner (au moins 128 bits) et ne donner le jeton qu'une fois. [L-5.2-7]
- Le serveur MUST limiter les demandes d'appairage par adresse et les
  tentatives sur un code : au-delà, il répond `429` `slow_down` avec
  `Retry-After`. [L-5.2-8] Il SHOULD répondre `429` `slow_down` aux
  interrogations plus fréquentes que `interval`. [L-5.2-9] Il MUST compter
  `interval` à partir de la dernière interrogation à laquelle il a répondu
  par `202` ou `200`, jamais d'une qu'il a refusée par `429`, et donner
  dans `Retry-After` les secondes qui restent avant qu'il réponde de
  nouveau : un client qui attend aussi longtemps que le dit `Retry-After`,
  puis `interval` entre ses interrogations, obtient toujours son jeton.
  [L-5.2-15]

- Un serveur MUST ignorer les portées demandées qu'il ne connaît pas, et
  appairer l'appareil pour les autres ; il répond `400` `bad_request` quand il
  n'en connaît aucune. [L-5.2-16] Un client demande donc d'un coup tout ce
  qu'il peut utiliser, à un serveur de n'importe quel âge, et lit dans
  `scopes` ce qu'il a obtenu.
- `device` est le nom sous lequel son utilisateur connaît l'appareil : un
  client SHOULD laisser son utilisateur le choisir, et en proposer un qui
  distingue deux appareils, jamais un identifiant matériel. [L-5.2-17]
- `app` est ce que le client dit de lui-même, pour les personnes qui lisent
  une liste d'appareils. Il ne prouve rien : un serveur MUST NOT accorder ni
  refuser quoi que ce soit à cause de lui. [L-5.2-18]

**Pendant l'attente.** Un appareil qui affiche un code dit où en est
l'appairage, et combien de temps le code vit encore :

- Un `202` MAY avoir un corps, `{"schema":1, "state":"waiting", "expires":412}` :
  `state` vaut `waiting` tant que personne n'a donné le code du côté du serveur,
  puis `seen` pendant qu'on décide ; `expires`, les secondes qui restent au code.
  Un serveur qui en donne un MUST donner les deux, et n'y dire ni qui a donné le
  code ni d'où. [L-5.2-19] Un client lit un `202` sans corps, ou avec un `state`
  qu'il ne connaît pas, comme `waiting` : une version ultérieure ajoute des
  états.
- Un `410` à une adresse d'interrogation dont le serveur se souvient encore
  SHOULD dire de quelle fin il s'agit, dans le membre `pairing` de son problème
  (§ 12) : `refused` ou `expired`. [L-5.2-20] Celui d'un appairage déjà retiré,
  ou que le serveur ne connaît pas, n'en a aucun.
- Un client SHOULD montrer l'état en mots et le temps restant, qu'il compte avec
  sa propre horloge depuis le dernier `expires` lu, jamais depuis une date :
  l'horloge d'une console peut être fausse. [L-5.2-21] À la fin, il arrête
  d'interroger, dit de quelle fin il s'agit quand le serveur le lui a dit, et
  propose un nouveau code. Annexe B.27.

**Avec un QR code.** `verify_complete` est `verify` avec le code dans sa
requête (le `verification_uri_complete` de la RFC 8628), pour que
l'utilisateur n'ait pas à le saisir :

- Un serveur MUST donner `verify_complete`, sur son origine, avec le code.
  [L-5.2-10] L'ouvrir MUST NOT approuver quoi que ce soit à lui seul :
  l'utilisateur se connecte toujours, voit l'appareil, ses portées et
  l'empreinte, et approuve. [L-5.2-11]
- Un client SHOULD afficher `verify_complete` sous forme de QR code, qu'il
  dessine lui-même : le serveur ne sert aucune image. [L-5.2-12] Il MUST
  garder le code et l'empreinte courte du serveur affichés à côté du QR
  code. [L-5.2-13] L'utilisateur le scanne avec un téléphone, compare
  l'empreinte qu'affiche la page avec celle de la console, et approuve là.

### 5.3 Épinglage, à l'appairage

Un serveur dont le certificat est accepté par le magasin d'autorités du
client n'a besoin de rien de plus. Sinon (un serveur du réseau local avec
un certificat auto-signé) :

- L'empreinte est le SHA-256 de la clé publique du serveur, son
  `SubjectPublicKeyInfo` (SPKI) en DER. Sa forme courte, pour les
  personnes, est formée de ses 16 premiers chiffres hexadécimaux, en
  majuscules, par groupes de 4 : `3F9A 1C07 B2E4 55D0`. Vecteurs de test :
  `vectors/spki.json`.
- Pendant l'appairage, l'appareil MUST afficher la forme courte de la clé
  qu'il voit, à côté du code. [L-5.3-1] La page d'approbation du serveur
  MUST afficher la forme courte de la sienne. [L-5.3-2] L'utilisateur
  n'approuve que si elles concordent. En HTTP en clair (§ 2.6), il n'y a pas de clé du serveur : celle de
  l'appareil prend sa place.
- Une fois appairé, le client MUST épingler le SHA-256 complet pour l'`uid`
  de ce serveur. [L-5.3-3] Il n'interroge et n'appelle que sur des
  connexions qui présentent cette clé : une clé qui a changé MUST échouer,
  quel que soit le certificat qui la porte, jusqu'à ce que l'utilisateur
  s'appaire de nouveau. [L-5.3-4]
- Avant l'appairage, un client peut lire la poignée de main et demander un
  code au travers d'un certificat qu'il n'a pas vérifié : il n'envoie alors
  rien de secret.
- Le lien d'une invitation (§ 5.5) porte l'empreinte complète : un client
  qui l'ouvre épingle celle-ci, sans demander à l'utilisateur de comparer.

### 5.4 Clés d'appareil et requêtes signées (fonctionnalité `signatures`)

Un jeton lié à une clé créée par l'appareil ne vaut rien sans cette clé :
copié depuis l'appareil, un journal ou une sauvegarde, il ne fonctionne pas
seul.

**À l'appairage.** L'appareil crée une paire de clés Ed25519 (RFC 8032) pour
ce serveur, conserve sa clé privée avec le jeton, et envoie la clé publique
avec sa demande d'appairage, `"key": {"alg": "ed25519", "public_key":
"<base64 of its 32 bytes>"}`. Le serveur lie à cette clé le jeton qu'il
délivre.

**S'appairer de nouveau.** Un client garde la clé qu'il a faite pour un serveur
après la disparition du jeton, pour qu'une suspension ne se lève pas en
s'appairant de nouveau (§ 5.11). Un appareil qui s'appaire de nouveau avec ce
serveur SHOULD envoyer la même clé. [L-5.4-17] Un client MUST NOT utiliser une
clé pour deux serveurs : il ne réutilise une clé que pour le serveur pour
lequel il l'a faite, le même `uid` joint à la même origine ou avec la clé du
serveur qu'il y a épinglée (§ 5.3). [L-5.4-18] Effacer les données de l'app
l'efface, et l'appairage suivant en fait une nouvelle.

- Un serveur qui délivre des jetons MUST proposer cette fonctionnalité : il
  accepte `key` à l'appairage, y lie le jeton et vérifie les signatures
  ci-dessous ; son `features.signatures` vaut alors 1, pour chaque
  appelant. [L-5.4-1]
- Un client SHOULD envoyer une clé quand il s'appaire. [L-5.4-2] Un client
  qui s'est appairé avec une clé MUST signer chaque requête qui porte son
  jeton. [L-5.4-3] Il MUST NOT envoyer sa clé privée où que ce soit.
  [L-5.4-4] Il SHOULD la conserver là où son système protège les clés,
  quand il dispose d'un tel endroit. [L-5.4-5]
- Un jeton délivré sans clé est **porteur seul** (bearer-only). Un serveur
  MAY refuser d'en délivrer, avec `400` `key_required` à une demande
  d'appairage sans `key`, et MAY refuser les jetons porteurs seuls qu'il a
  délivrés auparavant, avec `401` `signature_required`.
  `auth.bearer_only` (§ 4.2) dit s'il en délivre et en accepte encore.

**Signer une requête** (RFC 9421, signatures de messages HTTP, qui écrivent
leurs champs en Structured Field Values, RFC 9651). Une requête
qui porte un jeton lié porte une signature de ces composants, dans cet
ordre :

| Composant | Contenu |
|---|---|
| `"@method"` | La méthode, en majuscules (`GET`). |
| `"@target-uri"` | L'URI absolue de la requête (RFC 9421 § 2.2.2) : le schéma, l'hôte tel que dans `Host`, en minuscules, son port seulement s'il n'est pas celui par défaut du schéma, puis le chemin et la requête exactement tels qu'envoyés, leur encodage pour-cent inchangé. |
| `"authorization"` | La valeur de l'en-tête `Authorization` telle qu'envoyée. |
| `"content-digest"` | Seulement quand la requête a un corps : l'en-tête `Content-Digest` (RFC 9530, `sha-256`), que la requête porte alors. |

et ces paramètres, dans cet ordre : `created`, l'heure du client en
secondes Unix ; `nonce`, 22 à 64 caractères de base64url (`A`–`Z`,
`a`–`z`, `0`–`9`, `-`, `_`) contenant au moins 128 bits aléatoires,
nouveau pour chaque requête ; `keyid`, l'empreinte de la clé, le base64url
du SHA-256 de ses 32 octets, sans remplissage ; et `alg`, `"ed25519"`.
L'étiquette de la signature est `lantern` :

```http
GET /api/lantern/v1/apps?page_size=50 HTTP/1.1
Host: shelf.example.org
Authorization: Bearer et_c8V1nQ0xYb
Signature-Input: lantern=("@method" "@target-uri" "authorization");created=1793345400;nonce="tQ0Vb3Yt7sXx2c1mZ8kq4A";keyid="Zp3pS0eHqf…";alg="ed25519"
Signature: lantern=:<base64 of the 64 bytes>:
```

La base de signature (RFC 9421 § 2.5) compte une ligne par composant, puis
les paramètres, reliés par un saut de ligne (`\n`), sans saut de ligne
final :

```text
"@method": GET
"@target-uri": https://shelf.example.org/api/lantern/v1/apps?page_size=50
"authorization": Bearer et_c8V1nQ0xYb
"@signature-params": ("@method" "@target-uri" "authorization");created=1793345400;nonce="tQ0Vb3Yt7sXx2c1mZ8kq4A";keyid="Zp3pS0eHqf…";alg="ed25519"
```

`@signature-params` est la valeur du membre `lantern` de
`Signature-Input`, exactement telle qu'envoyée. `Signature` est la
signature Ed25519 des octets UTF-8 de la base, en base64 (avec
remplissage) entre deux-points. Les deux en-têtes ne portent que le membre
`lantern`. Les octets sont détaillés, cas par cas, dans
`vectors/signatures.json`.

Un serveur MUST vérifier la signature de chaque requête qui porte un jeton
lié, dans cet ordre, et répondre `401` (avec `WWW-Authenticate: Bearer
realm="lantern", error="invalid_token"`) avec le code indiqué : [L-5.4-6]

1. pas de `Signature-Input` ou pas de `Signature` : `signature_required` ;
2. un `Signature-Input` qui n'a pas la forme ci-dessus (d'autres composants
   ou dans un autre ordre, un paramètre manquant, un autre `alg`), un
   `keyid` qui n'est pas la clé du jeton, un `Content-Digest` absent d'une
   requête avec corps, ou une signature qui ne se vérifie pas :
   `signature_invalid` ;
3. un `created` de plus de `auth.skew` secondes avant ou après l'horloge du
   serveur : `signature_expired` ;
4. un `nonce` que le serveur a déjà vu pour cette clé dans la fenêtre :
   `signature_replayed`.

Un corps qui ne correspond pas à son `Content-Digest` donne `422`
`digest_mismatch`, comme au § 9.2.

`Content-Digest` est là pour l'intégrité : il lie le corps à la signature et
ne protège aucun secret. Son SHA-256 est public (il voyage dans un en-tête),
rapide et déterministe par conception : une empreinte de mot de passe, lente
et salée, n'a donc rien à y faire. Aucun corps de requête ne porte de secret
réutilisable : aucun mot de passe ne passe par un appareil (§ 5.2) et une
invitation est un code à usage unique (§ 5.5). Un secret ne doit pas être mis
dans un corps au motif qu'il y a l'empreinte. Un serveur qui stocke des mots
de passe les hache à part, avec une fonction à coût mémoire élevé (Argon2id,
RFC 9106, ou scrypt), jamais avec cette empreinte.

- **Horloge.** `auth.skew` vaut 300 secondes, sauf si un serveur en annonce
  une autre valeur, entre 60 et 900. Chaque réponse d'un serveur MUST porter
  `Date` (RFC 9110 § 6.6.1). [L-5.4-7] Un client dont la signature a été
  refusée comme `signature_expired` SHOULD calculer le décalage de son
  horloge par rapport à cette `Date` et signer de nouveau avec, une fois :
  l'horloge d'une console est souvent fausse. [L-5.4-8]
- **Rejeu.** Un serveur MUST conserver chaque nonce qu'il a accepté, par
  clé, pendant au moins deux fois `auth.skew`, et le refuser de nouveau
  pendant ce temps. [L-5.4-9] Une requête n'est ainsi acceptée qu'une fois,
  dans sa fenêtre, quoi que rejoue le réseau.
- Un `401` dû à une signature SHOULD porter `Accept-Signature` (RFC 9421
  § 5.1) avec les composants et paramètres attendus. [L-5.4-10]
- **Interroger avec une clé.** Un appairage qui a envoyé `key` interroge
  avec des requêtes signées par elle, sans `Authorization` : leurs
  composants sont `"@method"` et `"@target-uri"` seuls. Le serveur MUST ne
  donner le jeton qu'à une interrogation ainsi signée, et répondre `401`
  `signature_required` ou `signature_invalid` à toute autre. [L-5.4-11] Une
  adresse d'interrogation qui fuit ne donne rien.
- **Clés d'ordre faible.** Un serveur MUST refuser à l'appairage, avec
  `400`, une clé d'appareil qui ne se décode pas de façon canonique ou qui
  est l'un des 8 points d'ordre faible. [L-5.4-12] Il vérifie chaque
  signature d'une requête comme le dit le § 8.4 (`L-8.4-4`) : une clé ou un
  R d'ordre faible, ou un S supérieur ou égal à L, ne se vérifie jamais.
- Révoquer un appareil révoque son jeton et la liaison avec lui ; un
  appareil change de clé en s'appairant de nouveau.

**Algorithmes.** Chaque clé et signature de ce texte nomme son algorithme dans
`alg`, pour qu'une version ultérieure en ajoute un sans changer de route ni le
`schema` d'un document. Les valeurs enregistrées :

| `alg` | Clé publique | Signature | Défini par |
|---|---|---|---|
| `ed25519` | 32 octets, en base64 | 64 octets, en base64 | Ed25519 de la RFC 8032, l'`alg` de la RFC 9421 § 3.3.6 |

- `ed25519` est la seule valeur enregistrée. Un serveur qui émet des jetons
  MUST l'accepter, [L-5.4-13] et un client qui signe MUST pouvoir
  l'utiliser, [L-5.4-14] pour que deux parties aient toujours un algorithme en
  commun.
- Une valeur est ajoutée au tableau par une version de ce texte, avec ses
  encodages de clé et de signature et le document qui la définit, jamais par
  une implémentation de son propre chef. Une entrée pour une signature
  post-quantique (ML-DSA de FIPS 204, par exemple) attend un nom dans le
  registre des algorithmes de signature de la RFC 9421, ou une norme
  équivalente : ce texte n'en invente aucune.
- Un serveur MUST refuser à l'appairage, avec `400` `bad_request`, une `key`
  dont il ne connaît pas l'`alg`, et une requête dont la signature porte un
  `alg` autre que celui de la clé de son jeton (`signature_invalid`,
  ci-dessus). [L-5.4-15] Un client MUST NOT traiter le refus d'une clé qu'il
  a faite avec un algorithme autre que `ed25519` comme une erreur du
  serveur : il s'appaire de nouveau avec `ed25519`. [L-5.4-16]
- Un lecteur qui trouve un `alg` qu'il ne connaît pas dans un document qu'il
  lit (la `signature` d'un homebrew, § 8.4) la traite comme une signature
  qu'il ne peut pas vérifier : la signature n'est pas valide, et rien d'autre
  du document ne change (`L-3.2-2`).

### 5.5 Invitations

Une invitation permet à un appareil de s'appairer sans que personne ne se
connecte : un administrateur la crée (§ 5.7) et la transmet, sous forme de
lien ou de code. Un serveur peut aussi en transmettre une d'un compagnon, un
autre serveur, à un appareil qu'il a appairé (§ 26).

```json
{"schema": 1, "id": "i_3VxQ", "code": "MZ7Q-4KHP-XW2N-8TRD",
 "link": "https://shelf.example.org/pair?invitation=MZ7Q-4KHP-XW2N-8TRD&spki=3f9a1c07…",
 "user": "sam", "scopes": ["library"], "expires": "2026-11-06T18:00:00Z",
 "devices": 2, "used": 0, "rating_cap": {"age": 12}, "note": "Sam's consoles",
 "created": "2026-10-30T18:00:00Z"}
```

- `code` : dans l'alphabet de l'appairage (§ 5.2), 16 à 32 symboles (au
  moins 80 bits), par groupes de 4. `link` : `verify` avec
  `invitation=<code>` dans sa requête et le `spki=<SHA-256 complet de sa
  clé, en hexadécimal minuscule>` du serveur (§ 5.3), toujours quand aucune
  autorité ne garantit son certificat.
- `user` : le compte que rejoignent les appareils ; `scopes` : ce qu'ils
  peuvent faire, un sous-ensemble des portées de ce compte ; `expires` :
  quand elle prend fin, 30 jours plus tard au plus ; `devices` : combien
  d'appareils peuvent l'utiliser, de 1 à 100 ; `used` : combien l'ont fait ;
  `rating_cap` (§ 5.6) et `note`, facultatifs.
- Un appareil l'utilise en s'appairant (§ 5.2) avec
  `"invitation": "<code>"`, qu'un serveur MUST lire en ignorant la casse,
  les espaces et les tirets, comme un code d'appairage (§ 5.2). [L-5.5-4]
  L'appairage est approuvé aussitôt, pour le
  compte de l'invitation, avec celles des portées demandées que
  l'invitation détient, et son `rating_cap` : la première interrogation
  donne le jeton.
- Un serveur MUST NOT appairer un appareil avec une invitation inconnue,
  expirée, révoquée ou épuisée : il répond `410` `gone`. [L-5.5-1] Il MUST
  compter chaque appareil qu'il appaire avec une invitation, et s'arrêter à
  `devices`, même quand des appareils l'utilisent simultanément.
  [L-5.5-2] Il MUST limiter les tentatives sur les codes d'invitation par
  adresse comme il le fait pour les codes d'appairage (§ 5.2). [L-5.5-3]
- Un appareil appairé par une invitation garde son jeton quand
  l'invitation est révoquée ou expire : un administrateur révoque
  l'appareil lui-même (§ 5.7).
- Une invitation est un secret tant qu'elle peut être utilisée : elle est
  transmise par un canal auquel l'administrateur fait confiance, et
  quiconque la détient s'appaire.

### 5.6 Plafonds de classification

Un jeton MAY porter un plafond de classification par âge, fixé quand son
appareil est approuvé (sur la page du serveur, ou par le § 5.7) ou par son
invitation (§ 5.5), jamais par l'appareil lui-même : un contrôle parental
tenu sur le serveur, que la console d'un enfant ne peut pas assouplir.

```json
"rating_cap": {"age": 12, "unrated": "show"}
"rating_cap": {"system": "PEGI", "rating": "12", "unrated": "hide"}
```

Un plafond est un `age`, ou une classification d'un `system`, lue comme
l'âge que lui donne le tableau ci-dessous ; `unrated` dit ce que devient ce
qui n'a aucune classification que ce tableau sache lire : `show` (en
l'absence du champ) ou `hide`.

| `system` | `rating` → âge |
|---|---|
| `PEGI` | `3` 3, `7` 7, `12` 12, `16` 16, `18` 18 |
| `ESRB` | `EC` 3, `E` 6, `E10+` 10, `T` 13, `M` 17, `AO` 18 |
| `CERO` | `A` 0, `B` 12, `C` 15, `D` 17, `Z` 18 |
| `USK` | `0` 0, `6` 6, `12` 12, `16` 16, `18` 18 |
| `ACB` | `G` 0, `PG` 8, `M` 15, `MA15+` 15, `R18+` 18, `X18+` 18 |
| `CLASSIND` | `L` 0, `10` 10, `12` 12, `14` 14, `16` 16, `18` 18 |
| `GRAC` | `ALL` 0, `12` 12, `15` 15, `18` 18 |

Une classification d'un autre système, ou une que sa ligne ne liste pas
(`RP`), est une classification que ce tableau ne sait pas lire. L'âge d'un
titre (§ 7.1), ou d'un homebrew qui a des `ratings` (§ 8.1), est, pour un
plafond exprimé dans un `system`, sa classification dans ce système quand
il en a une ; sinon, et pour un plafond exprimé en `age`, le plus élevé des
âges de ses classifications que le tableau sait lire : le plafond fixé par
un parent n'est jamais assoupli par l'organisme le plus indulgent. S'il
n'en a aucune, il est non classé. Il dépasse le plafond quand son âge est
supérieur à celui du plafond.

Un serveur MUST cacher à un jeton plafonné tout titre au-dessus de son
plafond (ou non classé, avec `unrated` `hide`), les apps d'un tel titre, et
chaque homebrew au-dessus de ce plafond, partout : [L-5.6-1]

- les listages, ce qui manque, les mises à jour, les changements et les
  sections (§ 6.2–6.5, § 8.5) les omettent ; le `total` d'une page ne compte que ce
  que voit le jeton ;
- `GET <base>/v1/titles/{title_id}`, `GET <base>/v1/homebrew/{id}`, le
  fichier d'une app ou d'un homebrew caché, et un lot de codes de triche
  d'un titre caché donnent `404`, comme si le serveur n'en avait pas ;
  `GET <base>/v1/titles?ids=` liste les identifiants cachés dans
  `unknown` ; les changements de titres (§ 7.3) les omettent ;
- l'activité du compte (§ 5.8) omet ce qui les concerne, et un message
  (§ 5.9) garde son texte sans son `subject` ni le bouton qui les ouvre ou
  les obtient ; un retrait de l'un d'eux (§ 23) est omis ;
- aucun événement sur l'un d'eux n'est envoyé (§ 18.2).

- La poignée de main MUST montrer à son jeton son plafond dans
  `account.rating_cap`. [L-5.6-2] Aucune route ne permet à un appareil de
  le changer.
- Un plafond de classification est un filtre, pas un verrou : une app
  téléchargée auparavant, un jeu que la console a déjà, ou un autre
  serveur, sont hors de sa portée.

### 5.7 Administration (fonctionnalité `admin`)

Une petite API pour une application d'administration, sur un téléphone par
exemple : comptes, appareils, appairages en attente et invitations. Chaque
route ci-dessous exige la portée `admin` ; la famille est proposée
(`features.admin`) aux appelants qui la détiennent. Les listes sont des
pages, comme au § 6.2 : `{"schema":1, "items":[…], "total":3,
"next":null}`, avec `cursor` et `page_size`.

| Route | Rôle |
|---|---|
| `GET <base>/v1/admin/users` | Les comptes : `{"name":"lea", "state":"active", "scopes":["library","saves"], "devices":2, "created":"…"}`. |
| `POST <base>/v1/admin/users` | `{"schema":1, "name":"sam", "scopes":["library"]}` → `201` le compte ; `409` `conflict` quand le nom est pris. |
| `PATCH <base>/v1/admin/users/{name}` | `{"schema":1, "state":"frozen"}`, ou `"active"`, et `scopes` → `200` le compte. Avec `"frozen"`, `suspension` (§ 5.11). |
| `DELETE <base>/v1/admin/users/{name}?confirm=<name>` | Supprime le compte → `204` : ses appareils, invitations et appairages en attente, ses sauvegardes, les sauvegardes de ses apps, ses demandes, ses données de synchronisation, son activité, ses messages, sa télémétrie et ses retraits. |
| `GET <base>/v1/admin/devices?user=` | Les appareils, un jeton chacun : `{"id":"d_…", "user":"lea", "device":"Lea's Switch", "scopes":[…], "created":"…", "bound":true, "key":"<short fingerprint>", "rating_cap":{…}, "invitation":"i_…", "expires":"…"}`, et, quand le serveur les connaît, `app` (§ 5.2) et `last_used` (§ 5.8). |
| `DELETE <base>/v1/admin/devices/{id}` | Révoque le jeton de l'appareil → `204`. |
| `GET <base>/v1/admin/pairings` | Les appairages en attente d'approbation : `{"id":"pr_…", "code":"KQ4M-7TXD", "device":"Lea's Switch", "scopes":[…], "key":"<short fingerprint>", "created":"…", "expires":"…"}`, et `app`, `agreed` (§ 5.10) et `agreed_services` (§ 5.12) quand l'appareil les a donnés. |
| `POST <base>/v1/admin/pairings/{id}` | `{"schema":1, "decision":"approve", "user":"lea", "scopes":["library"], "rating_cap":{"age":12}}` → `204` ; `"decision":"refuse"` → `204`, et l'interrogation de l'appareil reçoit `410`. |
| `GET <base>/v1/admin/invitations` | Les invitations encore utilisables (§ 5.5). |
| `POST <base>/v1/admin/invitations` | `{"schema":1, "user":"sam", "scopes":["library"], "expires":"2026-11-06T18:00:00Z", "devices":2, "rating_cap":{"age":12}, "note":"…"}` → `201` l'invitation, avec son `code` et son `link`. |
| `DELETE <base>/v1/admin/invitations/{id}` | La révoque → `204` : son code donne `410`. |
| `GET <base>/v1/admin/requests?status=&user=&platform=` | Les demandes de tous les comptes (§ 11), de la plus récente à la plus ancienne, chacune avec son `user`. |
| `POST <base>/v1/admin/requests/{id}` | `{"schema":1, "decision":"decline", "reason":"…"}` ou `{"schema":1, "decision":"done"}` → `200` la demande (§ 11). |
| `GET <base>/v1/admin/messages?user=` | Les messages de tous les comptes, ou d'un seul (§ 5.9), du plus récent au plus ancien, chacun avec son `user`. |
| `POST <base>/v1/admin/messages` | `{"schema":1, "client_id":"…", "user":"lea", "body":"…"}`, ou `"everyone":true` au lieu de `user` → `201` le message (§ 5.9). |
| `GET <base>/v1/admin/messages/{id}/recipients` | À qui un message du serveur est allé, avec leur réponse, et quand ils l'ont vu s'ils partagent cela (§ 5.9). |
| `PUT <base>/v1/admin/messages/images/{sha256}` | Les octets d'un PNG ou d'un JPEG, pour les messages à venir → `204` (§ 5.9). |

- Un serveur MUST répondre à chaque route de cette famille par `403`
  `forbidden` pour un jeton sans la portée `admin` (`401` sans jeton).
  [L-5.7-1]
- Un serveur MUST NOT renvoyer de jeton, d'empreinte de jeton, de mot de
  passe ni d'empreinte de mot de passe dans aucun document de cette
  famille. [L-5.7-2]
- Un appareil révoqué ou un compte gelé MUST perdre son accès
  immédiatement, dès sa requête suivante, sauf ce que le § 5.11 laisse à un
  suspendu. [L-5.7-3]
- Une approbation MUST accorder au plus les portées que l'appareil a
  demandées et que son compte détient ; `user` est le compte de
  l'administrateur lui-même quand il est absent, et `scopes` les portées
  demandées. [L-5.7-4]
- Le `name` d'un compte compte 1 à 64 lettres, chiffres, `.`, `_` et `-`.
  Un compte créé ici n'a pas de mot de passe : ses appareils s'appairent
  par invitation, ou sont approuvés ici ; les moyens propres du serveur
  peuvent lui en donner un.
- Une application d'administration MUST afficher, à côté de chaque
  appairage en attente, son code et l'empreinte courte de la clé du serveur
  telle que l'application l'a épinglée, pour que son utilisateur les
  compare avec l'écran de la console comme sur la page du serveur (§ 5.3).
  [L-5.7-5]

**Supprimer un compte.** `confirm` répète le nom du compte, pour qu'un
geste malheureux ne supprime rien ; une application d'administration
demande à son utilisateur de le saisir.

- Un serveur MUST refuser une suppression dont le `confirm` n'est pas le
  nom du compte, avec `400`, et la suppression du propre compte de
  l'appelant, avec `409` `conflict`. [L-5.7-6] Il MAY refuser, avec `409`
  `conflict`, de supprimer un compte que sa propre configuration définit (un
  fichier de comptes qu'il ne fait que lire), et le dit dans `detail`.
- Une suppression MUST prendre effet immédiatement et en entier : les
  jetons du compte donnent `401` dès leur requête suivante, ses invitations
  `410`, ses appairages en attente sont refusés, et ses sauvegardes, les
  sauvegardes de ses apps (§ 9.5), ses demandes, ses données de
  synchronisation (§ 20), son activité (§ 5.8), ses messages (§ 5.9), sa
  télémétrie (§ 5.10) et ses retraits (§ 23) sont effacés ; le nom donne ensuite `404` sur les routes de cette famille. [L-5.7-7] Un compte
  créé plus tard sous le même nom n'en hérite rien.
- Une suppression ne peut pas être annulée : le protocole ne garde aucun
  compte dans une corbeille.

### 5.8 Son propre compte (fonctionnalité `account`)

Ce qu'une personne voit et fait de son propre compte depuis un appareil : sous
quel nom elle est connectée, se déconnecter, ses appareils, et ce que le
serveur retient de son activité. Ce qui concerne un autre compte relève du
§ 5.7.

| Route | Exige | Rôle |
|---|---|---|
| `GET <base>/v1/account` | un jeton | Le compte et l'appareil appelant, ci-dessous. |
| `PATCH <base>/v1/account` | portée `messages` | `{"schema":1, "views":true}`, ou `false` : si le compte dit quels messages il a vus (§ 5.9) → `200` le compte. |
| `DELETE <base>/v1/account/devices/current` | un jeton, même d'un compte gelé | Déconnecte l'appareil → `204`. |
| `PATCH <base>/v1/account/devices/current` | un jeton | `{"schema":1, "device":"Living room Switch"}`, `app`, ou les deux : renomme l'appareil appelant, ou dit la nouvelle version de son client → `200` l'appareil. |
| `GET <base>/v1/account/devices` | portée `account` | Les appareils du compte, le dernier appairé en premier : une page, comme au § 6.2. |
| `GET <base>/v1/account/activity` | portée `account` | L'activité du compte, de la plus récente à la plus ancienne : une page, comme au § 6.2. |
| `DELETE <base>/v1/account/activity` | portée `account` | L'efface → `204`. |

Un serveur qui émet des jetons SHOULD proposer cette famille, pour qu'un
appareil puisse se déconnecter. [L-5.8-1] `features.account` est au-dessus de 0
pour chaque appelant dont le jeton est d'un compte actif, quelles que soient
ses portées, et à 0 pour les autres. `401` et `403` sont ceux du § 5.1. Un
jeton ne gagne jamais de portée : un appareil appairé avant que son client ne
demande `account` s'appaire de nouveau pour l'obtenir. La portée n'ouvre rien
d'autre que les données du compte lui-même, si bien qu'un serveur MAY la
donner aux comptes qu'il a déjà sans le demander à son propriétaire.

**Le compte.**

```json
{"schema": 1, "name": "lea", "state": "active", "created": "2026-10-30T18:00:00Z",
 "scopes": ["library", "saves", "requests", "account", "messages"],
 "device": {"id": "d_4kP9", "device": "Living room Switch", "current": true,
            "app": {"name": "ExampleShelf", "version": "2.7.0"},
            "scopes": ["library", "saves", "account", "messages"], "bound": true,
            "created": "2026-11-02T09:12:03Z", "last_used": "2026-12-21T20:03:00Z",
            "rating_cap": {"age": 12}},
 "views": false,
 "totals": {"devices": 2, "saves": 14, "messages": 6, "unread": 1}}
```

- `device` est celui de l'appelant, avec les portées et le `rating_cap` de son
  jeton. Les `scopes`, en haut, sont celles du compte, et `created` quand il a
  été créé : `scopes` dit à un client ce qu'un nouvel appairage pourrait lui
  donner.
- `views`, pour un jeton avec `messages` là où le serveur a
  `limits.message_views` : si le compte dit quels messages il a vus (§ 5.9).
- `totals` compte ce que le jeton peut lister, et rien d'autre : `devices`
  avec la portée `account`, `saves` avec `saves`, `requests` avec `requests`,
  `messages`, `unread` et `unread_quiet` avec `messages` (§ 5.9), `app_backups`
  avec `app_backups` (§ 9.5), `telemetry` avec `account` (§ 5.10). Un serveur
  MUST omettre un compteur, et les `scopes` du compte lui-même, pour un jeton
  qui n'a pas la portée : `account` pour `scopes`. [L-5.8-2]

**Appareils.** Chaque élément est comme `device` ci-dessus ; `expires` aussi
quand son jeton en a un. `current` vaut `true` sur celui de l'appelant, et est
absent des autres. `last_used` est le moment où une requête est arrivée pour la
dernière fois avec son jeton.

- Un serveur MUST lister les appareils du compte de l'appelant, et ceux
  d'aucun autre. [L-5.8-3]
- Aucune route de cette famille ne modifie ni ne déconnecte un autre appareil
  que celui de l'appelant : une console perdue, ou celle d'un enfant, ne peut
  pas exclure les autres. Cela se fait sur la page du serveur lui-même
  (`account_url`, § 4.2) ou par le § 5.7.
- Un serveur MUST NOT donner dans les documents de cette famille une adresse
  réseau, un identifiant matériel, un jeton ni une clé, et donne `last_used` à
  la minute au plus (ses secondes sont à `00`). [L-5.8-4]
- Un nom est comme à l'appairage (§ 5.2) : un serveur MUST répondre `400` à un
  `PATCH` sans `device` ni `app`, ou avec un nom vide, plus long que ne le
  permet le § 13 ou contenant un caractère de contrôle. [L-5.8-5] Un appareil
  renommé garde son `id`, son jeton et ses portées.

**Se déconnecter.** L'appareil demande, puis oublie :

- Un serveur MUST répondre `204`, et révoquer immédiatement le jeton et le
  lien de sa clé : la requête suivante avec lui donne `401`, et son flux
  d'événements se termine comme le dit le § 18.1. [L-5.8-6] Il MUST le faire
  aussi pour l'appareil d'un compte gelé. [L-5.8-7] Rien du compte n'est
  effacé : ses sauvegardes, ses demandes et ses données de synchronisation
  restent ; seule la télémétrie envoyée par cet appareil s'en va (§ 5.10).
- Un client qui se déconnecte MUST le demander d'abord au serveur, quoi que
  dise `features.account`, puis effacer son jeton quelle que
  soit la réponse, ou sans réponse. [L-5.8-8] Il garde la clé qu'il a faite
  pour ce serveur (§ 5.4). Sauf s'il a reçu `204` (ou
  `401` : le jeton était déjà mort), il SHOULD dire à son utilisateur que
  l'accès existe toujours sur le serveur, et où le retirer. [L-5.8-9] Ce qui
  est installé sur l'appareil, et ses sauvegardes, ne changent pas.
- Un `401` `unauthorized` sur une autre requête signifie que l'accès a été
  retiré ailleurs, ou a expiré : un client le dit et propose de s'appairer de
  nouveau, plutôt que d'afficher une erreur.

**Activité.** Ce que le serveur retient de ce qu'ont fait les appareils du
compte, pour que le compte le lise et l'efface :

```json
{"schema": 1, "total": 2, "next": null, "items": [
  {"id": "a_91", "kind": "download", "time": "2026-12-21T20:03:00Z", "device": "Living room Switch",
   "platform": "switch", "title_id": "0100ABCD00010000", "name": "Frostline Tales"},
  {"id": "a_90", "kind": "signed_in", "time": "2026-12-21T19:58:00Z", "device": "Living room Switch"}]}
```

| `kind` | Quand | Avec |
|---|---|---|
| `signed_in` | Un appareil a été appairé | |
| `signed_out` | Un appareil s'est déconnecté, ou son jeton a été révoqué | |
| `download` | Un appareil a lu un fichier d'une app ou d'un homebrew | `platform`, `title_id` ou `homebrew` (son identifiant), `name` |
| `save` | Une sauvegarde a été gardée | `platform`, `title_id`, `name` |
| `request` | Un jeu a été demandé (§ 11) | `platform`, `title_id`, `name` |

- `device` est le nom de l'appareil au moment des faits ; `name`, celui du
  titre ou du homebrew, quand le serveur le connaît. Une version ultérieure
  ajoute des sortes : un client MUST sauter un élément dont il ne connaît pas
  le `kind`. [L-5.8-10]
- Quel que soit le nombre de requêtes que prend un téléchargement (des plages,
  une reprise), un serveur MUST n'en garder qu'un élément : un par appareil et
  par titre ou homebrew sur une journée. [L-5.8-11]
- `limits.activity_days` dit combien de jours le serveur garde un élément, de
  0 à 90 ; à 0 il n'en garde aucun, et la liste est vide. Un serveur qui
  propose cette famille MUST le donner, et effacer un élément une fois plus
  ancien. [L-5.8-12] 30 est une valeur par défaut raisonnable. Un client qui
  affiche l'activité dit que le serveur la garde, et pour combien de temps.
- Un serveur MUST lister l'activité du compte de l'appelant, et celle d'aucun
  autre, et dans la limite du plafond de classification du jeton (§ 5.6).
  [L-5.8-13]
- `DELETE` MUST effacer tous les éléments immédiatement, pour chaque appareil.
  [L-5.8-14] Ce qui arrive ensuite est gardé comme avant.
- Un compte que partagent plusieurs personnes montre à chacune ce qu'ont fait
  les autres : un compte par personne l'évite. Le propriétaire du serveur
  détient la machine et peut lire ce qu'elle garde (§ 16).

### 5.9 Messages (fonctionnalité `messages`)

Une personne et celui qui fait tourner le serveur s'écrivent : une question sur
un jeu, une réponse, ou une annonce à tout le monde (« fermé dimanche »). Il y
a une conversation par compte, entre lui et les administrateurs du serveur ;
les comptes ne s'écrivent pas entre eux.

| Route | Exige | Rôle |
|---|---|---|
| `GET <base>/v1/messages` | portée `messages` | Les messages du compte, du plus récent au plus ancien : une page, comme au § 6.2, avec `unread`. |
| `POST <base>/v1/messages` | portée `messages` | Écrit aux administrateurs → `201` le message. |
| `POST <base>/v1/messages/read` | portée `messages` | `{"schema":1, "up_to":"m_58"}` : lu, jusqu'à celui-là → `204`. `seen` dit lesquels ont été affichés en entier, là où le compte l'a accepté. |
| `PUT <base>/v1/messages/{id}/answer` | portée `messages` | `{"schema":1, "choice":"yes"}` : la réponse du compte à un message qui en demande une, à la place de la précédente → `204`. |
| `GET <base>/v1/messages/images/{sha256}` | portée `messages` ou `admin` | L'image d'un message. |
| `DELETE <base>/v1/messages/{id}` | portée `messages` | Retire un message de la vue du compte → `204`. |
| `GET <base>/v1/admin/messages?user=` | portée `admin` | Les messages de tous les comptes et les annonces, du plus récent au plus ancien, ou la conversation d'un compte : une page. |
| `POST <base>/v1/admin/messages` | portée `admin` | Écrit à un compte, ou à tout le monde → `201` le message. |
| `GET <base>/v1/admin/messages/{id}/recipients` | portée `admin` | À qui un message du serveur est allé, leurs réponses, et les vues qu'ils partagent : une page. |
| `PUT <base>/v1/admin/messages/images/{sha256}` | portée `admin` | Garde une image pour les messages à venir → `204`. |

`features.messages` est au-dessus de 0 pour un jeton d'un compte actif qui
détient la portée `messages`. Les routes d'administration appartiennent à la
famille du § 5.7 : une application d'administration sait que le serveur les a
par `limits.message_size` (§ 4.2), et un serveur sans messages y répond `404`.
Un appareil appairé avant que son client ne demande `messages` s'appaire de
nouveau pour l'obtenir, comme pour `account` (§ 5.8), et un serveur MAY de
même donner la portée aux comptes qu'il a déjà : elle n'ouvre rien d'autre que
la conversation du compte lui-même.

**Un message.**

```json
{"schema": 1, "total": 3, "unread": 1, "next": null, "items": [
  {"id": "m_58", "from": "server", "author": "Camille", "created": "2026-12-21T20:10:00Z",
   "body": "It is there now, with its update.", "language": "en", "reply_to": "m_57",
   "subject": {"kind": "title", "platform": "switch", "title_id": "0100ABCD00010000",
               "name": "Frostline Tales"},
   "level": "info", "read": false},
  {"id": "m_57", "from": "account", "device": "Living room Switch",
   "created": "2026-12-21T19:58:00Z", "body": "Could you add Frostline Tales?", "language": "en"},
  {"id": "m_50", "from": "server", "announcement": true, "created": "2026-12-18T08:00:00Z",
   "body": "The server is closed on Sunday.", "language": "en", "level": "important",
   "expires": "2026-12-28T00:00:00Z", "read": true}]}
```

- `from` : `account`, un message que le compte a écrit, ou `server`, un
  message que ses administrateurs lui ont écrit, ou à tout le monde quand
  `announcement` vaut `true`.
- `body` : le texte, ci-dessous ; `language`, facultatif, la langue qu'a donnée
  son auteur (§ 2.2 : un serveur ne traduit pas un message).
- `created` : quand le serveur l'a reçu. `expires`, facultatif : quand le
  message d'un administrateur cesse d'être utile.
- `author`, facultatif : le nom dont signe un administrateur, tel que donné
  dans ce message. Un serveur MUST NOT le remplir de lui-même, d'après le nom
  du compte de l'administrateur par exemple. [L-5.9-1]
- `level`, sur un message du serveur : `quiet`, `info` ou `important`
  (ci-dessous). Un lecteur MUST lire un niveau qu'il ne connaît pas, ou
  l'absence de niveau, comme `info`. [L-5.9-2]
- `reply_to`, facultatif : l'identifiant du message auquel il répond, qui peut
  avoir disparu.
- `subject`, facultatif : ce dont il parle : `{"kind":"title", "platform",
  "title_id"}` ou `{"kind":"homebrew", "platform", "homebrew"}`, et son `name`
  quand le serveur l'a et que le jeton de l'appelant peut le voir (portée
  `library`). Une version ultérieure ajoute des sortes : un lecteur MUST
  afficher un message dont il ne connaît pas le `subject`, sans le sujet.
  [L-5.9-3]
- `read`, sur les messages du serveur seulement : si l'un des appareils du
  compte l'a dit.
- `device`, sur les messages du compte seulement : le nom, au moment de
  l'envoi, de l'appareil qui l'a envoyé (§ 5.2), absent quand aucun appareil ne
  l'a fait (une page du serveur). Le serveur le tire du jeton : un client
  n'envoie rien sur son appareil, et un serveur MUST ignorer un `device` dans
  le corps. [L-5.9-4] C'est le nom que son utilisateur a choisi et peut changer
  (§ 5.8), et seuls le compte et les administrateurs le lisent, eux qui l'ont
  déjà (§ 5.7).

**Qui lit.** Un serveur MUST donner la conversation d'un compte à ce compte et
à la portée `admin`, et à personne d'autre. [L-5.9-5] Le message d'un
administrateur dit quel côté l'a écrit, pas quel compte : `author` est là pour
qui veut signer.

**Le texte.** `body` est du texte brut : pas de balisage, pas de HTML, et le
saut de ligne (LF) pour seul caractère de contrôle.

- Un serveur MUST refuser, avec `400`, un corps vide ou blanc, ou qui contient
  un caractère de contrôle autre que LF (U+0000 à U+001F, U+007F à U+009F),
  et, avec `413`, un corps au-dessus de `limits.message_size`, compté en octets
  d'UTF-8 comme compte le § 13. [L-5.9-6]
- Un serveur MUST garder et redonner le texte tel qu'il a été envoyé.
  [L-5.9-7]

**Écrire.** `{"schema":1, "client_id", "body"}`, avec `language`, `reply_to`
(un message de la vue de l'appelant) et `subject` quand le client les a.

- `client_id` : 16 à 64 lettres, chiffres, `_` et `-`, tirés au hasard par le
  client pour ce message. Un client qui envoie de nouveau un message, faute de
  réponse, MUST envoyer le même `client_id`. [L-5.9-8]
- Un serveur MUST répondre à un `client_id` que le même compte a déjà utilisé,
  avec le même contenu, par `200` et le message qu'il a gardé, sans rien écrire
  ni rien compter dans les limites ; [L-5.9-9] et avec un autre contenu, par
  `409` `conflict`. [L-5.9-10] Il se souvient d'un `client_id` aussi longtemps
  qu'il garde le message.
- `level`, `expires`, `author`, `announcement`, ainsi que `display`, `rich`,
  `image` et `actions` (ci-dessous), sont aux administrateurs : un serveur MUST
  les ignorer dans le message d'un compte. [L-5.9-11]
- Un `reply_to` qui ne nomme aucun message de la vue donne `400`. Un `subject`
  d'une sorte que le serveur ne connaît pas est omis, et le message part. Un
  `subject` n'a pas à être dans la bibliothèque, et c'est ce sur quoi une
  personne pose le plus de questions : un serveur en accepte un qu'il n'a pas
  comme il accepte tout autre, et MUST NOT laisser un jeton sans la portée
  `library` apprendre s'il l'a. [L-5.9-12]
- Un serveur MUST répondre `429` `slow_down`, avec `Retry-After`, à un compte
  qui écrit plus de `limits.messages_per_minute` messages en une minute ou de
  `limits.messages_per_day` en une journée, tous ses appareils réunis.
  [L-5.9-13]

**Lire et retirer.**

- `unread` compte les messages du serveur, annonces comprises, que le compte
  n'a pas lus ; `unread_quiet`, donné à côté par un serveur qui a le niveau
  `quiet`, combien d'entre eux sont de ce niveau. `POST …/read` marque comme lu
  `up_to` et tout ce qui le précède, pour chaque appareil ; un serveur MUST NOT
  le reprendre quand un appareil en nomme ensuite un plus ancien. [L-5.9-14] Un
  identifiant qui n'est pas dans la vue donne `404`.
- `DELETE` MUST retirer le message de la vue du compte, sur tous ses
  appareils, qu'il l'ait écrit, qu'il l'ait reçu ou que tout le monde l'ait
  reçu ; [L-5.9-15] la vue d'un autre compte et celle des administrateurs le
  gardent, jusqu'à ce qu'il soit effacé (ci-dessous). Un client le dit : il
  retire, il ne reprend pas. Un identifiant qui n'est pas dans la vue donne
  `404`.

**Le côté des administrateurs.** `{"schema":1, "client_id", "user", "body"}`,
ou `"everyone": true` au lieu de `user`, avec `language`, `subject`, `level`,
`expires`, `author` et `reply_to` (un message de cette conversation), et ce que
le serveur annonce en plus d'un texte (ci-dessous).

- Un serveur MUST refuser, avec `400`, un message avec à la fois `user` et
  `everyone` ou aucun des deux, un `user` inconnu, un `expires` qui n'est pas
  dans le futur, et un `reply_to` avec `everyone` ou d'une autre conversation.
  [L-5.9-16] `client_id` fonctionne comme ci-dessus, par compte
  d'administrateur. `messages_per_minute` et `messages_per_day` ne
  s'appliquent pas.
- `GET` donne chaque message avec son `user`, le compte de la conversation,
  absent d'une annonce, et sans `read` : qu'une personne ait lu un message lui
  appartient, et ce qu'elle accepte de partager est autre chose (ci-dessous).
  `?user=` garde la conversation de ce compte, sans les annonces ; un compte
  inconnu donne une page vide.
- Une annonce atteint chaque compte qui existe quand elle est faite : un compte
  créé plus tard MUST NOT la voir. [L-5.9-17]

**Ce qui est gardé.** Le serveur garde le texte qu'on lui donne, lisible par
son propriétaire (§ 16), et dit pour combien de temps :

- Un serveur qui propose cette famille MUST donner dans `limits` :
  `message_size`, de 512 à 4096 octets ; `messages_per_minute` et
  `messages_per_day`, 1 au moins ; `messages_kept`, 1 au moins ; et
  `message_days`, de 1 à 365. [L-5.9-18] 2048, 10, 100, 500 et 90 sont des
  valeurs par défaut raisonnables.
- Il MUST effacer un message une fois plus ancien que `message_days` ou passé
  son `expires`, et les plus anciens d'une conversation au-delà de
  `messages_kept` (les annonces sont comptées à part, jusqu'au même nombre).
  [L-5.9-19]
- Un message n'est pas dans l'activité du compte (§ 5.8), et est effacé avec
  le compte (§ 5.7).
- Pour un jeton avec un plafond de classification (§ 5.6), un serveur MUST
  omettre le `subject` d'un message, et chaque bouton qui ouvre ou obtient un
  titre ou un homebrew, quand il ne donnerait pas ce titre ou ce homebrew à ce
  jeton, qu'il soit caché ou absent de la bibliothèque de la même façon.
  [L-5.9-20] Le texte reste : un plafond filtre des jeux, pas ce que les gens
  écrivent.

**Plus qu'un texte.** Le message d'un administrateur peut aussi avoir un niveau
et une façon d'être affiché, un texte en blocs, une image et des boutons. Tout
cela est un ajout : `body` reste le texte entier, qu'un client qui ne connaît
rien d'autre affiche comme avant, si bien que celui qui écrit y dit tout.
Chaque partie n'existe que là où le serveur l'annonce dans `limits` (§ 4.2),
aux appelants qui reçoivent `message_size` :

| Dans `limits` | Ce que le serveur accepte | En son absence |
|---|---|---|
| `message_levels` | Les niveaux, dont `info` et `important` | `info` et `important` |
| `message_displays` | Les valeurs de `display` | Pas de `display` |
| `message_actions` | Les sortes de boutons | Pas d'`actions` |
| `message_rich` | Le nombre maximal de blocs dans `rich`, de 1 à 64 | Pas de `rich` |
| `message_image` | Le nombre maximal d'octets d'une image, de 65536 à 524288 | Pas d'`image` |
| `message_views` | `true` : quels messages ont été vus, par qui l'accepte | Aucune vue n'est relevée |

```json
{"id": "m_61", "from": "server", "created": "2026-12-22T18:00:00Z", "level": "info", "read": false,
 "body": "Frostline Tales 1.3.0\n\nIt repairs the saves of chapter 4.\n\n- Install it before you play\n- Your saves stay",
 "language": "en", "expires": "2027-01-05T18:00:00Z", "display": "banner",
 "rich": [{"kind": "heading", "runs": [{"text": "Frostline Tales 1.3.0"}]},
          {"kind": "paragraph", "runs": [{"text": "It repairs "}, {"text": "the saves of chapter 4", "bold": true}, {"text": "."}]},
          {"kind": "list", "items": [{"runs": [{"text": "Install it before you play"}]}, {"runs": [{"text": "Your saves stay"}]}]}],
 "image": {"url": "<base>/v1/messages/images/3b7e…", "sha256": "3b7e…", "type": "image/png",
           "width": 1280, "height": 720, "size": 214503},
 "actions": [{"kind": "get_title", "platform": "switch", "title_id": "0100ABCD00010000",
              "app_id": "0100ABCD00010800", "name": "Frostline Tales"},
             {"kind": "answer", "choices": [{"id": "yes", "label": "It works"}, {"id": "no", "label": "Still broken"}],
              "chosen": "yes"},
             {"kind": "link", "url": "https://games.example.org/frostline", "label": "What changed"}],
 "targeted": true, "targets": [{"console": "Q7rT2mXv9KpLw4ZsB1nYcE", "device": "Living room Switch"}]}
```

- Un serveur MUST n'annoncer que ce qu'il accepte et donne, et laisser son
  propriétaire désactiver chaque partie. [L-5.9-24] Il MUST omettre de tout
  message une partie qu'il n'annonce pas, ceux écrits auparavant compris, et
  donner comme `info` un niveau qu'il n'annonce pas. [L-5.9-25]
- Un serveur MUST refuser, avec `400`, un message d'administrateur qui
  contient une partie qu'il n'annonce pas, une sorte, un niveau ou un `display`
  qui n'est pas dans sa liste, ou d'une autre forme que ci-dessous. [L-5.9-26]
  Une partie n'est jamais abandonnée en silence : un message à tout le monde ne
  peut pas être repris. Un serveur plus ancien ne connaît aucun de ces champs
  et les ignore, si bien qu'une application d'administration MUST NOT en
  envoyer un que `limits` n'annonce pas. [L-5.9-27]
- Un client MUST afficher un message dont il ne connaît pas, ne peut pas
  afficher ou ne veut pas le `display`, le `rich`, l'`image` ou le bouton, sans
  cette partie, et avec son texte entier. [L-5.9-28]

**Le niveau et la façon d'être affiché.**

| `level` | Compte dans une pastille | Ce qu'un client peut en faire |
|---|---|---|
| `quiet` | Non | Le garder dans la liste. |
| `info` | Oui | L'afficher comme le demande `display`. |
| `important` | Oui | La même chose, et le garder en premier jusqu'à ce qu'il soit lu. |

| `display` | Ce que le serveur souhaite au plus |
|---|---|
| `list` | La liste, et rien d'autre. |
| `brief` | Un court avis qui disparaît de lui-même. |
| `banner` | Un bandeau qui reste jusqu'à ce que son utilisateur le ferme. |
| `poster` | L'écran entier, à l'ouverture de l'application. |

- `display` est un souhait, et le plus qu'un client fait : le client décide,
  avec son utilisateur. Il MUST NOT afficher plus que ce que dit `display`, plus
  que `brief` sans un `display` qu'il connaît, ni plus que la liste pour
  `quiet`. [L-5.9-29]
- Un client MUST laisser son utilisateur choisir, serveur par serveur, combien
  un message peut montrer, jusqu'à la liste seule ; tant qu'il n'a pas autorisé
  une affiche pour un serveur, le client montre celle de ce serveur comme un
  bandeau. [L-5.9-30]
- Une affiche n'est montrée qu'à l'ouverture de l'application, une à la fois et
  seulement tant qu'elle est non lue, donc une fois pour un compte. Un client
  MUST laisser une seule pression la fermer immédiatement. [L-5.9-31] Il MUST
  NOT montrer un message par-dessus un jeu, ni hors de l'application.
  [L-5.9-32]
- Un serveur MUST refuser, avec `400`, un `banner` ou un `poster` sans
  `expires`, et un message `quiet` dont le `display` n'est pas `list`.
  [L-5.9-33]
- Un client exclut `unread_quiet` du compte qu'il affiche, et ne donne aucun
  avis pour un message `quiet`.

**Un texte en blocs.** `rich` est le même texte que `body`, avec sa forme. Ce
n'est pas du Markdown, et il ne contient ni balisage, ni adresse, ni couleur :

- `heading` et `paragraph` ont des `runs` ; `list` a des `items`, de 1 à 32,
  chacun avec ses `runs`. Un run est un `text`, non vide, et `bold` quand il
  vaut `true`. De 1 à 64 runs, pas tous blancs ensemble. `text` suit la règle
  de `body` sur les caractères de contrôle ; un saut de ligne n'est que pour un
  `paragraph`.
- Le **texte brut** de `rich` est celui de chaque bloc, avec une ligne vide
  entre deux blocs : les textes de ses runs à la suite ; pour une liste, une
  ligne par élément, `- ` et ses runs. Un serveur MUST refuser, avec `400`, un
  `rich` dont le texte brut n'est pas `body`, caractère pour caractère.
  [L-5.9-34] Personne ne se voit alors dire autre chose que ce qu'affiche un
  client plus ancien. Une application d'administration écrit `body` à partir
  des blocs.
- Un client qui rencontre une sorte de bloc qu'il ne connaît pas MUST afficher
  `body` à la place de tout le `rich`, jamais le reste sans ce bloc.
  [L-5.9-35]

**Une image.** Une seule, dont le texte se passe : PNG ou JPEG, non animée, de
64 à 1280 pixels de large, de 64 à 720 de haut, et de `limits.message_image`
octets au plus.

- Un administrateur envoie d'abord ses octets, à une adresse qui contient leur
  SHA-256, puis un message avec `"image": {"sha256": "…"}`. Un serveur MUST
  refuser, avec `400`, des octets d'un autre SHA-256 ou qui ne sont pas une
  telle image, et un message dont il n'a pas l'image ; et, avec `413`, une
  image trop grosse. [L-5.9-36] Il garde pendant un jour au moins une image
  qu'aucun message ne contient encore.
- Un serveur MUST la servir lui-même, à un chemin de sa propre origine, et
  seulement à un compte dont la vue contient un message qui la porte, et à la
  portée `admin`. [L-5.9-37] À un autre, c'est `404`. Il l'efface avec le
  dernier message qui la contient.
- Un client MUST ne la prendre qu'à l'origine du serveur, sans suivre aucune
  redirection, et la vérifier comme le dit le § 4.2 d'une icône (`L-4.2-15`),
  selon ces bornes, avant de la décoder. [L-5.9-38] Quand quelque chose
  diffère, il affiche le message sans elle, et aucune erreur.
- Un serveur MUST NOT tenir la lecture d'une image pour une vue, ci-dessous.
  [L-5.9-39]

**Les boutons.** `actions` en contient 1 à 3, dans l'ordre où les montrer,
d'une liste fermée de sortes. Aucun ne contient une commande, un chemin ni un
argument propre au serveur.

| `kind` | Avec | Ce que fait une pression |
|---|---|---|
| `open_title` | `platform`, `title_id` | Ouvre la fiche du titre. |
| `open_homebrew` | `platform`, `homebrew` | Ouvre la fiche du homebrew. |
| `get_title` | `platform`, `title_id`, et `app_id` pour une mise à jour ou un contenu additionnel | Ouvre la page habituelle du client pour le télécharger. |
| `open_screen` | `screen` : `updates`, `downloads`, `requests`, `account` ou `telemetry` | Ouvre cet écran du client. |
| `answer` | `choices` : de 2 à 4, chacun un `id` et un `label` | Montre les choix, et envoie celui qui est pris. |
| `link` | `url`, HTTPS ; `label`, facultatif | Montre l'adresse, en texte et en QR code, ou ouvre le navigateur. |

- Le serveur ajoute le `name` d'un titre ou d'un homebrew comme il le fait à un
  `subject` (`L-5.9-12`). Le client formule chaque bouton lui-même, sauf les
  libellés d'un `answer` et d'un `link` : 1 à 80 octets, une ligne, en texte
  brut comme `body`.
- Un bouton MUST ne rien faire tant que son utilisateur ne le presse pas.
  [L-5.9-40] Un client MUST NOT télécharger, installer ni supprimer quoi que ce
  soit sur cette seule pression : `get_title` mène à la page où le client
  demande ce qu'il demande toujours, avec les mêmes contrôles. [L-5.9-41]
- Un client MUST NOT montrer un bouton d'une sorte ou d'un écran qu'il ne
  connaît pas, qu'il n'a pas, ou que cet appareil ne peut pas utiliser.
  [L-5.9-42] Une application qui ne télécharge rien ne montre aucun
  `get_title`.
- Un bouton MUST passer le même contrôle parental que l'écran qu'il ouvre ; là
  où un code PIN protège l'application, `answer` et `link` le demandent aussi.
  [L-5.9-43]
- **Un lien.** `url` compte 512 octets au plus, en ASCII, sans utilisateur ni
  mot de passe. Un client MUST montrer son hôte entier, en minuscules, `xn--…`
  laissé tel quel et avec son port quand il en a un, à côté du `label` et avant
  d'ouvrir quoi que ce soit, et ne lui envoyer ni jeton ni signature.
  [L-5.9-44] Un serveur MUST refuser une autre forme avec `400`, et un client
  ne montre aucun bouton pour elle. [L-5.9-45]
- **Une réponse.** Au plus un `answer` dans un message. Ses `id`, chacun une
  seule fois, sont de 1 à 32 lettres minuscules, chiffres, `_` et `-`. Un
  serveur MUST garder une réponse par compte, la dernière, pour tous ses
  appareils, la redonner à ce compte comme `chosen`, et répondre `400` à un
  choix qui n'est pas dans le message, ou à un message qui ne demande rien.
  [L-5.9-46] Un client dit avant la pression que les administrateurs voient la
  réponse, avec le nom du compte.
- Un client MUST NOT dire au serveur qu'un bouton a été pressé, sinon par la
  réponse que son utilisateur a choisie. [L-5.9-47]

**Un message choisi par la télémétrie.** Là où une console partage sa
télémétrie pour l'usage `messages` (§ 5.10), un administrateur peut choisir par
elle à qui écrire : chaque console sur un système plus ancien que 23.0.1, par
exemple. Cet usage est l'accord pour être choisi, et il n'y en a pas d'autre.
Le choix se fait sur les pages du serveur lui-même : cette version ne donne
aucune route pour le faire.

- Un serveur MUST marquer un tel message `targeted`, et donner dans `targets`
  les consoles du compte pour lesquelles il a été choisi : `console`,
  l'identifiant du § 5.10, et `device`, le nom de l'appareil qui a envoyé pour
  elle. [L-5.9-48] Un message va à un compte, une fois, quel que soit le nombre
  de ses consoles choisies ; `console` permet à l'application de dire « pour
  cette console », ou « pour Living room Switch » sur une autre.
- Un serveur MUST répondre `400` à `targeted` ou `targets` dans un message posté
  par un administrateur. [L-5.9-49] Ce qui n'est pas choisi par la télémétrie
  ne dit pas qu'il l'est.
- Un client MUST montrer, avec un message ciblé, qu'il a été choisi d'après ce
  que partage une console, et mener de là à son arrêt : l'usage `messages` de
  chaque entrée du compte (§ 5.10), ou la page du serveur (`account_url`,
  § 4.2) là où son jeton n'a pas `account`. [L-5.9-50]
- Quand cet usage s'arrête pour une console, de quelque façon que ce soit, un
  serveur MUST ne plus la choisir à partir de ce moment, un message préparé et
  pas encore envoyé compris, et la retirer des `targets` des messages qu'il
  garde. [L-5.9-51] Le message reste, et les annonces à venir aussi : elles
  vont à tout le monde.

**Ce qui a été vu.** Un administrateur peut vouloir savoir si un message a été
vu. C'est à la personne de le dire, une fois pour le compte, et c'est désactivé
tant qu'elle ne le fait pas.

- **Vu** signifie que le texte entier du message a été à l'écran : ouvert depuis
  la liste et lu jusqu'au bout, ou dans une affiche. Un client MUST NOT envoyer
  comme vu un message qui n'a été qu'un avis, un bandeau, une ligne de la liste,
  ou marqué comme lu avec d'autres. [L-5.9-52] Vu ne veut pas dire compris.
- L'accord est `views`, dans le compte (§ 5.8), `false` tant qu'un `PATCH` ne
  l'a pas posé. Un serveur MUST NOT le poser de lui-même, ni pour ses
  administrateurs. [L-5.9-53] Il est distinct de celui de la télémétrie, puisque
  les annonces vont à tout le monde, et peut être demandé sur le même écran : un
  client MUST demander comme le dit le § 5.10 (`L-5.10-6` à `L-5.10-9`), en le
  nommant. [L-5.9-54] Il MUST NOT prendre un autre accord pour celui-ci.
  [L-5.9-55]
- Un client envoie `seen` dans `POST …/read`, 1 à 100 identifiants, avec ou
  sans `up_to`, et rien d'autre : ni appareil, ni heure, ni façon dont il a été
  affiché. Il MUST NOT en envoyer aucun tant que `views` vaut `false`, ni jamais
  un message vu avant qu'il ne soit posé. [L-5.9-56] Hors ligne, il les garde et
  relit `views` avant de les envoyer ; quand il vaut `false`, il les efface.
- Un serveur MUST ne rien garder de `seen` pour un compte dont `views` vaut
  `false`, tandis qu'il prend `up_to` comme toujours et répond `204`.
  [L-5.9-57] Il ignore un identifiant qui n'est pas celui d'un message du
  serveur dans la vue : un message peut avoir disparu depuis. Il ne garde que la
  première fois, à l'heure de sa propre horloge, à la minute (ses secondes sont
  à `00`).
- Quand `views` passe à `false`, ou que son propriétaire désactive
  `message_views`, un serveur MUST effacer immédiatement toutes les vues du
  compte, ou de tous les comptes, et mettre `views` à `false`. [L-5.9-58] Il
  répond `403` `forbidden` à un `PATCH` vers `true` tant qu'il n'annonce pas
  `message_views`, et `200` vers `false`.
- Un serveur MUST NOT dire à ses administrateurs ce qui est lu, `up_to` compris,
  ni qu'un compte qui ne partage pas ses vues n'a pas vu un message : il leur
  est dit qu'il ne les partage pas. [L-5.9-59]

**À qui il est allé.** `GET …/admin/messages/{id}/recipients`, pour un message
du serveur seulement (`404` pour un autre) :

```json
{"schema": 1, "total": 2, "next": null, "items": [
  {"user": "lea", "views": true, "seen": "2026-12-22T18:42:00Z",
   "answer": {"choice": "yes", "time": "2026-12-22T18:43:00Z"}},
  {"user": "sam", "views": false}]}
```

- Les comptes auxquels il a été écrit et qui existent encore, par nom. `views`,
  si le compte les partage, est absent là où `message_views` l'est ; `seen`
  seulement avec `views` à `true`. Un compte qui a retiré le message est listé
  comme un autre, et rien ne le dit.
- Les vues et les réponses sont effacées avec leur message et avec leur compte.

**Les afficher.**

- Un client MUST afficher `body` et `author` comme du texte brut : il
  n'interprète aucun balisage et empêche leur direction (un texte de droite à
  gauche, une inversion de sens) de changer quoi que ce soit autour d'eux.
  [L-5.9-21]
- Un client MUST NOT ouvrir une adresse trouvée dans un message sans que son
  utilisateur le demande, ni rien aller chercher pour lui hormis son `image`.
  [L-5.9-22]
- Un client MUST NOT modifier un réglage, installer, supprimer ni envoyer quoi
  que ce soit à cause de ce que contient un message : un bouton que presse son
  utilisateur ouvre un écran, ou envoie la réponse qu'il a choisie, et rien de
  plus. [L-5.9-23] Un message `important` est affiché avec plus de poids, jamais
  comme une fenêtre qui empêche son utilisateur de jouer ou de la fermer.
- Un client montre que les administrateurs lisent la conversation, et n'y
  demande jamais un mot de passe, un jeton ni un code.

### 5.10 Télémétrie (fonctionnalité `telemetry`)

Ce qu'une console dit d'elle-même à un serveur, pour que celui qui fait
tourner le serveur puisse le voir, le compter et choisir à qui écrire : son
système, ses jeux, ses homebrews et le temps joué dans une semaine. Le serveur
en lit tout : c'est à cela que cela sert. C'est l'opposé de la sauvegarde
propre d'une app (§ 9.5), qu'aucun serveur ne lit, et il faut un accord à part.

| Route | Rôle |
|---|---|
| `GET <base>/v1/telemetry` | Ce que le serveur garde des consoles du compte, les dernières reçues en premier : une page d'entrées, comme au § 6.2. |
| `PUT <base>/v1/telemetry/{console}/{homebrew}` | Envoie un document, à la place du précédent → `201` son entrée la première fois, puis `200`. Il faut une plateforme (§ 4.3). |
| `GET <base>/v1/telemetry/{console}/{homebrew}` | L'entrée, avec le document dans `telemetry`. |
| `DELETE <base>/v1/telemetry/{console}/{homebrew}/{choice}` | Arrête un usage ou une section → `204`. |
| `DELETE <base>/v1/telemetry/{console}/{homebrew}` | Arrête tout, et l'efface → `204`, même quand il n'y avait rien. |
| `DELETE <base>/v1/telemetry` | La même chose, pour chaque console et app du compte → `204`. |

`{homebrew}` est l'identifiant de l'app qui envoie (§ 8.1), et `{console}` un
identifiant que le client tire pour la console, ci-dessous : deux apps d'une
même console envoient chacune un document, sous le même `{console}`, et aucune
ne remplace celui de l'autre. Une plateforme nommée (§ 4.3) n'écarte rien de ce
que les autres routes lisent ou effacent : une personne arrête depuis
n'importe lequel de ses appareils.

Tout cela exige la portée `account` (§ 5.8), et aucune portée à soi : ce
qu'ouvre un jeton de cette portée, ce sont les données du compte lui-même,
ce que sont celles-ci, et ce qui les laisse quitter la console est l'accord de
son utilisateur, qu'aucune portée ne remplace. `features.telemetry` est
au-dessus de 0 pour un jeton d'un compte actif qui détient cette portée, là où
le serveur propose la télémétrie.

**Ce que dit le serveur.** Dans la poignée de main (§ 4.2), à un appelant pour
qui la famille est au-dessus de 0 :

```json
"telemetry": {"sections": ["system", "apps", "homebrew", "play", "transfers"],
              "uses": ["view", "statistics", "messages", "rankings", "downloads", "history"]}
```

`sections` sont celles qu'il veut, et `uses` ce qu'il en fait :

| Usage | Ce que fait le serveur |
|---|---|
| `view` | La montre à ses administrateurs, console par console, avec les noms du compte et de l'appareil. |
| `statistics` | La compte avec celle des autres consoles. |
| `messages` | Choisit par elle à qui va le message d'un administrateur, ce que dit le message (§ 5.9). |
| `rankings` | Compte les jeux qu'elle a joués et qu'elle a parmi ceux des autres comptes, dans des listes que voit chaque utilisateur du serveur (**Classements**, ci-dessous). |
| `downloads` | Pour `statistics`, `messages` et `rankings`, regarde aussi ce que cette console a téléchargé, dans l'activité du compte (§ 5.8). |
| `history` | Garde ce qui a changé sur cette console, et pas seulement son dernier état. |

- Un serveur qui propose cette famille MUST donner `telemetry`, et dans
  `limits` `telemetry_size`, le plus grand document en octets, de 64 Kio à
  4 Mio, et `telemetry_days`, de 30 à 366. [L-5.10-1] 1 Mio et 180 sont des
  valeurs par défaut raisonnables.
- Un serveur MUST nommer chaque usage qu'il fait de la télémétrie, et aucun
  usage qu'il n'en fait pas. [L-5.10-2] Son propriétaire peut proposer la
  famille sans démarche de leur part, puisque rien ne vient avant qu'une
  personne accepte, et MUST pouvoir désactiver la famille, et chaque usage.
  [L-5.10-3] Un serveur qui ne propose plus un usage ou une section MUST cesser
  cet usage et effacer ce qu'il gardait pour lui seul, ou pour l'autre.
  [L-5.10-42]
- Une version ultérieure ajoute des sections et des usages. Un client MUST NOT
  en envoyer un qu'il ne connaît pas, ni l'accepter au nom de son
  utilisateur : il ne peut pas dire ce que c'est. [L-5.10-4] Les autres
  valent toujours.
- **Désactivée**, la famille n'est pas à 0 tant que le serveur en garde
  encore : son utilisateur ne pourrait plus l'effacer. Un serveur MUST plutôt
  donner `uses` vide jusqu'à ce qu'il ait tout effacé, et peut alors mettre la
  famille à 0. [L-5.10-5] Avec `uses` vide il n'accepte aucun document, ne fait
  aucun usage de ceux qu'il a, et les liste, les donne et les efface toujours.

**L'accord.** Un client n'envoie rien parce qu'un serveur peut le recevoir.

- Avant que son utilisateur accepte, un client MUST NOT envoyer de
  télémétrie, pas même qu'on le lui a demandé ou qu'il a refusé. [L-5.10-6]
  Accepter est un acte de sa part, fait pour cela, sur un écran qui nomme le
  serveur, chaque section, chaque usage, combien de temps un historique est
  gardé, et qui le lit.
- Un seul acte peut tout accepter, quand l'écran nomme tout. Là où les choix
  sont montrés un par un, un client MUST NOT en montrer un comme déjà fait,
  sauf un que le serveur propose ou exige (**Ce qu'un serveur demande**,
  ci-dessous), ce que dit alors sa ligne. [L-5.10-7] Rien n'est accepté avant
  l'acte qui ferme l'écran.
- Refuser MUST être aussi facile qu'accepter : sur le même écran, en un seul
  acte, montré avec le même poids. [L-5.10-8] Un client MUST NOT redemander ce
  que son utilisateur a refusé, à moins qu'il n'ouvre lui-même le réglage.
  [L-5.10-9]
- Un accord vaut pour un serveur, une app et ce qui était à l'écran. Un client
  MUST redemander, pour cela seul, avant d'envoyer une section, d'accepter un
  usage, ou de laisser garder un historique plus longtemps que ce qui a été dit
  à son utilisateur, l'absence de limite étant la plus longue ; [L-5.10-10]
  tant qu'il n'a pas répondu, ce qu'il a accepté avant continue tel quel. Ce
  qu'on lui a dit une fois et qu'il a refusé n'est pas un ajout. Les
  classements sous un nombre de comptes plus bas que celui qu'on lui a dit en
  sont un, et attendent la réponse (`L-5.10-50`).
- Un client MUST laisser son utilisateur arrêter chaque section et chaque
  usage, et tout l'ensemble, aussi facilement qu'il a accepté, et dire
  qu'arrêter efface. [L-5.10-11] Il le dit au serveur immédiatement ou, hors
  ligne, dès qu'il le peut ; il n'envoie aucun document avant de l'avoir fait.
  [L-5.10-12]
- Accepter la synchronisation, les sauvegardes, ou la télémétrie sur un autre
  serveur ou dans une autre app MUST NOT être tenu pour cet accord.
  [L-5.10-13]

**Ce qu'un serveur demande.** Son propriétaire peut proposer un choix, une
section ou un usage, ou l'exiger : aucun appareil n'utilise alors le serveur
sans lui. La poignée de main le dit à chaque appelant, avant tout jeton
(§ 4.2) :

```json
"asks": {"telemetry": {"sections": ["system", "apps", "play"],
                       "uses": ["view", "statistics", "history"],
                       "required": ["system", "view"], "proposed": ["play", "statistics"],
                       "history_days": 365, "held_from": "2027-01-12T00:00:00Z"}}
```

- `sections` et `uses` sont ceux de `telemetry`, plus haut ; `history_days`,
  avec `history`, et `rankings_accounts`, avec `rankings`, sont
  `limits.telemetry_history_days` et `limits.rankings_accounts`, absents comme
  eux. `required` et `proposed` nomment chacun certaines de ces sections et de
  ces usages, et aucun n'est dans les deux. Un choix qui n'est dans aucun est
  **facultatif**, comme tous l'étaient auparavant.
- Un serveur qui propose ou exige un choix MUST donner `asks`, [L-5.10-65] avec
  ce qu'un compte qui est à lui lit dans `telemetry` et dans `limits`.
  [L-5.10-66] Il MUST NOT proposer ni exiger un choix que son propriétaire n'a
  pas réglé ainsi : tant qu'il ne l'a pas fait, chaque choix est facultatif.
  [L-5.10-67] Un serveur qui exige quelque chose MUST exiger au moins l'un de
  `view`, `statistics`, `messages` et `rankings`, puisqu'un document en a
  besoin d'un. [L-5.10-68]
- **Proposé.** Un client peut montrer la ligne d'un choix proposé comme faite,
  et y dit alors que le serveur le propose. Il ne demande rien de plus à son
  utilisateur : un acte accepte toujours, un acte refuse, et ils se défont de
  la même façon.
- **Exigé, avant l'appairage.** Un client qui lit un `required` non vide MUST
  interroger son utilisateur, comme le dit **L'accord**, avant de demander un
  code, [L-5.10-69] sur un écran qui marque chaque choix exigé et dit qu'en
  refuser un, c'est ne pas utiliser ce serveur. Quand il refuse, le client MUST
  NOT demander de code, et n'envoie rien. [L-5.10-70] Une section exigée que
  l'app ne lit pas reste non connue, ce qui n'est pas un refus.
- Une version ultérieure ajoute des choix, et d'autres membres à `asks`, chacun
  avec son propre `required`. Un client qui lit dans un `required` un choix
  qu'il ne connaît pas, ou un `required` non vide dans un membre qu'il ne
  connaît pas, ne peut pas l'accepter à la place de son utilisateur
  (`L-5.10-4`) : il MUST NOT s'appairer, et dit que l'app est plus ancienne que
  ce que ce serveur demande. [L-5.10-71] Ce qu'il ne connaît pas et qui n'est
  pas exigé, il le saute.
- `agreed`, dans la demande d'appairage (§ 5.2) : les choix exigés que son
  utilisateur a acceptés, sans les sections que l'app ne lit pas. Un client
  MUST ne l'envoyer qu'à un serveur qui exige quelque chose, et seulement après
  cet acte. [L-5.10-72] Un serveur MUST répondre `403` `agreement_required`, et
  ne donner aucun code, à une demande d'appairage dont `agreed` n'a pas un
  usage qu'il exige, celle d'une invitation aussi ; [L-5.10-73] son problème a
  le membre `asks`, tel que la poignée de main le donne. Il MUST NOT en refuser
  une pour une section qui manque à `agreed`. [L-5.10-74] Sa page d'approbation
  montre `agreed` à qui approuve. Une fois appairé, le client envoie aussitôt
  son premier document.
- **Y être tenu.** Un appareil **satisfait** à ce que son serveur exige quand il
  a envoyé au moins une entrée, et que chaque entrée qu'il a envoyée en dernier
  a chaque usage exigé en vigueur, et aucune section exigée refusée ou arrêtée.
  Un serveur MAY retenir un appareil qui n'y satisfait pas. Il MUST alors
  répondre `403` `agreement_required`, avec `asks`, à chaque appel de cet
  appareil sauf la poignée de main, le § 5.8 et la présente section,
  [L-5.10-75] pour que son utilisateur voie toujours ce que détient le serveur,
  accepte de nouveau, l'efface, ou se déconnecte ; et MUST répondre comme
  auparavant dès l'instant où l'appareil y satisfait de nouveau. [L-5.10-76]
  Retenir n'efface rien et ne révoque rien.
- Un jeton sans la portée `account` ne peut envoyer aucune entrée : un serveur
  MUST NOT retenir son appareil, que rien ne libérerait. [L-5.10-83]
- Un serveur MUST NOT retenir un appareil pour un choix qu'il ne fait que
  proposer, ni parce qu'il n'a envoyé aucune entrée dans la journée qui suit son
  appairage. [L-5.10-77] Quand un choix devient exigé, il MUST donner
  `held_from`, un instant (§ 2.3), [L-5.10-78] et MUST NOT retenir avant cet
  instant, pour ce choix, un appareil qui était déjà appairé. [L-5.10-82] Un
  choix qui n'est plus exigé ne retient plus personne dès cet instant, et ce
  qui avait été accepté demeure.
- **Arrêter ce qui est exigé.** Arrêter reste aussi facile (`L-5.10-11`). Un
  client MUST dire d'abord que ce serveur exige le choix, et que l'app
  n'utilisera plus le serveur. [L-5.10-79] Une fois arrêté, et de même quand il
  lit un choix exigé dans `stopped`, reçoit ce `410`, ou `403`
  `agreement_required`, il MUST ne rien appeler de ce serveur sauf la poignée de
  main, le § 5.8 et la présente section, [L-5.10-80] dit quel choix le serveur
  exige et où l'accepter de nouveau, et ne demande pas de lui-même
  (`L-5.10-32`).
- **Exigé plus tard.** Un choix qui devient exigé est un ajout pour un
  utilisateur qui n'a jamais répondu à son sujet : le client le lui demande
  seul (`L-5.10-10`), dit à partir de quand le serveur y tient les appareils, et
  ce qu'il avait accepté continue jusqu'à sa réponse. Pour qui l'a refusé, ce
  n'en est pas un (`L-5.10-9`) : le client le dit comme ci-dessus, une fois
  `held_from` passé.
- Les apps d'un même auteur qui partagent un jeton sur une console (§ 5.8) ont
  chacune leur propre accord (`L-5.10-13`) : l'une MUST NOT appeler le serveur,
  sauf comme ci-dessus, avant que son utilisateur ait accepté pour elle ce que
  le serveur exige. [L-5.10-81]
- Un client plus ancien ne lit pas `asks` et n'envoie pas `agreed` : il
  s'appaire avec un serveur qui n'exige rien, et reçoit `403` d'un serveur qui
  exige, dont le `detail` dit de mettre l'app à jour. Un serveur plus ancien ne
  donne pas d'`asks` : un client demande une fois appairé, comme auparavant.
  Vecteurs de test : `vectors/asks.json`.

**Un document.**

```json
{"schema": 1, "consent": "Zk3vQ0s1T9bXhR7mWc2LpA",
 "uses": ["view", "statistics", "messages", "rankings", "history"], "history_days": 365,
 "rankings_accounts": 5, "refused": [],
 "app": {"name": "ExampleShelf", "version": "2.7.0"},
 "system": {"model": "switch-oled", "version": "23.0.1",
            "custom": {"name": "atmosphere", "version": "1.12.0"},
            "modules": [{"id": "org.example.agent", "name": "Example agent", "version": "0.4.0"}]},
 "apps": [
   {"title_id": "0100ABCD00010000", "app_id": "0100ABCD00010000", "type": "base", "version_code": 0},
   {"title_id": "0100ABCD00010000", "app_id": "0100ABCD00010800", "type": "update",
    "version_code": 196608, "version_name": "1.3.0"}],
 "homebrew": [
   {"id": "org.example.frostline", "version": "1.4.0", "build": 10400, "source": "server"},
   {"name": "Pocket Radio", "version": "0.6.0", "source": "manual"}],
 "play": {"first_week": "2026-W50", "last_week": "2026-W52", "partial": ["2026-W50", "2026-W52"],
          "titles": [{"title_id": "0100ABCD00010000", "weeks": {"2026-W51": 340, "2026-W52": 95}}]},
 "transfers": {"first_week": "2026-W49", "last_week": "2026-W52",
               "groups": [{"link": "wifi", "bars": 1, "storage": "card", "downloads": 12, "rate": 9400000,
                           "slowed_by": {"network": 8, "limited": 2}}]}}
```

- `consent` : 16 à 64 lettres, chiffres, `_` et `-`, tirés au hasard par le
  client chaque fois que son utilisateur accepte quelque chose, et alors
  seulement. Un client MUST garder le même jusqu'à la fois suivante.
  [L-5.10-14] Il permet au serveur de distinguer une console qui n'a pas encore
  appris que son utilisateur a arrêté d'une console dont l'utilisateur a
  accepté de nouveau.
- `uses` : ceux que son utilisateur a acceptés, l'un de `view`, `statistics`,
  `messages` et `rankings` au moins : `downloads` et `history` ne font que s'y
  ajouter.
- `history_days`, REQUIRED avec `history` : les jours qu'on a dits à son
  utilisateur, ou `null` quand on lui a dit qu'il n'y a pas de limite.
  [L-5.10-15] Un serveur accepte n'importe quel nombre de jours, et le redonne
  tel qu'il est venu : un nombre qui remonte plus loin que son calendrier
  n'efface rien.
- `rankings_accounts`, REQUIRED avec `rankings` : le nombre de comptes qu'on a
  dit à son utilisateur, 1 ou plus. [L-5.10-48]
- `refused` : les sections que veut le serveur et que l'utilisateur a
  refusées. Une section **refusée** est absente et listée ici ; une section
  avec **rien** dedans est là, et vide ; une section absente et non listée est
  **inconnue** : cette app ne la lit pas, ou n'a pas pu. Un serveur MUST NOT
  prendre une section absente pour une section vide. [L-5.10-16]
- `app` : l'app qui envoie, et aucune autre : chacune parle de sa propre
  version.
- `system` : `version`, celle du système, comme dans le `requires.min` du
  profil ; `model`, un mot du profil (annexe A) ; `custom`, le système modifié,
  dont le `name` est aussi un mot du profil ; `modules`, ce qui tourne en
  arrière-plan et que l'app connaît, chacun avec un `name`, et un `id` là où
  c'est un homebrew. Tous sont facultatifs.
- `apps` : les jeux, mises à jour et contenus additionnels installés, chaque
  `app_id` une seule fois, avec les champs du § 6.1 : `version_code` est
  comparé, `version_name`, facultatif, est lu.
- `homebrew` : chacun avec son `id` ou, à défaut, son `name` ; `version`, et
  `build` quand il est connu (§ 8.1) ; et `source`, facultatif : `server`
  quand un client l'a installé depuis un serveur, lequel n'est pas dit, ou
  `manual`.
- `play` : des minutes par jeu et par semaine, tous les utilisateurs de la
  console réunis. Une semaine est une semaine ISO 8601, du fuseau horaire de la
  console elle-même : `2026-W52` commence le lundi. Le document couvre de
  `first_week` à `last_week`, 12 semaines au plus, et `partial` liste celles
  qu'il couvre en partie, comme celle qui n'est pas finie. Une semaine couverte
  et non listée pour un jeu vaut 0 minute ; une semaine non couverte est
  **inconnue**, et un lecteur MUST NOT l'afficher ni la compter comme 0.
  [L-5.10-17] Vecteurs de test : `vectors/telemetry.json`.
- `transfers` : à quelle vitesse cette console télécharge depuis ce serveur, et
  ce qui la ralentit (**Des téléchargements lents**, ci-dessous).

Ce qu'un client MUST NOT y mettre : un jour ni une heure, le nom d'un
utilisateur ou lequel a joué, un numéro de série ni aucun identifiant
matériel, une adresse, le nom d'un réseau, un lieu, une région, une langue, ni
l'espace restant. [L-5.10-18]

**L'identifiant de la console.** `{console}` compte 22 à 64 lettres, chiffres,
`_` et `-`. Un client MUST le tirer au hasard, sur 128 bits au moins, jamais à
partir d'un identifiant du matériel ou d'un compte, et en utiliser un autre
pour un autre serveur ou un autre compte du même serveur. [L-5.10-19] Les apps
d'un même auteur peuvent le partager sur une console : un serveur compte alors
cette console une fois.

**Réception.**

- Un serveur MUST répondre `400` à un document qui a un champ d'une autre forme
  que ci-dessus, un `app_id`, un jeu de `play` ou un groupe de `transfers` deux
  fois, une section à la fois présente et refusée, plus de 12 semaines (4 pour
  `transfers`) ou une semaine hors de celles qu'il couvre, aucun des quatre usages, `history` sans `history_days`, ou
  `rankings` sans `rankings_accounts` ; et `413` à un document au-dessus de
  `limits.telemetry_size` ; et garder ce qu'il avait. [L-5.10-20]
- Il MUST NOT garder un champ que ce texte ne définit pas, ni une section qu'il
  ne demande pas ; [L-5.10-21] un client qui en envoie trop par erreur ne laisse
  rien derrière lui. Un serveur qui borne le nombre d'entrées d'un compte répond
  `413` quand la borne est atteinte, et n'en supprime aucune.
- Les usages **en vigueur** sont ceux du document que le serveur propose et qui
  n'ont pas été arrêtés (ci-dessous). Un serveur MUST ne faire aucun autre usage
  du document. [L-5.10-22] Quand il ne reste aucun de `view`, `statistics`,
  `messages` et `rankings`, il MUST répondre `403` `forbidden` et n'en rien
  garder. [L-5.10-23]
- Un document prend la place du précédent, en entier. Le serveur le date quand
  il le reçoit : l'horloge d'une console peut être fausse.
- Un client SHOULD en envoyer un par jour au plus, et un quand son utilisateur
  change un choix. [L-5.10-24] Il en envoie aussi un qui n'a pas changé : son
  arrivée dit que la console est toujours là.

**Une entrée.**

```json
{"platform": "switch", "console": "Q7rT2mXv9KpLw4ZsB1nYcE", "homebrew": "org.example.shelf",
 "received": "2026-12-22T19:30:00Z", "size": 1184,
 "device": "Living room Switch", "device_id": "d_4kP9",
 "uses": ["view", "statistics", "history"], "sections": ["system", "apps", "homebrew", "play"],
 "refused": [], "stopped": ["messages"],
 "history": {"since": "2026-12-01", "days": 365}}
```

- `uses` sont ceux en vigueur, `sections` celles gardées, `stopped` ce qui a
  été arrêté au serveur ; `received` est donné à la minute (ses secondes sont à
  `00`), et `size` est celle du document gardé, en octets. `device` et
  `device_id` sont ceux de l'appareil qui l'a envoyé en dernier (§ 5.2, § 5.8).
- Le document dans `telemetry` est celui gardé : ses `uses` sont aussi ceux en
  vigueur, et ce qui a été effacé n'y est pas.
- **Plus aucun usage.** Une entrée dont le serveur ne fait plus aucun des
  usages, parce que son propriétaire a désactivé la famille ou ces usages, a
  `uses` vide, et son document aussi. Un serveur MUST la lister et la donner
  encore, jusqu'à ce qu'elle soit effacée, [L-5.10-43] et un client la lit comme
  une autre. Seul un document qui est envoyé a besoin d'un usage.
- `history` est là quand cet usage est en vigueur : le premier jour qu'il
  contient, et combien de jours il garde, `null` sans limite.
- Un serveur MUST donner les entrées du compte, et celles d'aucun autre, au
  compte, [L-5.10-25] et omettre d'un document qu'il donne à un jeton avec un
  plafond de classification les jeux que le plafond cache, dans `apps` et dans
  `play` (§ 5.6). [L-5.10-26]
- En dehors du compte, seuls ses administrateurs lisent la télémétrie, sur les
  pages du serveur lui-même, et seulement pour un usage en vigueur. Un serveur
  MUST NOT la donner à un autre compte, à un pair ni à un autre serveur.
  [L-5.10-27] Un classement n'en est pas : il ne dit rien de personne
  (`L-5.10-53`).

**Arrêter.** Sur la console qui l'a envoyée, depuis une autre, ou sur la page
du serveur (`account_url`, § 4.2) :

- `{choice}` est un usage ou une section. Un serveur MUST l'arrêter
  immédiatement, effacer ce qu'il gardait pour lui seul (la section ; pour
  `history`, l'historique), et le lister dans `stopped`. [L-5.10-28] Il donne
  `404` là où il n'y a pas une telle entrée. Quand il ne reste aucun de `view`,
  `statistics`, `messages` et `rankings`, tout est arrêté, comme ci-dessous. Une
  console peut aussi en arrêter un en envoyant un document sans cet usage, ou
  avec cette section refusée, ce qui efface autant.
- Tout arrêter MUST effacer le document et son historique immédiatement, et le
  serveur ne se souvient que des identifiants de la console et de l'app, et de
  `consent`. [L-5.10-29]
- Une console endormie à ce moment-là ne peut pas la remettre. Tant qu'un
  document vient avec le `consent` de celui qui a été arrêté, un serveur MUST
  omettre ce qui est dans `stopped`, [L-5.10-30] et répondre `410` `gone`, sans
  rien garder, quand tout a été arrêté. [L-5.10-31] Un autre `consent` est un
  nouvel accord, et efface les deux.
- Un client MUST tenir `stopped`, et ce `410`, pour le choix de son propre
  utilisateur : il l'affiche ainsi, n'en envoie plus, et ne redemande pas de
  lui-même. [L-5.10-32]
- Quand l'appareil qui l'a envoyée en dernier se déconnecte ou est révoqué, ou
  que le compte est supprimé (§ 5.7), un serveur MUST effacer ses entrées comme
  si tout était arrêté. [L-5.10-33] Un client qui se déconnecte oublie son
  `consent` : s'appairer de nouveau redemande.

**Combien de temps.**

- Un serveur MUST effacer une entrée, son historique avec elle, quand rien
  n'est venu pour elle depuis `limits.telemetry_days` ; [L-5.10-34] mais une
  entrée dont l'historique n'a pas de limite, des deux côtés, reste jusqu'à ce
  qu'elle soit arrêtée.
- Un serveur qui propose `history` donne `limits.telemetry_history_days`, 1 au
  moins, ou l'omet quand il garde un historique sans limite : l'absence est la
  durée la plus longue, si bien qu'un serveur qui l'oublie promet moins de vie
  privée qu'il n'en donne, jamais plus. Un client MUST le dire avant que son
  utilisateur accepte. [L-5.10-35]
- Un serveur MUST effacer ce que contient un historique de plus ancien que le
  plus petit de ses propres jours et du `history_days` du dernier document, dès
  que l'un des deux baisse ; [L-5.10-36] et l'historique entier de cette console
  pour cette app, quand un de leurs documents vient sans `history`.
  [L-5.10-37] Repris, il repart de zéro.
- Un historique MUST NOT contenir un temps plus fin que le jour où un document
  est arrivé, ni, pour le jeu, plus fin que la semaine. [L-5.10-38] Il dit quand
  le serveur a appris un changement, pas quand il a été fait, et ne contient
  rien d'avant l'accord. Un serveur SHOULD laisser le compte le lire en entier,
  sur sa page. [L-5.10-39] Cette version ne donne aucune route pour cela.
- Ce qui a été compté sans le nom d'un compte ni l'identifiant d'une console
  peut rester après son effacement, et un serveur le dit à ses utilisateurs. Un
  serveur SHOULD tenir la télémétrie hors de ses propres sauvegardes, qui
  ramèneraient ce qu'une personne a effacé. [L-5.10-40]

**Téléchargements.** `downloads` ne garde rien de plus : un serveur lit
l'activité telle qu'elle est (§ 5.8), aussi longtemps que le dit
`limits.activity_days`, et pour les appareils dont l'entrée a cet usage en
vigueur. Qui efface son activité la retire aussi de là. Un serveur MUST NOT
l'utiliser ainsi pour les autres. [L-5.10-41]

**Des téléchargements lents.** La section `transfers` permet à un serveur de dire
à une personne, ou à celui qui le fait tourner, pourquoi les téléchargements sont
lents : la liaison de la console, son stockage, ou le serveur lui-même. C'est une
section comme les autres : un client la demande à son utilisateur, pour cela seul
quand il a accepté les autres avant (`L-5.10-10`), et n'en envoie rien tant qu'il
n'a pas accepté.

```json
{"first_week": "2026-W49", "last_week": "2026-W52",
 "groups": [{"link": "wifi", "bars": 1, "storage": "card", "downloads": 12, "rate": 9400000,
             "slowed_by": {"network": 8, "limited": 2}}]}
```

- *Quels téléchargements.* Ceux qui ont fini de `first_week` à `last_week`, 4
  semaines ISO 8601 au plus, du fuseau horaire de la console elle-même. Un client
  MUST ne compter que les fichiers qu'il a lus sur ce serveur ou sur les miroirs
  que celui-ci nomme (§ 19.2, § 19.7), jamais ceux d'un autre serveur ni d'un
  pair. [L-5.10-59] Il MUST ne compter que ceux qui lui ont donné 200 000 000
  octets et ont duré 60 secondes, au moins : un plus court dit peu de chose.
  [L-5.10-60] Un téléchargement dure de sa première requête jusqu'à l'écriture de
  son dernier octet, sans le temps où il était en pause, où la console dormait, ou
  pendant lequel le serveur lui a demandé d'attendre (`Retry-After`).
- *`groups`* : un pour chaque `link` et `storage` qu'ont eus de tels
  téléchargements ; quand il n'y en a pas, la liste est vide. `link` est `wifi` ou
  `wired` ; `storage`, là où le fichier a été écrit, `internal` ou `card`. L'un ou
  l'autre est omis quand le client ne le connaît pas, ou quand il a changé pendant
  le téléchargement.
- `bars`, facultatif, avec `wifi` seulement : la force du signal, de 0 à 3, la
  médiane des téléchargements du groupe.
- `downloads` : combien, 1 ou plus. `rate` : la médiane de leurs débits, chacun
  étant ses octets divisés par sa durée, en octets par seconde. Un client MUST
  l'arrondir à deux chiffres significatifs, la moitié vers le haut (9 437 184
  donne `9400000`). [L-5.10-61] D'un nombre pair de valeurs, la médiane est la
  plus basse des deux du milieu.
- `slowed_by` : combien d'entre eux chaque cause a ralentis, sans les causes qui
  n'en ont ralenti aucun :

  | Cause | Le téléchargement était en train |
  |---|---|
  | `network` | d'attendre des octets, et le serveur n'a rien dit de lui-même |
  | `limited`, `busy`, `cold` | d'attendre des octets, et le serveur a dit ce mot (§ 6.7) |
  | `processing` | de déchiffrer, de décompresser ou de vérifier |
  | `storage` | d'écrire |

  Un client MUST ne compter une cause pour un téléchargement que quand elle a pris
  70 % de sa durée, ou plus : une seule cause alors, ou aucune. [L-5.10-62] Un
  téléchargement qu'aucune n'explique n'est que dans `downloads`, si bien que la
  somme des causes peut être inférieure, jamais supérieure.
- *Des mots à venir.* Une version ultérieure ajoute des liaisons, des stockages et
  des causes. Un serveur MUST omettre une cause qu'il ne connaît pas, et un groupe
  dont il ne connaît pas le `link` ou le `storage`, et prendre le reste du
  document. [L-5.10-63] Ce qu'un client relit se lit de la même façon.
- *Son historique.* Un historique MUST NOT contenir `transfers` : d'un document au
  suivant, il dirait les jours des téléchargements. [L-5.10-64]

Elle ne nomme aucun jeu, aucun fichier, aucun réseau ni aucun jour, et un client la
montre à son utilisateur telle qu'elle serait envoyée. Vecteurs de test :
`vectors/transfers.json`.

**Classements.** Avec `rankings`, un serveur donne à ses utilisateurs des listes
de ses jeux, comme des sections (§ 6.5) dont le `kind` dit ce qui a été
compté :

| `kind` | Dans l'ordre | Ce qu'il lit |
|---|---|---|
| `most-played` | Des comptes qui ont joué au jeu 30 minutes ou plus sur la période. | `play` |
| `rising` | Combien de comptes de plus l'ont fait que sur la période précédente, de même longueur ; un jeu qui n'a pas monté n'y est pas. Seule une console dont le document couvre chaque semaine des deux, et aucune en partie, est comptée. | `play` |
| `most-installed` | Des comptes qui ont le jeu installé (sa `base`), le jour du comptage. | `apps` |
| `most-downloaded` | Des comptes qui ont téléchargé le jeu sur la période, par les appareils pour lesquels `downloads` est aussi en vigueur. | L'activité (§ 5.8) |

Un serveur donne celles qu'il veut. Une personne qui a refusé une section n'est
laissée hors que des listes qui la lisent. Une version ultérieure ajoute des
sortes qui lisent ces mêmes choses ; une sorte qui en lirait une autre a besoin
d'un usage à elle, puisque personne ne l'a acceptée ici.

- *Ce qu'il lit.* Pour `rankings`, un serveur MUST ne rien lire d'un document
  hormis `play` et `apps`, et quand c'est le seul des quatre usages en vigueur,
  ne garder aucune autre section. [L-5.10-44] Un client dont l'utilisateur n'a
  accepté que celui-là MUST n'envoyer aucune autre section. [L-5.10-45] Un
  serveur qui propose `rankings` veut l'une de ces deux au moins.
- *Combien de comptes.* Un jeu n'est dans une liste que quand assez de comptes
  comptent pour lui : moins il y en a, plus il est facile de deviner qui. Le
  propriétaire du serveur choisit combien, à partir de 1, ce qui convient à des
  personnes qui se connaissent ; 5 est une valeur par défaut raisonnable, et 10
  là où elles ne se connaissent pas. Un serveur qui propose `rankings` MUST
  donner ce nombre dans `limits.rankings_accounts`, [L-5.10-46] et MUST omettre
  de chaque liste un jeu qui en a moins (de la période elle-même, pour
  `rising`). [L-5.10-52]
- *Ce qu'on dit à son utilisateur.* Avant que son utilisateur accepte, un
  client MUST dire que chaque utilisateur du serveur voit ces listes, et ce que
  signifie ce nombre : qu'un jeu a besoin d'autant de comptes ou, à 1 ou 2, que
  d'autres peuvent deviner qui joue. [L-5.10-58] Une limite absente MUST être
  lue comme 1, jamais comme un nombre plus sûr. [L-5.10-47]
- *Un nombre plus bas est un autre accord.* Tant que le `rankings_accounts`
  d'un document est au-dessus du nombre propre au serveur, `rankings` MUST NOT
  être en vigueur pour lui, avec ce qui s'ensuit pour un usage qui ne l'est pas.
  [L-5.10-49] Un client qui lit un nombre inférieur à celui qu'on a dit à son
  utilisateur MUST redemander, pour cela seul, et laisser l'usage hors de ce
  qu'il envoie jusqu'à ce qu'il réponde. [L-5.10-50] Un nombre plus élevé ne
  demande rien.
- *Des comptes, pas des minutes.* Un compte MUST compter une fois pour un jeu,
  quels que soient ses consoles, ses apps et ses minutes : [L-5.10-51] les
  minutes de ses consoles sont additionnées, et quand deux apps d'une même
  console disent la même semaine d'un jeu, la plus grande est retenue. Un
  serveur qui sait que deux `title_id` sont des éditions d'un même jeu peut les
  compter comme un seul.
- *Ce qui n'est jamais dit.* Un serveur MUST NOT donner un nombre de comptes, un
  nombre de minutes, une hausse ni un nom avec un classement, pas dans son titre
  non plus. [L-5.10-53] Les jeux à égalité viennent dans l'ordre de leurs noms,
  qui ne dit rien des minutes.
- *Quand.* Une période est de 4 semaines ISO 8601 terminées, et la précédente
  est les 4 semaines d'avant. Un serveur MUST compter une fois par semaine au
  plus, [L-5.10-54] pour qu'aucune liste ne montre ce qu'une seule personne vient
  de changer ; mais il recompte, ou retire les listes, dès que son propriétaire
  relève le nombre. Il ne donne `most-downloaded` que quand il avait encore
  toute la période d'activité (`limits.activity_days`).
- *À qui.* Un serveur MUST ne donner un classement qu'à un jeton d'un compte
  actif, [L-5.10-55] jamais à un appelant sans jeton, même là où sa
  bibliothèque est publique. Ce que l'appelant ne peut pas voir est omis comme
  partout (§ 5.6), et une liste contient de 3 à 20 apps de la bibliothèque du
  serveur, telle qu'elle est donnée ; avec moins, elle n'est pas donnée.
- *Arrêter.* Ce qu'une personne arrête n'est pas dans le comptage suivant, une
  semaine plus tard au plus ; les listes déjà faites ne nomment personne, et un
  client le dit. Quand le propriétaire désactive l'usage, les listes MUST
  disparaître immédiatement. [L-5.10-56]
- Une section tirée de la télémétrie ou de l'activité des comptes, quel que soit
  son `kind`, et aussi sans `kind`, MUST suivre tout ceci. [L-5.10-57] Une
  section qui ne vient de personne, comme le choix propre du propriétaire ou les
  derniers jeux ajoutés, n'en a pas besoin.

Vecteurs de test : `rankings` de `vectors/telemetry.json`.

Aucun événement ne parle de la télémétrie, et elle n'est pas dans l'activité du
compte.

### 5.11 Suspension

Qui fait tourner un serveur peut suspendre un accès et lever la suspension plus
tard : un compte entier (`state` `frozen`, § 5.7), ou, par les moyens propres
du serveur, un seul de ses appareils. Les deux se lisent de la même façon sur
le réseau : la poignée de main donne `account.state` `frozen`, et une route qui
a besoin de l'accès répond `403` `account_frozen`. Un appareil perdu ou donné
est révoqué, non suspendu.

**Ce que cela dit.** La poignée de main d'un jeton suspendu, et le compte au
§ 5.7, peuvent donner `suspension` :

```json
{"of": "device", "reason": "Back after the holidays.", "language": "en",
 "until": "2026-12-07T00:00:00Z"}
```

- `of` : `account` ou `device`, ce qui est suspendu. Un client lit une valeur
  qu'il ne connaît pas comme `account`.
- `reason`, facultatif : ce que la personne qui fait tourner le serveur a écrit
  pour la personne suspendue ; `language`, facultatif, la langue dans laquelle
  elle l'a écrit.
- `until`, facultatif : quand le serveur lèvera la suspension de lui-même. Un
  client le montre comme une date, et lit la poignée de main pour savoir si elle
  a été levée : l'horloge d'une console peut être fausse.

Les règles :

- Un serveur MUST ne donner `suspension` qu'à un jeton dont il suspend l'accès,
  et dans l'API d'administration (§ 5.7). [L-5.11-1]
- Un serveur MUST ne mettre dans `reason` que ce que son opérateur a écrit pour
  être lu par cette personne : jamais une note privée, une ligne de journal, le
  nom d'une autre personne ou une adresse. [L-5.11-2]
- `reason` est un texte brut d'au plus 512 octets d'UTF-8, avec le saut de ligne
  pour seul caractère de contrôle : un serveur MUST en refuser un autre avec
  `400`. [L-5.11-3]
- Un serveur qui donne un `until` MUST lever la suspension à cet instant.
  [L-5.11-4]
- Un client SHOULD montrer la raison, comme les mots du serveur et non les
  siens. [L-5.11-5] Il MUST la montrer en texte brut, borné, et n'ouvrir aucune
  adresse qu'elle contient sans que son utilisateur le demande. [L-5.11-6]
- Un serveur SHOULD aussi donner la raison comme `detail` de ses erreurs
  `account_frozen`, pour un client antérieur à `suspension`. [L-5.11-7]

**Les messages restent ouverts.** Une personne suspendue peut encore avoir à
demander pourquoi, ou à répondre. Un serveur qui a des messages (§ 5.9) SHOULD
les garder ouverts à un jeton suspendu qui détient la portée `messages`, sauf si
son opérateur les a fermés pour cette suspension. [L-5.11-8] Alors
`features.messages` est au-dessus de 0 dans sa poignée de main, avec les limites
des messages, et les routes du compte au § 5.9 répondent comme pour un compte
actif, limites comprises.

- Un serveur MUST n'ouvrir à un jeton suspendu rien d'autre que la poignée de
  main, la déconnexion (§ 5.8) et, là où il les garde ouverts, les messages du
  compte : toutes les autres fonctionnalités restent à 0, les routes
  d'administration du compte d'un administrateur et le flux d'événements
  compris. [L-5.11-9]
- Un serveur MUST traiter, dans ses messages, un jeton suspendu comme un jeton
  sans la portée `library`, et omettre tous les boutons sauf `answer` et `link`.
  [L-5.11-10]

Un client propose les messages d'un accès suspendu quand `features.messages` le
dit. Il n'a pas de flux d'événements : il les lit quand son utilisateur les
ouvre.

**S'appairer de nouveau.** La suspension d'un appareil retient sa clé.

- Un serveur MUST NOT appairer un appareil dont la clé est celle d'un appareil
  suspendu, ni par une approbation ni par une invitation, quel que soit le
  compte, tant que dure la suspension, même après que cet appareil s'est
  déconnecté. [L-5.11-11] Il répond à l'approbation par `409` `conflict` au
  § 5.7, et à l'appairage par invitation par `403` `account_frozen`.
- Une clé prouve seulement qu'un appareil l'a gardée : une app dont on a effacé
  les données, ou une app modifiée, en fait une autre. La page d'approbation
  d'un serveur SHOULD avertir qui approuve un appairage que le compte choisi est
  suspendu, ou a un appareil suspendu. [L-5.11-12]

Lever une suspension rend au jeton ce qu'il avait, et rien de plus : le client
relit la poignée de main. Un serveur MUST effacer `suspension`, avec sa raison,
quand il la lève. [L-5.11-13]

### 5.12 Services

Un **service** est une famille que le propriétaire d'un serveur propose à côté
du catalogue, et que l'utilisateur d'une app active et désactive, serveur par
serveur : ce qu'une console garde sur le serveur ou lui dit, et ce que le
serveur dit à la personne. Le catalogue (bibliothèque, titres, homebrews,
demandes, file) n'en est pas un. Un service porte le nom de sa famille :

| Service | Activé par son utilisateur | Niveaux qu'un serveur peut fixer | Fermé aux nouveaux |
|---|---|---|---|
| `app_backups` (§ 9.5) | avant la première sauvegarde (`L-9.5-12`) | facultatif, proposé, exigé | `limits.app_backups_new` |
| `saves` (§ 9) | avant que l'app envoie sa première sauvegarde | facultatif, proposé, exigé | `limits.saves_new` |
| `telemetry` (§ 5.10) | par l'accord (`L-5.10-6`) | ceux de ses choix, dans `asks.telemetry` : il n'est jamais nommé dans `asks.services` | `uses` vide (`L-5.10-5`) |
| `messages` (§ 5.9) | actif dès l'appairage ; son utilisateur peut le désactiver | facultatif | |
| `groups` (§ 28) | avant le premier échange (`L-28-3`) | facultatif, proposé | `limits.groups_new` |

Une version ultérieure ajoute des services, chacun avec ses niveaux. Un serveur
a chacun à un seul **niveau**, le même pour tous les comptes :

| Niveau | Comment il est dit | Ce que cela veut dire |
|---|---|---|
| désactivé | la famille à 0 (§ 4.2) | non proposé ; un droit qui manque à un compte fait de même pour lui seul |
| facultatif | dans aucune des listes ci-dessous | comme était chaque service avant la présente section |
| proposé | dans `asks.services.proposed` | l'app peut le montrer comme choisi, en disant que le serveur le propose |
| exigé | dans `asks.services.required` | un appareil qui le propose ne s'appaire pas sans lui |

```json
"asks": {"services": {"required": ["app_backups"], "proposed": ["saves"]}}
```

- Un serveur MUST NOT nommer un service dans `required` ou `proposed` sans que
  son propriétaire l'ait réglé ainsi, qu'il le propose et en prenne de nouveaux,
  et que le tableau admette ce niveau pour lui ; aucun n'est dans les deux.
  [L-5.12-1] Un serveur SHOULD laisser son propriétaire désactiver chaque
  service et en fixer le niveau. [L-5.12-2]

**Ce que fait un client.** Une app propose un service quand elle l'a et demande
sa portée (§ 5.2).

- Un client MUST NOT commencer à envoyer pour `saves`, `app_backups` ou
  `groups` avant un acte de son utilisateur pour ce serveur, que le service soit
  proposé ou exigé. [L-5.12-3]
- Il MUST laisser son utilisateur désactiver chaque service aussi facilement
  qu'il l'a activé, pour ce serveur seul, les autres continuant. [L-5.12-4] Un
  accord vaut pour un serveur, une app et un service : en accepter un MUST NOT
  être tenu pour en accepter un autre. [L-5.12-5]
- **Proposé.** Il peut montrer la ligne d'un service proposé comme faite, en
  disant que le serveur le propose ; l'acte qui ferme l'écran l'active, et
  refuser est aussi facile. Un client saute, dans `proposed`, un nom qu'il ne
  connaît pas.
- **Exigé, avant l'appairage.** Un client qui lit dans `required` un service
  qu'il propose MUST interroger son utilisateur avant de demander un code, sur
  un écran qui nomme le serveur et dit que refuser, c'est ne pas l'utiliser.
  [L-5.12-6] Quand il refuse, le client MUST NOT demander de code. [L-5.12-13]
  Un même écran peut demander cela et ce que le § 5.10 exige. Un service exigé
  que l'app ne propose pas n'est pas demandé et n'est pas un refus. Un client
  qui lit dans `required` un nom qu'il ne connaît pas, ou un nom qui n'admet pas
  d'exigence dans le tableau qu'il connaît, MUST NOT s'appairer, et dit que
  l'app est plus ancienne que ce que ce serveur demande. [L-5.12-7]
- `agreed_services`, dans la demande d'appairage (§ 5.2) : les services exigés
  que son utilisateur a acceptés. Un client MUST ne l'envoyer qu'à un serveur
  qui exige un service qu'il propose, et seulement après cet acte. [L-5.12-8] Un
  serveur MUST répondre `403` `agreement_required`, avec `asks`, et ne donner
  aucun code, à une demande d'appairage dont les `scopes` nomment un service
  exigé qui manque à son `agreed_services`, celle d'une invitation aussi.
  [L-5.12-9] Sa page d'approbation montre `agreed_services` à qui approuve.
- **Une exigence porte sur l'appairage.** Un serveur ne peut pas savoir ce
  qu'une console a activé, et MUST NOT retenir un appareil appairé pour un
  service (comme le § 5.10 en retient un pour la télémétrie). [L-5.12-10] Pour
  un appareil appairé avant qu'un service ne devienne exigé, c'est un service
  proposé.
- **Arrêter ce qui est exigé.** Un client dont l'utilisateur désactive un
  service qu'il a accepté à l'appairage, et que le serveur exige encore, MUST
  dire d'abord que ce serveur l'exige et que l'app n'utilisera plus le serveur.
  [L-5.12-11] Une fois désactivé, il MUST ne rien appeler de ce serveur sauf la
  poignée de main, le § 5.8, le § 5.10 et les routes qui effacent ce que le
  service gardait, jusqu'à ce qu'on le réactive. [L-5.12-12]

Un client plus ancien lit `asks.services` comme un membre ultérieur
(`L-5.10-71`) : il s'appaire avec un serveur qui ne fait que proposer, et pas
avec un serveur qui exige un service ; un client qui ne lit pas du tout `asks`
reçoit `403` quand il demande la portée d'un service exigé. Un serveur plus
ancien ne nomme aucun service : chacun est facultatif. Vecteurs de test :
`services` dans `vectors/asks.json`.

**Ce qu'une app peut encore désactiver.** D'autres familles ont aussi une face
sur un appareil. Ce ne sont pas des services au sens ci-dessus : un serveur ne
leur fixe aucun niveau, aucune n'est jamais nommée dans `asks.services`, et
l'appairage ne demande rien à leur sujet.

| Ce que l'utilisateur désactive | Familles |
|---|---|
| Les jeux | `library`, `changes` |
| Les fiches des jeux et leurs images | `titles` |
| Les homebrews | `homebrew` |
| Les codes de triche | `cheats` |
| Les demandes | `requests` |
| Les jeux laissés à cette console | `pickups` |
| Les souhaits et les suivis | `sync` |
| Les classements | `sections` |
| Les miroirs et les consoles proches | `peers` |
| Continuer sans le serveur | `offline` |
| Les compagnons du serveur | `companions` |

- Une app qui en a une SHOULD laisser son utilisateur la désactiver pour ce
  serveur seul, et la réactiver aussi facilement. [L-5.12-14] Chacune est active
  dès l'appairage ; ce qu'une section demande à son utilisateur avant le premier
  usage vaut toujours (§ 19.4, § 20.1, § 27.5).
- Tant qu'une est désactivée, l'app SHOULD n'appeler aucune de ses routes sur ce
  serveur, et n'en montrer aucune de ses entrées. [L-5.12-15] Pour `pickups`,
  elle dit d'abord qu'elle n'en accepte aucun (§ 23.1).
- En désactiver une SHOULD ne rien effacer sur l'appareil, pour que la
  réactiver suffise. [L-5.12-16]

Ce qu'un serveur impose, comme sa file (§ 25), et ce qui n'a pas de face sur un
appareil n'ont pas d'interrupteur.

## 6. Bibliothèque (fonctionnalité `library`)

Un serveur MAY ne proposer aucune bibliothèque : il garde des sauvegardes, sert
des homebrews ou fait le relais entre les appareils d'une personne, et ne
détient aucun jeu. Son `features.library` vaut alors 0 pour chaque appelant, et
il est conforme comme un autre (§ 17).

- Un tel serveur MUST donner 0 dans `features` à `changes` et à `sections`
  aussi, qui sont des parties de la bibliothèque, [L-6-1] et MUST répondre `404`
  `not_found` sur les routes des § 6.2 à § 6.5, jamais `401` ni `403` à un jeton
  qu'il accepte. [L-6-2] Un client antérieur à ce paragraphe voit ainsi ce qui
  est absent, et aucun accès perdu.
- Il MUST NOT retirer à un compte la portée `library` pour cette raison :
  [L-6-3] la portée couvre les homebrews et le reste du catalogue (§ 4.2), et
  dit à un client que le compte n'y est pour rien.
- Les fichiers que nomme une autre famille, comme les paquets d'un homebrew,
  MUST être toujours servis comme le dit le § 6.6. [L-6-4]

Pour un client, `features.library` à 0 pour un appelant dont les
`account.scopes` contiennent `library` dit que ce serveur n'a pas de
bibliothèque. Sans cette portée, ce compte ne peut pas en lire une, et un compte
gelé ne lit rien (§ 5.11).

- Un client MUST NOT présenter un serveur sans bibliothèque comme une erreur, ni
  comme une limite posée au compte. [L-6-5]
- Il SHOULD ne montrer aucun jeu pour ce serveur, plutôt qu'une liste vide.
  [L-6-6]
- Il MUST NOT rien effacer de l'appareil pour cette raison : les jeux installés,
  le serveur avec son jeton et sa clé épinglée, et ce que son utilisateur a
  choisi pour lui restent tous. [L-6-7]

### 6.1 App

Une app est un paquet installable : un jeu de base, une mise à jour ou un
contenu additionnel.

```json
{"id": "a_9Qx2…",
 "platform": "switch",
 "title_id": "0100ABCD00010000",
 "app_id": "0100ABCD00010800",
 "type": "update",
 "version_code": 196608,
 "version_name": "1.3.0",
 "name": "Frostline Tales",
 "size": 734003200,
 "installed_size": 1073741824,
 "min_system": {"version": "18.1.0", "exact": true},
 "consoles": ["switch2"],
 "format": "nsz",
 "sha256": "3a7bd3e2…",
 "atlas": "Q900001",
 "added": "2026-10-28T19:02:11Z",
 "file": "<base>/v1/files/f_Zk…"}
```

- `id` : opaque, stable tant que le fichier ne change pas.
- `platform` : la plateforme à laquelle elle est destinée (§ 4.3).
- `title_id` : l'identifiant du jeu ; `app_id` : l'identifiant de ce
  paquet, le même que `title_id` là où la plateforme n'en a pas d'autre. Ce
  sont deux chaînes opaques de 1 à 128 lettres, chiffres, `.`, `_` et `-`,
  comparées à l'identique (casse comprise), dont le profil de la plateforme
  donne la forme (annexe A). Un identifiant n'est unique qu'au sein de sa
  plateforme. `changes` n'est jamais un identifiant de titre (§ 7.3).
- `type` : un mot en minuscules tiré de la liste du profil. `base` (un jeu),
  `update` (une version plus récente d'un jeu, dans un paquet à part) et
  `dlc` (un contenu additionnel) ont le même sens sur toutes les plateformes
  qui les connaissent.
- `version_code` : un entier, tel que le profil le dérive ; les clients
  comparent des entiers, jamais du texte. `version_name`, facultatif, est la
  version lisible par les personnes (`1.3.0`), jamais comparée. Vecteurs de
  test : `vectors/version-codes.json`.
- `size` : en octets, un entier de la plage d'I-JSON (§ 2.3 : 8 Pio au
  plus). `installed_size`, facultatif :
  les octets qu'occupe l'app une fois installée, quand le serveur les
  connaît (ceux d'un `nsz`, décompressé), qu'un client compare à son espace
  libre (§ 6.3).
- `format` : un mot en minuscules tiré de la liste des formats de paquet du
  profil. Un client MUST NOT installer une app dont il ne connaît pas le
  `format` : un serveur plus récent que le client, ou un profil qui s'est
  enrichi, peut en lister un. [L-6.1-3]
- `requires`, facultatif : ce que l'appareil doit fournir pour installer et
  faire tourner l'app, un tableau d'au plus 8 jetons en minuscules
  (`^[a-z0-9][a-z0-9-]{0,31}$`), chacun au plus une fois. Le profil liste ses
  jetons et ce que chacun signifie (annexe A) ; une app qui n'en a aucun
  n'a besoin de rien au-delà de son `format`. Ce n'est pas le `requires` d'un
  homebrew (§ 8.7), qui est un objet. Un client MUST NOT installer une app
  qui porte un jeton qu'il ne connaît pas ou ne peut pas satisfaire.
  [L-6.1-4] Il MAY quand même la lister, comme indisponible, en disant
  pourquoi (le format, le jeton) : la cacher laisse l'utilisateur se demander
  où est passé le jeu.
- `includes`, facultatif : les versions du même jeu que ce paquet contient
  déjà, un tableau d'au plus 16 `{app_id, version_code}` (un `app_id` comme
  ci-dessus, un `version_code` comme ci-dessus), comme un jeu de base stocké
  avec sa mise à jour fusionnée. Une fois l'app installée, l'appareil a aussi
  ces versions : un serveur les compte comme installées (§ 6.3), et un client
  MUST NOT installer une app de type `update` qu'une app installée
  `includes` à un `version_code` égal à celui de la mise à jour ou supérieur.
  [L-6.1-5] Vecteurs de test : `vectors/app-requires.json`.
- `min_system`, facultatif : la plus ancienne version du système que le paquet
  demande à l'appareil, `{"version": "18.1.0", "exact": true}`. `version` est
  une version à points (§ 8.7) dans la numérotation propre au profil
  (annexe A), et `exact` un booléen : `true` quand le paquet lui-même
  l'énonce, `false` quand c'est un plancher que le serveur a calculé (un
  système plus ancien ne peut pas faire tourner le paquet, un plus récent
  peut ne pas le pouvoir non plus). C'est un avertissement qui vient avant le
  téléchargement, jamais un jeton `requires` : un client ancien refuse une app
  qui a un jeton qu'il ne connaît pas (`L-6.1-4`), alors qu'il ignore un champ
  qu'il ne connaît pas (`L-3.2-2`), si bien que le champ ne coûte rien aux
  clients qui le précèdent. Un serveur MUST NOT donner la version du système
  comme un jeton `requires`. [L-6.1-6] Il MUST ne donner `exact: true` que pour
  une version que le paquet énonce. [L-6.1-7] Un client qui lit la version du
  système de l'appareil, et la trouve inférieure à `version`, MUST le dire
  avant de télécharger le paquet, avec les deux versions. [L-6.1-8] Il MAY
  alors refuser le paquet quand `exact` vaut `true` ou laisser le choix à
  l'utilisateur, et il MUST NOT le refuser pour un `exact: false` seul.
  [L-6.1-9] Un client qui ne sait pas lire la version de l'appareil, ou ne
  connaît pas la numérotation du profil, ne dit rien et installe comme il le
  ferait sans le champ. Vecteurs de test : `vectors/min-system.json`.
- `consoles`, facultatif : là où le profil nomme plusieurs consoles d'une même
  plateforme (annexe A : `switch1` et `switch2`), celles pour lesquelles le
  paquet est fait, en tableau de 1 à 8 mots en minuscules
  (`^[a-z0-9][a-z0-9-]{0,31}$`), chacun une seule fois. Comme `min_system`,
  c'est un avertissement avant le téléchargement, qui ne coûte rien aux clients
  qui le précèdent. Ce n'est pas `arch` (§ 8.2) : un paquet sans `arch` tourne
  partout, un paquet sans `consoles` ne dit rien.
  - Un serveur MUST ne le donner que quand le paquet lui-même l'énonce, comme
    le dit le profil, ou, pour le paquet d'un homebrew, quand son éditeur le
    fait (§ 8.2, `L-8.2-14`) ; jamais d'après le nom d'un fichier, un identifiant
    ou une marque absente. [L-6.1-10] Il MUST NOT le donner sur une plateforme dont le
    profil ne nomme aucune console. [L-6.1-11]
  - Un client MUST lire son absence comme « inconnu », jamais comme la première
    console de la plateforme, et installe alors comme il le ferait sans le
    champ. [L-6.1-12] Il MUST lire un nom bien formé qu'il ne connaît pas comme
    une autre console que la sienne, pas comme une erreur. [L-6.1-13]
  - Un client dont la console n'est pas listée MUST le dire avant de
    télécharger le paquet. [L-6.1-14] Il MAY alors le refuser, ou laisser le
    choix à son utilisateur. Celui qui ne sait pas reconnaître sa propre console
    ne dit rien.
  - Ce qu'énonce le fichier prévaut sur le champ : un client qui lit la console
    dans le fichier qu'il a reçu MUST s'y fier, et le dire avant d'installer
    quand ce n'est pas la sienne, quoi qu'ait dit `consoles`. [L-6.1-15]
    Vecteurs de test : `vectors/consoles.json`.
- `sha256` : celui du fichier tel qu'il est servi, en hexadécimal
  minuscule. Un serveur MUST le donner, après avoir haché le fichier avant
  de le lister. [L-6.1-1]
- `atlas`, facultatif : l'identifiant du jeu dans
  [Atlas](https://atlas.boreale.dev/), les données ouvertes sur les jeux de
  Boréale : son élément Wikidata, `Q` suivi de chiffres (`Q900001`), la clé
  du `links.json` d'Atlas, qui relie entre eux les identifiants d'un jeu sur
  chaque plateforme (un identifiant de titre Switch, un identifiant d'app
  Steam…). Un client MAY lire les données d'Atlas grâce à lui (la notoriété
  d'un jeu, des jeux similaires) ; les fichiers d'Atlas pour une
  plateforme sont indexés par les identifiants propres à cette plateforme,
  que donne `links.json`. C'est une indication sur le jeu, jamais son
  identité : un client MUST NOT installer ni apparier quoi que ce soit sur
  la seule foi d'`atlas`. [L-6.1-2] Atlas est une adresse externe (§ 7.1).
- `mirrors`, facultatif : d'autres adresses du même fichier, depuis
  lesquelles un client peut le lire (§ 19.2).
- `chunks`, facultatif : où se trouve l'index de morceaux du fichier, pour
  une mise à jour qui ne télécharge que ce qui a changé (§ 22).

**Variantes.** Un même jeu peut être proposé en plusieurs paquets qui
diffèrent par leur `format`, leur `requires` ou leur `consoles` : un paquet simple, et un
autre stocké avec une compression que l'appareil ne sait peut-être pas lire.
Des apps MAY partager un `app_id` et un `version_code` quand elles diffèrent
par l'un d'eux. Ce sont des apps distinctes, chacune
avec son `id`, sa `size`, son `sha256` et son `file`, et la bibliothèque
les liste toutes : le client choisit (annexe B.15). Deux apps de même
`app_id`, `version_code`, `format`, `requires` et `consoles` sont un seul
paquet listé deux fois.

### 6.2 Listage

`GET <base>/v1/apps?platform=&type=&format=&title_id=&q=&sort=&page_size=&cursor=` →

```json
{"schema": 1, "items": [App, …], "total": 4123, "next": "c_…"}
```

- `platform` l'emporte sur `Lantern-Platform` (§ 4.3) ; `type` et
  `title_id` MUST filtrer, et `q` garder les apps dont le `name` le
  contient, comparés comme le dit le § 2.3. [L-6.2-1] `q` fait 256 octets
  au plus.
- `format`, facultatif, est un mot de format (§ 6.1) et garde les apps de ce
  format : un serveur MUST filtrer par lui quand il est donné. Une valeur qui
  n'est le format d'aucune app donne une liste vide, jamais une erreur, pour
  qu'un client puisse demander un format qu'un serveur ne connaît pas.
  [L-6.2-7]
- `sort` : `name` (par défaut), selon le `name` comparé comme le dit le
  § 2.3 ; `added`, du plus récent au plus ancien ; ou `release`, du plus
  récent au plus ancien selon la date de sortie du titre de l'app, celles
  qui n'en ont pas en dernier. Les ex aequo MUST être départagés par `id`,
  comparé octet par octet, du plus petit au plus grand, pour que l'ordre
  soit stable. [L-6.2-2]
- `cursor` est opaque ; `next` vaut `null` sur la dernière page. Lire avec
  un curseur pendant que la bibliothèque change MUST ne sauter ni répéter
  aucune app. [L-6.2-3]
- Un curseur MUST donner `410` quand il a expiré (le client relit alors la
  liste depuis le début), et `400` quand le serveur ne l'a jamais donné, ou
  l'a donné pour un autre listage (ou `410`, quand le serveur ne sait pas le
  distinguer d'un curseur expiré). [L-6.2-4]
- `page_size` vaut au plus `limits.page_size` ; une valeur plus grande MUST
  être ramenée à cette limite. [L-6.2-5] Une valeur qui n'est pas un entier
  positif, ou un `q` de plus de 256 octets, MUST donner `400`. [L-6.2-6]
  Sans `page_size`, le serveur choisit, dans la limite de
  `limits.page_size`.
- `total`, facultatif, est le nombre d'éléments que contient le listage
  entier pour cet appelant et ces filtres, quand le serveur les compte.

### 6.3 Ce qui manque à l'appareil

`POST <base>/v1/apps/missing`, avec `Lantern-Platform` (ou `?platform=`) :
`400` sans.

```json
{"schema": 1,
 "installed": [{"app_id": "0100ABCD00010000", "version_code": 0},
               {"app_id": "0100ABCD00010800", "version_code": 131072}],
 "want": ["update", "dlc"],
 "formats": ["nsp", "nsz"],
 "satisfies": ["fs-compression"]}
```

→ un listage (§ 6.2), pour cette plateforme, qui MUST contenir exactement :
[L-6.3-1]

- avec `update` dans `want` : pour chaque jeu installé, sa mise à jour la
  plus récente dont le `version_code` est supérieur au plus élevé des
  `version_code` installés de ce jeu. Une mise à jour est une app de type
  `update`, ou, sur une plateforme dont le profil dit qu'un paquet plus
  récent remplace le jeu de base, une app de type `base` du même `app_id` ;
- avec `dlc` : les contenus additionnels des jeux installés qui ne sont pas
  installés ;
- avec `base` : les jeux qui ne sont pas installés ;

et, quand la requête porte `formats` ou `satisfies` (ci-dessous), seulement
les apps que l'appareil peut installer : celles dont le `format` est dans
`formats` et dont tous les `requires` sont dans `satisfies`. Le filtre
s'applique en dernier à ce que donnent les règles ci-dessus : il écarte des
apps, il ne choisit jamais une autre version à leur place.

Un serveur connaît le jeu d'une app installée par sa bibliothèque, ou par
la règle du profil quand il en a une. Paginé avec `cursor` dans la requête.

`installed` est toujours envoyé, et peut être vide (une console sur
laquelle rien n'est encore installé) ; `want` contient une ou plusieurs
des valeurs `base`, `update` et `dlc`. Un serveur MUST répondre `400` à un
`want` vide ou contenant une autre valeur, et à un `formats` ou un
`satisfies` qui n'est pas un tableau d'au plus 16 mots (ci-dessous) ; il
ignore un `app_id` installé qu'il ne connaît pas ; un `app_id` listé deux
fois compte pour son `version_code` le plus élevé. [L-6.3-2]

`formats` et `satisfies` sont facultatifs et disent ce que l'appareil peut
installer. `formats` est un tableau d'au plus 16 mots de format (§ 6.1) : les
formats qu'il lit. `satisfies` est un tableau d'au plus 16 jetons de
`requires` (§ 6.1) : ceux qu'il fournit. Quand l'un est présent, un serveur
MUST écarter du listage les apps dont le `format` n'est pas dans `formats`,
et les apps dont les `requires` ne sont pas tous dans `satisfies` ; une app
sans `requires` passe toujours le second test, et un tableau vide est
présent (`formats: []` écarte toutes les apps). [L-6.3-3] Quand l'un est
absent, ce filtre n'est pas appliqué : un client qui ne l'envoie pas reçoit
toutes les variantes. Un mot de `formats` a la forme d'un mot de format
(`^[a-z0-9]{1,16}$`), un mot de `satisfies` celle d'un jeton
(`^[a-z0-9][a-z0-9-]{0,31}$`) ; un mot qui ne l'a pas est mal formé (`400`,
ci-dessus), tandis qu'un mot ou un jeton qu'aucune app ne porte n'est pas
une erreur.

**Versions incluses.** Un `{app_id, version_code}` installé qui égale celui
d'une app, quelle que soit sa variante, installe aussi les `includes` de
cette app (§ 6.1) : un serveur MUST les traiter eux aussi comme installés,
pour toutes les règles ci-dessus, afin de ne jamais proposer une mise à jour
que l'appareil a déjà dans un jeu de base. [L-6.3-4]

**Espace libre.** C'est le client qui décide de ce qui tient, pas le
serveur : il compare son espace libre à l'`installed_size` de chaque app
(sa `size` quand il n'y en a pas), et dit lesquelles ne tiennent pas avant
de les télécharger. La requête ne porte pas l'espace libre de l'appareil.
Seul l'appareil connaît ses stockages (une carte, sa mémoire interne), ce
qu'une installation demande en plus du paquet, et ce que son utilisateur
s'apprête à supprimer ; et la réponse reste la même pour tous les
appareils d'une plateforme, ce qui la rend simple à calculer et à mettre
en cache.

### 6.4 Changements (fonctionnalité `changes`)

`GET <base>/v1/changes?since=<token>` → `{"schema":1, "added":[App…],
"removed":["a_…"], "since":"<next token>"}`, pour la plateforme que le
client a nommée, ou pour toutes les plateformes. Sans `since`, la route
MUST ne renvoyer aucune app, et le jeton courant. [L-6.4-1] Un jeton
`since` MUST donner `410` quand il est trop ancien pour le serveur (le
client relit alors toute la bibliothèque), et `400` quand le serveur ne l'a
jamais donné (ou `410`, comme pour un curseur, § 6.2). [L-6.4-2] Une
app dont le fichier a changé est une autre app (son `id` change, § 6.1) :
l'ancien identifiant figure dans `removed`, la nouvelle app dans `added`.
Avec `wait`, une requête attend que quelque chose change, et son document porte
les événements du § 18 (§ 18.3).

### 6.5 Sections (fonctionnalité `sections`)

`GET <base>/v1/sections` → `{"schema":1, "sections":[{"id":"new",
"title":"New", "apps":["a_…", …]}, …]}` : des rayons que le serveur
compose. Un client MAY les afficher à côté des siens. L'ordre des `apps` est
celui du rayon : un client qui le montre comme tel SHOULD le garder.
[L-6.5-1]

Une section peut aussi dire ce qu'elle est :

```json
{"id": "played", "title": "Most played", "kind": "most-played",
 "period": {"first_week": "2026-W48", "last_week": "2026-W51"}, "calculated": "2026-12-21",
 "apps": ["a_7Hn3Wc", "a_9Qx2Lm", "a_4Tb8Vd"]}
```

- `kind` : un mot en minuscules de 32 caractères au plus, lettres, chiffres et
  `-`. Ce texte définit les classements `most-played`, `rising`,
  `most-installed` et `most-downloaded` (§ 5.10), dont la première app est la
  première de la liste ; un client qui en connaît un peut l'afficher avec ses
  propres mots. Une version ultérieure ajoute des sortes : un client MUST
  traiter une section dont il ne connaît pas le `kind` comme une section qui
  n'en a pas, avec son `title`. [L-6.5-2]
- `period` : la première et la dernière semaine comptées, des semaines
  ISO 8601 (§ 5.10) ; `calculated` : le jour du comptage, en UTC.
- Un serveur MUST donner au plus une section de chacune de ces quatre sortes,
  avec de 3 à 20 apps, une par jeu, `calculated` et, sauf pour
  `most-installed`, `period`. [L-6.5-3]

### 6.6 Fichiers

`GET <file>` :

- MUST prendre en charge `Range` (`206` ; `416` avec
  `Content-Range: bytes */<size>`) et envoyer `Content-Length`,
  `Accept-Ranges: bytes` et un `ETag` fort. [L-6.6-1]
- MUST envoyer `Repr-Digest: sha-256=:<base64>:` (RFC 9530) sur chaque
  réponse, entière (`200`) ou partielle (`206`), et sur `HEAD` : l'empreinte
  du fichier entier, la même que le `sha256` de l'app. [L-6.6-2]
- Les octets servis MUST être ceux dont le document donne le SHA-256, de la
  taille qu'il donne, sans `Content-Encoding` (§ 2.1). [L-6.6-3]
- MUST honorer `If-Range` avec son `ETag` (RFC 9110 § 13.1.5) : la plage
  quand l'étiquette correspond, le fichier entier (`200`) sinon, pour qu'un
  client qui reprend un fichier qui a changé recommence depuis le début
  (annexe B.4). [L-6.6-6]
- Une requête de plusieurs plages MAY recevoir le fichier entier (`200`) ;
  un serveur MUST NOT répondre en `multipart/byteranges`, qu'aucun client
  de ce texte ne lit. [L-6.6-7] Une plage de suffixe (`bytes=-500`) est une
  plage comme une autre.
- L'identifiant dans le chemin est opaque et non énumérable. Il MAY
  expirer : le client relit alors l'app. Un identifiant inconnu ou expiré
  MUST donner `404` ou `410`. [L-6.6-4]
- Un serveur MAY proposer une forme décompressée d'un fichier compressé
  sous une entrée d'app distincte (avec ses propres `format`, `size` et
  `sha256`), jamais en silence.
- Un client MUST vérifier le SHA-256 de ce qu'il a téléchargé par rapport
  au `sha256` de l'app avant de l'installer, et le refuser s'ils diffèrent,
  sauf s'il installe morceau par morceau comme le dit le § 22.5. [L-6.6-5]

Il en va de même pour tout fichier vers lequel pointe le protocole : les
paquets de homebrews (§ 8), les sauvegardes (§ 9) et les lots de codes de
triche (§ 10).

### 6.7 Ce qui ralentit un fichier

Un téléchargement va à l'allure de son maillon le plus lent, et un client ne voit
que son propre côté. Quand le plus lent est le serveur, celui-ci peut le dire avec
les octets, dans l'en-tête `Lantern-Pace`, pour qu'un client ne dise pas pour rien à
son utilisateur de se rapprocher de son Wi-Fi :

```
Lantern-Pace: limited;on=account;for=12600
```

C'est un Item de la RFC 9651, un jeton de cette liste, celui qui pèse le plus quand
plusieurs sont vrais :

| Mot | Ce que dit le serveur |
|---|---|
| `limited` | Il n'envoie pas ces octets plus vite qu'une limite que son propriétaire a fixée. |
| `busy` | Il envoie autant qu'il peut, à plusieurs à la fois. |
| `cold` | Il n'a pas ces octets sous la main et va d'abord les chercher à un endroit plus lent. La fois suivante sera peut-être plus rapide. |

Avec `limited`, deux paramètres, tous deux facultatifs :

- `on` : `account` ou `device`, quand la limite est posée sur le compte de cet
  appelant, ou sur cet appareil qui est à lui. Sans lui, la limite est celle du
  serveur, ou le serveur ne le dit pas.
- `for` : dans combien de secondes la limite prend fin, de 1 à 604800 (une semaine).
  Sans lui, le serveur ne le dit pas, ou elle n'a pas de fin.

**Ce que fait un serveur.** Tout cela est facultatif, et un serveur plus ancien n'en
envoie rien.

- Un serveur qui retient ou retarde les octets d'un fichier SHOULD le dire sur le
  `200` ou le `206` qui les porte, et sur le `429` ou le `503` qui les fait attendre à
  un client. [L-6.7-1] Il s'en tient à ce qu'il sait quand la réponse commence. Un
  `HEAD`, qui ne porte pas d'octets, n'en a pas.
- Il MUST NOT envoyer un mot qui n'est pas vrai de ces octets, pour ce qu'il en sait :
  une limite qui n'est pas atteinte ne ralentit personne. [L-6.7-2]
- Une limite posée sur un compte, ou sur un de ses appareils, ne regarde que ce
  compte : un serveur MUST NOT la dire, ici ni nulle part ailleurs dans ce
  protocole, à un autre compte, à un appelant sans jeton, à un miroir ni à un pair.
  [L-6.7-3] Ses administrateurs, qui l'ont posée, la connaissent.
- Il MUST NOT en dire plus des autres par là : ni combien ils sont, ni qui, ni d'où
  viennent les octets. [L-6.7-4] Là où peu de personnes partagent un serveur, `busy`
  dit qu'une autre télécharge, et `cold` que personne n'a lu ce fichier récemment :
  son propriétaire peut préférer les omettre.
- Un serveur qui limite SHOULD ralentir les octets plutôt que les refuser, et en
  laisser toujours venir : un client prend une connexion qui reste muette pour une
  connexion perdue (annexe B.1). [L-6.7-5]
- Un miroir ou un pair MAY envoyer l'en-tête, à propos de lui seul, et MUST NOT
  donner `on` : il ne connaît aucun compte. [L-6.7-6]

**Ce que fait un client.**

- Un client MUST lire comme absent un en-tête qu'il ne peut pas lire, qui dépasse 256
  octets, ou dont il ne connaît pas le mot, et omettre un paramètre qu'il ne connaît
  pas ou dont la valeur est d'une autre forme. [L-6.7-7] L'absence ne dit rien, et
  surtout pas que le serveur est rapide.
- C'est une indication pour des personnes. Un client MUST NOT la prendre pour une
  erreur, ni vérifier moins, ni demander plus à la fois à cause d'elle. [L-6.7-8]
- Il l'affiche avec ses propres mots, dans la langue de son utilisateur, et seulement
  une fois qu'il a vu par lui-même que le téléchargement attend le serveur (annexe
  B.20).

Vecteurs de test : `pace` de `vectors/transfers.json`.

## 7. Titres (fonctionnalité `titles`)

Ce que le serveur sait d'un jeu, sur une plateforme : la fiche qu'un client
affiche à côté de ses apps. Lue avec la portée `library`.

### 7.1 Un titre

`GET <base>/v1/titles/{title_id}` →

```json
{"schema": 1, "platform": "switch", "title_id": "0100ABCD00010000",
 "language": "en", "name": "Frostline Tales",
 "publisher": "Fjord Works", "developer": "Fjord Works",
 "release": "2025-03-14", "updated": "2026-10-28T19:02:11Z",
 "atlas": "Q900001",
 "genres": ["adventure", "puzzle"], "tags": ["co-op", "winter"],
 "players": {"min": 1, "max": 4, "online": true, "online_max": 8},
 "ratings": [{"system": "PEGI", "rating": "7"}, {"system": "ESRB", "rating": "E10+"}],
 "languages": ["en", "fr", "ja"],
 "summary": "Guide a lantern-bearer across a frozen archipelago.",
 "description": "…",
 "icon": {"url": "<base>/v1/media/9f2c….jpg", "width": 256, "sha256": "9f2c…"},
 "banner": {…}, "screenshots": [{…}],
 "video": {"url": "https://video.example.org/frostline", "external": true}}
```

- `platform` et `title_id` : comme pour une app (§ 6.1). Un titre est
  propre à une plateforme : le même jeu sur deux plateformes a deux titres.
  Un titre de la bibliothèque MUST être servi pour sa plateforme, et un
  titre inconnu donner `404`. [L-7.1-1]
- `language` dit dans quelle langue sont `summary` et `description`, la
  meilleure dont dispose le serveur pour `Accept-Language` (§ 2.2).
- `atlas`, facultatif : l'identifiant Atlas du jeu (§ 6.1).
- `genres` : zéro ou plusieurs genres d'une liste fixe, `action`,
  `adventure`, `rpg`, `strategy`, `simulation`, `sports`, `racing`,
  `puzzle`, `platformer`, `shooter`, `fighting`, `music`, `party`,
  `education` et `other`. Une version ultérieure peut ajouter des genres :
  un client affiche un genre qu'il ne connaît pas comme `other`. `tags` sont
  des mots libres (32 au plus, de 64 octets chacun).
- `players` : `min` et `max` sur un même appareil ; `online`, si le jeu se
  joue en ligne, et `online_max`, combien de joueurs au plus.
- `ratings` : les classifications par âge, chaque `system` étant le nom
  court d'un organisme (`PEGI`, `ESRB`, `CERO`, `USK`, `ACB`, `CLASSIND`,
  `GRAC`…) et `rating` sa classification telle que cet organisme l'écrit
  (`7`, `E10+`, `A`). Les plafonds de classification les lisent (§ 5.6).
- `release` : la date de sortie du jeu ; `updated` : la date du dernier
  changement de cette fiche.
- `icon`, `banner`, `screenshots` (16 au plus) : des images. Une image sur
  l'origine du serveur SHOULD être adressée par son contenu et servie avec
  une longue durée de cache. [L-7.1-2] Une image ailleurs MUST être marquée
  `"external": true`. [L-7.1-3]
- `video` : une page ou une vidéo ailleurs, toujours `external`.
- Un client MUST NOT envoyer de jeton, ni aucun identifiant de connexion, à
  une adresse `external`. [L-7.1-4] Il SHOULD n'ouvrir une `video` que si
  l'utilisateur le demande. [L-7.1-5]

Ce qu'un serveur peut savoir en plus du jeu, par ses propres données ou par
des données ouvertes comme celles d'Atlas. Chaque champ est facultatif, et un
client qui n'en connaît pas un l'ignore (`L-3.2-2`) :

- `scores` (8 au plus) : ce qu'on a pensé du jeu, une entrée par source.
  `source` est le nom qu'une personne lit (32 caractères au plus), `by` vaut
  `critics` (la presse) ou `players` (une valeur qu'un client ne connaît pas
  désigne un autre public, montré sous le seul nom de la source), `score` un
  entier de 0 à 100 et `count`, facultatif, le nombre de critiques ou de votes
  dont il vient. Les notes de deux sources ne sont pas sur une même échelle :
  un client montre chacune avec sa source et n'en fait pas de moyenne.
- `popularity` : `score`, de 1 à 100, à quel point le jeu est connu, et
  `trend`, facultatif, de combien on l'a cherché en plus ou en moins
  dernièrement, en pourcentage (-100 au moins). Les deux comparent les jeux
  d'une même source du serveur ; ils servent à trier et à mettre en avant. Un
  serveur MAY ne pas signaler au § 7.3 un changement de `popularity` seule, ce
  qui évite qu'un chiffre quotidien fasse renvoyer toute la bibliothèque.
- `similar` (16 au plus) : le `title_id` de jeux proches de celui-ci, le plus
  proche d'abord. Un serveur MUST n'y lister que d'autres titres de la même
  plateforme qu'il sert à cet appelant, pour qu'un plafond de classification
  (§ 5.6) ou un partage cache un jeu ici aussi. [L-7.1-6]
- `also_on` (16 au plus) : les autres boutiques qui vendent le jeu. `store` est
  un mot en minuscules (`steam`, `ps`, `xbox`, `gog`, `epic`… ; un client
  montre celle qu'il ne connaît pas par son `name`), `name` le nom de la
  boutique pour une personne, et `url`, facultative, la page du jeu chez elle.
- `credits` (16 au plus) : de qui vient une partie de la fiche. `about` est le
  champ crédité (`summary`, `description`, `screenshots`, `scores`…), `source`
  le nom à montrer, `url`, facultative, la page d'où il vient, et `license`,
  facultatif, son identifiant SPDX. Un serveur MUST donner un crédit pour ce
  qu'il prend à une source dont les conditions en demandent un [L-7.1-7], et un
  client qui montre ce champ MUST montrer la source sur le même écran ou à un
  geste de là. [L-7.1-8]

L'`url` de `also_on` et de `credits` est une page `https` ailleurs : un client
la traite comme celle de `video` (`L-7.1-4`, `L-7.1-5`).

### 7.2 Plusieurs titres à la fois

`GET <base>/v1/titles?ids=<id>,<id>,…` (100 au plus, séparés par des
virgules) → `{"schema":1, "titles":[Title…], "unknown":["…"]}` : les titres
que le serveur a parmi ces identifiants, pour la plateforme que le client a
nommée (ou pour chaque plateforme qui a l'identifiant), et les identifiants
qu'il ne connaît pas. Un serveur MUST placer chaque identifiant demandé
dans l'une des deux listes, un identifiant demandé deux fois n'y figurant
qu'une fois, et répondre `400` à plus de 100 identifiants ou à aucun.
[L-7.2-1]

### 7.3 Changements

`GET <base>/v1/titles/changes?since=<token>` → `{"schema":1,
"titles":[Title…], "removed":[{"platform":"switch","title_id":"…"}],
"since":"<next token>", "more":false}` : les titres ajoutés ou modifiés, et
ceux supprimés, depuis le jeton ; un serveur MUST suivre pour eux les
règles du § 6.4, et de même pour ses jetons. [L-7.3-1] Un serveur MAY n'en
donner qu'une partie : `more` vaut alors `true`, et le client redemande
avec le nouveau `since`.

## 8. Homebrews (fonctionnalité `homebrew`)

Les homebrews que propose un serveur : des applications, des jeux, des
portages et des outils faits par leurs auteurs, lus avec la portée
`library`. Les mods (des fichiers qui modifient un jeu) sont hors du champ
de cette version.

### 8.1 Une entrée

`GET <base>/v1/homebrew/{id}` →

```json
{"schema": 1,
 "id": "org.example.frostline", "platform": "switch",
 "kind": "app", "name": "Frostline", "author": "Noor",
 "tags": ["journal", "night mode"], "version": "1.4.0", "build": 10400,
 "license": "MIT", "source": "https://code.example.org/noor/frostline",
 "language": "en", "summary": "A pocket journal for long nights.",
 "description": "…",
 "icon": {"url": "https://media.example.org/frostline/icon.jpg", "external": true},
 "screenshots": [],
 "requires": {"text": "Atmosphère 1.7 or later", "min": {"atmosphere": "1.7.0"}},
 "updated": "2026-10-29T08:00:00Z",
 "package": {"format": "zip", "file": "<base>/v1/files/f_…",
             "size": 482113, "installed_size": 471136,
             "sha256": "…", "manifest_sha256": "…",
             "manifest": [{"path": "/switch/org.example.frostline/frostline.nro",
                           "size": 471040, "sha256": "…"},
                          {"path": "/config/org.example.frostline/settings.ini",
                           "size": 96, "sha256": "…"}]},
 "signature": {"alg": "ed25519", "public_key": "<base64>", "value": "<base64>"}}
```

- `id` : stable, sous forme de DNS inversé, en minuscules
  (`org.example.frostline`) : celui de l'auteur, le même pour toutes les
  versions. Les identifiants sous `local.` sont propres à un serveur, pour
  un homebrew dont l'auteur n'en a pas donné ; ils ne sont stables que sur
  ce serveur. Un identifiant est unique au sein de sa plateforme.
- `system_id` : l'identifiant que la plateforme elle-même donne au logiciel
  installé, là où elle en a un (annexe A : un identifiant de titre Vita ou
  PS4, un identifiant de titre 3DS, un nom de paquet Android).
- `kind` : ce que c'est : `app`, `game` (un jeu à part entière), `port` (un
  jeu porté sur la plateforme, § 8.6), `emulator`, `tool`, `overlay`
  (affiché par-dessus d'autres logiciels), `sysmodule` (tourne en arrière-
  plan avec le système) ou `theme`. Un lecteur MUST lire un `kind` qu'il ne
  connaît pas, ou son absence, comme `app`. [L-8.1-1]
- `genres`, facultatif : zéro ou plusieurs des genres d'un titre (§ 7.1),
  de la même liste fixe, lus de la même façon (un genre qu'un lecteur ne
  connaît pas est `other`). Ils sont faits pour un `game` ou un `port` ; un
  autre `kind` MAY en avoir.
- `tags`, facultatif : des mots libres pour le reste, comme `video player`
  ou `file manager` (le § 13 les borne, comme ceux d'un titre).
- Un client construit ses rayons à partir de `kind` (Jeux, Portages,
  Émulateurs, Outils, Superpositions…) et, à l'intérieur, des sous-rayons à
  partir de `genres`. Une entrée n'a pas d'autre champ de rayon : la
  `category` d'un brouillon antérieur a disparu, et un serveur MUST NOT
  l'écrire. [L-8.1-2]
- `name`, `author`, `summary` et `description` (localisés, `language` comme
  pour un titre, § 7.1), `icon` et `screenshots` (des images, § 7.1).
- `license` : une expression de licence SPDX ; `source` : l'endroit où se
  trouve son code. `assets_license`, facultatif : la licence des
  ressources libres ou de remplacement qu'il embarque, quand elle diffère
  (SPDX, `LicenseRef-` permis).
- `version` est destiné aux personnes ; `build` est un entier qui croît à
  chaque version, celui que compare un client.
- `requires`, facultatif : ce dont l'appareil a besoin (§ 8.7) : `text`
  pour les personnes, les conditions qu'un client vérifie avant de proposer
  le paquet (`min` et `gpu`), et `homebrew`, les homebrews dont il a besoin
  (un environnement d'exécution, un chargeur, un greffon), chacun
  `{"id":…, "min_build":…}` de la même plateforme, qu'un client installe
  d'abord, ou dont il signale l'absence.
- `ratings`, facultatif : des classifications par âge, comme celles d'un
  titre (§ 7.1) ; les plafonds de classification les lisent (§ 5.6).
- `atlas`, facultatif : pour un `game` ou un `port`, l'identifiant Atlas du
  jeu (§ 6.1).
- `updated` : la date du dernier changement de cette entrée.
- `package` : le paquet (§ 8.2) ; `packages`, facultatif, d'autres paquets
  du même build pour d'autres architectures (§ 8.2) ; `console_packages`,
  facultatif, d'autres paquets du même build pour d'autres consoles (§ 8.2).
- `port`, pour un `kind` `port` seulement : ce que dit le § 8.6.
- Une entrée MUST être la même sur sa propre route que dans un listage, aux
  manifestes près, que le listage omet. [L-8.1-3] Un identifiant inconnu
  MUST donner `404`. [L-8.1-4]

### 8.2 Paquets et manifestes

Un paquet est un fichier, téléchargé comme celui d'une app (§ 6.6) :
`format`, `file`, `size`, `sha256` et `manifest_sha256` sont REQUIRED.
[L-8.2-1] `installed_size`, facultatif, est ce qu'il occupe une fois
installé (pour une archive, la somme des tailles de son manifeste). C'est
soit :

- **un fichier unique**, d'un des formats du profil : `path` dit où il va
  sur l'appareil (le profil dit où va un format) ; soit
- **une archive** (`zip`) avec un **manifeste** : chaque fichier qu'elle
  installe, son `path` sur l'appareil, sa `size` et son `sha256`, tous
  REQUIRED. [L-8.2-2] L'archive MUST contenir chacun d'eux sous son chemin
  sans le `/` initial, de cette taille et de ce SHA-256 ; tout le reste
  qu'elle contient est ignoré. [L-8.2-3]

Un fichier unique est un manifeste d'une seule entrée : son `path`, sa
`size` et son `sha256`. Là où le profil dit que l'installateur propre à la
plateforme installe un format, le paquet n'a pas de `path`, et son
manifeste est vide (`[]`).

Un `path` est absolu sur le stockage de l'appareil, tel que le profil le
fait correspondre : il commence par `/` ; ses parties sont séparées par
`/`, aucune n'est vide, `.` ou `..` ; il ne contient ni `\`, ni `:`, ni
`"`, ni caractère de contrôle, ni NUL ; une partie fait au plus 255
octets, le chemin 1024. Deux chemins d'un même manifeste ne sont jamais
identiques à la casse près, comparés comme le dit le § 2.3. Un serveur MUST NOT servir un manifeste qui
enfreint ces règles, ou dont des chemins se trouvent hors des racines du
profil pour les homebrews (annexe A). [L-8.2-4] Vecteurs de test :
`vectors/paths.json`.

`manifest_sha256` est le SHA-256, en hexadécimal minuscule, de la forme
canonique du manifeste : le tableau JSON de ses entrées triées par `path`
(en octets UTF-8), chaque entrée `{"path":…,"sha256":…,"size":…}` avec ses
clés dans cet ordre, sans espace, et les caractères non ASCII écrits tels
quels, en UTF-8. Un serveur MUST donner l'empreinte du manifeste qu'il
sert. [L-8.2-5] Un listage (§ 8.5) omet `manifest` et garde
`manifest_sha256` ; la route propre de l'entrée a les deux.

Sur une plateforme à plusieurs architectures (annexe A), un paquet MAY
porter `arch`, la liste de celles sur lesquelles il tourne : `aarch64`,
`armhf` (ARM 32 bits, virgule flottante matérielle), `x86`, `x86_64` ou
`riscv64` (RISC-V 64 bits) ; une version ultérieure peut en ajouter
d'autres, de 1 à 32 lettres minuscules, chiffres et `_`. Un nom qui n'a
pas cette forme enfreint ce texte. Un lecteur MUST traiter un nom bien
formé qu'il ne connaît pas comme n'étant pas sa propre architecture : il
n'installe jamais un paquet sur la seule foi de ce nom. [L-8.2-6] Un paquet
sans `arch` tourne sur toutes les architectures de sa plateforme (un
paquet pour un environnement d'exécution, comme un script ou du bytecode,
n'en a pas). Chaque paquet de `packages` MUST avoir un `arch`, et une
`signature` quand l'entrée est signée (§ 8.4). [L-8.2-7] Un client prend
un paquet dont l'`arch` liste la sienne, ou à défaut un paquet sans
`arch` ; il MUST ignorer les autres, et ne rien installer quand aucun ne
convient. [L-8.2-8] Sur une plateforme à une seule architecture (l'annexe A
le dit), un paquet MUST NOT porter `arch`. [L-8.2-9]

Sur une plateforme dont le profil nomme plusieurs consoles (annexe A), un
paquet MAY porter `consoles`, celles pour lesquelles il est fait, selon les
règles de celui d'une app (§ 6.1, `L-6.1-10` à `L-6.1-15`). Un serveur MUST ne
donner le `consoles` d'une archive que quand chaque programme qu'elle contient
énonce la même chose : un programme qui n'énonce rien, à côté d'un qui énonce,
laisse le champ absent. [L-8.2-10]

Un serveur MAY aussi donner `consoles` à un paquet dont aucun programme n'en
énonce, d'après ce que l'éditeur de ce fichier dit par ailleurs : un fichier
qu'un catalogue de homebrews liste pour la première Switch seule est
`["switch1"]`. Un serveur qui le fait MUST donner toutes les consoles pour
lesquelles l'éditeur liste ce même fichier, et aucune autre. [L-8.2-14] Un client
MAY lister à part les entrées qui n'ont aucun paquet pour sa console ; il MUST
NOT alors les cacher sans un moyen de les atteindre. [L-8.2-15]

Un auteur qui compile la même version pour
chaque console a une seule entrée : `package` contient un build, et
`console_packages` les autres, du même `build`.

- Chaque paquet de `console_packages` MUST avoir `consoles`, et une
  `signature` quand l'entrée est signée (§ 8.4), et aucune console ne peut être
  dans deux paquets d'une même entrée. [L-8.2-11] Un client qui précède ce
  champ installe `package` : un serveur SHOULD y mettre celui de la première
  console de la plateforme. [L-8.2-12]
- Un client qui connaît sa console MUST prendre, parmi `package` et
  `console_packages`, celui dont le `consoles` la liste, ou sinon `package`,
  avec l'avertissement de `L-6.1-14` quand son `consoles` en liste d'autres ; il
  ne prend jamais un paquet de `console_packages` qui ne liste pas sa console, à
  moins que son utilisateur ne demande celui-là. [L-8.2-13] Vecteurs de test :
  `vectors/consoles.json`.
- Ils ne sont pas dans `packages` : les clients qui précèdent ce texte y sautent
  un paquet sans `arch`, ou refusent une entrée à plusieurs paquets sur une
  plateforme à une seule architecture.

Un paquet MAY porter `mirrors`, comme une app (§ 19.2), et `chunks` (§ 22).

Là où le profil le dit (Android), un paquet porte aussi `signer_sha256` :
le SHA-256, en hexadécimal minuscule, du certificat qu'utilise la
signature propre à la plateforme pour ce paquet.

### 8.3 Installation

Un client MUST :

- refuser un paquet dont le téléchargement ne correspond pas à son
  `sha256`, ou un fichier d'une archive qui ne correspond pas à son entrée
  du manifeste ; [L-8.3-1]
- refuser un manifeste qui contient un chemin enfreignant le § 8.2, ou situé
  hors des racines du profil pour les homebrews (annexe A), et n'en rien
  installer ; [L-8.3-2]
- n'écrire que les chemins du manifeste, et seulement des fichiers : ne
  jamais suivre un lien qui en sort ; [L-8.3-3]
- n'écrire sans demander que sous les racines du profil qui n'exigent pas
  de consentement ; pour tout chemin ailleurs, montrer chacun de ces
  chemins à l'utilisateur et n'installer que s'il est d'accord ; [L-8.3-4]
- refuser une entrée dont le `system_id` est celui d'un logiciel qu'un
  autre `id` a installé, et n'en rien installer ; [L-8.3-5]
- conserver chaque manifeste installé, et ne désinstaller que d'après lui :
  supprimer ses fichiers, puis les dossiers qu'il a créés et qui restent
  vides, rien d'autre. Une mise à jour supprime les fichiers de l'ancien
  manifeste que le nouveau n'a plus. [L-8.3-6]

Un serveur MUST NOT servir deux entrées d'une même plateforme ayant le même
`system_id`. [L-8.3-7]

### 8.4 Signature

Un auteur MAY signer ses paquets avec ed25519 (RFC 8032). L'entrée porte
alors `signature` : `alg` (`ed25519`), `public_key` (les 32 octets de la
clé, en base64) et `value` (les 64 octets de la signature, en base64).

Les octets signés sont les octets UTF-8 de l'objet JSON

```text
{"build":<build>,"id":"<id>","manifest_sha256":"<hex>","platform":"<platform>","purpose":"lantern-homebrew-1","sha256":"<hex>"}
```

avec ces clés dans cet ordre, sans espace, `build` en décimal, et les
valeurs de l'entrée, `sha256` et `manifest_sha256` étant celles de
`package`. La forme de chaque valeur (§ 8.1, § 8.2, § 4.3) ne laisse rien à
échapper, si bien que les octets sont les mêmes pour tous ceux qui les
écrivent. Un paquet de `packages` ou de `console_packages` porte sa propre
`signature`, par la même clé, sur le même objet avec ses propres `sha256` et `manifest_sha256`.
Vecteurs de test : `vectors/homebrew-signatures.json`.

- Un serveur MAY servir une signature qu'on lui donne, telle qu'on la lui
  donne ; il ne signe pas à la place d'un auteur. Il SHOULD vérifier une
  signature avant de la servir. [L-8.4-1]
- Un client MUST vérifier la signature du paquet qu'il installe quand il y
  en a une, et refuser le paquet quand elle ne se vérifie pas. [L-8.4-2]
- Un vérificateur de signature Ed25519 (d'un homebrew ici, d'une requête au
  § 5.4) MUST d'abord décoder la clé publique et le R de la signature, et
  refuser la signature quand l'un d'eux ne se décode pas, n'est pas encodé
  de façon canonique (un y supérieur ou égal à p, ou x = 0 avec son bit de
  signe à 1), ou est l'un des 8 points d'ordre faible ([8]P est l'élément
  neutre), et quand S est supérieur ou égal à L ; alors seulement il
  vérifie l'équation. [L-8.4-4] Sans cela, une clé et un R d'ordre faible
  avec S = 0 passent l'équation sans cofacteur pour environ un message sur
  8, et n'importe qui peut contrefaire une signature. Vecteurs de test :
  `vectors/ed25519-refused.json`.
- À la première installation d'un `id`, le client épingle sa `public_key`
  (ou le fait qu'il n'en avait pas). Une version ultérieure signée par une
  autre clé, ou non signée après une version signée, MUST être refusée sauf
  si l'utilisateur accepte explicitement le changement, après que le client
  a affiché les empreintes courtes des deux clés (le SHA-256 des 32 octets,
  sous la forme du § 5.3). [L-8.4-3]
- Un serveur MUST NOT servir une signature que L-8.4-4 refuse. [L-8.4-5]

### 8.5 Routes

- `GET <base>/v1/homebrew?platform=&q=&kind=&genre=&page_size=&cursor=` →
  une page (§ 6.2) d'entrées, triées par nom : `{"schema":1,
  "items":[Entry…], "total":12, "next":null}`. `q` garde les entrées dont le
  nom le contient, sans tenir compte de la casse ; `kind`, celles de ce
  `kind` (tel qu'un lecteur le lit, § 8.1) ; `genre`, celles dont les
  `genres` le contiennent. Ces filtres MUST garder ces entrées et aucune
  autre. [L-8.5-1] Un `kind` ou un `genre` qui n'est pas un mot en
  minuscules (1 à 32 lettres, chiffres et `_`, commençant par une lettre)
  MUST donner `400` ; un que le serveur ne connaît pas, une page vide.
  [L-8.5-2]
- `GET <base>/v1/homebrew/{id}` → l'entrée (§ 8.1), avec ses manifestes.
- `POST <base>/v1/homebrew/updates`, avec une plateforme (§ 4.3) :
  `{"schema":1, "installed":[{"id":"org.example.frostline", "build":10300}]}`
  → une page qui MUST contenir les entrées de ces identifiants dont le
  `build` est supérieur à celui installé, et seulement celles-là, paginée
  avec `cursor` dans la requête, comme au § 6.3. [L-8.5-3]

### 8.6 Portages de jeux

Un portage (`kind` `port`) est un jeu porté sur la plateforme, comme un
portage du code source ou une recréation du moteur d'un jeu, qui peut
tourner sur les données de la copie que l'utilisateur possède du jeu
original. Un serveur MUST NOT servir ces données : le paquet d'un portage
contient le portage et, tout au plus, des ressources libres de diffusion,
et aucune route de cette famille ne sert un fichier que le portage
réclame à l'utilisateur. [L-8.6-1]

Une entrée de `kind` `port` a un objet `port` :

```json
"port": {
  "original": {"name": "Harbor Lights", "year": 1998, "developer": "Fjord Works",
               "stores": [{"store": "gog", "id": "1207658000",
                           "url": "https://store.example.org/harbor-lights"}]},
  "engine": {"name": "Lighthouse", "version": "2.1.0",
             "source": "https://code.example.org/lea/lighthouse"},
  "data_root": "/switch/harborlights/",
  "assets": "user_owned",
  "requires_data": [
    {"path": "data/HARBOR.PAK", "size": 214748364,
     "accept": [{"sha256": "…", "label": "1.0"}, {"sha256": "…", "md5": "…", "label": "1.1"}],
     "hint": "In the folder where the game is installed."},
    {"one_of": [[{"path": "music/THEME.OGG", "hint": "From the soundtrack edition."}],
                [{"path": "data/MUSIC.PAK", "hint": "Next to HARBOR.PAK."}]],
     "optional": true}]}
```

- `original` : le jeu qu'il porte : son `name` et, facultatifs, son `year`,
  son `developer`, les `stores` qui le vendent (chaque `store` un nom de
  boutique d'Atlas, son `id` dans celle-ci, et son `url`, externe : § 7.1)
  et son `title` (`{"platform", "title_id"}`) quand un serveur l'a sous
  forme d'app.
- `engine` : son `name` et, facultatifs, sa `version`, sa `source` et sa
  `license` quand elle diffère de celle de l'entrée.
- `assets` : d'où viennent les ressources du jeu : `included` (des
  ressources libres dans le paquet, sous `assets_license`), `demo_included`
  (les données d'une démo, libres de diffusion, dans le paquet),
  `free_external` (des données libres que l'utilisateur récupère ailleurs)
  ou `user_owned` (tirées de la propre copie de l'utilisateur). Un lecteur
  lit une valeur qu'il ne connaît pas comme `user_owned`.
- `data_root` : le dossier où le portage attend ses données, sous la forme
  d'un chemin absolu (§ 8.2) qui se termine par `/`. Il se trouve sous les
  zones du profil réservées aux données des portages (annexe A) ;
  l'utilisateur l'approuve une fois, à la première installation. Dès lors,
  le client peut y écrire les fichiers de données de l'utilisateur sans
  redemander ; les fichiers propres au portage suivent toujours les racines
  du manifeste (§ 8.3).
- `requires_data` : les fichiers que fournit l'utilisateur, chacun étant
  soit un fichier, soit un groupe :
  - un fichier : `path`, relatif à `data_root`, exact (casse comprise) :
    des parties séparées par `/`, comme le dit le § 8.2, mais sans le `/`
    initial, et sans lettre de lecteur ; `size`, facultatif, en octets ;
    `accept`, facultatif, les versions connues du fichier que le portage
    accepte, chacune avec un `label` et un ou plusieurs de `sha256`, `sha1`
    et `md5` (en hexadécimal minuscule) ; `hint`, que chaque fichier a, qui
    dit où l'utilisateur le trouve dans sa copie, localisé comme
    `description`, et qui ne pointe jamais vers un téléchargement du
    fichier ; et `optional`, `true` quand le portage tourne sans lui
    (`false` en son absence) ;
  - un groupe : `one_of`, deux listes de fichiers ou plus, dont une seule
    suffit, et `optional` comme pour un fichier.
- Un serveur MUST servir un objet de portage de ces formes, son
  `data_root` dans les zones du profil. [L-8.6-2]

Un client MUST :

- refuser un portage dont le `data_root` ou l'un des chemins de données
  enfreint ces règles, et n'en rien installer ; [L-8.6-3]
- avant de lancer le portage, vérifier que chaque fichier non facultatif
  est présent et, quand un `accept` les donne, que son SHA-256 est l'un
  d'eux (il MAY vérifier `sha1` et `md5` là où aucun `sha256` n'est donné) ;
  sinon, ne rien lancer, et montrer à l'utilisateur chaque fichier manquant
  ou inconnu avec son `hint` ; [L-8.6-4]
- ne jamais récupérer ces données sur le réseau : l'utilisateur les copie
  depuis sa propre copie, par les moyens dont dispose l'appareil. [L-8.6-5]

Les fichiers de données d'un portage ne figurent jamais dans son
manifeste : une mise à jour ou une désinstallation (§ 8.3) ne les supprime
ni ne les écrase jamais.

### 8.7 Exigences matérielles et logicielles

`requires` dit ce dont un appareil a besoin pour faire tourner une entrée :

```json
"requires": {"text": "glibc 2.30, OpenGL ES 2 or Vulkan, 1 GiB of memory, 640×480",
             "min": {"glibc": "2.30", "ram_mb": 1024, "screen": "640x480"},
             "gpu": ["gles2", "vulkan"],
             "homebrew": [{"id": "org.example.lanternlight-runtime", "min_build": 200}]}
```

- `text`, REQUIRED : les exigences, pour les personnes. [L-8.7-1]
- `min` : le minimum dont l'appareil doit disposer. Ses clés sont celles du
  profil (annexe A), comme `firmware`, sous forme de nombres pointés
  (`18.0.0`), et celles-ci, que tout profil peut utiliser :
  - `glibc` : la version de la bibliothèque C GNU, pointée (`2.30`) ;
  - `ram_mb` : la mémoire, un entier, en Mio (`1024`) ;
  - `screen` : la taille de l'écran en pixels, `<width>x<height>`
    (`640x480`) : la largeur et la hauteur de l'appareil sont chacune au
    moins celles-là.
- `gpu` : les interfaces graphiques que l'entrée sait utiliser, `gles2`,
  `gles3` (OpenGL ES 2 et 3), `gl` (OpenGL de bureau) et `vulkan` :
  l'appareil doit en proposer au moins une. Une version ultérieure peut
  ajouter des noms.
- `homebrew` : les homebrews dont elle a besoin (§ 8.1).

`min` et `gpu` sont des conditions. Un client MUST les vérifier avant de
proposer un paquet : [L-8.7-2]

- une condition qu'il sait lire et que l'appareil ne remplit pas : le
  client n'installe pas le paquet, et dit quelle condition échoue et
  pourquoi (`glibc 2.30 or later; this device has 2.28`) ;
- une condition qu'il ne sait pas lire (une clé ou un nom de `gpu` qu'il ne
  connaît pas, une valeur d'une autre forme, ou quelque chose qu'il ne peut
  pas apprendre de l'appareil) : le client propose quand même le paquet,
  avec un avertissement qui nomme la condition, et affiche `text` ;
- sinon il propose le paquet. Deux versions pointées se comparent partie
  par partie, comme des nombres, une partie absente valant `0`.

Vecteurs de test : `vectors/requires.json`. Une clé de `requires` que ce
texte ne liste pas est une condition qu'un client ne sait pas lire, sauf
celles propres à un éditeur (`x-<vendor>-`, § 3.3), qu'il ignore.

Un serveur ne fait que servir les conditions, telles que l'auteur de
l'entrée les a données : il MUST garder les clés qu'il ne connaît pas, et
ne jamais juger un appareil d'après elles ni filtrer un listage avec elles.
[L-8.7-3]

## 9. Sauvegardes (fonctionnalité `saves`, portée `saves`)

### 9.1 Les sauvegardes

`GET <base>/v1/saves?platform=&title_id=` → `{"schema":1,
"saves":[Save…]}`, qui MUST contenir les sauvegardes du compte lui-même, de
la plus récente à la plus ancienne pour chaque titre (l'ordre des titres
étant celui du serveur), une sauvegarde étant : [L-9.1-1]

```json
{"platform": "switch", "title_id": "0100ABCD00010000", "save_id": "s_03",
 "created": "2026-10-30T09:12:00Z", "size": 1052672, "sha256": "…",
 "kind": "account", "game_version_code": 196608, "profile": "Lea",
 "note": "Chapter 4", "device": "Lea's Switch"}
```

- `slot`, facultatif : lequel des dossiers de sauvegarde du titre il
  s'agit, quand un titre en a plusieurs (annexe A), tel que la plateforme
  le nomme (1 à 64 lettres, chiffres, `.`, `_` et `-`).
- `kind` : `account` (la sauvegarde d'un utilisateur), `device` (celle de
  l'appareil, partagée par ses utilisateurs), `bcat` (des données que le
  système a téléchargées pour le jeu), `cache`, ou `other`, selon la façon
  dont le profil fait correspondre les types propres à la plateforme. Une
  sauvegarde envoyée sans `kind` n'en a pas, et un lecteur la lit comme
  `other`.
- `game_version_code` : le `version_code` du jeu (§ 6.1) au moment de la
  sauvegarde, pour qu'un client SHOULD avertir avant de restaurer une
  sauvegarde sur un jeu plus ancien. [L-9.1-2]
- `profile` : le nom que l'utilisateur a donné au profil auquel appartient
  la sauvegarde, tel que l'appareil l'affiche. Jamais un identifiant
  matériel ou de compte.
- `device` : le nom de l'appareil appairé qui l'a envoyée (§ 5.2).
- `encryption`, seulement pour une sauvegarde chiffrée sur l'appareil : son
  schéma de chiffrement et son identifiant de clé (§ 9.4).
- L'archive est un zip dont le profil donne le contenu (annexe A) ; les
  octets d'une sauvegarde chiffrée sont ce zip, chiffré (§ 9.4).
- Le serveur garde au plus `limits.saves_kept_per_title` sauvegardes par
  titre, plateforme et compte, et supprime les plus anciennes au-delà, sauf
  ce que le § 9.6 lui fait garder.
- `GET` et `DELETE <base>/v1/saves/{title_id}/{save_id}` : l'archive, sous
  forme de fichier (§ 6.6), et sa suppression, qui MUST répondre `204`, la
  sauvegarde donnant ensuite `404`. [L-9.1-3]

Toute route qui écrit une sauvegarde exige une plateforme (§ 4.3).

**Fermé aux nouvelles.** Un propriétaire qui ne veut plus de nouvelles
sauvegardes peut fermer la famille au lieu de la désactiver, pour que les gens
gardent celles qu'ils ont : elle reste au-dessus de 0, et `limits.saves_new` vaut
`false` (absent, il vaut `true`). Un serveur qui dit `false` MUST répondre `403`
`forbidden` à une sauvegarde envoyée, en une requête ou en ouvrant un envoi, et
liste, donne et efface toujours celles qu'il a. [L-9.1-4] Un client MUST NOT en
envoyer une là ; il dit que le serveur n'en accepte plus. [L-9.1-5]

### 9.2 En une seule requête

Pour une sauvegarde d'au plus `limits.save_body` octets :
`POST <base>/v1/saves/{title_id}`, l'archive zip comme corps
(`Content-Type: application/zip`), avec :

- `Content-Digest: sha-256=:<base64>:` (RFC 9530) : le serveur MUST
  répondre `400` sans lui, et `422` `digest_mismatch` quand le corps ne lui
  correspond pas. [L-9.2-1]
- `Lantern-Save-Kind`, `Lantern-Save-Slot` et `Lantern-Game-Version`
  (l'entier `game_version_code`), en ASCII tels quels ; `Lantern-Profile`
  et `Lantern-Note` (UTF-8, encodés en pour-cent) ; tous dans les limites
  du § 13.

→ `201` avec l'entrée de la sauvegarde. Un corps plus grand donne `413`.

### 9.3 Envoi reprenable

Pour toute sauvegarde jusqu'à `limits.save_size` octets, envoyée par
morceaux qui survivent à une connexion perdue :

1. `POST <base>/v1/saves/{title_id}/uploads` `{"schema":1,
   "size":5242880, "sha256":"…", "kind":"account",
   "game_version_code":196608, "profile":"Lea", "note":"Chapter 4"}` →
   `201` `{"schema":1, "upload":"<base>/v1/uploads/u_…",
   "chunk_size":1048576, "offset":0, "expires":"2026-10-31T09:12:00Z"}`. Une
   `size` supérieure à `limits.save_size` MUST donner `413`. [L-9.3-1]
2. `PATCH <upload>` avec `Upload-Offset: <n>` et un morceau d'au plus
   `chunk_size` octets comme corps (`Content-Type:
   application/offset+octet-stream`) → `204` avec le nouvel
   `Upload-Offset`. Un décalage différent de celui du serveur MUST donner
   `409` `conflict` avec l'`Upload-Offset` du serveur ; un morceau plus
   grand, `413`. [L-9.3-2] Un morceau MAY porter son propre
   `Content-Digest`, que le serveur vérifie alors (`422`
   `digest_mismatch`).
3. `HEAD <upload>` MUST répondre `204` avec `Upload-Offset`,
   `Upload-Length` et `Lantern-Chunk-Size` (le `chunk_size` de l'envoi) :
   où reprendre après une interruption, et par quels morceaux, pour un
   client qui n'a gardé que l'adresse de l'envoi. [L-9.3-3] Un
   serveur ne garde que des morceaux entiers, ou dit dans `Upload-Offset`
   combien il a gardé d'un morceau coupé.
4. Le morceau qui atteint `size` termine l'envoi : le serveur MUST vérifier
   le SHA-256 de l'archive entière, puis répondre `201` avec l'entrée de la
   sauvegarde, ou `422` `digest_mismatch` et la jeter. [L-9.3-4]

`DELETE <upload>` abandonne un envoi (`204`). Un envoi non terminé à
`expires` disparaît (`404` ou `410`). Seul le compte qui a ouvert un envoi
le voit.

### 9.4 Chiffrement de bout en bout (fonctionnalité `encrypted_saves`)

Un client MAY chiffrer une sauvegarde avant de l'envoyer, avec une clé que
seuls les appareils de son utilisateur détiennent : le serveur conserve
alors des octets qu'il ne peut pas lire. Un serveur qui propose cette
famille conserve ces sauvegardes telles qu'elles arrivent, avec les
métadonnées qui restent en clair.

**La clé de sauvegarde.** 32 octets aléatoires, créés une fois, à partir de
la source d'aléa sûre de son système, par le premier appareil de
l'utilisateur qui chiffre, et transportés par l'utilisateur vers ses autres
appareils (ci-dessous). Elle ne va jamais à un serveur. Deux valeurs en
sont tirées par HKDF-SHA-256 (RFC 5869), avec un sel vide :

- l'**identifiant de clé**, les 8 premiers octets de HKDF(info
  `lantern-save-e2e-1 key id`), écrits en 16 chiffres hexadécimaux
  minuscules : la clé dont une sauvegarde a besoin, stocké et affiché en
  clair ;
- la **clé d'enveloppe**, 32 octets de HKDF(info `lantern-save-e2e-1 wrap`).

**Une sauvegarde, schéma `lantern-save-e2e-1`.** Pour chaque sauvegarde, le
client crée une **clé de fichier** aléatoire de 32 octets, l'enveloppe avec
la clé d'enveloppe, et chiffre l'archive (le zip du § 9.1) avec elle par
morceaux, avec XChaCha20-Poly1305 (draft-irtf-cfrg-xchacha-03 : HChaCha20,
puis le ChaCha20-Poly1305 de la RFC 8439), comme le fait le STREAM d'age
avec ChaCha20-Poly1305 :

| Octets | Contenu |
|---|---|
| 0–7 | `LTNE2E01`, en ASCII |
| 8–15 | les 8 octets de l'identifiant de clé |
| 16–39 | le nonce de l'enveloppe : 24 octets aléatoires |
| 40–87 | la clé de fichier scellée par la clé d'enveloppe avec ce nonce, les octets 0–15 comme données additionnelles : 32 octets, puis l'étiquette de 16 octets |
| 88– | les morceaux |

Les octets 0–87 forment l'**en-tête**. L'archive est découpée en morceaux
de 65 536 octets, le dernier plus court (une archive vide est un seul
morceau vide). Le morceau *i*, à partir de 0, est scellé par la clé de
fichier avec le nonce de 24 octets formé de 16 octets nuls, de *i* sur 7
octets gros-boutiste, et d'un octet, `01` pour le dernier morceau et `00`
pour les autres, avec l'en-tête comme données additionnelles ; il est
écrit sous la forme de ses octets, puis de son étiquette de 16 octets. La
sauvegarde chiffrée fait 88 + *n* + 16 × (nombre de morceaux) octets pour
une archive de *n* octets. Vecteurs de test : `vectors/encrypted-saves.json`.

- Un lecteur MUST refuser une sauvegarde dont l'identifiant de clé n'est
  pas celui de sa clé, dont l'en-tête ou un morceau ne s'ouvre pas, dont le
  dernier morceau n'est pas marqué comme dernier, ou qui continue après
  lui, et n'en rien restaurer. [L-9.4-1] Un morceau coupé, déplacé,
  supprimé ou ajouté ne passe ainsi jamais inaperçu.
- Un client MUST NOT envoyer la clé de sauvegarde, une clé de fichier, la
  clé d'enveloppe ou la phrase de récupération à aucun serveur ni pair : de
  la clé, seul son identifiant quitte l'appareil. [L-9.4-2]
- Un client MUST créer une nouvelle clé de fichier et un nouveau nonce
  d'enveloppe, à partir d'une source d'aléa sûre, pour chaque sauvegarde.
  [L-9.4-3] Celui qui reprend un envoi (§ 9.3) garde l'en-tête qu'il a créé
  et chiffre de nouveau vers les mêmes octets, sans conserver le fichier
  chiffré.
- Un client MUST garder l'archive d'une sauvegarde identique, octet pour
  octet, depuis sa première lecture jusqu'à la fin de l'envoi, quel que soit
  le nombre de passes (le condensat, l'envoi, chaque reprise) : le nonce du
  bloc *i* ne dépend que de *i*, donc une archive qui a changé entre deux
  passes scelle deux clairs sous une même clé et un même nonce, ce qui livre
  leur XOR à qui détient les deux. [L-9.4-10] Il lit un instantané, ou un
  fichier que rien n'écrit, et quand il n'en est pas sûr, il SHOULD garder
  l'étiquette de 16 octets de chaque bloc à la première passe et la comparer
  à celle qu'il obtient en le scellant de nouveau, puis arrêter l'envoi et
  recommencer une autre sauvegarde, avec une nouvelle clé de fichier, si
  l'une diffère. [L-9.4-11]

**L'envoyer.** Comme toute sauvegarde (§ 9.2, § 9.3), avec son
`encryption`, `{"scheme": "lantern-save-e2e-1", "key_id":
"0a1b2c3d4e5f6071"}`, dans le document de l'envoi (§ 9.3), ou dans l'en-tête
`Lantern-Save-Encryption: lantern-save-e2e-1; key_id=0a1b2c3d4e5f6071`
d'une requête du § 9.2. `size`, `sha256`, `Content-Digest` et
`Repr-Digest` sont ceux des octets chiffrés, tels que le serveur les
conserve.

- Un serveur qui propose cette famille MUST conserver les octets d'une
  sauvegarde chiffrée tels qu'envoyés, la lister avec son `encryption`, et
  ne pas exiger d'elle ce qu'il vérifie d'une archive en clair, comme
  d'être un zip. [L-9.4-4] Il MAY vérifier que les octets commencent par
  `LTNE2E01` et l'identifiant de clé des métadonnées, et répondre `400`
  sinon.
- Un serveur qui ne la propose pas MUST répondre `400` à une sauvegarde
  envoyée avec un `encryption`, plutôt que de la conserver comme une
  archive. [L-9.4-5]
- Le titre, `kind`, `slot`, `game_version_code`, `profile`, `note`,
  `device`, les dates et les tailles restent en clair : le serveur en a
  besoin pour lister et conserver les sauvegardes. Un client SHOULD omettre
  `profile` et `note` d'une sauvegarde chiffrée, sauf si son utilisateur
  veut qu'ils soient affichés. [L-9.4-6]

**Transporter la clé.** L'utilisateur fait passer la clé d'un appareil à
l'autre sous l'une de deux formes des mêmes 35 octets : les 32 octets de la
clé, puis les 3 premiers octets de SHA-256(`lantern-save-key` ‖ la clé),
écrits dans l'alphabet de l'appairage (§ 5.2), 5 bits par symbole, les plus
significatifs d'abord : 56 symboles, affichés en 14 groupes de 4.

- Une **phrase de récupération**, que l'utilisateur note et saisit sur
  l'autre appareil : `7KQ2-MZ4P-…`. Des symboles plutôt que des mots : rien
  à traduire dans les langues qu'affiche une console, pas de liste de 2048
  mots à embarquer dans un homebrew, l'alphabet que l'utilisateur saisit
  déjà à l'appairage, sans `0`, `O`, `1` ni `I`, et un contrôle de 24 bits
  qui détecte un symbole mal saisi. Un lecteur ignore la casse, les espaces
  et les tirets.
- Un **QR code** : `LANTERN-SAVE-KEY-1:` suivi des 56 symboles, qui
  tiennent dans le mode alphanumérique du QR code, pour qu'un appareil muni
  d'une caméra le scanne.

- Un client MUST refuser une phrase ou un QR code dont le contrôle ne
  correspond pas, et le dire avant toute autre chose. [L-9.4-7]
- Un client MUST n'afficher la phrase ou le QR code que lorsque son
  utilisateur le demande, sur son propre écran. [L-9.4-8] Il SHOULD
  demander à l'utilisateur de noter la phrase quand il crée la clé.
  [L-9.4-9] Il conserve la clé là où son système protège les clés, comme
  une clé d'appareil (§ 5.4).

**Ce qui est perdu.** Le serveur ne peut plus montrer ce que contient une
sauvegarde, vérifier que c'est un zip, ni ne garder qu'une copie de deux
sauvegardes de la même partie : la même archive donne d'autres octets à
chaque fois. Personne ne peut rendre une sauvegarde à un utilisateur qui a
perdu à la fois sa clé et sa phrase. Le serveur voit toujours de quel titre
il s'agit, quand, quelle taille et depuis quel appareil ; il peut supprimer
une sauvegarde, en retenir une, ou en rendre une plus ancienne : la clé
protège ce que contient une sauvegarde, pas sa présence.

### 9.5 Les sauvegardes propres d'une app (fonctionnalité `app_backups`, portée `app_backups`)

Ce qu'un homebrew détient de son utilisateur et qu'aucune sauvegarde de jeu ne
contient (un historique de jeu, des réglages, des listes), gardé sur un serveur
pour qu'il revienne après la perte d'une carte, la réinitialisation ou le
remplacement d'une console. Ce n'est pas une sauvegarde de jeu : cela
n'appartient à aucun titre. C'est toujours chiffré sur l'appareil, par la
construction et avec la clé de sauvegarde du § 9.4 : cette famille n'a pas de
forme en clair, et le serveur garde des octets qu'il ne peut pas lire.

| Route | Rôle |
|---|---|
| `GET <base>/v1/app-backups` | Celles du compte, de la plus récente à la plus ancienne : une page, comme au § 6.2. `?homebrew=<id>` garde celles d'un homebrew ; la plateforme nommée (§ 4.3), celles de cette plateforme. |
| `POST <base>/v1/app-backups/{homebrew}` | En envoie une, en une seule requête → `201` son entrée. Il faut une plateforme (§ 4.3). |
| `GET <base>/v1/app-backups/{homebrew}/{backup_id}` | Ses octets, comme un fichier (§ 6.6), de type `application/octet-stream`. |
| `DELETE <base>/v1/app-backups/{homebrew}/{backup_id}` | L'efface → `204`. |
| `DELETE <base>/v1/app-backups/{homebrew}` | Efface tout ce que le compte a de ce homebrew, de chaque appareil, sur la plateforme nommée ou sur toutes → `204`, même quand il n'y avait rien. |

`{homebrew}` est l'identifiant propre du homebrew (§ 8.1), celui que son auteur
a choisi, le même sur chaque serveur ; le serveur n'a pas à l'avoir dans sa
bibliothèque.

**Proposée quand son propriétaire le dit.** Un serveur MUST garder cette
famille à 0 tant que son propriétaire ne l'a pas activée. [L-9.5-1] Elle est
au-dessus de 0 pour un jeton d'un compte actif qui détient la portée
`app_backups`, que la portée `saves` ne donne pas. Un client MUST NOT proposer
ces sauvegardes, ni en envoyer une, là où la famille est à 0 ou absente.
[L-9.5-2]

**Fermée aux nouvelles.** Un propriétaire qui ne veut plus de ces sauvegardes
priverait, en désactivant la famille, les gens de celles qu'ils ont. Il peut la
fermer à la place : la famille reste au-dessus de 0, et
`limits.app_backups_new` vaut `false` (absent, il vaut `true`). Un serveur qui
dit `false` MUST répondre `403` `forbidden` à toute sauvegarde envoyée, et
toujours lister, donner et effacer celles qu'il a. [L-9.5-22] Un client MUST NOT
en envoyer une là, ni proposer de commencer ; il propose de restaurer et
d'effacer ce qui est gardé, et dit que le serveur n'en accepte plus.
[L-9.5-23] Désactivée, la famille est à 0 et ses routes répondent `404` : ce que
le serveur gardait n'est plus donné, et l'effacer relève du choix du
propriétaire.

**Une entrée.**

```json
{"platform": "switch", "homebrew": "org.example.frostline", "backup_id": "b_07",
 "created": "2026-12-22T19:30:00Z", "size": 26728, "sha256": "…",
 "device": "Living room Switch", "device_id": "d_4kP9",
 "encryption": {"scheme": "lantern-app-e2e-1", "key_id": "0a1b2c3d4e5f6071"}}
```

- `created` est celui du serveur, à sa réception ; `size` et `sha256` sont ceux
  des octets chiffrés. `device` est le nom qu'avait alors l'appareil (§ 5.2),
  et `device_id` son identifiant (§ 5.8), qui distingue deux consoles d'un même
  nom. Un appareil qui s'appaire de nouveau est un autre appareil : ses
  sauvegardes antérieures restent, sous l'identifiant qu'il avait.
- `parts` et `app_version`, facultatifs : ce que la sauvegarde contient et la
  version de l'app qui l'a faite, quand son utilisateur a accepté de le dire
  (**Ce qu'une sauvegarde contient**, plus bas).
- Ceci, et ce que dit toute requête (une adresse, une heure), est tout ce qu'a
  le serveur. Un client MUST NOT lui envoyer autre chose sur une sauvegarde,
  comme un titre, un nom de profil ou une note, hormis ses parties et la version
  de son app, comme le dit **Ce qu'une sauvegarde contient**. [L-9.5-3]
- Un serveur MUST lister les sauvegardes du compte de l'appelant, et celles
  d'aucun autre, administrateurs compris : ils n'ont aucune route ici.
  [L-9.5-4]

**Le schéma `lantern-app-e2e-1`.** Le `lantern-save-e2e-1` du § 9.4, octet pour
octet, avec la même clé de sauvegarde, le même identifiant de clé et la même
phrase de récupération, à deux choses près :

- les octets 0 à 7 sont `LTNAPP01` ;
- la clé d'enveloppe est 32 octets de HKDF(info `lantern-app-e2e-1 wrap `, puis
  l'identifiant du homebrew, en ASCII) : l'info se termine par une espace, puis
  l'identifiant, comme `lantern-app-e2e-1 wrap org.example.frostline`.

Ce qui est chiffré est ce que l'app écrit, pas un zip que ce texte connaît. Un
serveur qui donne la sauvegarde d'un homebrew pour celle d'un autre, ou pour la
sauvegarde d'un jeu, donne ainsi des octets qui ne s'ouvrent pas. Les règles du
lecteur et du client du § 9.4 valent ici (`L-9.4-1` à `L-9.4-3`, `L-9.4-7` à
`L-9.4-11`) : une nouvelle clé de fichier pour chaque sauvegarde, pour qu'aucune
clé et aucun nonce ne servent jamais deux fois ; rien de restauré d'une
sauvegarde qui ne s'ouvre pas, en entier ou comme le dit **Lire une partie** ; la clé jamais envoyée. La clé de
sauvegarde est aléatoire : elle n'est jamais faite à partir d'un mot de passe,
d'un code PIN ni de quoi que ce soit qu'une personne a choisi. Vecteurs de
test : `vectors/app-backups.json`.

**En envoyer une.** Les octets chiffrés comme corps (`Content-Type:
application/octet-stream`), avec `Content-Digest` comme le dit le § 9.2, et
`Lantern-Save-Encryption: lantern-app-e2e-1; key_id=0a1b2c3d4e5f6071`. Il n'y a
pas d'envoi reprenable : une telle sauvegarde est petite.

- Un serveur MUST répondre `400` à une sauvegarde sans cet en-tête, d'un autre
  schéma, plus courte que 104 octets, ou dont les 16 premiers octets ne sont pas
  `LTNAPP01` et l'identifiant de clé de l'en-tête, et n'en rien garder : ce
  qu'une app envoie en clair par erreur n'est pas gardé. [L-9.5-5] Il MUST
  répondre `400` sans `Content-Digest`, et `422` `digest_mismatch` quand le corps
  ne lui correspond pas. [L-9.5-6]
- Un serveur qui propose cette famille MUST donner dans `limits`
  `app_backup_size`, la plus grande en octets, de 1 à 64 Mio, et
  `app_backups_kept`, combien il en garde par homebrew, plateforme et appareil,
  1 au moins ; et répondre `413` à une plus grande. [L-9.5-7] 8 Mio et 10 sont
  des valeurs par défaut raisonnables.
- Un serveur MUST garder les octets tels qu'envoyés. [L-9.5-8] Il MUST répondre
  aux mêmes octets envoyés de nouveau pour ce homebrew par le même appareil,
  tant qu'il les garde, par `200` et l'entrée qu'il a : un client dont la
  réponse s'est perdue envoie les mêmes octets, pas un nouveau chiffrement de
  ceux-ci. [L-9.5-9]
- Au-delà de `app_backups_kept`, un serveur abandonne la plus ancienne de ce
  homebrew, de cette plateforme et de cet appareil. Il MUST NOT en abandonner une
  d'un autre pour faire de la place, ni une pour son seul âge. [L-9.5-10] Celui
  qui borne aussi ce qu'un compte garde en tout répond `413` quand c'est plein,
  et n'abandonne rien.
- Une sauvegarde effacée MUST donner `404` immédiatement, et ses octets ne sont
  pas gardés. [L-9.5-11] Supprimer le compte les efface toutes (§ 5.7).

**Lire une partie.** Une app dont la sauvegarde contient plusieurs sortes de
données peut laisser son utilisateur en restaurer certaines sans télécharger le
reste. Le serveur sert le fichier comme le dit le § 6.6, `Range` compris, et ne
sait rien de ce que contient une plage ; il voit quelles plages sont lues.

Chaque bloc du schéma s'ouvre seul. Une sauvegarde de `size` octets (celle de
l'entrée) a *n* = ⌈(`size` − 88) / 65 552⌉ blocs, et le bloc *i*, à partir de 0,
commence à l'octet 88 + 65 552 × *i*, sur 65 552 octets sauf le dernier, qui
finit le fichier.

- Un client MAY lire l'en-tête et quelques blocs d'une sauvegarde de son app au
  lieu de la sauvegarde entière. Celui qui le fait MUST tirer *n* de `size`,
  ouvrir le bloc *n* − 1 comme celui marqué dernier avant de restaurer quoi que
  ce soit, et ne rien restaurer de la sauvegarde quand l'en-tête, ce bloc ou un
  bloc lu ne s'ouvre pas. [L-9.5-24] Une sauvegarde tronquée, ou plus longue
  qu'elle n'était, est ainsi refusée comme le serait une sauvegarde entière.
- Il MUST NOT restaurer une partie sans pouvoir dire qu'elle est entière : chaque
  bloc qui en contient un octet ouvert, et une empreinte de la partie, lue dans la
  sauvegarde, égale à ce qu'il a lu. [L-9.5-25] La façon dont une sauvegarde dit
  où sont ses parties est le format de l'app (annexe B.17).

**Ce qu'une sauvegarde contient, quand son utilisateur le dit.** Par défaut le
serveur ne sait rien de ce qu'une sauvegarde contient. Son propriétaire peut
demander à connaître les sortes de données qu'elle contient et la version de
l'app ; seul l'utilisateur les donne, et la sauvegarde reste chiffrée.
`limits.app_backup_parts` dit comment le serveur demande :

| `limits.app_backup_parts` | Le client | Une sauvegarde envoyée sans |
|---|---|---|
| absent : le serveur n'en prend pas | ne propose rien, n'envoie rien | gardée |
| `optional` | propose, rien de coché | gardée |
| `proposed` | peut montrer la case cochée, en disant que le serveur le propose | gardée |
| `required` | dit que sans elles il ne peut pas sauvegarder sur ce serveur | refusée, `403` `forbidden` |

Un client lit comme absente une valeur qu'il ne connaît pas. Elles partent dans
deux en-têtes de la requête qui envoie la sauvegarde :

```
Lantern-App-Backup-Parts: activity, settings
Lantern-App-Version: 1.5.0
```

Le premier est une liste, séparée par des virgules, de 1 à 32 identifiants, sans
répétition, chacun de la forme `[a-z][a-z0-9_]{0,31}` ; le second, 1 à 64 octets
d'ASCII imprimable. L'entrée les rend dans `parts`, une liste, et `app_version`.

- Un client MUST NOT envoyer l'un des deux en-têtes sans que
  `limits.app_backup_parts` de la poignée de main soit l'une des trois valeurs et
  que son utilisateur ait accepté, pour ce serveur. [L-9.5-26] Il MUST dire, là où
  il demande, que le serveur lira les sortes de données de la sauvegarde et la
  version de l'app, et nommer ces sortes. [L-9.5-27]
- Quand elles sont requises et que son utilisateur refuse, un client MUST NOT
  envoyer de sauvegarde à ce serveur, et continue d'offrir de restaurer et
  d'effacer ce qu'il garde, et tout le reste du serveur. [L-9.5-28] Quand le
  serveur en vient à demander plus strictement qu'au moment de la réponse
  (`optional`, puis `proposed`, puis `required`), il MUST redemander avant la
  sauvegarde suivante, et ce que l'utilisateur a refusé reste tu jusqu'à sa
  réponse. [L-9.5-29] Son utilisateur arrête quand il veut : les sauvegardes déjà
  envoyées gardent ce qui en a été dit jusqu'à leur abandon ou leur effacement.
- L'identifiant d'une partie nomme une sorte de données (`activity`, `settings`) :
  un client MUST NOT y mettre le nom d'un jeu, d'une personne ou d'un profil, ni
  un nombre ou une taille. [L-9.5-30] Un client MUST envoyer les deux en-têtes ou
  aucun. [L-9.5-31]
- Un serveur dont `limits.app_backup_parts` est l'une des trois valeurs MUST
  garder avec l'entrée ce que disent les en-têtes et le rendre dans `parts` et
  `app_version`. [L-9.5-32] Il MUST répondre `400`, sans rien garder, à un en-tête
  d'une autre forme ou à l'un des deux sans l'autre. [L-9.5-37]
- À `required`, un serveur MUST répondre `403` `forbidden` à une sauvegarde
  envoyée sans eux, et n'en rien garder. [L-9.5-33] L'exigence ne porte que sur
  les nouvelles sauvegardes : un serveur MUST NOT refuser pour elle autre chose,
  comme lister, donner ou effacer des sauvegardes, l'appairage ou une autre
  famille. [L-9.5-34] Un client qui reçoit ce `403` relit la poignée de main.
- Un serveur qui ne donne pas `limits.app_backup_parts` MUST ignorer les deux
  en-têtes, sans rien en garder. [L-9.5-35] Celui qui cesse de le donner MUST
  effacer les parties et versions qu'il gardait ; les sauvegardes restent.
  [L-9.5-36]

Les mêmes octets envoyés de nouveau donnent l'entrée que le serveur a
(`L-9.5-9`) : une sauvegarde envoyée sans ses parties n'en reçoit pas ensuite. Un
client plus ancien que ceci ne peut pas sauvegarder sur un serveur qui les
requiert.

**Ce que fait un client.**

- Il MUST demander à son utilisateur avant la première sauvegarde, en nommant le
  serveur, et n'envoyer qu'à ce serveur : un autre serveur, ajouté plus tard,
  est une autre question. [L-9.5-12] Son utilisateur l'arrête quand il veut, et
  un client qui arrête propose d'effacer ce que garde le serveur.
- Il MUST NOT mettre de jeton, de clé d'appareil ni de clé de sauvegarde dans une
  sauvegarde. [L-9.5-13] Il SHOULD y mettre la version de son format, quand elle
  a été faite et par quelle console : le `created` et le `device` du serveur ne
  prouvent rien, et un client le dit quand une sauvegarde est plus ancienne que
  ce qu'affirme le serveur. [L-9.5-14]
- Quand un listage montre un `key_id` et que l'appareil ne détient pas de clé de
  sauvegarde, il MUST demander la phrase de récupération avant d'en créer une
  nouvelle ; son utilisateur peut répondre qu'il l'a perdue. [L-9.5-15] Il
  compare l'identifiant de la clé qu'on lui a donnée à celui de la sauvegarde
  avant de télécharger quoi que ce soit, et le dit quand c'est une autre clé.
- Avant la première sauvegarde sous une clé qu'il a créée, il MUST montrer la
  phrase, et dire que sans elle, et sans un appareil qui détient encore la clé,
  personne ne pourra plus lire ces sauvegardes. [L-9.5-16] Il SHOULD vérifier
  qu'elle a été notée, en demandant quelques-uns de ses groupes. [L-9.5-17]
- Il MUST demander à son utilisateur avant qu'une sauvegarde restaurée ne
  remplace ou ne rejoigne ce que détient l'appareil. [L-9.5-18] Un appareil qui
  ne détient encore rien, neuf ou réinitialisé, SHOULD proposer de restaurer
  avant d'envoyer sa première sauvegarde. [L-9.5-19]
- Il SHOULD en envoyer une par jour au plus, sauf si son utilisateur le demande,
  et aucune quand rien n'a changé. [L-9.5-20]

**Après une réinitialisation.** La console s'appaire de nouveau, liste les
sauvegardes de son app, demande la phrase qu'exige leur `key_id`, ouvre celle
que choisit son utilisateur et la restaure. Qui a perdu la phrase mais a encore
la clé sur un autre appareil l'affiche depuis celui-là (§ 9.4). Qui a perdu les
deux ne peut qu'effacer les anciennes sauvegardes et recommencer avec une
nouvelle clé. Qui craint que sa clé soit connue en crée une autre, envoie une
nouvelle sauvegarde et efface les anciennes.

**Ce que le serveur voit encore.** Quel homebrew, sur quelle plateforme, depuis
quel appareil, quand, quelle taille, et quel identifiant de clé : deux
appareils avec une même clé sont ceux d'une même personne. Les tailles et les
heures disent à peu près combien une app détient et à quelle fréquence cela
change. Il peut supprimer une sauvegarde, en retenir une, ou en redonner une
plus ancienne.

Ces sauvegardes sont pour leur seul utilisateur, et ne disent au serveur rien
de ce qu'elles contiennent hormis les sortes de données et la version de l'app,
quand leur utilisateur le dit. Ce qu'une personne accepte de laisser lire à un
serveur est une autre affaire, avec une famille et un consentement à part : un
client MUST NOT prendre le consentement à l'un pour le consentement à l'autre.
[L-9.5-21] Elles ne sont pas dans l'activité du compte (§ 5.8), que la liste ne
ferait que répéter, et aucun événement n'en parle.

### 9.6 Sauvegardes entre consoles (`limits.save_lineage`)

Une même personne joue sur plusieurs consoles. Pour qu'un client sache quelle
sauvegarde est la plus récente, et quand deux consoles ont chacune avancé de
leur côté, une sauvegarde dit de quoi elle est partie et, chiffré, à qui elle
est et ce qu'elle contient. Un serveur dont `limits.save_lineage` vaut `true`
garde les deux. Il ne compare rien et ne fusionne rien : les clients lisent,
et la personne décide.

**Ce que dit une sauvegarde.** Deux champs d'une entrée (§ 9.1), facultatifs
tous les deux :

- `parents` : les `save_id` des sauvegardes dont elle est partie, 8 au plus.
  Une liste vide dit qu'elle commence sa propre lignée. Une sauvegarde faite
  après avoir joué sur une sauvegarde restaurée ou déjà envoyée nomme
  celle-ci ; une sauvegarde qui tranche entre plusieurs les nomme toutes.
  Absent, la sauvegarde ne dit rien de sa lignée.
- `sealed` : ce que le client dit d'elle et que le serveur ne peut pas lire,
  en Base64, sur une sauvegarde chiffrée seulement (§ 9.4).

Ils vont dans le document de l'envoi (§ 9.3), ou dans les en-têtes d'une
requête du § 9.2 : `Lantern-Save-Parents`, les identifiants séparés par des
virgules, ou `none` pour une liste vide, et `Lantern-Save-Sealed`.

- Un serveur avec `limits.save_lineage` MUST garder `parents` et `sealed`
  tels qu'envoyés et les rendre avec l'entrée, y compris un parent qui nomme
  une sauvegarde qu'il n'a plus, supprimée ou effacée. [L-9.6-1]
- Il MUST répondre `400`, sans rien garder, à des `parents` de plus de
  8 identifiants, ou avec un identifiant répété ou mal formé, et à un
  `sealed` sur une sauvegarde sans `encryption`, de plus de
  1 536 caractères, qui n'est pas en Base64, de moins de 104 octets ou dont
  les 16 premiers octets ne sont pas `LTNSEAL1` et l'identifiant de clé de la
  sauvegarde. [L-9.6-2]

**Ce qui est gardé.** Parmi les sauvegardes d'un titre, d'une plateforme et
d'un compte, une **tête** est une sauvegarde qui a `parents` et qu'aucune
autre ne nomme parmi les siens. Deux têtes ou plus peuvent être deux consoles
qui ont chacune continué depuis le même point.

- Au-delà de `limits.saves_kept_per_title`, un serveur avec
  `limits.save_lineage` supprime la plus ancienne qu'il a le droit de
  supprimer. Il MUST NOT supprimer, pour faire de la place, une tête, ni la
  sauvegarde la plus récente envoyée par chaque appareil ; il en garde alors
  plus que ce nombre. [L-9.6-3] La personne peut toujours effacer n'importe
  laquelle (§ 9.1).
- Un tel serveur MUST donner `limits.saves_total_size`, pas en dessous de
  `limits.save_size`. [L-9.6-4]
- Un serveur qui donne `limits.saves_total_size` MUST répondre `413`
  `too_large` à une sauvegarde qui ferait dépasser ce total aux sauvegardes
  du compte, une fois parties celles que la limite par titre supprime : à la
  requête qui l'envoie (§ 9.2), à l'ouverture d'un envoi et à son dernier
  morceau, sans rien en garder et sans supprimer une autre sauvegarde pour
  faire de la place sous cette borne. [L-9.6-5] Un client dit que le serveur
  est plein, et que la personne peut effacer des sauvegardes.

**Le bloc scellé, schéma `lantern-save-seal-1`.** Le
`lantern-save-e2e-1` du § 9.4, octet pour octet, avec la même clé de
sauvegarde et le même identifiant de clé, à deux choses près :

- les octets 0 à 7 sont `LTNSEAL1` ;
- la clé d'enveloppe est formée des 32 octets de HKDF(info
  `lantern-save-seal-1 wrap `, puis la plateforme, une espace et le
  `title_id`, en ASCII), comme
  `lantern-save-seal-1 wrap switch 0100ABCD00010000`.

Ce qu'il chiffre est un document JSON de 1 024 octets au plus :

```json
{"schema": 1, "sha256": "…", "parents": ["s_03"],
 "person": "5f0c…", "name": "Lea", "content_sha256": "…",
 "copy": "9b1e…", "copy_parents": ["c04d…"]}
```

- `sha256` : celui des octets de la sauvegarde telle qu'envoyée, celui de
  l'entrée.
- `parents` : ceux de l'entrée.
- `person`, pour une sauvegarde de `kind` `account` : 32 chiffres
  hexadécimaux en minuscules, tirés au hasard une fois par personne, les mêmes
  sur chaque console où elle joue. La personne dit sur chaque console lequel
  de ses profils elle est.
- `name`, facultatif : le nom du profil.
- `content_sha256` : l'empreinte de ce que contient la sauvegarde, ci-dessous.
- `copy` et `copy_parents`, facultatifs : de quelle copie de la sauvegarde il
  s'agit, et de quelles copies elle a été faite, ci-dessous.

- Un client MUST tirer `person` d'une source aléatoire sûre, jamais d'un
  identifiant de compte ou de matériel. [L-9.6-6] Il fait une nouvelle clé de
  fichier et un nouveau nonce d'enveloppe pour chaque bloc (`L-9.4-3`).
- Un lecteur MUST ignorer un bloc qui ne s'ouvre pas avec la clé de sa
  sauvegarde, sa plateforme et son titre, ou dont le `sha256` ou les
  `parents` ne sont pas ceux de l'entrée : un serveur ne peut ni en déplacer
  un vers une autre sauvegarde ni changer une lignée sans que cela se voie. Un
  bloc d'un `schema` plus élevé est lu comme absent. [L-9.6-7]

Un champ ajouté plus tard garde le `schema` du bloc, et un lecteur ignore
celui qu'il ne connaît pas (§ 3.2) ; le bloc tient toujours dans ses
1 024 octets.

**Une copie et sa lignée.** `parents` nomme des sauvegardes d'un serveur, par
des identifiants que ce serveur a donnés : une copie qui passe d'une console à
une autre par un autre chemin, ou qu'aucun serveur n'a, n'en a pas. Le bloc
peut donc aussi nommer la copie elle-même :

- `copy` : l'identifiant de la copie, 32 chiffres hexadécimaux en minuscules,
  tirés au hasard quand la copie est faite ;
- `copy_parents` : les identifiants `copy` des copies dont elle a été faite,
  la plus récente d'abord, 8 au plus.

Une copie garde les deux partout où elle va, sur chaque serveur où elle est
envoyée et sur chaque console qui la prend. Deux sauvegardes de même `copy` et
de même `content_sha256` sont donc la même copie, envoyée deux fois. Un client
MAY les montrer comme un seul choix ; la sauvegarde envoyée ensuite les nomme
toutes les deux dans `parents` (`L-9.6-10`). `copy` et `copy_parents` ne
changent rien d'autre à ce qu'un client conclut plus bas, et ne sont pas
comparés aux champs de l'entrée : le serveur ne les voit pas.

- Un client qui envoie `copy` MUST le tirer au hasard, jamais d'un
  identifiant de compte ou de matériel, et le garder, avec ses
  `copy_parents`, pour cette copie et aucune autre. [L-9.6-11]
- Un client MUST retirer les plus anciens de `copy_parents`, ou le champ
  entier, plutôt que de laisser le bloc dépasser 1 024 octets. [L-9.6-12]
- Un lecteur MUST lire le reste d'un bloc dont `copy` ou `copy_parents` n'a
  pas la forme ci-dessus, et tenir ce champ pour absent. [L-9.6-13]
- Après avoir écrit une copie dans une console, un client SHOULD nommer cette
  copie dans les `copy_parents` de la prochaine copie qu'il fait de cette
  sauvegarde. [L-9.6-14]

**Ce que contient une sauvegarde.** Les mêmes fichiers donnent le même
`content_sha256` sur toute console, quels que soient le zip ou le
chiffrement : le SHA-256 de, pour chaque fichier de la sauvegarde, dans
l'ordre des octets UTF-8 de leurs chemins, son chemin depuis la racine de la
sauvegarde (les noms joints par `/`), un octet nul, sa taille en décimal
ASCII, un octet nul, et les 32 octets de son SHA-256. Les dossiers ne comptent
pas. Vecteurs de test : `vectors/save-lineage.json`, avec ceux du bloc.

**Ce qu'un client conclut.** Il lit les sauvegardes d'une personne, d'un
`kind` et d'un `slot` d'un titre, et retient pour la sauvegarde de chaque
console sa **base** : la dernière sauvegarde envoyée depuis elle ou écrite
dedans. Ici, toute sauvegarde qu'aucune autre ne nomme est une tête, même sans
`parents` : elle peut être plus récente malgré tout.

- La seule tête est la base : il n'y a rien de plus récent.
- La seule tête est partie de la base, en suivant `parents` : une sauvegarde
  plus récente existe. Le client peut la proposer.
- Sinon (plusieurs têtes, pas de base, ou une lignée qu'il ne peut pas
  remonter jusqu'à la base), il ne peut pas savoir laquelle la personne veut.

- Un client MUST NOT écrire une sauvegarde dans une console sans que la
  personne demande cette écriture. [L-9.6-8]
- Quand il ne peut pas savoir, ou quand la sauvegarde de la console a changé
  depuis sa base et qu'une plus récente existe, il MUST montrer chaque choix,
  la sauvegarde de la console comprise, avec la console qui l'a envoyée, sa
  date et sa taille, et laisser la personne choisir ; il n'efface de lui-même
  aucune des autres. [L-9.6-9]
- La sauvegarde envoyée après un choix MUST nommer dans `parents` toutes les
  têtes montrées, 8 au plus, les plus récentes d'abord, pour que le choix ne
  soit pas redemandé. [L-9.6-10]

**Ce que le serveur voit encore.** Avec ce que le § 9.4 laisse en clair, de
quelle sauvegarde chacune est partie, donc quand les consoles d'une personne
ont divergé. Il ne voit ni qui est la personne ni si deux sauvegardes
contiennent la même chose.

## 10. Codes de triche (fonctionnalité `cheats`)

- `GET <base>/v1/cheats?platform=&title_id=&build_id=` →
  `{"schema":1, "cheats":[Set…]}`, où un lot est
  `{"id":"cs_…", "platform":"switch", "title_id":"0100ABCD00010000",
  "build_id":"4A1B2C3D4E5F6071", "source":"Community list",
  "note":"Endless lamp oil", "updated":"2026-10-29T21:00:00Z",
  "size":512, "sha256":"…"}`. Un build peut avoir plusieurs lots, de
  plusieurs sources. Les filtres MUST garder ces lots et aucun autre.
  [L-10-1]
- `build_id` : le build du jeu auquel le lot est destiné, sous la forme du
  profil (annexe A), sur les plateformes dont les codes de triche en
  dépendent ; absent ailleurs.
- `GET <base>/v1/cheats/{id}` → le texte du lot, sous forme de fichier
  (§ 6.6), dans le format propre à la plateforme et d'au plus 1 Mio, que le
  client écrit là où le dit le profil (annexe A). Un identifiant inconnu
  MUST donner `404`. [L-10-2]
- Avec la portée `cheats.write`, un serveur MAY accepter
  `POST <base>/v1/cheats` ainsi que `PUT` et `DELETE
  <base>/v1/cheats/{id}` ; le corps de `POST` et de `PUT` est
  `{"schema":1, "platform", "title_id", "build_id", "source", "note",
  "text"}`. `POST` répond `201` avec le nouveau lot (`{"schema":1,
  "id":…}`, tel que listé), `PUT` et `DELETE` `204`. Un `POST` d'un lot qui
  existe (même plateforme, même titre, même build et même source) répond
  `409` `conflict` : `PUT` le remplace. Un serveur qui ne les accepte pas
  répond `405`. Un serveur qui les accepte MUST répondre ainsi. [L-10-3]
  Sans la portée, l'écriture MUST être refusée (`401`, `403` ou `405`).
  [L-10-4]

## 11. Demandes (fonctionnalité `requests`)

Un utilisateur demande à son serveur un jeu que celui-ci n'a pas ; son
administrateur l'ajoute, ou refuse, et dit pourquoi.

- `GET <base>/v1/requests` → `{"schema":1, "requests":[{"id", "platform",
  "title_id", "name", "status", "created", "updated", "reason"}…]}` :
  celles du compte lui-même, de la plateforme nommée (§ 4.3), de la plus
  récente à la plus ancienne. `status` : `open`, `done` ou `declined` ;
  `updated`, le moment du dernier changement de statut ; `reason`, sur une
  demande refusée seulement, les mots de l'administrateur pour celui qui
  l'a faite (512 octets au plus).
- `POST <base>/v1/requests` `{"schema":1, "platform":"switch",
  "title_id":"…"}` → `201` avec la nouvelle demande (`{"schema":1,
  "id":…}`, telle que listée), ou `200` avec la demande ouverte pour le
  même titre. `platform` vaut par défaut celle du client (§ 4.3). Un
  serveur MUST répondre ainsi. [L-11-1]
- `DELETE <base>/v1/requests/{id}` : le compte retire sa propre demande,
  quel que soit son statut. Un serveur MUST répondre `204`, et `404` pour la
  demande d'un autre compte ou une demande inconnue. [L-11-2]
- Chaque appareil du compte lit les mêmes demandes ; l'événement `request`
  (§ 18.2) leur dit quand une demande est créée, change de statut ou est
  retirée, sauf à un appareil dont le plafond de classification cache le titre
  (§ 5.6) : il ne reçoit aucun événement, et lit la demande dans ce listage.

**États.** Une demande ne passe d'un état à l'autre que comme le dit ce
tableau :

| De | Vers | Comment | Événement `request` (§ 18.2) |
|---|---|---|---|
| (aucun) | `open` | Le compte demande un titre pour lequel il n'a pas de demande ouverte (`POST`). | `"status": "open"` |
| `open` | `done` | Le titre arrive dans la bibliothèque (le serveur le voit), ou un administrateur indique qu'elle est satisfaite. | `"status": "done"` |
| `open` | `declined` | Un administrateur la refuse, avec ou sans `reason`. | `"status": "declined"` |
| tout état | (aucun) | Le compte la retire (`DELETE`). | `"deleted": true` |

- `done` et `declined` sont définitifs : un serveur MUST NOT changer le
  statut d'une demande autrement que comme le dit le tableau, et un compte
  qui redemande le même titre crée une nouvelle demande. [L-11-3]
- Avec la portée `admin` (§ 5.7), `GET <base>/v1/admin/requests` liste
  les demandes de tous les comptes, de la plus récente à la plus ancienne,
  chacune avec son `user`, par pages comme au § 6.2, filtrées par
  `status`, `user` et `platform` ; `POST <base>/v1/admin/requests/{id}`
  tranche une demande ouverte : `{"schema":1, "decision":"decline",
  "reason":"Only the games this household owns."}` (`reason` facultatif,
  avec `decline` seulement) ou `{"schema":1, "decision":"done"}`. Un
  serveur MUST répondre `200` avec la demande telle qu'elle est alors,
  `409` `conflict` quand elle n'est plus ouverte, `404` quand il ne la
  connaît pas, et `400` à une autre décision ou à un `reason` avec `done`.
  [L-11-4]
- Un serveur MUST donner la `reason` d'une demande refusée à celui qui l'a
  faite, dans son listage, telle que l'administrateur l'a écrite. [L-11-5]
  Elle est destinée aux personnes, dans la langue de l'administrateur : le
  serveur ne la traduit pas.
- Un serveur MUST envoyer l'événement `request` à chaque changement du
  tableau, aux flux du compte et à ceux de la portée `admin`, mais à aucun
  dont le plafond de classification cache le titre (§ 18.2). [L-11-6]

## 12. Erreurs

Toute erreur MUST être du `application/problem+json` (RFC 9457) avec un vrai
code d'état, jamais `2xx`. [L-12-1] `429` est celui de la RFC 6585 § 4.

```json
{"schema": 1, "type": "https://lantern.boreale.dev/errors/account-frozen",
 "title": "Account frozen", "status": 403, "code": "account_frozen",
 "detail": "Your access is paused until Sunday.", "language": "en"}
```

Son `status` MUST être celui de la réponse, et son `code` l'un de ceux que
le tableau donne pour ce statut. [L-12-2] Son `type` est la page du code,
`https://lantern.boreale.dev/errors/<code, with - for _>`.

| Statut | `code` | Quand |
|---|---|---|
| 400 | `bad_request`, `key_required` | Une requête ou un corps mal formés, un paramètre donné deux fois, un corps qui n'est pas en I-JSON (§ 2.3, § 2.4) ; un curseur ou un jeton `since` que le serveur n'a jamais donné ; une plateforme manquante là où il en faut une ; un message vide, qui contient un caractère de contrôle ou n'a pas de destinataire unique (§ 5.9) ; la sauvegarde d'une app en clair (§ 9.5) ; un appairage sans clé d'appareil, sur un serveur qui ne délivre que des jetons liés (§ 5.4) |
| 401 | `unauthorized`, `signature_required`, `signature_invalid`, `signature_expired`, `signature_replayed` | Pas de jeton là où il en faut un, ou un jeton inconnu, révoqué ou expiré (avec `WWW-Authenticate: Bearer`) ; un jeton lié sans signature (§ 5.4) ; une signature qui ne se vérifie pas ou n'a pas la forme que donne le § 5.4 ; le `created` d'une signature hors de la fenêtre du serveur ; le `nonce` d'une signature déjà vu |
| 403 | `forbidden`, `account_frozen`, `agreement_required`, `https_required` | Une requête en HTTP en clair que le serveur n'accepte pas (§ 2.6) ; une portée manquante ; la sauvegarde d'une app, une sauvegarde ou le premier document d'un groupe envoyés à un serveur qui n'en accepte plus de nouveaux, une sauvegarde d'app sans les parties et la version qu'il exige (§ 9.5) ; une télémétrie dont le serveur ne fait aucun des usages (§ 5.10) ; un compte gelé ; un appairage sans ce que le serveur exige, ou un appareil qui n'y satisfait plus, avec le membre `asks` (§ 5.10, § 5.12) ; l'autorisation d'un pair absente ou non valide (§ 19.4) ; un laissez-passer qu'un dépositaire n'accepte pas, une carte que son serveur ne donne pas (§ 27) ; l'`installed` d'un autre appareil (§ 20.4) ; `auto` d'une console plafonnée, le retrait d'une autre console (§ 23) |
| 404 | `not_found` | |
| 405 | `bad_request` | Une méthode que la route n'accepte pas (avec `Allow`) |
| 409 | `conflict` | Le décalage d'un envoi qui n'est pas celui du serveur (avec `Upload-Offset`) ; un lot de codes de triche ou un compte qui existe déjà (§ 10, § 5.7) ; un compte qui ne peut pas être supprimé (§ 5.7) ; une écriture de synchronisation d'une autre génération (§ 20.4) ; une décision sur une demande qui n'est plus ouverte (§ 11) ; un `client_id` utilisé pour un autre message (§ 5.9) ou pour d'autres retraits (§ 23.2) ; un passage qu'un retrait ne peut pas faire (§ 23.3) ; un passe sans place, ou quand il n'en reste aucun (§ 25.4) ; une carte pour le `peer` d'un autre appareil (§ 27.5) |
| 410 | `gone` | Un curseur, un jeton `since`, un identifiant d'événement, une révision de synchronisation, un appairage (avec le membre `pairing`, § 5.2), une invitation ou un identifiant de fichier expirés ; une télémétrie que son utilisateur a arrêtée (§ 5.10) |
| 412 | `precondition_failed` | Une écriture de synchronisation dont le `If-Match` n'est pas celui de la collection (§ 20.4) |
| 413 | `too_large` | Une sauvegarde ou un morceau au-delà de la limite du serveur ; une collection de synchronisation pleine (§ 20.5) ; un message au-delà de `limits.message_size` (§ 5.9) ; la sauvegarde d'une app au-delà de `limits.app_backup_size`, ou un compte qui en est plein (§ 9.5) ; un compte plein de sauvegardes (§ 9.6) ; le document d'un groupe, ou les groupes d'un appareil, au-delà des limites du § 28 ; une télémétrie au-delà de `limits.telemetry_size` (§ 5.10) |
| 416 | `bad_request` | Une plage hors du fichier (avec `Content-Range: bytes */<size>`) |
| 422 | `unsupported_schema`, `digest_mismatch` | Un document de requête d'un schéma que le serveur ne sait pas lire ; un corps dont le SHA-256 n'est pas celui annoncé |
| 429 | `slow_down` | Trop de requêtes, de messages, d'invitations à un compagnon (§ 26.2), de tentatives d'appairage, d'interrogations, de flux d'événements ou de téléchargements depuis un pair (avec `Retry-After`) |
| 500 | `internal` | Une défaillance du serveur lui-même ; le client peut réessayer plus tard |
| 503 | `unavailable`, `maintenance`, `queued` | Analyse en cours, ou un court arrêt (avec `Retry-After`) ; un compagnon qui ne donne pas d'invitation pour l'instant (§ 26.2) ; une maintenance, avec le membre `maintenance` (§ 4.4) ; un fichier dont le tour n'est pas venu, avec le membre `queue` (§ 25) |

- Une route inconnue MUST donner `404` `not_found`. [L-12-3]
- La réponse à un `HEAD` n'a pas de corps, celle d'une erreur comprise :
  son statut et ses en-têtes le disent.
- `title` et `detail` sont destinés aux personnes, dans la langue
  `language` (§ 2.2) ; un client les affiche bornés et sans caractères de
  contrôle, et n'agit que d'après `status` et `code`.
- De nouveaux codes MAY venir avec des versions ultérieures de ce texte :
  un client qui reçoit un `code` qu'il ne connaît pas MUST agir d'après le
  seul statut. [L-12-4]

## 13. Limites

Un client MUST borner ce qu'il lit. [L-13-1] Un serveur MUST rester dans
ces limites : [L-13-2]

| Élément | Au plus |
|---|---|
| Un document JSON | 32 Mio, profondeur d'imbrication 16 |
| Un champ de texte | 4 Kio (`name` et la `reason` d'une demande 512 octets, `note` 120 octets, `profile` 64 octets), en UTF-8 ; sauf le `text` d'un lot de codes de triche (§ 10), 1 Mio, la limite propre au lot |
| Le `q` d'un listage | 256 octets |
| Une page | 1000 éléments |
| Titres lus à la fois | 100 |
| Un manifeste | 4096 fichiers, chaque chemin 1024 octets |
| Les `packages` d'un homebrew | 16 |
| Les `console_packages` d'un homebrew, le `consoles` d'un paquet | 8 |
| La sauvegarde d'une app (§ 9.5) | `limits.app_backup_size`, 64 Mio au plus |
| Les `parents` d'une sauvegarde ; son `sealed`, décodé (§ 9.6) | 8 identifiants ; 1 152 octets |
| Le document scellé d'un groupe, décodé ; documents par appareil et par homebrew ; homebrews par appareil (§ 28) | 16 384 octets ; 16 ; 8 |
| `Lantern-App-Backup-Parts`, `Lantern-App-Version` (§ 9.5) | 32 identifiants de 32 caractères ; 64 octets |
| Le `body` d'un message (§ 5.9) | `limits.message_size`, 4 Kio au plus |
| Les `rich`, `actions`, `image` d'un message (§ 5.9) | `limits.message_rich` blocs, 64 au plus, de 32 éléments chacun, de 64 runs chacun ; 3 boutons, 4 choix, un libellé de 80 octets, une `url` de 512 octets ; `limits.message_image`, 512 Kio au plus, 1280 sur 720 pixels |
| `seen` (§ 5.9) | 100 identifiants |
| La télémétrie (§ 5.10) | `limits.telemetry_size`, 4 Mio au plus ; 12 semaines, 4 pour `transfers` ; 64 `modules` ; une version de 64 octets |
| Un classement (§ 6.5) | 20 apps |
| Les `tags` d'un titre ou d'un homebrew | 32, de 64 octets chacun |
| Les `requires_data` d'un portage | 256 fichiers, chaque liste `accept` 32 |
| Un lot de codes de triche | 1 Mio |
| Un datagramme de découverte | 1200 octets |
| L'icône du serveur (§ 4.2) | 256 Kio, 512 pixels de côté |
| `Signature-Input`, `Signature` | 1 Kio chacun |
| Les `data` d'un événement (§ 18) | 4 Kio |
| Les `mirrors` d'un fichier (§ 19.2), les `sources` d'une autorisation (§ 19.7) | 8 |
| Une autorisation (§ 19.3), un laissez-passer, une carte, `Lantern-Proof` (§ 27) | 1 Kio |
| La liste des fichiers d'un laissez-passer (§ 27.2) ; chaque liste de ce qui a été retiré (§ 27.3) | 100 000 ; 50 000 |
| `Lantern-Pace` (§ 6.7) | 256 octets |
| Les `title_ids`, `consoles` laissés à la fois (§ 23.2) | 8 ; 32 |
| Une liste partagée (§ 24.2) | 50 000 identifiants |
| `text`, `open` d'une maintenance (§ 4.4) | 512 octets ; 32 familles |
| Une écriture de synchronisation (§ 20.4) | 1000 éléments ; une collection `limits.sync_items`, 100 000 au plus |
| Un index de morceaux (§ 22.1) | 8 Mio ; 100 000 morceaux, chacun de 4 fois la `size` de son découpeur au plus (16 Mio), ou de cette `size` avec `lantern-fixed-1` (4 Mio) |

Un serveur MUST refuser un document de requête qui dépasse ces limites, ou
ses propres limites plus basses, avec `400` ou `413`, sans jamais défaillir
à cause de lui. [L-13-3]

## 14. Mise en cache

La mise en cache propre à HTTP (RFC 9111) s'applique à chaque route : ce qui suit dit seulement sur quoi s'appuient un serveur et un client Lantern.

Chaque `GET` qui renvoie du JSON SHOULD porter un `ETag` et honorer
`If-None-Match` avec `304`. [L-14-1] Un serveur qui envoie un `ETag` MUST
répondre à un `If-None-Match` qui le contient (comparé faiblement, RFC 9110
§ 13.1.2), ou `*`, par `304`, sans corps, et avec les `ETag`, `Vary` et
`Cache-Control` que porterait le `200` ; [L-14-3] et son `ETag` MUST
changer quand le document qu'il enverrait à cet appelant change : une
autre page, une autre plateforme, langue, compression ou un autre plafond
de classification. [L-14-4] Les pages d'un listage sont des documents
comme les autres, chacune avec son étiquette. Les réponses aux appels authentifiés
SHOULD porter `Cache-Control: private` et `Vary: Authorization` ; les
réponses qui dépendent de la plateforme ou de la langue varient aussi selon
`Lantern-Platform` et `Accept-Language`, et les réponses compressées selon
`Accept-Encoding` (§ 2.1). [L-14-2]

Ce qu'une adresse nomme par le SHA-256 de ce qu'elle porte ne change jamais :
l'icône du serveur (§ 4.2), les images du § 7.1, les index de morceaux du § 22.1, la liste d'un laissez-passer (§ 27.2) et les fichiers d'une
bibliothèque statique ou d'un pair (§ 19.2, § 21). Un serveur SHOULD y
répondre avec un `max-age` long et `immutable` (RFC 8246), `private` comme
les autres quand les autorisations de l'appelant décident de qui peut les
lire, pour qu'un client ne les revalide jamais. [L-14-5]

## 15. Sécurité et vie privée

- Aucun identifiant matériel, aucun en-tête de pistage. Un serveur ne
  connaît un appareil que par le nom que son utilisateur lui a donné
  pendant l'appairage, et le profil d'une sauvegarde que par le nom que son
  utilisateur lui a donné.
- Aucun mot de passe ne transite par l'appareil : il détient un jeton par
  serveur, que l'utilisateur peut révoquer depuis le serveur (§ 5), lié à
  une clé que l'appareil a créée (§ 5.4).
- Aucun chiffrement propriétaire des documents : TLS les protège, avec une
  clé épinglée à l'appairage quand aucune autorité ne la garantit (§ 5.3).
  Les sauvegardes peuvent être chiffrées sur l'appareil, par une
  construction ouverte dont le serveur ne voit jamais la clé (§ 9.4) ; les
  sauvegardes propres d'une app le sont toujours, et ne quittent l'appareil que
  pour un serveur que son utilisateur a choisi (§ 9.5).
- Rien de ce que contient une console n'en sort pour la synchronisation
  sans le consentement de son utilisateur, et l'utilisateur supprime ce que
  conserve le serveur (§ 20).
- La télémétrie, que le serveur lit, ne quitte une console qu'une fois que son
  utilisateur a accepté chaque section et chaque usage, pour ce serveur ; elle
  ne contient ni nom, ni identifiant du matériel, ni temps plus fin que la
  semaine, et l'arrêter l'efface (§ 5.10). Les classements que voient les
  utilisateurs sont comptés à partir de ceux qui l'ont accepté, et ne disent ni
  qui ni combien.
- Ce que les appareils d'un compte se disent par le serveur est scellé avec une
  clé qu'il n'a jamais ; il voit qui passe, et quand (§ 28).
- Un fichier pris sur un miroir ou un pair est vérifié comme s'il venait du
  serveur ; un pair, ou un miroir qui en demande une, ne sert que des
  fichiers, par leur empreinte, aux détenteurs d'une autorisation (§ 19). Un
  miroir apprend l'adresse d'où un fichier est lu, et quel fichier, jamais de
  quel compte ni de quel appareil il s'agit (§ 19.7).
- Quand le serveur est absent, un appareil lit ce qu'il pouvait déjà lire, pendant
  quelques jours, par un laissez-passer dont seule sa propre clé se sert. Un droit
  retiré entre-temps dure jusqu'à la fin du laissez-passer, chez un dépositaire
  coupé lui aussi (§ 27.7).
- Ce qu'un serveur dit de sa maintenance, et qu'une est prévue, est pour ceux qui peuvent
  y lire quelque chose (§ 4.4).
- Un serveur dit d'un mot qu'il ralentit un fichier, et ne dit une limite posée sur
  un compte qu'à ce compte (§ 6.7).
- Une file dit combien attendent devant un appareil, jamais qui, ni qui passe en premier (§ 25).
- Un serveur n'en nomme un autre qu'à ses propres appareils, quand les deux propriétaires en
  sont d'accord. Aucun jeton ne passe de l'un à l'autre, et une console ne s'y appaire qu'une
  fois que son utilisateur a dit oui (§ 26).
- Ce qu'un serveur retient de l'activité d'un compte, c'est à ce compte de le
  lire et de l'effacer, 90 jours au plus, sans adresse réseau (§ 5.8).
- Un message est lu par son compte et les administrateurs du serveur, jamais
  par un autre compte, et est effacé avec l'âge (§ 5.9). C'est du texte brut :
  rien dedans ne fait agir un client, et ses boutons, d'une liste fermée,
  ouvrent un écran quand on les presse.
- Quels messages une personne a vus n'est dit à personne tant qu'elle ne l'a
  pas accepté, et arrêter l'efface (§ 5.9).
- Un jeu laissé à une console est proposé, jamais poussé : la console demande, sauf si son
  utilisateur en a choisi autrement là, et le soumet à chaque vérification. Le serveur
  apprend ce que sont devenus les jeux laissés là, et d'aucun autre (§ 23).
- Un site web mène à un serveur par un simple lien, ne détient aucun jeton, et n'a la liste de
  ses jeux que quand la personne l'envoie, sans ce qui lui est caché (§ 24).
- La découverte est une indication, jamais une preuve (§ 4.1). Le nom et le
  logo d'un serveur non plus (§ 4.2).
- Un serveur ne peut pas changer les réglages d'un client ni ajouter
  d'en-têtes à ses requêtes ultérieures.
- Un client vérifie le SHA-256 d'un téléchargement avant de l'installer
  (§ 6.6), et la signature d'un homebrew quand il en a une (§ 8.4) ; pour
  un fichier reconstitué à partir de morceaux, chaque morceau puis le tout
  (§ 22).
- Un client dans un navigateur garde sa clé là où aucun script ne la lit,
  et un serveur ne prend aucun identifiant dans un cookie (§ 2.5,
  annexe A.7).
- Un homebrew n'écrit que les fichiers de son manifeste, sous les racines
  du profil, et rien hors des racines qui n'exigent pas de consentement
  sans l'accord de l'utilisateur (§ 8.3).
- Un serveur ne sert jamais les données qu'un portage tire de la propre
  copie du jeu de l'utilisateur (§ 8.6).
- Aucun identifiant de connexion ne va à une adresse externe (§ 7.1).
- Les serveurs sont faits pour les propres jeux de l'utilisateur.

## 16. Modèle de menaces

Ce contre quoi Lantern protège, et ce qu'il laisse à d'autres. Chaque
menace nomme les règles qui y répondent.

**Un réseau hostile** (le Wi-Fi d'un café, un réseau local avec un intrus,
une réponse DNS ou de découverte falsifiée, quelqu'un qui enregistre le
trafic).

- Protégé : TLS partout, HTTP en clair sur le bouclage seulement tant que personne ne l'a choisi pour un
  serveur à la maison (§ 2, § 2.6) ; la
  clé d'un serveur du réseau local comparée par l'utilisateur et épinglée à
  l'appairage, une clé qui change refusée (§ 5.3) ; la découverte, une
  indication à laquelle on ne se fie jamais (§ 4.1) ; jetons et
  signatures envoyés seulement à l'origine du serveur (§ 2) ; des requêtes
  signées avec un nonce et une heure, pour qu'une requête enregistrée ne
  soit jamais acceptée deux fois (§ 5.4) ; chaque fichier vérifié par
  rapport à son SHA-256, le même dans le document et dans `Repr-Digest`
  (§ 6.6) ; le certificat d'un pair épinglé, et l'utilisateur consulté, jamais
  une connexion silencieuse, quand un pair n'en montre aucun, en montre un
  autre, ou ne chiffre pas (§ 19.6).
- Non protégé : un premier appairage où l'utilisateur ne compare pas les
  empreintes ; le premier usage d'un pair, dont une réponse falsifiée peut
  aussi donner l'empreinte annoncée, à moins que l'utilisateur ne la compare
  (§ 19.6) ; ce que révèlent les tailles et les horaires du trafic (quel
  jeu a été téléchargé) ; un réseau qui coupe la connexion.
- Non protégé, en HTTP en clair choisi pour un serveur à la maison (§ 2.6) : qui est sur le réseau lit tout ce
  qui passe, et qui le modifie décide de ce que l'appareil télécharge et installe, et peut remplacer la clé de
  l'appareil à l'appairage si la personne n'en compare pas l'empreinte. Ce qui tient encore : l'adresse doit être
  locale, un jeton ne vaut rien sans la clé qui signe pour lui, et aucun mot de passe n'est tapé. Une adresse de
  `100.64.0.0/10` peut être le réseau partagé d'un opérateur, et non celui de la maison.

**Un serveur malveillant ou compromis.**

- Protégé : un client n'écrit que les chemins d'un manifeste, sous les
  racines du profil, et demande avant toute racine qui exige un
  consentement (§ 8.2, § 8.3) ; la signature d'un auteur, dont la clé est
  épinglée par homebrew, est vérifiée quoi que dise le serveur, si bien
  qu'un serveur ne peut pas contrefaire la mise à jour d'un auteur
  (§ 8.4) ; un homebrew ne peut pas s'approprier l'identifiant système d'un
  autre (§ 8.3) ; les données d'un portage ne sont jamais récupérées sur le
  réseau (§ 8.6) ; un serveur ne peut pas changer les réglages d'un client
  (§ 15) ; les identifiants de connexion ne vont jamais à des adresses
  externes (§ 7.1) ; chaque document est borné (§ 13) et lu selon la règle
  du `schema` (§ 3.2) ; son icône est vérifiée avant d'être décodée, et jamais
  présentée comme une vérification (§ 4.2) ; un message est affiché en texte
  brut et ne fait rien faire de lui-même à un client : un bouton ouvre un écran
  qui demande comme toujours, un lien montre d'abord son hôte entier, une image
  vient du serveur et est vérifiée, et le client décide de la part de l'écran
  qu'un message occupe (§ 5.9) ; un compagnon qu'il nomme n'est ajouté que par
  l'utilisateur, qui en voit l'hôte, et ne reçoit aucun identifiant d'un autre
  serveur (§ 26).
- Non protégé : ce que dit un message : un serveur peut y écrire n'importe
  quoi, une adresse vers une fausse page comprise ; les jeux et les homebrews non signés sont ce que le serveur
  dit qu'ils sont : ne les installez que depuis un serveur auquel vous faites
  confiance. Un serveur voit ce que demandent ses clients, peut retenir une
  mise à jour ou mentir sur la fiche d'un jeu ou ses classifications (un
  plafond de classification se fie aux classifications du serveur, § 5.6),
  et conserve les sauvegardes telles qu'elles sont envoyées.

**Ce qu'un serveur relaie entre les appareils d'un compte** (§ 28).

- Protégé : il ne peut ni lire ni fabriquer un document, ni en prêter un à un
  autre appareil, nom ou tour ; un plus ancien redonné est en dessous de ce que
  le lecteur a pris.
- Non protégé : il peut retenir des documents, que les lecteurs voient comme un
  membre absent, et il apprend quand chaque appareil passe. Un lecteur qui a
  perdu sa trace, comme après une réinstallation, peut reprendre un vieux
  document, mais jamais comme la preuve qu'un membre est là. Qui détient la clé
  des sauvegardes et un accès au compte peut écrire sous son propre appareil, et
  n'est membre qu'une fois qu'un utilisateur l'a confirmé ; n'importe quel
  appareil du compte qui a la portée peut effacer ce que tous ont laissé, et les
  autres l'envoient alors de nouveau.

**Un jeton ou un appareil volé.**

- Protégé : un jeton lié à la clé de son appareil ne sert à rien sans elle
  (§ 5.4) ; chaque appareil a son propre jeton, que l'utilisateur révoque
  depuis la page du serveur ou une application d'administration (§ 5.1,
  § 5.7), et auquel son propre appareil renonce en se déconnectant (§ 5.8),
  sans moyen de déconnecter les autres ; le serveur ne garde que des
  empreintes des jetons (§ 5.1) ; les
  portées et un plafond de classification limitent ce que peut faire un
  jeton (§ 5.1, § 5.6) ; une adresse d'interrogation qui fuit ne donne rien
  (§ 5.4).
- Signatures contrefaites : une clé ou un R d'ordre faible, ou une
  signature encodée de façon non canonique, est refusée avant l'équation
  de vérification, par tout vérificateur, et une clé d'appareil d'ordre
  faible l'est à l'appairage (§ 8.4, § 5.4) : avec elles, l'équation seule
  accepte une contrefaçon pour environ un message sur 8, pour les requêtes
  comme pour les homebrews.
- Un jeu laissé avec lui aux autres consoles du compte (§ 23) attend que la personne qui les
  tient accepte, sauf si elle a choisi `auto` ; il n'installe rien d'autre qu'un jeu de ce
  serveur.
- Il ouvre un compagnon sans plus de portées qu'il n'en a, et sous le même plafond de
  classification (§ 26.2) ; il est alors à révoquer là-bas aussi.
- Non protégé : un appareil volé détient sa clé et son jeton jusqu'à ce que
  l'utilisateur le révoque ; un jeton porteur seul, qu'un serveur peut
  refuser (§ 5.4), fonctionne pour quiconque le copie.

**Un manifeste hostile** (un chemin qui sort de son dossier, un lien, deux
chemins qui ne diffèrent que par la casse, un sysmodule glissé dedans, une
archive plus grande qu'elle ne le dit).

- Protégé : les règles du § 8.2 sur les chemins, et les racines du profil
  (annexe A) ; un client n'écrit que des fichiers, jamais au travers d'un
  lien, et vérifie chacun par rapport à son manifeste (§ 8.3) ; l'empreinte
  d'un manifeste figure dans la signature d'un auteur (§ 8.4) ; les limites
  du § 13 ; les chemins de données d'un portage sont relatifs à son dossier
  de données, que l'utilisateur approuve une fois (§ 8.6).
- Non protégé : ce que fait un homebrew une fois qu'il tourne.

**Un auteur de homebrew malveillant.**

- Protégé : un changement de clé est refusé sauf si l'utilisateur
  l'accepte, après avoir vu les deux empreintes (§ 8.4) ; un identifiant
  système qu'un autre homebrew a installé est refusé (§ 8.3) ; tout chemin
  hors de ses propres dossiers, comme celui d'un sysmodule, est d'abord
  montré à l'utilisateur (§ 8.3) ; ses exigences sont vérifiées avant qu'il
  soit proposé (§ 8.7).
- Non protégé : une signature prouve qui a fait un homebrew, pas qu'il est
  sûr. Lantern n'examine aucun code et ne l'isole pas : c'est le choix de
  l'utilisateur, et celui de la plateforme.

**Une console perdue.**

- Protégé : elle ne détient aucun mot de passe (§ 5.2) ; l'utilisateur
  révoque son appareil depuis le serveur ou une application
  d'administration sur un téléphone (§ 5.7), et son jeton échoue alors
  immédiatement ; ses sauvegardes restent sur le serveur, pour le compte
  (§ 9).
- Non protégé : ce qui se trouve sur le stockage propre de la console (ses
  sauvegardes, ses jeux, sa clé tant qu'elle n'est pas révoquée) : le
  protéger revient à la plateforme.

**Un miroir ou un pair hostile** (un miroir qui sert d'autres octets, une
console du réseau local qui ment, un pair qui répond lentement ou jamais).

- Protégé : chaque fichier venu d'un miroir ou d'un pair est vérifié par sa
  taille et son SHA-256, d'après le document du serveur, avant d'être
  conservé, ou morceau par morceau d'après l'index du serveur (§ 19.1,
  § 22.5) ; aucun jeton, aucune signature ni aucun cookie ne leur est envoyé
  (§ 19.1) ; un client s'arrête à la taille annoncée, quitte une source qui a
  menti et se rabat sur son serveur (§ 19.7), si bien qu'une source qui ment ou
  disparaît coûte du temps, et jamais un octet faux installé.
- Non protégé : en HTTP en clair, quiconque observe le réseau voit quel
  fichier va où ; un pair ou un miroir peut refuser de servir, ou servir
  lentement. Un miroir voit l'adresse réseau de chaque client, les fichiers
  qu'il lit, quand, et les plages qu'il demande, et peut les garder ou les
  répéter ; avec le temps, il peut relier entre elles les lectures d'une même
  adresse. Il peut se servir d'une autorisation qu'on lui a envoyée, jusqu'à ce
  qu'elle expire, pour lire ce même fichier ailleurs (§ 19.7).

**Une source qui n'est pas celle qu'a nommée le serveur** (§ 19.7 : un nom qui
mène ailleurs, un imposteur sur le réseau).

- Protégé : un client n'envoie son autorisation que sur une connexion dont le
  certificat a le `spki` du serveur, ou que garantit son magasin d'autorités,
  et ne suit aucune redirection ; ce qu'il lit est vérifié comme venant de
  n'importe quel miroir.
- Non protégé : en HTTP en clair sur un réseau privé, un imposteur ou
  quiconque écoute lit l'autorisation, qui vaut ce seul fichier jusqu'à ce
  qu'elle expire.

**Un laissez-passer en de mauvaises mains** (§ 27 : un laissez-passer copié, une
console volée ou révoquée pendant l'absence du serveur, une console qui voudrait
lire plus que sa part).

- Protégé : un laissez-passer ne vaut rien sans la clé de son appareil, et chaque
  requête est signée pour un dépositaire, un fichier et un instant (§ 27.4) ; il ne
  nomme que des fichiers que son appareil pouvait lire, et ne montre à un
  dépositaire que celui qu'il demande (§ 27.2) ; il finit en `offline.lifetime`
  secondes, 30 jours au plus ; un dépositaire qui joint son serveur refuse en une
  minute ce qui a été retiré, et celui qui ne le joint pas, ce qui l'a été avant
  son dernier passage (§ 27.3) ; qui n'a pas le droit de lire un fichier n'apprend
  pas qu'un dépositaire l'a.
- Non protégé : tant qu'un dépositaire est coupé du serveur, un appareil révoqué ou
  volé depuis, ou dont le plafond de classification a été abaissé, y lit encore ce
  qu'il pouvait lire, jusqu'à la fin de son laissez-passer (§ 27.7) ; un dépositaire
  dont l'horloge retarde le lui donne d'autant plus longtemps ; un dépositaire peut
  relier entre elles les demandes d'un même appareil ou d'un même compte.

**Un imposteur parmi les consoles proches, pendant l'absence du serveur.**

- Protégé : un client n'envoie un laissez-passer qu'à un pair pour le certificat
  duquel le serveur a signé une carte, sur cette connexion même, et ne demande rien à
  son utilisateur (§ 27.5) ; ce qu'il reçoit est vérifié par les empreintes qu'il
  tenait de son serveur.
- Non protégé : la propre console d'un membre a une carte, et apprend quel fichier on
  lui demande, et de quelle adresse ; une carte reste valable jusqu'à sa fin, pour une
  console révoquée depuis.

**Quelqu'un sur le réseau local, contre un pair** (l'ordinateur portable
d'un invité, une télévision connectée).

- Protégé : un pair ne sert rien sans une autorisation d'un serveur auquel
  il s'est appairé, pour ce fichier précis, valable quelques minutes
  (§ 19.3, § 19.4), ou un laissez-passer que signe la clé de son détenteur
  (§ 27.4) ; il ne sert que des apps et des paquets de homebrews
  qu'il détient en entier, par leur empreinte, jamais une sauvegarde, une
  clé, un jeton ni un chemin (§ 19.4) ; il est désactivé tant que son
  utilisateur ne l'active pas, ne répond qu'à ses propres réseaux, et
  limite ses téléchargements et ses requêtes (§ 19.4).
- Non protégé : une autorisation vue sur un réseau en HTTP en clair peut
  être rejouée, pour ce même fichier, jusqu'à son expiration ; la réponse
  de découverte d'un pair révèle au réseau son nom et les uid de ses
  serveurs.

**Un déluge de flux d'événements, ou un flux trop curieux** (§ 18).

- Protégé : chaque jeton détient au plus quelques flux, au-delà desquels un
  serveur répond `429` (§ 18.4) ; un flux ne porte que ce que son appelant
  pourrait lire, selon la portée, le compte, la plateforme et le plafond de
  classification (§ 18.2) ; le flux d'un jeton révoqué se termine à son
  battement de cœur suivant (§ 18.1) ; les événements nomment ce qui a
  changé, jamais les documents, qui se lisent avec les droits du jeton.
- Non protégé : un flux dit à son appelant quand quelque chose qu'il peut
  voir a changé, et donc quand le propriétaire du serveur travaille sur la
  bibliothèque.

**Un serveur curieux, pour ce qu'il garde de l'utilisateur** (§ 5.8, § 5.10, § 9.4, § 9.5, § 20).

- Protégé : rien de ce que contient une console n'en sort pour la
  synchronisation sans le consentement de son utilisateur, donné
  nommément pour `installed` (§ 20.1) ; l'utilisateur supprime ce que garde
  le serveur, immédiatement, et une console endormie ne peut pas le
  remettre (§ 20.3, § 20.5) ; l'activité du compte est effacée avec l'âge, et
  par son utilisateur quand il le demande (§ 5.8) ; une sauvegarde chiffrée sur
  l'appareil est faite d'octets que le serveur ne peut pas lire, par une clé
  qu'il ne voit jamais (§ 9.4), et la sauvegarde d'une app n'est jamais autre
  chose (§ 9.5) ; la télémétrie ne part qu'après que son utilisateur a accepté
  ce que le serveur dit en faire, et ce qu'il arrête, depuis n'importe lequel de
  ses appareils, est effacé et n'est pas remis par une console endormie
  (§ 5.10) ; un message choisi par elle le dit et mène à l'arrêter, et les
  messages qui ont été vus ne sont dits que par qui l'a accepté (§ 5.9).
- Non protégé : la télémétrie, une fois envoyée : un serveur peut s'en servir
  autrement qu'il ne le dit, la copier ou la garder, et aucune règle de ce texte
  ne peut l'en empêcher, c'est pourquoi une personne accepte serveur par
  serveur ; les semaines et les jeux qu'elle contient, qui dans un foyer disent
  qui était là ; la qualité de la connexion d'un foyer, par `transfers` ; un classement, quand il suffit de peu de comptes, ou quand tout
  le monde joue au même jeu, d'où d'autres devinent qui joue (§ 5.10) ; la
  liste des téléchargements, aussi longtemps que le serveur la garde : son
  propriétaire peut la lire, ou en garder plus qu'il ne le dit ; les messages,
  que lisent ses administrateurs, et le retrait d'un message par un compte ne le
  cache qu'à lui-même (§ 5.9) ; le moment où l'image d'un message est lue, qui
  laisse deviner que le message a été montré (§ 5.9) ; les métadonnées d'une sauvegarde chiffrée (son titre, ses
  dates, ses tailles et son appareil) ou de celle d'une app (son homebrew, ses
  dates, ses tailles et son appareil), et ce que garde un serveur tant que
  la synchronisation est active ; un serveur peut supprimer une
  sauvegarde, en retenir une ou en rendre une plus ancienne ; un
  utilisateur qui perd à la fois sa clé de sauvegarde et sa phrase perd ses
  sauvegardes chiffrées.

**Une bibliothèque statique** (§ 21) : ce que contient un hébergeur web ou
une clé USB.

- Protégé : la même chose que face à un serveur malveillant : manifestes,
  racines, empreintes et signatures des auteurs sont vérifiés quelle que
  soit la source (§ 8, § 6.6).
- Non protégé : une bibliothèque statique est publique pour quiconque
  atteint ses fichiers, n'a ni jeton, ni plafond de classification, ni
  appairage ; sur un stockage local, rien ne dit qui l'a écrite.

**Un index de morceaux ou une source de morceaux malveillants** (§ 22 :
un serveur ou une bibliothèque statique dont l'index ment, un miroir ou un
pair qui sert d'autres octets pour une plage, un index fait pour qu'un
client écrive plus que le fichier).

- Protégé : l'index est vérifié par la taille et le SHA-256 que donne son
  app ou son paquet, et doit nommer ce fichier-là (§ 22.3) ; chaque morceau
  est vérifié par son SHA-256 avant d'être gardé, et le fichier reconstitué
  par le `sha256` du document avant que quoi que ce soit en soit installé
  (§ 22.3, § 6.6) ; un morceau n'est nommé que par son empreinte, si bien
  qu'un morceau trouvé ailleurs (dans la graine d'un autre jeu, par
  exemple) est fait des mêmes octets, et l'empreinte du fichier fixe leur
  ordre et leur place : aucun morceau n'en remplace un autre ; les morceaux
  s'additionnent pour donner la taille du fichier, chacun de 16 Mio au
  plus, 100 000 au plus dans un index de 8 Mio au plus (§ 13), si bien
  qu'un client n'écrit jamais plus que la taille du fichier, quoi que dise
  un index : rien ne gonfle comme le ferait une archive ; un client peut
  toujours lire le fichier entier à la place.
- Non protégé : les plages qu'un client demande disent à son serveur, ou à
  un miroir, quels morceaux lui manquent, et donc à peu près quelle version
  il avait ; une source malveillante fait perdre à un client du temps et de
  la bande passante jusqu'à ce qu'il se rabatte sur le fichier entier.

**Une page web malveillante** (un site que l'utilisateur ouvre dans le
navigateur où tourne un client Lantern, une page d'une autre origine).

- Protégé : un serveur ne répond qu'aux pages des origines qu'autorise son
  propriétaire (§ 2.5), et ne prend aucun identifiant dans un cookie : une
  page d'une autre origine n'emprunte rien de ce qui appartient à
  l'utilisateur ; la clé d'un client dans un navigateur ne peut pas être
  lue hors du stockage de son origine, et son jeton ne vaut rien sans elle
  (annexe A.7) ; un client dans un navigateur n'atteint que les serveurs
  auxquels son navigateur fait confiance, et ne demande jamais à son
  utilisateur d'accepter un avertissement de certificat (annexe A.7) ; un lien vers la page d'un
  jeu ne change rien en étant ouvert, ne peut pas être encadré, et ne dit rien avant une
  connexion (§ 24.1) ; la liste des jeux va à l'origine exacte d'un site que permet le
  propriétaire du serveur, après un geste, et à personne d'autre, quelle que soit la page qui a
  ouvert la fenêtre (§ 24.2) ; un site ne la prend que de la fenêtre et de l'origine qu'il a
  ouvertes (§ 24.3).
- Non protégé : une adresse mal saisie, ou saisie sur la foi de quelqu'un d'autre, mène à un faux
  serveur, dont la page peut demander un mot de passe : l'hôte est montré d'abord, et les clés
  d'accès (*passkeys*), qu'un navigateur lie à lui, ne donnent rien à un autre. Un script qui
  s'exécute dans un site qui garde une adresse et une liste lit les deux, et rien de plus ;
  un script qui s'exécute dans une page d'une origine
  autorisée (une faille de script intersite du client) se sert de la clé
  tant qu'il s'exécute ; un serveur qui autorise toutes les origines laisse
  n'importe quelle page qu'ouvre son utilisateur lire ce qu'il donne
  anonymement, depuis le réseau de l'utilisateur lui-même (une ludothèque à
  la maison) : `*` est réservé à ce qui est public de toute façon.

**Un jeton d'administration volé.**

- Protégé : il est lié à la clé de son appareil comme tout autre (§ 5.4) ;
  une suppression demande le nom du compte et refuse celui de l'appelant
  (§ 5.7).
- Non protégé : quiconque détient l'appareil et la clé d'un administrateur
  peut supprimer d'autres comptes et leurs données, et lire et écrire des
  messages au nom du serveur (§ 5.9) : la confirmation protège d'une erreur de
  manipulation, pas d'un attaquant. Réservez la
  portée `admin` à peu d'appareils.

Hors du champ : les droits sur les jeux. Lantern sert les propres jeux d'un
utilisateur et n'impose rien (§ 15).

## 17. Conformité

Une suite de conformité (`conformance/`) s'exécute contre l'URL d'un
serveur, avec ou sans jeton, et vérifie chaque exigence de ce texte qu'elle
peut voir de l'extérieur ; chaque contrôle nomme les identifiants qu'il
couvre. Les règles qu'elle ne peut pas voir (celles d'un client, ou
l'intérieur d'un serveur) sont listées par identifiant sur la
[page de traçabilité](https://lantern.boreale.dev/requirements/) du site.
Avec un jeton, elle n'écrit que ce qu'elle supprime ensuite : des
sauvegardes, les sauvegardes d'une app, la télémétrie d'une console qui
n'existe pas, un lot de codes de triche, une demande, des éléments de
synchronisation, les documents d'un groupe, un jeu laissé à son propre appareil, les appareils qu'elle appaire et les invitations qu'elle
crée (ce que l'activité d'un compte en retient demeure, § 5.8), et, avec
`--admin-writes`, un compte à elle, qu'elle supprime ensuite (§ 5.7), ses
messages avec lui (§ 5.9). Avec `--static`, elle vérifie une bibliothèque statique (§ 21) au
lieu d'un serveur, à une adresse ou dans un dossier ; avec `--peer`, un pair
(§ 19.4), jusqu'à remplir ses `slots` de téléchargement ; avec
`--fetch-mirrors`, les octets de chaque miroir que nomme la bibliothèque
(§ 19.2), lus sans jeton ni aucun identifiant du serveur, et ceux des
sources de ses autorisations (§ 19.7), lus avec la seule autorisation ; avec
`--second`, qu'un autre serveur et celui-ci s'accordent sur les fichiers qu'ils listent
tous les deux, et qu'un client peut en lire un chez les deux (§ 22.6) ; avec
`--origin`, les réponses à une page de cette origine, requêtes
préliminaires comprises (§ 2.5), d'un serveur ou d'une bibliothèque
statique en HTTP. Ses contrôles de
limitation de débit de l'appairage et des invitations passent en dernier :
ils laissent l'adresse de la suite limitée pendant un moment. Un serveur de référence (`server/`) sert un dossier de paquets et
de homebrews, l'exporte sous forme de bibliothèque statique, et passe la
suite ; `server/peer.py` est un pair de référence.

**Niveaux.** Une implémentation est conforme à un niveau :

| Niveau | Contenu |
|---|---|
| `Lantern Core` | Transport, versions et poignée de main (§ 2–4) ; jetons, appairage et requêtes signées quand elle délivre des jetons (§ 5.1–5.4) ; la bibliothèque quand elle est proposée, avec ce qui manque, les changements et les sections quand ils sont proposés, et les fichiers (§ 6), avec leur file quand elle est proposée (§ 25) ; les compagnons quand ils sont proposés (§ 26) ; erreurs, limites et mise en cache (§ 12–14) |
| `+titles` | Titres (§ 7) |
| `+homebrew` | Homebrews, paquets, manifestes, signatures, portages et exigences (§ 8) |
| `+saves` | Sauvegardes (§ 9) |
| `+cheats` | Codes de triche, et leur écriture quand elle est proposée (§ 10) |
| `+requests` | Demandes (§ 11) |
| `+account` | Son propre compte : déconnexion, appareils, activité (§ 5.8) |
| `+messages` | Messages : une conversation, ce qui est lu, le retrait, les limites, et le côté des administrateurs avec `admin` ; les blocs, images, boutons et vues qu'il annonce (§ 5.9) |

| `+admin` | Administration, invitations, plafonds de classification, suppression de comptes (§ 5.5–5.7), et décisions sur les demandes quand les demandes sont proposées (§ 11) |
| `+events` | Événements : le flux, l'interrogation longue et leurs limites (§ 18) |
| `+peers` | Autorisations, miroirs et sources (§ 19.2, § 19.3, § 19.7) ; avec `--peer`, le profil du pair (§ 19.4) |
| `+offline` | Les laissez-passer d'un serveur : leur forme, leur liste, ce qui a été retiré, les cartes (§ 27) |
| `+sync` | Synchronisation : collections, règle de fusion, suppression (§ 20) |
| `+encrypted_saves` | Sauvegardes chiffrées de bout en bout conservées telles qu'envoyées (§ 9.4) |
| `+app_backups` | Les sauvegardes propres d'une app, toujours chiffrées : conservées telles qu'envoyées, refusées en clair, limitées, effacées (§ 9.5) |
| `+telemetry` | Télémétrie : ce que dit le serveur, un document gardé, refusé, arrêté et effacé, et jamais remis ; les classements qu'on en tire (§ 5.10) |
| `+pickups` | Jeux laissés à une console : ce que chacune accepte, laisser, refus, états, annuler (§ 23) |
| `+deltas` | Mises à jour différentielles : les index de morceaux, leur route et les morceaux qu'ils nomment (§ 22) |
| `+groups` | Les appareils d'un même compte ensemble : des documents gardés tels qu'envoyés, refusés en clair, limités, effacés, et refusés à un jeton qui n'y a pas droit (§ 28) |
| `Lantern Static` | Une bibliothèque statique : son organisation, ses documents et ses fichiers (§ 21), sans les routes d'un serveur |

Un serveur sans bibliothèque (§ 6) atteint `Lantern Core` comme un autre.

La suite affiche les niveaux qu'atteint un serveur : un niveau est atteint
quand sa famille est proposée à l'appelant (`Lantern Core` demande la portée
`library` là où il n'y a pas de bibliothèque), qu'aucun de ses contrôles
n'échoue, et qu'aucun n'a été laissé de côté faute de jeton ou de portée
(exécutez-la avec un jeton qui détient toutes les portées, et anonymement
sur un serveur public). Chaque niveau d'un serveur exige `Lantern Core` ;
`Lantern Static` est à part, pour une bibliothèque statique lue avec
`--static`.

**Le nom.** Seule une implémentation qui passe la suite à un niveau peut se
dire « Lantern compatible » et afficher le badge, avec ce niveau et la
version du texte : « Lantern compatible 0.9 · Core +titles ». Les badges et
le registre des implémentations sont
[sur le site](https://lantern.boreale.dev/conformance/) ; une
implémentation rejoint le registre par une pull request accompagnée de son
rapport.

**Vecteurs de test** (`vectors/`), pour les bibliothèques de clients et de
serveurs : requêtes signées (§ 5.4), signatures de homebrews (§ 8.4),
l'icône d'un serveur (§ 4.2), empreintes SPKI (§ 5.3), chemins (§ 8.2), `version_code` par profil
(annexe A), exigences (§ 8.7), `requires` et `includes` d'une app (§ 6.1, § 6.3), les consoles pour lesquelles un paquet est fait (§ 6.1, § 8.2), plafonds de classification (§ 5.6), ce qu'un client montre d'un message (§ 5.9), la télémétrie (§ 5.10), ce qui ralentit un téléchargement (§ 5.10, § 6.7), une maintenance (§ 4.4), les jeux laissés à une console (§ 23), les liens depuis un site (§ 24), une file (§ 25), les compagnons d'un serveur (§ 26), les laissez-passer, les preuves, les cartes et ce qui a été retiré (§ 27),
sauvegardes chiffrées et phrases de récupération (§ 9.4), les sauvegardes propres d'une app (§ 9.5), autorisations
(§ 19.3) et leurs sources (§ 19.7), règle de fusion de la synchronisation (§ 20.4), JSON canonique
(§ 2.3), organisation statique (§ 21.1), morceaux et leurs index (§ 22)
et un fichier chez plusieurs serveurs (§ 22.6), chaque cas avec ce que décide un lecteur.

## 18. Événements (fonctionnalité `events`)

Ce qui a changé, poussé par le serveur au moment où cela arrive, pour qu'un
client en arrière-plan (le homebrew d'une console pendant que son
utilisateur joue, une intégration domotique comme boreale-ha) l'apprenne
sans relire la bibliothèque encore et encore. Deux voies portent les mêmes
événements : un flux (18.1), et l'interrogation longue (18.3) pour un client
qui ne peut pas garder une connexion ouverte. L'annexe B.10 dit comment une
console et une intégration domotique s'en servent.

### 18.1 Le flux

`GET <base>/v1/events`, avec `Accept: text/event-stream`, répond `200`
avec `Content-Type: text/event-stream` et `Cache-Control: no-store`, et
garde la réponse ouverte : des Server-Sent Events, tels que les définit le
standard HTML du WHATWG.

```text
retry: 5000

id: s_9f2c01aa_1042
event: ready
data: {"schema":1}

: heartbeat

id: s_9f2c01aa_1043
event: request
data: {"schema":1,"id":"r_7Qm2","platform":"switch","title_id":"0100ABCD00010000","status":"done"}
```

- L'`id` de chaque événement est un jeton de `GET <base>/v1/changes`
  (§ 6.4) : le flux et `changes?since=` partagent leurs jetons. Un serveur
  MUST donner à chaque événement un `id` qu'accepte `changes?since=`, et qui
  reprend juste après cet événement. [L-18.1-1]
- Un flux MUST commencer par un champ `retry`, les millisecondes qu'un
  client attend avant de se reconnecter, puis un événement `ready` dont
  l'`id` est le jeton à partir duquel il part : celui que le client a
  donné, ou le jeton courant. [L-18.1-2] Un client qui s'est connecté sans
  jeton apprend ainsi où il en est.
- Un client reprend avec `Last-Event-ID: <token>`, ou `?since=<token>`
  quand il ne peut pas poser l'en-tête (la requête l'emporte). Le serveur
  MUST alors envoyer, après `ready`, chaque événement postérieur à ce jeton
  que l'appelant peut voir, dans l'ordre, puis les nouveaux à mesure qu'ils
  arrivent. [L-18.1-3] Il MUST envoyer ces événements avant le premier
  battement de cœur du flux, pour qu'un client sache, à ce battement, qu'il
  est à jour. [L-18.1-10] Un jeton trop ancien pour le serveur MUST donner
  `410` `gone`, et un jeton qu'il n'a jamais donné `400` (ou `410`, comme
  pour `since`, § 6.4), avant que le flux ne commence. [L-18.1-4] Le client
  relit alors ce qu'il affiche (la bibliothèque, ses demandes) et se
  connecte sans jeton.
- `data` est une ligne de JSON, un document avec son `schema` (§ 3.2). Un
  lecteur MUST ignorer un événement dont il ne connaît pas l'`event`, et un
  événement dont le document est d'un `schema` plus récent. [L-18.1-5]
- Un serveur MUST écrire une ligne de commentaire (`:` suivi de n'importe
  quoi) ou un événement au moins toutes les `limits.heartbeat` secondes,
  pour que le client, et les mandataires entre eux, voient le flux en vie.
  [L-18.1-6] Un client qui n'entend rien pendant deux fois cette durée se
  reconnecte.
- Un serveur MUST NOT appliquer de `Content-Encoding` à un flux : chaque
  événement part dès qu'il est écrit. [L-18.1-7]
- La requête est authentifiée, et signée quand son jeton est lié (§ 5.4),
  une fois, à l'ouverture du flux. Un serveur MUST terminer le flux d'un
  jeton révoqué, ou d'un compte gelé ou supprimé, au plus tard à son
  battement de cœur suivant (§ 5.7). [L-18.1-8] Un serveur MAY terminer
  n'importe quel flux quand il le veut, au bout d'une heure par exemple :
  le client se reconnecte avec le dernier `id` qu'il a lu.
- Un client MUST attendre au moins `retry` avant de se reconnecter, et
  espacer ses tentatives comme le dit l'annexe B.2 tant que la connexion
  échoue. [L-18.1-9]

### 18.2 Les événements

| `event` | Qui le reçoit | `data` |
|---|---|---|
| `ready` | Chaque flux | `{"schema":1}` : le flux commence (18.1). |
| `library` | Portée `library` | `{"schema":1, "families":["apps","titles","homebrew","cheats"], "platforms":["switch"]}` : quelque chose de ces familles a changé sur ces plateformes. Le client relit leurs changements (§ 6.4, § 7.3) ou leurs listages. |
| `request` | Portée `requests` : les demandes du compte lui-même ; portée `admin` : celles de tous les comptes, avec leur `user` | `{"schema":1, "id", "platform", "title_id", "status"}` (§ 11), à chaque changement du tableau du § 11 ; `"deleted": true` à la place de `status` quand elle a été retirée. |
| `pairing` | Portée `admin` | Un appairage en attente d'approbation, tel que le liste le § 5.7 : `{"schema":1, "id", "code", "device", "key", "expires"}`. |
| `save` | Portée `saves` : les sauvegardes du compte lui-même | Une sauvegarde conservée : `{"schema":1, "platform", "title_id", "save_id", "created", "device"}` (§ 9). |
| `sync` | Portée `sync.read` : celles du compte lui-même | `{"schema":1, "collection":"wishes", "rev":42}` : une collection a changé (§ 20). |
| `message` | Portée `messages` : la conversation du compte lui-même, annonces comprises ; portée `admin` : celle de chaque compte, avec son `user` | Un message a été écrit : `{"schema":1, "id", "from", "level", "unread", "unread_quiet"}` (§ 5.9). Quand seul ce qui est lu, retiré ou répondu a changé, `{"schema":1, "unread"}`, sans `id`, au compte seul. |
| `maintenance` | Chaque flux | `{"schema":1, "active":true, "spread":60}` : la `maintenance` de la poignée de main a changé (§ 4.4). Le client relit la poignée de main, après une attente qu'il tire au hasard entre 0 et `spread` secondes (0 à 3600). |
| `pickup` | Portée `pickups` : ceux du compte lui-même | `{"schema":1, "id", "console", "platform", "title_id", "state"}` (§ 23.3) : un retrait a été laissé ou a changé d'état ; `"deleted": true` à la place de `state` quand il a été annulé. |
| `turn` | Portée `library` : l'appareil dont c'est le tour, lui seul | `{"schema":1, "hold":60}` : son tour est venu (§ 25), et lui est gardé `hold` secondes (10 à 600). Le client demande son fichier. |
| `shutdown` | Chaque flux | `{"schema":1, "retry":30}` : le serveur s'arrête ; le client se reconnecte au moins `retry` secondes plus tard. |

- Un serveur MUST n'envoyer à un appelant que les événements de ce qu'il
  pourrait lire avec son jeton : de ses portées et de son compte, de sa
  plateforme quand il en a nommé une (`Lantern-Platform` ou `?platform=`,
  § 4.3), et dans les limites de son plafond de classification (§ 5.6).
  [L-18.2-1] Un événement `library` ne nomme que les familles et les
  plateformes dont l'appelant voit un changement ; un changement qu'il ne
  peut pas voir ne lui donne aucun événement. Un événement qui nomme un titre
  (`request`, `save`, `pickup`) n'est pas envoyé à un jeton dont le plafond cache ce
  titre, que ce soit la demande ou la sauvegarde du compte lui-même, ou un
  jeton de la portée `admin` ; un titre que le serveur n'a pas est non classé,
  comme au § 5.6.
- Un serveur SHOULD envoyer `shutdown` à chaque flux avant de s'arrêter
  volontairement. [L-18.2-2]
- Un événement `message` MUST NOT contenir le texte du message, son auteur ni
  son sujet. [L-18.2-3] `unread` est le compte du compte au moment des faits,
  seulement dans les événements de la portée `messages`, comme `unread_quiet`
  là où le serveur a le niveau `quiet` ; `level` est là sur un message du
  serveur ; `user` est absent pour une annonce. Un client qui signale à son
  utilisateur un nouveau message le fait pour un événement avec un `id` dont le
  `from` est `server` et dont le `level` n'est pas `quiet` : les autres ne font
  que mettre à jour un compteur ou un écran.
- Un client MUST attendre comme le dit l'événement `maintenance` avant de relire la poignée
  de main. [L-18.2-4] `active` dit si une maintenance est en cours. L'événement ne contient
  aucun `text`. Un serveur qui termine ses flux pour une maintenance l'envoie d'abord.
- Un événement dit ce qui a changé, jamais les documents : le client les
  lit sur leurs routes, selon leurs propres règles, et les `data` d'un
  événement restent petites (§ 13). Une version ultérieure peut ajouter des
  événements.

### 18.3 Interrogation longue

`GET <base>/v1/changes?since=<token>&wait=<seconds>` : les mêmes
événements, pour un client qui ne peut pas garder un flux ouvert (une
console qui se met en veille, un mandataire qui coupe les réponses
longues).

- Avec `wait`, un serveur MUST répondre dès qu'un événement que l'appelant
  peut voir survient après `since`, ou une fois `wait` secondes écoulées, au
  premier des deux ; un `wait` supérieur à `limits.wait` est ramené à cette
  valeur. [L-18.3-1]
- Son document MUST être celui du § 6.4, avec `events` : chaque événement
  postérieur à `since` que le flux enverrait à cet appelant, chacun
  `{"id", "event", "data"}`, dans l'ordre (sauf `ready` et `shutdown`),
  `[]` quand l'attente s'est terminée sans événement ; son `since` reprend
  après le dernier d'entre eux. [L-18.3-2]
- `wait` sans `since`, ou qui n'est pas un entier à partir de 0, MUST
  donner `400`. [L-18.3-3]
- Le client redemande aussitôt avec le nouveau `since` ; il n'attend
  (annexe B.2) qu'après une erreur.

### 18.4 Limites

- Un serveur qui propose `events` MUST donner, dans les `limits` de sa
  poignée de main : `heartbeat`, le nombre maximal de secondes entre deux
  battements de cœur, de 5 à 60 ; `event_streams`, combien de flux un jeton
  peut détenir à la fois (pour un appelant anonyme : une adresse), au moins
  1 ; et `wait`, l'attente la plus longue d'une interrogation longue, de 30
  à 300 secondes. [L-18.4-1]
- Au-delà d'`event_streams`, un serveur MUST répondre `429` `slow_down`,
  avec un `Retry-After` d'au plus `heartbeat` secondes : d'ici là, il a vu
  si un flux plus ancien du jeton écoute encore. [L-18.4-2]
- Un serveur MUST aussi tenir au plus `event_streams` interrogations
  longues d'un jeton en attente à la fois (pour un appelant anonyme : une
  adresse), comptées à part de ses flux : un flux ne prend pas la place
  d'une interrogation, ni l'inverse. Au-delà, la réponse est celle de la
  ligne précédente. [L-18.4-4]
- Un client SHOULD détenir un seul flux par serveur, et aucun tant qu'il
  n'a rien à montrer de ce que disent les événements. [L-18.4-3]

## 19. Miroirs et pairs (fonctionnalité `peers`)

Un fichier, c'est son SHA-256 (§ 6.6, annexe B.5) : quiconque sert ses
octets sert le fichier, et un client les vérifie de la même façon d'où
qu'ils viennent. Un client peut donc prendre un fichier de sa bibliothèque
quelque part de plus proche que son serveur : un **miroir** que nomme le
serveur, ou un **pair**, une console appairée sur le même réseau qui le
détient déjà. Seuls des fichiers passent par là, par leur empreinte : des
apps et des paquets de homebrews, jamais une sauvegarde, un document, ni
rien qui soit désigné par un chemin. Quand le serveur est absent, aucune
autorisation n'est faite : le § 27 dit comment un client continue.

### 19.1 Ce que vérifie un client, quelle que soit la source

- Un client MUST vérifier la taille et le SHA-256 de ce qu'un miroir ou un
  pair a servi par rapport au document de son serveur (celui de l'app, ou
  celui du paquet) avant d'en conserver ou d'en installer quoi que ce soit,
  ou chacun de ses morceaux par rapport à l'index de son serveur (§ 22.3,
  § 22.5), en traitant miroirs et pairs comme non fiables : rien de ce qu'ils disent
  (une taille, un en-tête, une redirection, un document) ne décide de quoi
  que ce soit. [L-19.1-1]
- Un client MUST NOT envoyer à un miroir ou à un pair son jeton, ses
  signatures, un cookie ni aucun identifiant de connexion de son serveur
  (§ 2) ; un pair (§ 19.4), ou un miroir nommé dans les `sources` d'une
  autorisation (§ 19.7), reçoit une autorisation, et rien d'autre,
  hormis un laissez-passer et ce qui va avec lui (§ 27.4).
  [L-19.1-2]
- Un client SHOULD cesser de lire une source dès qu'elle a donné plus
  d'octets que la taille, et prendre le fichier sur son serveur quand ce
  qu'a donné une source échoue à sa vérification. [L-19.1-3]

### 19.2 Miroirs

Une app (§ 6.1) ou un paquet de homebrew (§ 8.2) MAY porter `mirrors`, au
plus 8 autres adresses des mêmes octets : `[{"url":
"https://mirror.example.org/frostline.nsz"}]`.

- L'`url` d'un miroir est absolue, en `https`, ou en `http` pour une
  adresse d'un réseau privé : `10.0.0.0/8`, `172.16.0.0/12`,
  `192.168.0.0/16`, `fc00::/7` ou `fe80::/10`, ou de bouclage, pour les
  tests (§ 2). Un client MUST NOT lire un miroir en HTTP en clair à une
  autre adresse. [L-19.2-1]
- Un serveur MUST ne nommer comme miroir qu'une adresse qui sert exactement
  les octets du fichier, et n'y mettre aucun de ses jetons. [L-19.2-2]
- Un client lit un miroir comme un fichier (§ 6.6), avec `Range` pour
  reprendre. Un miroir est une indication : un client peut l'ignorer, et
  prend le fichier sur son serveur quand le miroir échoue.

Quiconque connaît une telle adresse peut lire le fichier. Un miroir qui ne sert
que ceux que son serveur autorise est nommé ailleurs, avec une autorisation :
§ 19.7.

### 19.3 Autorisations

Un pair ne sert un fichier qu'à un client que son serveur autorise à le
lire. Le serveur le dit par une **autorisation** (grant) : une courte
déclaration, signée par une clé propre au serveur, qu'un pair vérifie sans
rien demander à personne.

`GET <base>/v1/grants/sha256/{hex}`, avec la portée `library` →

```json
{"schema": 1, "sha256": "3a7bd3e2…", "size": 734003200,
 "grant": "eyJleHAiOjE3OTMzNDYwMDAsInB1cnBvc2UiOi…Iq9k",
 "expires": "2026-10-30T09:40:00Z",
 "sources": [{"url": "https://north.example.org/lantern/v1/blobs/sha256/3a7bd3e2…",
              "spki": "4a5fd3e0…"}]}
```

`sources`, facultatif, nomme les miroirs qui servent le fichier au détenteur de
cette autorisation (§ 19.7).

- Le serveur MUST répondre `200` avec une autorisation seulement pour un
  fichier qu'il servirait à l'appelant (selon ses portées et sa
  plateforme, dans les limites de son plafond de classification : § 5.6),
  et `404` sinon, comme pour un fichier qu'il n'a pas. [L-19.3-1]
- Une autorisation s'écrit `<payload>.<signature>`, chacun en base64url
  sans remplissage. Le contenu est formé des octets UTF-8 de l'objet JSON
  `{"exp":<Unix seconds>,"purpose":"lantern-grant-1","sha256":"<hex>","size":<bytes>,"uid":"<server's uid>"}`,
  avec ces clés dans cet ordre et sans espace, `uid` étant celui de la
  poignée de main du serveur (§ 4.2) ; la signature est la signature
  Ed25519 (RFC 8032) de ces octets par la clé d'autorisation du serveur,
  dont la poignée de main donne la clé publique dans `peers.key`. Vecteurs
  de test : `vectors/grants.json`.
- L'`exp` d'une autorisation MUST se situer au plus
  `peers.grant_lifetime` secondes dans le futur, et `peers.grant_lifetime`
  valoir au plus 900. [L-19.3-2] Une autorisation désigne un fichier d'un
  serveur : quiconque la détient peut lire ce fichier sur un pair, comme
  son détenteur le pourrait sur son serveur.
- La clé d'autorisation MUST ne signer que les autorisations et les déclarations
  du § 27, chacune avec son propre `purpose`, et rester sur
  le serveur, sa clé publique, `peers.key`, étant la même pour chaque
  appelant. [L-19.3-3] Un serveur ne la change que si elle fuit : un pair
  refuse alors ses autorisations jusqu'à ce qu'il relise la poignée de
  main.

### 19.4 Pairs

Une console appairée MAY servir aux autres appareils de son réseau les
fichiers de son serveur qu'elle détient : c'est alors un **pair**. Cette
fonction est désactivée tant que son utilisateur ne l'active pas.

Un pair a une seule route, sous un chemin de base qui lui est propre (la
`base` de sa réponse de découverte) : `GET <peer base>/v1/blobs/sha256/{hex}`,
avec `Lantern-Grant: <grant>` → le fichier dont le SHA-256 est `<hex>`,
servi comme le dit le § 6.6 : `Range`, un `ETag` fort, `Repr-Digest`,
`Content-Length`, `Accept-Ranges` ; de même pour `HEAD`. Un pair qui accepte les
laissez-passer en a d'autres (§ 27.4, § 27.5).

Un pair MUST :

- ne servir un fichier qu'avec une autorisation qui se vérifie avec la
  `peers.key` du serveur dont elle nomme l'`uid`, un serveur auquel il
  s'est appairé et dont il a lu la poignée de main sur la connexion
  épinglée (§ 5.3), dont l'`exp` n'est pas dépassé selon son horloge et
  dont le `sha256` est celui du chemin, ou avec un laissez-passer qu'il a
  vérifié comme le dit le § 27.4, et répondre `403` `forbidden` sinon ;
  [L-19.4-1]
- ne servir que des fichiers qu'il détient en entier, dont il a vérifié la
  taille et le SHA-256 d'après le document de son serveur, et seulement des
  apps et des paquets de homebrews : jamais une sauvegarde, une clé, un
  jeton, un document ni rien qui soit désigné par un chemin ; un fichier
  qu'il ne détient pas donne `404` `not_found` ; [L-19.4-2]
- ne servir que tant que son utilisateur le permet, et seulement aux
  adresses de ses propres réseaux ; [L-19.4-3]
- servir au plus `slots` téléchargements à la fois (sa réponse de
  découverte, de 1 à 8), et quelques requêtes par seconde et par adresse,
  en répondant `429` `slow_down` avec `Retry-After` au-delà ; [L-19.4-4]
- répondre aux erreurs comme le dit le § 12, en `application/problem+json`,
  sans `WWW-Authenticate` : un pair n'accepte aucun jeton. [L-19.4-5]

Un pair parle HTTP en clair sur un réseau privé (les adresses du § 19.2),
jamais sur un lien entre deux appareils (§ 19.8),
ou HTTPS avec un certificat à lui, dont aucune autorité ne se porte garante et
qu'un client épingle comme le dit le § 19.6. Ce qu'il sert est vérifié par son
empreinte, et rien de secret ne lui parvient qu'une autorisation, valable pour
un fichier pendant quelques minutes ; mais une connexion que personne ne
vérifie ne cache rien au réseau, et une autorisation envoyée à un imposteur
est une autorisation qu'il lit. Un client MUST NOT envoyer une autorisation en HTTP en clair à une adresse hors d'un
réseau privé. [L-19.4-6]

### 19.5 Trouver des pairs

- Un client qui cherche des pairs ajoute `"peers": true` à son datagramme de
  découverte (§ 4.1). Un pair ne répond qu'à un tel datagramme, en unicast,
  avec `{"schema":1, "lantern":"peer", "uid":"<the peer's own uid>",
  "name":"Lea's Switch", "port":47116, "base":"/lantern", "tls":false,
  "slots":2, "servers":["6f1c2a8e-…"]}` : `servers` sont les uid des
  serveurs dont il accepte les autorisations, et `tls` dit s'il parle
  HTTPS ; un pair qui le fait ajoute `"spki":"<hex>"`, l'empreinte de son
  certificat (§ 19.6). Sa réponse MUST avoir cette forme, rester dans les limites du
  § 4.1, et ne venir que d'un pair activé. [L-19.5-1] Un client plus ancien
  que cette version ignore une réponse dont le `lantern` n'est pas
  `server`.
- Un pair MAY aussi s'annoncer par DNS-SD sous `_lantern-peer._tcp`, avec
  les clés TXT `uid=<the peer's own uid>`, `servers=<uid>,…`, `path=<base>`,
  `v=1` et `tls=0` ou `1`, et `spki=<hex>` quand `tls=1`.
- Un pair qui parle HTTPS MUST donner `spki` dans sa réponse et dans son
  enregistrement TXT : le SHA-256 du `SubjectPublicKeyInfo` DER du certificat
  qu'il sert (§ 5.3), 64 chiffres hexadécimaux en minuscules. Un pair qui parle
  HTTP en clair n'en donne aucun. [L-19.5-3]
- Un pair qui s'annonce par DNS-SD MUST donner `uid` dans son enregistrement
  TXT, celui de sa réponse (la forme du § 4.2 : un UUID en minuscules). Le nom
  de l'instance DNS-SD est une étiquette pour l'utilisateur, comme `name` :
  n'importe qui sur le réseau peut le prendre, il n'est pas unique, et ce n'est
  pas un `uid`. [L-19.5-4]
- Un client prend l'`uid` d'un pair dans la clé TXT `uid`, ou dans la réponse
  d'un datagramme (§ 4.1) envoyé à l'adresse du pair. Il MUST NOT prendre le
  nom d'instance, le `name` ni l'adresse pour un `uid`. Un enregistrement dont
  l'`uid` n'est pas un UUID, ou qu'un autre `uid` contredit (l'enregistrement
  et une réponse de la même adresse, ou deux enregistrements d'une même
  instance), est un pair qu'il ne peut pas identifier. [L-19.5-5]
- Un enregistrement sans `uid` (un pair plus ancien que cette version) laisse
  au client le datagramme : il MAY interroger cette adresse, et utilise l'`uid`
  d'une réponse qui en vient. Sans réponse, il a un pair sans `uid`. Un client
  MUST NOT garder ni chercher d'épinglage pour un pair sans `uid` (§ 19.6).
  [L-19.5-6]
- Un client interroge les pairs dont les `servers` contiennent l'`uid` de
  son serveur ; il MAY d'abord demander `HEAD` à un pair, pour voir s'il
  détient le fichier. Une réponse est une indication, comme la découverte
  (§ 4.1).
- Un client SHOULD chercher des pairs au plus une fois par minute, et lire
  un fichier depuis au plus 2 pairs à la fois. [L-19.5-2]

### 19.6 Se fier à la connexion d'un pair

Le certificat d'un pair est le sien, si bien qu'aucune autorité ne peut s'en
porter garante ; un client l'épingle plutôt, comme il épingle celui de son
serveur (§ 5.3), et demande à son utilisateur quand il ne le peut pas. Ce que
sert un pair reste vérifié par son empreinte (§ 19.1) : cette section protège ce
que l'empreinte ne peut pas, l'autorisation qu'envoie un client et qui la lit,
et le fait que la connexion n'est pas celle qu'a ouverte un imposteur du réseau
local.

Un client garde, par profil de console, un **épinglage de pair** pour chaque
`uid` de pair que son utilisateur lui a permis d'utiliser : `tls` avec
l'empreinte (`spki`) du certificat, ou `plain`. Le client lit la réponse du pair
(§ 19.5) et, en HTTPS, le certificat de la connexion qu'il va utiliser, et met
le pair dans un état :

| État | Quand | Ce que fait le client |
|---|---|---|
| **Connu** | Un épinglage existe et correspond : pour `tls`, l'empreinte du certificat est celle de l'épinglage, et le `spki` de la réponse, quand elle en donne un, aussi (une réponse sans `spki` n'y change rien) ; pour `plain`, le pair répond en HTTP en clair. | Continue. |
| **Première rencontre** | Pas d'épinglage, ou un `plain` ; le pair parle HTTPS, annonce `spki` et son certificat a cette empreinte. | L'épingle, montre sa forme courte (§ 5.3) dans sa liste de pairs, continue. |
| **Non épinglable** | Pas d'épinglage, ou un `plain` ; le pair parle HTTPS et n'annonce aucun `spki` (un pair plus ancien), ou son certificat n'est pas celui qu'il annonce. | Demande. |
| **Changé** | Un épinglage `tls` existe et le certificat du pair, ou le `spki` qu'il annonce, est un autre. | Demande. |
| **Rétrogradé** | Un épinglage `tls` existe et le pair répond maintenant en HTTP en clair (un épinglage `plain`, et un pair qui parle maintenant HTTPS, sont les deux premières lignes ci-dessus). | Demande. |
| **Non protégé** | Pas d'épinglage ; le pair parle HTTP en clair. | Demande. |

- Un client MUST en décider avant d'envoyer à un pair une autorisation ou quoi
  que ce soit hors la poignée de main TLS, sur la connexion même qu'il utilise
  ensuite, et MUST NOT envoyer l'autorisation dans les états qui demandent tant
  que son utilisateur n'a pas choisi. [L-19.6-1] Un pair dont son serveur se porte
  garant par une carte n'est dans aucun de ces états : le client peut lire d'abord la
  carte, ce qui n'apprend rien au pair (§ 27.5). Il calcule l'empreinte à partir
  du certificat que présente cette connexion, comme le dit le § 5.3 ; il ignore
  les dates, les noms et la chaîne du certificat, dont personne ne se porte
  garant, et ne propose toujours aucun protocole plus ancien que TLS 1.2 (§ 2).
  [L-19.6-2]
- Dans un état qui demande, un client MUST dire ce qui ne va pas avec des mots
  que lit son utilisateur : un pair qui ne montre aucune empreinte, un
  certificat qui n'est pas celui qu'il annonce, un certificat ou une protection
  qui a changé depuis la dernière utilisation du pair, un pair qui ne chiffre
  pas (son autorisation et le fichier traversent le réseau en clair, à la portée
  de qui écoute). [L-19.6-3]
- Il MUST proposer trois choix, le troisième étant celui par défaut : **se fier
  une fois** (ce transfert seulement, rien de gardé), **épingler** (garder ce
  que montre le pair maintenant, `tls` avec l'empreinte qu'il présente ou
  `plain`, à la place de tout épinglage antérieur, pour ce pair dorénavant) et
  **refuser** (le fichier vient de son serveur ou d'une autre source, § 19.1).
  [L-19.6-4] Pour un pair sans `uid` (§ 19.5), qui n'a pas d'épinglage à garder,
  il ne propose que le premier et le troisième, et le pair est dans un état qui
  demande quoi que dise la table d'épinglage : **Non épinglable** quand il parle
  HTTPS, **Non protégé** quand il parle HTTP en clair. [L-19.6-10]
- Un client MUST NOT choisir pour son utilisateur : il ne se fie pas une fois ni
  n'épingle de lui-même, ni après un délai, ni pour un pair utilisé auparavant,
  ni parce que la réponse du pair le lui demande. Un client qui n'a personne à
  qui demander (un transfert en arrière-plan) refuse. [L-19.6-5]
- Un client MUST NOT utiliser l'épinglage d'un `uid` pour un autre, et un
  épinglage appartient à un pair, pas à une adresse : un pair qui change
  d'adresse le garde, et une adresse qui répond avec un autre `uid` n'en a
  aucun. [L-19.6-6]
- Un client SHOULD laisser son utilisateur voir les pairs qu'il a épinglés et en
  oublier un, ce qui le remet en **Première rencontre** ou **Non protégé**.
  [L-19.6-7]
- Un pair qui parle HTTPS SHOULD montrer la forme courte de son empreinte
  (§ 5.3) là où son utilisateur active le partage, pour que l'utilisateur puisse
  la comparer à celle que montre un client. [L-19.6-8]

Un épinglage protège chaque usage après le premier. Le premier, **Première
rencontre**, repose sur la réponse d'un datagramme, qui ne prouve rien (§ 4.1) :
un imposteur qui répond avant le vrai pair est épinglé par un client qui ne l'a
jamais vu. Comparer la forme courte, comme le permet la dernière règle ci-dessus,
ferme cela, et un client peut demander la comparaison avant d'épingler. Un pair
dont le certificat est renouvelé apparaît comme **Changé** :

- Un pair SHOULD garder sa clé quand il renouvelle son certificat. [L-19.6-9]

### 19.7 Miroirs qui demandent une autorisation

Un serveur qui a beaucoup d'appareils peut laisser l'envoi des fichiers à des
miroirs à lui, sans les ouvrir à tout le monde : un tel miroir ne sert un
fichier qu'avec une autorisation, comme le fait un pair. Le serveur les nomme
dans la réponse d'autorisation (§ 19.3), dans `sources` : 8 au plus, dans
l'ordre où les essayer, choisis pour cet appelant à ce moment.

```json
"sources": [{"url": "https://north.example.org/lantern/v1/blobs/sha256/3a7bd3e2…", "spki": "4a5fd3e0…", "load": "low"},
            {"url": "http://192.168.1.30:47117/lantern/v1/blobs/sha256/3a7bd3e2…"}]
```

- `url` : l'adresse absolue du fichier sur ce miroir, de la forme que le
  § 19.2 donne à celle d'un miroir.
- `spki`, facultatif, avec une adresse `https` seulement : le SHA-256 du
  `SubjectPublicKeyInfo` DER du certificat du miroir (§ 5.3), 64 chiffres
  hexadécimaux en minuscules, pour un miroir dont aucune autorité ne garantit
  le certificat.
- `load`, facultatif : à quel point ce miroir est occupé, tel que le sait son
  serveur quand il répond : `low` (peu), `medium` (moyennement) ou `high`
  (beaucoup). Il vaut une minute.

Elles sont là, et non dans le document de l'app, pour qu'un miroir qui arrive ou
s'en va ne change aucun catalogue. Sans `sources`, ou avec une liste vide, il n'y
a pas de tel miroir. Un client qui ne connaît pas le champ l'ignore, et lit le
fichier sur son serveur comme avant ; un serveur qui ne le connaît pas ne
l'envoie jamais, et un client fait alors de même.

Un miroir n'a pas à détenir toute la bibliothèque. Il peut être une copie des
fichiers qu'un serveur a sous la main, les plus demandés, et changer avec eux :
les `sources` diffèrent alors d'un fichier à l'autre et d'un moment à l'autre, et
un fichier que peu demandent n'en a aucune.

**Ce que fait un serveur.**

- Un serveur MUST donner à chaque source une `url` de la forme du § 19.2, sans
  aucun de ses jetons et sans rien qui nomme le compte ou l'appareil de
  l'appelant. [L-19.7-1]
- Il MUST ne nommer qu'un miroir qui détient le fichier, d'après sa propre
  vérification des octets du miroir ou sur la parole du miroir une fois que
  celui-ci en a vérifié la taille et le SHA-256, et qui demande une
  autorisation. [L-19.7-2]
- Il MUST continuer de servir à sa propre adresse (le `file` de l'app, ou celui
  du paquet) chaque fichier pour lequel il nomme des sources : `sources` est une
  indication, qu'un client peut laisser de côté. [L-19.7-3] Quand trop de
  clients demandent à la fois, il peut les faire attendre, par `429` ou `503`
  et `Retry-After` (§ 12, annexe B.2), ou dans une file (§ 25).
- Il SHOULD ne nommer une adresse d'un réseau privé qu'à un appelant de ce
  réseau : ailleurs, la même adresse est celle d'une autre machine. [L-19.7-4]
- L'ordre est son conseil, et sa première source celle dont se sert un client, sauf
  s'il en sait plus. Il SHOULD mettre en premier le miroir qui servira le mieux cet
  appelant, par sa place et sa charge, et donner dans un ordre différent d'un
  appelant à l'autre les miroirs qui feraient aussi bien, pour que mille appareils
  qui demandent à la fois n'aillent pas tous au même. [L-19.7-19] Là où il servirait
  lui-même le mieux le fichier, il ne nomme aucune source.

**Ce que fait un client.** Un client qui lit sur de tels miroirs demande à son
serveur l'autorisation du fichier avant le téléchargement, essaie les sources
dans leur ordre, et prend le fichier sur son serveur quand aucune ne convient.

- Il MUST passer une source dont il ne peut pas se servir (une `url` d'une autre
  forme, un `spki` qui n'est pas fait de 64 chiffres hexadécimaux en minuscules
  ou qui accompagne du HTTP en clair), et se servir des autres et de
  l'autorisation comme si elle n'y était pas. [L-19.7-5] Il ne lit jamais une
  source dont le `spki` est faux comme une source qui n'en a pas. Un `load` qu'il ne
  connaît pas vaut une absence, et la source est gardée.
- En HTTPS, avant d'envoyer l'autorisation ou la moindre requête, un client MUST
  vérifier le certificat de la connexion même dont il se sert ensuite : avec
  `spki`, que sa clé a cette empreinte, ce qui tient lieu de magasin d'autorités
  et remplace les noms et les dates du certificat ; sans lui, par son magasin
  d'autorités, comme le dit le § 2. [L-19.7-6] Quand la vérification échoue, il
  n'envoie rien et passe à la source suivante, et MUST NOT demander à son
  utilisateur d'accepter le miroir. [L-19.7-18] Le serveur garantit chaque source
  à chaque autorisation : un client n'en garde donc aucun épinglage, et les choix
  du § 19.6 ne la concernent pas.
- Il envoie l'autorisation dans `Lantern-Grant`, avec une requête qui MUST ne rien
  porter d'autre de son utilisateur, de son appareil ni de son serveur :
  `User-Agent`, `Range` et `If-Range`, et ce qu'il faut à HTTP lui-même, mais
  aucun autre en-tête de ce texte, ni langue, ni nom, ni adresse de provenance.
  [L-19.7-7]
- Il MUST NOT suivre une redirection d'une source, qui porterait l'autorisation à
  une adresse que son serveur n'a pas nommée. [L-19.7-8]
- Il vérifie ce que donne une source comme le dit le § 19.1. Quand un morceau ou
  le fichier échoue, il MUST jeter ce qui a échoué, et ne plus rien lire de ce
  fichier sur cette source. [L-19.7-9] Il SHOULD NOT réessayer cette source pour
  un autre fichier avant une heure. [L-19.7-10]
- Quand une source refuse, traîne ou disparaît, un client SHOULD continuer avec la
  suivante, puis avec son serveur, à partir du dernier octet qu'il a (ou du
  dernier morceau qu'il a vérifié), sans montrer d'échec à son utilisateur.
  [L-19.7-11] Le `403` d'une source peut seulement vouloir dire que
  l'autorisation a expiré. Son `404` dit qu'elle ne détient plus le fichier, même
  au milieu d'un téléchargement : elle n'a pas menti, et un client peut lui demander
  un autre fichier aussitôt.
- Une autorisation est vérifiée au début d'une requête. Un client dont
  l'autorisation est sur le point d'expirer SHOULD en demander une autre à son
  serveur avant sa prochaine requête, et suivre les sources de la nouvelle
  réponse. [L-19.7-12]

**Choisir parmi elles.** Un client qui ne fait rien ici suit l'ordre, et fait bien.
Celui qui veut faire mieux sait une chose que son serveur ignore : à quelle vitesse
va chaque miroir de là où il se trouve.

- Il MAY mesurer les premières sources, trois au plus, chacune par une plage du
  fichier dont il a de toute façon besoin, et MUST NOT demander des octets à une
  source seulement pour la mesurer. [L-19.7-20]
- Il SHOULD garder la première source qui répond, sauf si une autre est au moins deux
  fois plus rapide et que son `load` n'est pas `high` ; de plusieurs dans ce cas, il
  prend la plus rapide. [L-19.7-21] Une différence plus petite ne vaut pas de défaire
  ce que le serveur a équilibré.
- Il MAY passer à une autre source pendant un téléchargement quand celle qu'il lit
  devient lente, et SHOULD NOT le faire plus d'une fois par minute. [L-19.7-22]
- Il ne dit rien à son serveur de ce qu'il a mesuré.

**Ce que fait un miroir.** Il répond comme un pair (§ 19.4), à l'adresse que nomme
son serveur, quel que soit le réseau du client :

- Il MUST ne servir un fichier, comme le dit le § 6.6, qu'avec une autorisation qui
  se vérifie avec la `peers.key` de son serveur, lue sur une connexion qu'il a
  authentifiée, dont l'`exp` n'est pas passé à son horloge quand la requête
  commence et dont le `sha256` est celui du fichier, ou avec un laissez-passer qu'il a
  vérifié comme le dit le § 27.4, et répondre `403` `forbidden` sinon, sans `WWW-Authenticate`. [L-19.7-13]
- Il MUST ne servir que des fichiers qu'il détient en entier, dont il a vérifié la
  taille et le SHA-256 d'après le document de son serveur, et répondre `404`
  `not_found` pour tout autre. [L-19.7-14] Il peut se défaire d'un fichier à tout
  moment, quelles que soient les autorisations en cours pour ce fichier, y compris
  entre deux requêtes d'un même téléchargement.
- Il SHOULD finir une réponse commencée pendant que l'autorisation était valable,
  même au-delà de son `exp`. [L-19.7-15]
- Il MUST NOT rediriger vers une autre adresse. [L-19.7-16]
- Il peut dire que c'est lui qui ralentit les octets (§ 6.7).
- Il SHOULD ne garder ce que disent ses requêtes (une adresse, un fichier, une
  heure) que le temps qu'il lui faut pour servir et se protéger. [L-19.7-17]

**Ce qu'apprend un miroir.** L'adresse réseau d'où un fichier est lu, le fichier par
son SHA-256 et sa taille, l'`uid` du serveur, l'heure, les plages, et le nom et la
version du client. Ni le compte, ni l'appareil, ni la bibliothèque, ni ce que
l'utilisateur lit d'autre. Un miroir ne peut pas faire d'autorisation, et celle
qu'on lui a envoyée vaut ce même fichier, jusqu'à ce qu'elle expire, sur un autre
miroir ou un pair. Chaque source que mesure un client apprend cela, même quand il lit
le reste ailleurs.

**Quand un miroir ment ou disparaît.** On ne se fie à lui pour rien : la taille, le
SHA-256 et l'index viennent du serveur seul. D'autres octets se découvrent au
premier morceau qui échoue, 4 Mio au plus avec le découpeur du § 22.4, ou à la fin
du fichier sans index ; le client continue alors ailleurs. Le pire que puisse faire
un miroir est de faire perdre du temps, et le serveur du client est toujours la
dernière source. Un miroir qui ne peut pas joindre son serveur sert encore les
détenteurs d'une autorisation jusqu'à ce qu'elle expire ; aucune autorisation
nouvelle n'est faite tant que le serveur est absent, ce à quoi servent les
laissez-passer (§ 27).

### 19.8 Un lien entre deux appareils

Deux consoles peuvent se joindre par un lien radio à elles, sans routeur et
sans réseau autour : ce que donne le jeu local d'une plateforme. Sur un tel
lien, un pair sert comme sur n'importe quel réseau, par les mêmes routes et
sous les mêmes règles (§ 19.4, § 27.4, § 27.5), et un client le trouve comme
le dit le § 19.5, par un datagramme envoyé à l'adresse de diffusion du lien ou
à l'appareil qui l'a ouvert. Ce qui change, c'est l'adresse, et qui peut se
tenir autour.

Les adresses d'un tel lien sont souvent des adresses IPv4 de lien local,
`169.254.0.0/16` (RFC 3927). Ce sont des adresses des propres réseaux d'un
appareil (`L-4.1-2`, `L-19.4-3`), et non celles d'un réseau privé (§ 19.2) :
le routeur d'une maison tient les inconnus dehors, et un lien radio est
entendu par quiconque est à portée.

- Un pair MUST parler HTTPS à une adresse de `169.254.0.0/16`, et répond
  `403` `forbidden` à une requête qui lui arrive en HTTP en clair depuis l'une
  d'elles. [L-19.8-1]
- Un client MUST NOT parler HTTP en clair à une adresse de `169.254.0.0/16` :
  un pair qui y répond en HTTP en clair est refusé sans question à son
  utilisateur, et un épinglage `plain` (§ 19.6) n'y est ni utilisé ni gardé.
  [L-19.8-2] En HTTPS, le § 19.6 et le § 27.5 s'appliquent tels quels.
- Un appareil MUST NOT ouvrir ni rejoindre un tel lien de lui-même : seulement
  quand son utilisateur le demande, sur cet appareil, pour un transfert qu'il
  a choisi. [L-19.8-3] Un réglage allumé ne vaut pas cette demande.
- Un appareil MUST NOT en ouvrir ni en rejoindre un là où les réglages de sa
  plateforme restreignent la communication avec les autres utilisateurs, ni
  là où il ne peut pas le savoir ; il dit pourquoi. [L-19.8-4]
- Un appareil qui ouvre un lien SHOULD n'y laisser entrer qu'un autre
  appareil, et le fermer quand le transfert finit, quand l'application se
  ferme, et après 2 minutes sans personne. [L-19.8-5] Il revient au réseau
  qu'il a quitté, et ne change aucun des réseaux que l'appareil garde.
- Ce qu'un appareil annonce par radio pour être trouvé SHOULD être un nom et
  une valeur tirée au hasard : ni `uid`, ni compte, ni numéro de série, ni
  serveur, ni fichier. [L-19.8-6]
- Un client qui voit un pair pour la première fois sur un tel lien
  (**Première rencontre**, § 19.6) SHOULD faire comparer à son utilisateur la
  forme courte de l'empreinte sur les deux écrans avant d'épingler.
  [L-19.8-7] Un pair dont une carte se porte garante n'en a pas besoin
  (§ 27.5).

Un appareil sur un tel lien a souvent quitté son réseau, et son serveur avec :
le § 27 dit comment il continue, avec un laissez-passer demandé avant. Une
autorisation (§ 19.3) se demande elle aussi avant le lien, et vaut 15 minutes
au plus. Le chiffrement propre au lien, là où la plateforme en a un, s'ajoute
à tout cela et n'en remplace rien. Vecteurs de test :
`vectors/peer-links.json`.

## 20. Synchronisation (fonctionnalité `sync`)

Les souhaits d'un utilisateur, et ce que chacune de ses consoles a
installé, conservés par son serveur pour que toutes ses consoles les
voient, avec les portées `sync.read` et `sync.write`. Les demandes (§ 11)
appartiennent déjà au compte : chaque appareil du compte lit les mêmes, et
l'événement `request` (§ 18.2) leur signale un changement.

### 20.1 Consentement

- Un client MUST demander à son utilisateur avant d'activer la
  synchronisation, en disant quelles collections il envoie et à quel
  serveur, et ne rien lire ni écrire de `<base>/v1/sync` avant son accord.
  [L-20.1-1] La réponse est conservée par profil de console et par
  serveur : une console à plusieurs utilisateurs demande à chacun, et
  synchronise chaque profil avec le compte que son utilisateur a choisi (un
  profil qui veut sa propre synchronisation s'appaire avec son propre
  compte, § 5.2).
- Ce qu'une console a installé MUST NOT en sortir sans un consentement
  donné nommément pour cela : accepter de synchroniser les souhaits ne le
  couvre pas. [L-20.1-2]
- Un client MUST permettre à son utilisateur de désactiver la
  synchronisation ; il cesse alors aussitôt d'envoyer, et propose de
  supprimer ce que conserve le serveur (20.5). [L-20.1-3]

### 20.2 Collections

| Collection | Un élément par | `key` | `value` |
|---|---|---|---|
| `wishes` | Jeu souhaité | `<platform>/<title_id>` | `{"platform", "title_id", "name"?, "note"?}` |
| `installed` | Appareil du compte | L'identifiant de l'appareil, `d_…` (§ 5.7), que `GET <base>/v1/sync` donne à l'appareil | `{"device":"Lea's Switch", "platform":"switch", "apps":[{"app_id", "version_code"}…], "homebrew":[{"id", "build"}…]}` |

Un élément est `{"key", "value", "updated", "rev"}`, ou une suppression,
`{"key", "deleted": true, "updated", "rev"}` :

- `updated` : la date du dernier changement de l'élément, en UTC, à la
  milliseconde (`2026-10-30T09:12:03.250Z`), telle que l'a vue l'appareil
  qui l'a changé, corrigée de son décalage par rapport à la `Date` du
  serveur (annexe B.9) ;
- `rev` : la révision de la collection quand le serveur a accepté le
  changement, un entier qui croît à chaque changement de la collection.

Une version ultérieure peut ajouter des collections : un lecteur ignore
celle qu'il ne connaît pas.

### 20.3 Lecture

`GET <base>/v1/sync` (portée `sync.read`) → `{"schema":1,
"generation":"g_4Rz1", "device":"d_3f9a1c07b2e455d0",
"collections":{"wishes":{"rev":42, "items":12}, "installed":{"rev":7,
"items":2}}}` : ce que conserve le compte ; `device`, la clé propre de
l'appelant dans `installed`.

`GET <base>/v1/sync/{collection}?since=<rev>&page_size=&cursor=` →
`{"schema":1, "collection":"wishes", "generation":"g_4Rz1", "rev":42,
"items":[Item…], "next":null}`, une page comme au § 6.2 : avec `since`, les
éléments changés après cette révision, suppressions comprises ; sans lui,
tous les éléments sauf les suppressions. `rev` est celle de la collection
au moment où sa première page a été lue.

- Un serveur MUST donner, après `since`, chaque élément dont la `rev` est
  supérieure, suppressions comprises, ou répondre `410` `gone` quand il ne
  conserve plus les suppressions aussi loin en arrière ; le client relit
  alors la collection en entier. [L-20.3-1]
- `generation` ne change que quand les données de synchronisation du
  compte sont supprimées (20.5). Un client qui lit une autre `generation`
  que celle qu'il a gardée MUST NOT réécrire ses propres éléments : il
  abandonne sa copie de l'état de synchronisation, désactive la
  synchronisation et redemande l'accord de son utilisateur (20.1).
  [L-20.3-2] Ainsi, une console en veille pendant que son utilisateur
  supprimait ses données ne peut pas les faire revenir.

### 20.4 Écriture et conflits

`PATCH <base>/v1/sync/{collection}` (portée `sync.write`), `{"schema":1,
"generation":"g_4Rz1", "items":[{"key", "value", "updated"} or {"key",
"deleted": true, "updated"}…]}` → `200` `{"schema":1, "collection",
"generation", "rev", "items":[…]}` : chaque élément envoyé, tel que le
serveur le conserve alors, avec sa `rev`.

La règle de fusion, élément par élément, la même sur tous les serveurs :

1. De l'élément qu'a le serveur et de celui envoyé, le serveur garde celui
   dont l'`updated` est le plus tardif.
2. À `updated` égal, une suppression l'emporte ; entre deux valeurs, celle
   dont le JSON canonique (§ 2.3) est la plus grande chaîne d'octets ;
   quand elles sont identiques, le serveur garde celle qu'il a.
3. Un élément qu'il garde prend la `rev` suivante de la collection ; un
   élément qu'il ne garde pas reçoit pour réponse l'élément tel que le
   serveur l'a.

Ainsi, deux consoles qui changent deux éléments ne perdent jamais le
changement de l'autre, et deux consoles qui changent le même élément
aboutissent au même résultat, quel que soit l'ordre dans lequel arrivent
leurs changements. Vecteurs de test : `vectors/sync-merge.json`.

- Un serveur MUST fusionner selon ces règles, élément par élément, et
  répondre pour chaque élément envoyé tel qu'il le conserve alors.
  [L-20.4-1]
- Un serveur MUST prendre un `updated` de plus de `auth.skew` secondes en
  avance sur son horloge comme sa propre heure : une console dont
  l'horloge avance ne peut pas gagner tous les conflits à venir. [L-20.4-2]
- `If-Match: "<generation>-<rev>"`, ceux de la collection tels qu'une
  lecture les a donnés, rend une écriture tout ou rien : quand la
  collection a changé depuis, un serveur MUST ne rien changer et répondre
  `412` `precondition_failed`. [L-20.4-3] Un client l'envoie quand il a
  écrit ses éléments à partir de la collection entière, et laisse la règle
  fusionner sinon.
- Un serveur MUST refuser une écriture d'une autre `generation` que la
  sienne avec `409` `conflict` : les données ont été supprimées depuis.
  [L-20.4-4]
- Dans `installed`, un appareil MUST ne pouvoir écrire que son propre
  élément : un serveur répond `403` `forbidden` à une écriture d'une autre
  clé. [L-20.4-5]
- Un serveur MUST répondre `400` à un élément dont la `key` ou la `value`
  n'a pas la forme de sa collection (une clé de `wishes` est une plateforme
  et un identifiant de titre des § 4.3 et § 6.1), ou dont l'`updated`
  n'est pas une telle date. [L-20.4-6]

### 20.5 Suppression et conservation

- `DELETE <base>/v1/sync/{collection}`, et `DELETE <base>/v1/sync` pour
  toutes les collections (portée `sync.write`) → `204`. Un serveur MUST
  effacer ces éléments, suppressions comprises, immédiatement, et donner au
  compte une nouvelle `generation`. [L-20.5-1] Ses autres appareils
  l'apprennent à leur lecture suivante (20.3), et par l'événement `sync`.
- Un serveur MUST conserver une suppression au moins 30 jours, pour qu'un
  appareil qui se synchronise une fois par mois l'apprenne. [L-20.5-2]
- Un serveur MUST effacer les données de synchronisation d'un compte qu'il
  supprime (§ 5.7). [L-20.5-3]
- Un serveur SHOULD donner `limits.sync_items`, le nombre maximal
  d'éléments d'une collection, et répondre `413` `too_large` à une
  écriture au-delà. [L-20.5-4]

## 21. Bibliothèques statiques

Une bibliothèque servie sous forme de fichiers, qui ne changent que quand
on les réécrit : chez un hébergeur web comme GitHub Pages, sur le serveur
web d'un NAS, ou sur une clé USB ou une carte SD lues sans aucun serveur.
Une bibliothèque statique est en lecture seule, et publique pour quiconque
atteint ses fichiers.

### 21.1 Organisation

Une bibliothèque statique est un dossier, sa **racine** : une adresse
(`https://lea.example.org/library/`) ou un dossier sur un stockage que lit
l'appareil. Chaque route de lecture est un fichier sous elle :

| Route | Fichier |
|---|---|
| La poignée de main (§ 4.2) | `lantern.json` |
| `GET <base>/v1/apps?platform=<p>` | `v1/apps/<p>/pages/<n>.json` : la page *n*, à partir de 1 |
| `GET <base>/v1/titles/{title_id}` | `v1/titles/<p>/<title_id>.json` |
| Tous les titres d'une plateforme | `v1/titles/<p>/pages/<n>.json` : le document du § 7.2, avec `next` |
| `GET <base>/v1/homebrew?platform=<p>` | `v1/homebrew/<p>/pages/<n>.json` |
| `GET <base>/v1/homebrew/{id}` | `v1/homebrew/<p>/<id>.json` |
| `GET <base>/v1/cheats?platform=<p>&title_id=<t>` | `v1/cheats/<p>/<t>.json` |
| `GET <base>/v1/cheats/{id}` | `v1/cheats/<id>.txt` |
| Un fichier (§ 6.6) | `v1/blobs/sha256/<hex>` : le fichier dont le SHA-256 est `<hex>` |
| L'index de morceaux d'un fichier (§ 22.1) | `v1/chunks/sha256/<hex>.json` : l'index du fichier dont le SHA-256 est `<hex>` |

`<p>` est une plateforme des `platforms` de la poignée de main. Un titre
sans lot de codes de triche n'en a pas de fichier. Vecteurs de test :
`vectors/static-layout.json`.

- Un listage est trié comme le trie un serveur (par nom : § 6.2, § 8.5) et
  découpé en pages de `static.page_size` éléments : le curseur de la page
  *n* + 1 est `"<n+1>"`, et `next` vaut `null` sur la dernière page. Une
  plateforme qui n'a rien d'une famille a une première page vide. La même
  bibliothèque donne les mêmes pages.
- Une bibliothèque statique MUST ne contenir ces fichiers que là où le
  tableau les place, chacun valide selon son schéma comme l'est le document
  d'un serveur (§ 3.2), ses pages chaînées comme ci-dessus, ainsi que
  chaque fichier vers lequel pointent ses documents, de leur taille et de
  leur SHA-256. [L-21.1-1]
- Chaque `file` d'un document, chaque `url` d'une image qui n'est pas
  `external`, et chaque `url` de `chunks` (§ 22.1), MUST être un chemin
  relatif à la racine, comme
  `v1/blobs/sha256/3a7b…` : sans schéma, sans `/` initial, sans partie
  `..`, sans `\` et sans requête. [L-21.1-2]
- Ses textes sont dans une seule langue, le `language` de la poignée de
  main (§ 2.2).

### 21.2 Sa poignée de main

`lantern.json` est une poignée de main (§ 4.2) avec `static` :
`{"generated": "2026-10-30T18:00:00Z", "page_size": 100}`, quand ses
fichiers ont été écrits et la taille de ses pages. Sa `base` est `.` : la
racine.

- La poignée de main d'une bibliothèque statique MUST indiquer `account`
  `{"state":"anonymous", "scopes":["library","cheats"]}` (sans `cheats`
  quand elle n'en a pas), et donner 0 dans `features` à chaque famille
  qu'une bibliothèque statique ne peut pas proposer : `changes`,
  `sections`, `saves`, `encrypted_saves`, `app_backups`, `requests`, `pairing`,
  `signatures`, `account`, `messages`, `telemetry`, `pickups`, `admin`, `events`, `peers`
  et `sync` (ou l'omettre). [L-21.2-1]
- Il peut porter `about` (§ 4.2), dont l'icône est un fichier de la
  bibliothèque (`v1/blobs/sha256/<hex>`) ; il n'a pas d'`account_url`.
- `cheats`, quand il est au-dessus de 0, est en lecture seule (§ 10).
  `deltas` peut être au-dessus de 0 : une bibliothèque statique contient
  les index de morceaux de ses fichiers (§ 22). `limits` ne donne que
  `page_size`.

### 21.3 En lire une

- Un client MUST lire les fichiers d'une bibliothèque statique comme du
  JSON quel que soit leur `Content-Type` (une clé USB n'en a pas, et un
  hébergeur web peut en annoncer un autre), et vérifie chaque fichier qu'il
  prend par sa taille et son SHA-256 (§ 6.6), comme depuis un serveur.
  [L-21.3-1] Un hébergeur web peut compresser ce qu'il sert : le client
  vérifie les octets une fois décodés.
- Ce qu'une bibliothèque statique ne peut pas fournir, un client le calcule
  à partir de ses pages : ce qui manque, selon les règles du § 6.3 sur tout
  le listage de sa plateforme ; les filtres et la recherche (§ 6.2, § 8.5) ;
  les mises à jour des homebrews (§ 8.5), en comparant `build`. Un client
  MUST calculer ce qui manque selon les règles du § 6.3, comme le ferait un
  serveur. [L-21.3-2]
- Une bibliothèque statique n'a ni appairage, ni jeton, ni plafond de
  classification : quiconque lit ses fichiers les lit tous, et une
  bibliothèque à une adresse publique est publique. Elle n'a ni
  changements ni événements : un client relit `lantern.json`, puis ses
  pages quand `static.generated` a changé (leur `ETag`, là où HTTP en
  donne un, épargne celles qui n'ont pas changé).
- Sur HTTP, le § 2 s'applique : HTTPS sauf sur le bouclage (le § 2.6 ne vaut que pour les serveurs). Les fichiers
  d'une bibliothèque statique ne sont pas les routes d'un serveur (§ 2.4) :
  un client peut suivre la redirection d'un hébergeur web entre eux en
  HTTPS, puisqu'il ne leur envoie aucun identifiant. Sur un stockage
  local, rien ne dit qui a écrit les fichiers, sinon l'utilisateur qui l'a
  branché ; les vérifications des § 6.6 et § 8 s'appliquent comme pour
  tout serveur.
- Un client à qui l'on donne une adresse MUST y chercher une bibliothèque
  dans cet ordre : d'abord le `/.well-known/lantern` de l'origine, où la
  poignée de main d'un serveur (une poignée de main sans `static`) est le
  serveur de cette origine (§ 4.2) ; puis `<address>/lantern.json`, où une
  poignée de main avec `static` est une bibliothèque statique dont la
  racine est l'adresse. Il passe sur une erreur, un document qu'il ne sait
  pas lire (pas du JSON, ou d'un `schema` plus récent, § 3.2) et un
  document de l'autre sorte : une poignée de main avec `static` au
  `/.well-known/lantern` ne fait jamais de la racine de l'origine une
  bibliothèque statique. Un dossier sur un stockage n'a pas d'origine : son
  `lantern.json` seulement. [L-21.3-3]
- En HTTP, les fichiers d'une bibliothèque statique SHOULD porter
  `Access-Control-Allow-Origin: *`, pour qu'une page de n'importe quelle
  origine les lise (GitHub Pages l'envoie). [L-21.3-4] Un navigateur les lit
  avec des requêtes qui n'ont pas besoin de requête préliminaire
  (annexe A.7), à laquelle un hébergeur web ne répond pas.

## 22. Mises à jour différentielles (fonctionnalité `deltas`)

Une version plus récente d'un paquet contient une grande partie de la
version qu'a un appareil. Avec cette famille, un client prend ces octets
dans ce qu'il détient et ne télécharge que le reste. Un fichier est découpé
en **morceaux** selon une règle qui ne dépend que de ses octets (§ 22.2),
de sorte que deux versions d'un fichier partagent les morceaux qui n'ont
pas changé, et son **index** les liste, chacun par sa taille et son
SHA-256 (§ 22.1). Rien n'est calculé à chaque requête : l'index est un
document écrit une fois, qu'une bibliothèque statique contient sous forme
de fichier ; un morceau est une plage du fichier (§ 6.6), que son serveur,
un miroir ou un pair servent comme ils servent le fichier (§ 19). Chaque
morceau est vérifié par son SHA-256, et le fichier reconstitué par le
`sha256` de son app ou de son paquet, avant que quoi que ce soit en soit
installé ; un client qui ne peut pas se servir d'un index lit le fichier
entier, comme sans cette famille. Les sauvegardes ne sont pas concernées.

Un client qui a gardé les `chunks` d'une app ou d'un paquet peut prendre l'index lui-même
d'un miroir ou d'un pair (§ 27.4) : sa `size` et son `sha256` disent si c'est le bon.

Un index sert une seconde fin : un client qui lit un fichier entier sur un miroir
ou un pair peut le vérifier au fur et à mesure, morceau par morceau, plutôt qu'à la
fin (§ 22.5). Pour cela seul, une règle plus simple suffit, qui ne coûte à un
serveur rien de plus que le SHA-256 du fichier (§ 22.4). C'est aussi ce qui permet à un
client de prendre un même fichier chez plusieurs de ses serveurs à la fois (§ 22.6).

### 22.1 Index de morceaux

Une app (§ 6.1) et un paquet de homebrew (§ 8.2) MAY porter `chunks`, qui
dit où se trouve l'index de leur fichier :

```json
"chunks": {"url": "<base>/v1/chunks/sha256/3a7bd3e2…", "size": 1033, "sha256": "5f0e9c1d…"}
```

`url` est l'adresse de l'index (dans une bibliothèque statique, son
chemin, § 21.1) ; `size` et `sha256` sont ceux des octets de l'index.
L'index, en JSON canonique (§ 2.3) :

```json
{"chunker":{"alg":"lantern-cdc-1","size":65536},"chunks":[[48083,"ece35ba2…"],[39083,"775fb5ff…"],[136252,"c236d967…"]],"schema":1,"sha256":"3a7bd3e2…","size":223418}
```

- `sha256` et `size` : ceux du fichier entier, tels que les donne son app
  ou son paquet.
- `chunker` : comment le fichier a été découpé : `alg`, `lantern-cdc-1`
  (§ 22.2) ou `lantern-fixed-1` (§ 22.4), et sa `size`, une puissance de deux de 65 536 (64 Kio) à
  4 194 304 (4 Mio). Une version ultérieure peut ajouter des découpeurs.
- `chunks` : chaque morceau du fichier, dans l'ordre, sous la forme
  `[size, sha256]` : sa taille en octets et le SHA-256 de ses octets, en
  hexadécimal minuscule. Le décalage d'un morceau est la somme des tailles
  de ceux qui le précèdent ; les tailles s'additionnent pour donner celle
  du fichier. Un fichier vide n'en a aucun.

Un serveur qui donne `chunks` MUST servir à son `url` un index de ce
fichier, de cette forme et dans les limites du § 13, découpé par son
`chunker` exactement comme le dit le § 22.2 ou le § 22.4 et écrit en JSON canonique
(§ 2.3) : ses octets sont ceux dont `chunks` donne la `size` et le
SHA-256. [L-22.1-1] Un fichier a ainsi le même index partout où il est
découpé avec les mêmes `alg` et `size`. Vecteurs de test : `vectors/chunks.json`.

`GET <base>/v1/chunks/sha256/{hex}`, avec la portée `library`, → l'index
du fichier dont le SHA-256 est `{hex}`. Un serveur MUST y répondre pour
chaque fichier pour lequel il donne `chunks` et que l'appelant peut lire
(selon ses portées et sa plateforme, dans la limite de son plafond de
classification : § 5.6), et `404` sinon, comme pour un fichier qu'il n'a
pas. [L-22.1-2] Un client qui détient un fichier peut ainsi demander son
index par son seul SHA-256.

Un serveur MAY ne pas donner `chunks` pour un fichier (un petit fichier n'y
gagne rien). `features.deltas` est le `schema` des index qu'il écrit
(§ 4.2).

### 22.2 Le découpeur, `lantern-cdc-1`

Un découpeur défini par le contenu, de la famille du hachage « gear »
(comme FastCDC), à un seul paramètre, sa `size` S = 2^b, b allant de 16 à
22 :

- un morceau fait au moins `min` = S / 4 octets et au plus `max` = 4 × S,
  sauf le dernier du fichier, qui peut être plus court ; le masque M est
  l'entier de 64 bits dont les b bits de poids fort sont à 1,
  (2^b − 1) × 2^(64 − b) ;
- la table gear G donne, pour chaque valeur d'octet i de 0 à 255, les
  8 premiers octets, lus comme un entier gros-boutiste, du SHA-256 des
  13 octets ASCII `lantern-cdc-1` suivis de l'octet i ;
- le premier morceau commence au début du fichier, chacun des suivants là
  où le précédent s'est terminé. Quand il reste `min` octets ou moins, ils
  forment le dernier morceau. Sinon h vaut 0, et pour chaque octet B à
  partir du début du morceau + `min`, h devient (2 × h + G[B]) modulo
  2^64 ; le morceau se termine juste après le premier octet après lequel
  h AND M vaut 0, ou après son `max`-ième octet, ou à la fin du fichier, au
  premier des trois.

La fin d'un morceau ne dépend que de son début et des octets qui le
suivent : une modification d'un fichier déplace les fins voisines, et plus
loin les morceaux se terminent là où ils se terminaient dans l'ancienne
version. Ses `min` premiers octets ne sont pas hachés, ce qui évite les
morceaux minuscules et rend le découpeur rapide.

### 22.3 Mettre à jour avec un index

Un client qui détient des octets d'une version plus ancienne (le paquet
qu'il a téléchargé et gardé, les fichiers qu'une archive a installés, un
fichier d'une autre version : ses **graines**) reconstitue un fichier plus
récent :

1. Il lit l'index à `chunks.url`, et le vérifie.
2. Il découpe chaque graine avec le `chunker` de l'index (§ 22.2, § 22.4), et y
   prend chaque morceau de l'index qu'il y trouve, de même taille et de
   même SHA-256.
3. Il lit les autres morceaux comme des plages du fichier (§ 6.6), auprès
   de son serveur, d'un miroir ou d'un pair (§ 19), en réunissant à son gré
   des voisins en une seule plage.
4. Il vérifie le fichier reconstitué, puis l'installe comme tout
   téléchargement.

- Avant de se servir d'un index, un client MUST vérifier que ses octets
  ont la taille et le SHA-256 que donne `chunks` ; le traiter comme absent
  quand son `schema` est plus élevé que celui qu'il connaît (§ 3.2) ou que
  son découpeur lui est inconnu ; et le refuser quand son `sha256` ou sa
  `size` ne sont pas ceux de son fichier, ou que ses morceaux ont une autre
  forme que celle du § 22.1 : chacun de 1 octet au `max` du découpeur (avec
  `lantern-fixed-1`, des tailles que donne le § 22.4), son
  SHA-256 en minuscules, 100 000 au plus, leurs tailles s'additionnant pour
  donner celle du fichier. [L-22.3-1]
- Un client MUST vérifier le SHA-256 de chaque morceau, d'où qu'il vienne,
  avant de le garder, et la taille et le SHA-256 du fichier entier par
  rapport à ceux de son app ou de son paquet avant d'en installer quoi que
  ce soit (§ 6.6), sauf ce que permet le § 22.5, et refuser ce qui ne
  correspond pas. [L-22.3-2]
- Un client MUST NOT écrire plus que la taille du fichier, ni lire d'une
  source plus que la plage qu'il a demandée. [L-22.3-3]
- Un client SHOULD lire le fichier entier (§ 6.6) quand il ne peut pas se
  servir d'un index, ou quand un morceau ou une source échoue, comme il le
  ferait sans cette famille. [L-22.3-4]

Un miroir ou un pair se lit pour une plage comme pour un fichier : sans
identifiant du serveur, un pair ou une source avec une autorisation (§ 19). Un fichier
partiel garde les morceaux qu'il a vérifiés : un client reprend avec eux
après une connexion perdue ou une mise en veille (annexe B.4).

Ce que coûte une modification : les morceaux qu'elle touche, environ
1,25 × S chacun. Un paquet que son format compresse d'un bloc, en un seul
flux, diffère partout d'une version à l'autre et n'y gagne rien ; un
paquet compressé par blocs ou par fichier, comme le sont `nsz` et `zip`,
garde identiques les octets des parties qui n'ont pas changé, que ses
morceaux retrouvent.

### 22.4 Le découpeur fixe, `lantern-fixed-1`

Chaque morceau fait `size` octets, sauf le dernier du fichier, qui est ce qui
reste : de 1 octet à `size`. Un fichier de N octets a N / `size` morceaux, arrondi
au-dessus, et un fichier vide n'en a aucun. Le `max` du § 22.3 est `size`.

- Un client MUST refuser un index découpé par `lantern-fixed-1` dont les morceaux
  ont d'autres tailles que celles-là. [L-22.4-1]
- Un serveur qui écrit un index par `lantern-fixed-1` SHOULD prendre une `size` de
  4 194 304 (4 Mio) pour chaque fichier. [L-22.4-2] Deux serveurs qui ont le même fichier
  donnent alors le même index, à l'octet près, qu'un client peut comparer (§ 22.6). Un
  fichier de cette taille ou moins n'y gagne rien : son seul morceau est le fichier.

Un serveur fait cet index pendant qu'il lit le fichier pour son SHA-256, là où
`lantern-cdc-1` regarde chaque octet une seconde fois. Il sert à vérifier un fichier
à mesure qu'il arrive (§ 22.5) : deux versions ne partagent que les morceaux qui n'ont
pas bougé, si bien qu'une mise à jour télécharge presque tout. En morceaux de 4 Mio,
15 Go en font environ 3 600, dans un index d'environ 280 Ko.

Un fichier a un seul index, quel que soit le découpeur. Un serveur qui en donne déjà un
par `lantern-cdc-1` fait mieux de le garder : ses clients se mettent à jour par
différences avec lui, et vérifient un miroir avec lui tout aussi bien. Un client qui ne
connaît pas `lantern-fixed-1` lit un tel index comme absent (`L-22.3-1`), et le fichier
en entier.

### 22.5 Installer au fil de la lecture

Certaines plateformes installent un paquet pendant qu'il se télécharge, sans place pour
le garder d'abord. Le SHA-256 d'un fichier n'est connu qu'à sa fin, trop tard pour des
octets d'une source que personne ne garantit ; son index, que le serveur a donné, est
connu avant le premier octet.

Un client MAY remettre à un installeur un fichier de n'importe quelle source (§ 19)
avant de l'avoir lu en entier, à ces conditions :

- Il MUST avoir l'index du fichier venu de son serveur, vérifié comme le dit le
  § 22.3, avant de remettre le moindre octet. [L-22.5-1] Sans index, il n'installe ce
  qu'un miroir ou un pair a donné qu'une fois le fichier entier vérifié (§ 19.1).
- Il MUST tenir chaque morceau en entier et en vérifier la taille et le SHA-256 avant
  qu'aucun de ses octets ne soit remis, décompressé ou lu pour ce qu'il contient.
  [L-22.5-2]
- Avant que l'installation soit rendue définitive, il MUST faire l'une des deux
  vérifications ci-dessous, et défaire l'installation quand elle échoue. [L-22.5-3]
- Quand un morceau échoue, il MUST n'en rien remettre, et prendre ce morceau à une autre
  source. [L-22.5-4] Ce qui a été remis avant était vérifié, et reste.

Les deux vérifications qui terminent une installation :

1. **Le fichier entier** : sa taille et son SHA-256 sont ceux de son app ou de son
   paquet. Quand ils diffèrent alors que chaque morceau correspondait, l'index et le
   document se contredisent, ce qui est la faute du serveur et non celle d'un miroir.
2. **Ce qui a été installé**, pour un client qui lit le fichier dans le désordre, ou qui
   laisse de côté ce que l'appareil a déjà : chaque octet qu'il a utilisé vient d'un
   morceau qu'il a vérifié, et chaque contenu qu'il a installé, en entier, a l'empreinte
   que le paquet lui-même en donne. Le profil d'une plateforme dit de quelle empreinte il
   s'agit (annexe A) ; là où il n'en dit aucune, seule la première vérification convient.

La seconde ne montre pas que l'index est celui du fichier dont le document donne le
`sha256` : elle croit le serveur sur parole, comme pour le document. Un client qui a lu
tout le fichier dans l'ordre a son SHA-256 sans rien payer, et fait la première.

### 22.6 Un fichier chez plusieurs serveurs

Un client peut connaître plusieurs serveurs, chacun avec sa bibliothèque, son compte et
ses règles, qui ne savent rien les uns des autres. Deux d'entre eux qui listent le même
`sha256` ont le même fichier, si bien qu'un client peut continuer avec l'un quand l'autre
s'arrête, ou lire les deux à la fois. Cette section dit à quelles conditions. Elle ne
demande rien de nouveau à un serveur : celui qui donne les `chunks` d'un fichier a fait
sa part.

**Le même fichier, et son index.**

- Deux fichiers sont le même quand leur `sha256` et leur `size` le sont. Un client MUST
  NOT assembler des octets de fichiers qui diffèrent par l'un ou l'autre, quoi que ce soit
  d'autre qui soit égal : le titre, l'`app_id`, la version, le nom. [L-22.6-1]
- Il MUST n'utiliser les octets d'un second serveur dans un fichier que s'il détient
  l'index de ce fichier, donné par l'un de ses serveurs et vérifié contre le document de
  ce serveur comme le dit le § 22.3, et s'il vérifie chaque morceau avec lui, quel que
  soit le serveur d'où vient le morceau. [L-22.6-2] Il garde ce seul index jusqu'à la fin
  du fichier, même quand le serveur qui l'a donné s'en va.
- Sans index, il prend le fichier à un serveur à la fois. Il MAY continuer avec un autre
  depuis le dernier octet qu'il a, comme avec un miroir ; il MUST alors vérifier le
  fichier entier avant d'en utiliser quoi que ce soit, et, quand cela échoue, tout jeter
  et prendre le fichier à un seul serveur. [L-22.6-3] Rien ne dit lequel était dans l'erreur.
- Deux index d'un même fichier, du même `alg` et de la même `size`, sont les mêmes octets
  (§ 22.1), et ont donc le même `sha256` dans `chunks`. Quand deux serveurs en donnent de
  différents, l'un des deux est faux : un client MUST NOT mélanger leurs octets, et prend
  le fichier à l'un d'eux, par son propre index. [L-22.6-4] Des index découpés autrement
  peuvent être justes tous les deux, et ne disent rien l'un de l'autre.

Un index vaut ce que vaut le serveur qui l'a donné. Un client SHOULD utiliser celui du
serveur où son utilisateur a choisi le fichier, quand il en donne un. [L-22.6-5]

**Quand un morceau est faux.**

- Un client MUST jeter un morceau qui échoue, le prendre à un autre serveur, et ne plus
  rien lire de ce fichier chez le serveur qui l'a envoyé. [L-22.6-6] Il SHOULD NOT
  mélanger de nouveau les octets de ce serveur à ceux d'un autre avant qu'une heure soit
  passée ; [L-22.6-7] la bibliothèque de ce serveur reste, et peut être lue seule.
- Quand le même morceau échoue chez deux serveurs, l'index est douteux : le client MUST
  cesser de s'en servir, et prendre le fichier entier à un seul serveur, par l'index de
  celui-ci ou sans index. [L-22.6-8]
- Il SHOULD laisser son utilisateur savoir quel serveur a envoyé des octets qui ne
  correspondaient pas, dans le détail du téléchargement. [L-22.6-9] Il dit qu'ils ne
  correspondaient pas, non que le serveur a menti : un disque qui lâche fait de même, et
  un index faux aussi.

**Ce que chaque serveur apprend.**

- Une requête MUST porter les identifiants du serveur auquel elle va et d'aucun autre :
  son jeton, sa signature, ses autorisations ; et de même pour ce qui est venu d'autre
  d'un serveur, un `ETag`, un id, un curseur ou l'adresse d'un fichier. [L-22.6-10] Chaque
  connexion est vérifiée comme celle de ce serveur (§ 2, § 5.3).
- Un client MUST NOT dire à un serveur que son utilisateur en a un autre : ni son nom, ni
  son adresse, ni son `uid`, ni qu'un fichier s'y trouve aussi, en vient ou pour quelle
  part. [L-22.6-11] Demander à un serveur une invitation à un compagnon qu'il a lui-même
  nommé (§ 26.2) ne lui apprend rien de plus, et ce qui en est advenu ne lui est pas dit.
  Cela vaut pour toute requête, y compris un message, un jeu demandé et
  la télémétrie ; ce qui est partagé des téléchargements compte les octets du serveur
  auquel cela va (§ 5.10).
- Il MUST ne demander à un serveur un fichier, son index ou son autorisation que quand ce
  serveur lui liste le fichier. [L-22.6-12] Demander par un SHA-256 appris ailleurs dirait
  ce que l'autre détient.

Un serveur peut encore deviner : il voit qu'une partie seulement d'un fichier a été
demandée. C'est aussi le cas d'un téléchargement que son utilisateur a arrêté. Un serveur
MUST NOT y voir une faute. [L-22.6-13]

**À chacun ses règles.**

- Ce qu'un serveur demande ou refuse vaut pour lui seul, et entièrement : un
  `Retry-After`, un `429`, un `503`, une maintenance (§ 4.4), une limite qu'il dit
  appliquer (§ 6.7), un `401`, un `403` ou un `404`. Un client MUST s'y tenir avec ce
  serveur, quoi que permettent les autres. [L-22.6-14] Il peut prendre pendant ce temps à
  un autre ce que cet autre liste.
- Deux adresses dont les poignées de main donnent le même `uid` sont un seul serveur : un
  client MUST les compter pour un ici. [L-22.6-15]
- Un client SHOULD lire un fichier chez deux serveurs à la fois au plus, miroirs compris,
  et n'ouvrir pas plus de connexions pour deux qu'il n'en ouvrirait pour un. [L-22.6-16]

Conseils en annexe B.5. Vecteurs de test : `vectors/several-servers.json`.

## 23. Jeux laissés à une console (fonctionnalité `pickups`, portée `pickups`)

Une personne choisit un jeu sur son téléphone, ou sur la page de son serveur,
et une de ses consoles le trouve à son prochain passage. Un **retrait**
(*pickup*) est un jeu laissé à une console, qui vient le prendre : ce n'est pas
un ordre. La console, et la personne qui la tient, ont le dernier mot. Personne
n'atteint une console endormie, ou dont le client est fermé : le retrait attend
sur le serveur.

| Route | Rôle |
|---|---|
| `GET <base>/v1/pickups/consoles` | Les consoles du compte qui ont dit ce qu'elles font d'un retrait : une page, comme au § 6.2. |
| `PUT <base>/v1/pickups/consoles/current` | `{"schema":1, "accept":"ask"}` : l'appareil appelant dit ce qu'il en fait → `200` la console. Il faut une plateforme (§ 4.3). |
| `GET <base>/v1/pickups` | Les retraits du compte, du plus récent au plus ancien : une page, comme au § 6.2. `?console=` garde ceux d'une console (son identifiant, ou `current` pour l'appelant), `?state=` ceux d'un état (ou `open`, pour `waiting`, `seen` et `queued`) ; la plateforme nommée (§ 4.3), ceux de cette plateforme. |
| `POST <base>/v1/pickups` | Laisse des jeux à des consoles → `201`, ci-dessous. |
| `PUT <base>/v1/pickups/{id}/state` | `{"schema":1, "state":"queued"}` : la console dit ce qu'un retrait est devenu → `200` le retrait. |
| `DELETE <base>/v1/pickups/{id}` | En annule un → `204`. |

`features.pickups` est au-dessus de 0 pour un jeton d'un compte actif qui détient
les portées `pickups` et `library`. Un appareil appairé avant que son client ne
demande `pickups` s'appaire de nouveau pour l'obtenir, comme pour `messages`
(§ 5.9), et un serveur MAY de même donner la portée aux comptes qu'il a déjà :
elle n'ouvre que ce qui est au compte lui-même.

- Un serveur MUST laisser son propriétaire désactiver cette famille. [L-23-1]
- Il MUST ne donner les retraits et les consoles d'un compte qu'à ce compte, et
  n'accepter un retrait que pour une console du compte de l'appelant. [L-23-2] Un
  administrateur n'a aucune route ici : pour signaler un jeu à quelqu'un, il y a
  le message et son bouton (§ 5.9).

### 23.1 Ce qu'une console accepte

```json
{"schema": 1, "total": 2, "next": null, "items": [
  {"id": "d_4kP9", "device": "Living room Switch", "platform": "switch", "accept": "ask",
   "current": true, "last_used": "2026-12-24T18:03:00Z"},
  {"id": "d_7mQ2", "device": "Lea's Switch", "platform": "switch", "accept": "none",
   "last_used": "2026-12-20T09:41:00Z"}]}
```

`accept` vaut `none`, `ask` ou `auto` : aucun retrait, demander sur la console
avant chacun, ou les mettre dans sa file sans demander. `id`, `device`, `current`
et `last_used` sont ceux du § 5.8. Une console qui ne l'a jamais dit n'est pas
dans la liste, et ne reçoit rien.

- Un client MUST commencer à `ask`, [L-23.1-1] et MUST NOT passer à `auto` sans que
  son utilisateur l'ait choisi sur cette console : rien de ce que dit le serveur
  n'y change quoi que ce soit. [L-23.1-2]
- Là où son utilisateur choisit, un client MUST dire que le serveur apprend ce que
  devient chaque jeu laissé là. [L-23.1-3]
- Un jeton qui porte un plafond de classification (§ 5.6) n'a jamais `auto` : un
  serveur MUST y répondre `403` `forbidden`, et donner et appliquer `ask` pour une
  console plafonnée depuis. [L-23.1-4]
- Quand une console passe à `none`, un serveur MUST mettre à `declined` les
  retraits qui sont `waiting` ou `seen` pour elle. [L-23.1-5]
- Un serveur MUST sortir de la liste l'appareil dont le jeton est révoqué, expiré ou
  déconnecté, et effacer ses retraits. [L-23.1-6]

### 23.2 Laisser un jeu

```json
{"schema": 1, "client_id": "n5Yw0Kq2Zr8Tb1Lx", "platform": "switch",
 "title_ids": ["0100ABCD00010000"], "consoles": ["d_4kP9", "d_7mQ2"]}
```

→

```json
{"schema": 1, "items": [
   {"id": "pk_81", "platform": "switch", "title_id": "0100ABCD00010000", "name": "Frostline Tales",
    "console": "d_4kP9", "state": "waiting", "by": "Lea's phone",
    "created": "2026-12-24T09:12:00Z", "updated": "2026-12-24T09:12:00Z", "expires": "2027-01-23T09:12:00Z"}],
 "refused": [{"title_id": "0100ABCD00010000", "console": "d_7mQ2", "reason": "console"}]}
```

- `title_ids` : 1 à 8, chacun une fois ; `consoles` : 1 à 32 identifiants du § 23.1,
  chacun une fois, ou `"all": true` à la place, pour celles de cette plateforme dont
  `accept` n'est pas `none` à l'arrivée de la requête. Une console ajoutée plus tard
  n'en reçoit rien. Un serveur MUST répondre `400` aux deux ensemble, à aucun des
  deux, et à un identifiant qui n'a pas sa forme. [L-23.2-1]
- Il y a un retrait par jeu et par console. `name` est celui de la bibliothèque,
  quand l'appelant peut le voir ; `by`, le nom de l'appareil qui l'a laissé, absent
  quand c'est une page du serveur. Seul le titre est laissé : la console choisit ses
  paquets comme quand son utilisateur demande ce jeu là.
- Un serveur MUST décider pour chaque jeu et chaque console à part, et dire dans
  `refused` ceux qu'il n'a pas pris, avec le premier `reason` qui s'applique :
  [L-23.2-2]

| `reason` | Quand |
|---|---|
| `title` | La bibliothèque n'a pas ce jeu pour cet appelant. |
| `console` | Ce n'est pas une console du § 23.1 de ce compte et de cette plateforme, ou elle n'en accepte aucun. |
| `rating_cap` | Le plafond de classification de la console cache le jeu (§ 5.6). |
| `waiting` | Le même jeu est déjà ouvert pour cette console. |
| `full` | `limits.pickups_per_console` ou `limits.pickups_per_account` est atteint. |

- Un jeu que cache le plafond de l'appelant MUST être refusé avec `title`, comme un
  jeu que la bibliothèque n'a pas. [L-23.2-3]
- Le statut est `201` quand quelque chose a été laissé, et `200` sinon.
- `client_id` est tiré comme au § 5.9, et renvoyé avec la même requête faute de
  réponse. Un serveur MUST alors répondre `200` avec les retraits qu'il a créés pour
  lui, tels qu'ils sont à présent, et n'en créer aucun ; [L-23.2-4] et répondre `409`
  `conflict` quand le contenu est autre. [L-23.2-5] Il s'en souvient pendant
  `limits.pickup_days`.
- Un client SHOULD dire avant l'envoi qu'une console prend le jeu à son prochain
  passage, et montrer `last_used`. [L-23.2-6]

### 23.3 Ce qu'il devient

| De | À | Qui |
|---|---|---|
| (rien) | `waiting` | Le compte le laisse. |
| `waiting` | `seen` | La console : il a été montré à son utilisateur. |
| `waiting`, `seen` | `queued` | La console : il est dans sa file. |
| `waiting`, `seen`, `queued` | `installed` | La console : le jeu y est, à présent ou déjà. |
| `waiting`, `seen`, `queued` | `declined` | La console : son utilisateur n'en veut pas. |
| `waiting`, `seen`, `queued` | `failed` | La console, avec un `reason`. |
| `waiting`, `seen`, `queued` | `expired` | Le serveur, `limits.pickup_days` après son dernier changement. |

`installed`, `declined`, `failed` et `expired` sont définitifs. `reason` va avec
`failed`, et vaut `space` (pas de place), `incompatible` (cette console ne peut pas
le lancer ou l'installer), `gone` (le serveur ne le donne plus), `download`,
`install` ou `other`.

- Un serveur MUST ne changer un état que comme le dit le tableau : `409` `conflict`
  pour un autre passage, `200` et rien de changé pour l'état qu'il a déjà. [L-23.3-1]
  Il MUST répondre `400` à un état que la console ne peut pas donner (`waiting`,
  `expired`, ou un qu'il ne connaît pas), à `failed` sans un `reason` qu'il connaît,
  et à un `reason` avec un autre état. [L-23.3-2]
- Un serveur MUST accepter un état de la console à qui le retrait est destiné, et
  d'aucune autre : `403` `forbidden` pour un autre appareil du compte, `404` pour
  celui d'un autre compte. [L-23.3-3]
- Un serveur qui offre cette famille MUST donner dans `limits` `pickup_days`, de 1 à
  30 ; `pickups_per_console`, de 1 à 100 ; et `pickups_per_account`, de 1 à 1000, ces
  deux-là comptant les ouverts. [L-23.3-4] 30, 50 et 200 sont de bons défauts. Il MUST
  effacer un retrait `pickup_days` après son passage à un état définitif. [L-23.3-5]
- Un serveur MUST omettre, pour un jeton qui porte un plafond de classification,
  chaque retrait d'un jeu qu'il ne donnerait pas à ce jeton, caché ou absent de la
  bibliothèque sans distinction, quel que soit celui qui l'a laissé, et répondre `404`
  à son identifiant. [L-23.3-6]
- `DELETE` annule un retrait dans n'importe quel état, depuis n'importe quel appareil
  du compte. La console qui ne l'a pas commencé l'abandonne ; celle qui l'a commencé
  peut continuer.
- Un lecteur MUST sauter un retrait sans `title_id` qu'il puisse lire, et ne rien
  faire d'un retrait dont il ne connaît pas le `state`. [L-23.3-7]
- Un serveur qui offre `events` MUST envoyer l'événement `pickup` (§ 18.2) quand un
  retrait est laissé, change d'état ou est annulé. [L-23.3-8]

### 23.4 Ce que fait une console

- Un client MUST lire `?console=current&state=open`, et n'agir sur aucun autre.
  [L-23.4-1] Il regarde quand il s'ouvre, quand il se réveille et à l'événement
  `pickup` (annexe B.22).
- Avec `ask`, il MUST montrer ce qui a été laissé, et par qui, et n'ajouter à sa file
  que ce que son utilisateur accepte sur cette console. [L-23.4-2]
- Un retrait ne donne aucun droit et ne fait sauter aucune vérification : un client
  MUST lire le titre et ses paquets par les routes du serveur lui-même, et soumettre
  le téléchargement et l'installation à chaque règle, réglage, contrôle parental et
  question que rencontre un jeu demandé là par son utilisateur. [L-23.4-3]
- Un client MUST NOT supprimer, déplacer, lancer ni remplacer quoi que ce soit, ni
  changer un réglage, à cause d'un retrait ; celui qui manque de place le dit, avec
  `failed` et `space`. [L-23.4-4]
- Le même jeu laissé par deux serveurs SHOULD n'être qu'une fois dans la file.
  [L-23.4-5]
- Un client dont l'utilisateur a cessé d'accepter MUST dire `none` au serveur, dès
  qu'il peut le joindre, et n'en prendre aucun d'ici là. [L-23.4-6]

Conseils en annexe B.22. Vecteurs de test : `vectors/pickups.json`.

## 24. Liens depuis un site web

Un site qui parle de jeux peut mener son visiteur à son propre serveur, avec un jeu
déjà choisi, sans compte, sans jeton et sans requête à ce serveur : il y ouvre une
page, où la personne est chez elle. Et il peut garder, dans le navigateur, la liste
des jeux qu'a ce serveur, une fois que la personne la lui a envoyée.

Ces deux adresses sont des pages pour un navigateur, à la racine de l'origine. Ce ne
sont pas des routes de ce texte : le § 2.4 et le § 2.5 ne s'y appliquent pas, et une
page peut avoir la session des pages propres du serveur. Un serveur dit lesquelles il
a dans sa poignée de main (§ 4.2), dans `pages` : `title` (§ 24.1), `share` (§ 24.2).
Un serveur plus ancien répond `404`.

### 24.1 La page d'un jeu

`GET /.well-known/lantern-title?platform=switch&title_id=0100ABCD00010000`

`title_id` porte 1 à 8 identifiants, séparés par des virgules, puisqu'un jeu peut en
avoir un par région : la page montre ceux qu'a la bibliothèque. Ce que la personne
peut y faire revient au serveur : le laisser à ses consoles (§ 23), le souhaiter
(§ 20), le demander (§ 11).

- Un serveur MUST répondre `400`, avec une page qui ne répète rien de la requête, quand
  `platform` ou `title_id` manque, est donné deux fois ou n'a pas sa forme (§ 4.3,
  § 6.1). [L-24.1-1] Il ignore tout autre paramètre.
- Ouvrir l'adresse MUST ne rien changer, que la personne soit connectée ou non : aucun
  retrait, souhait ni demande n'en naît. [L-24.1-2]
- Ce que la personne y fait ensuite MUST passer par un `POST` qui porte une valeur que
  ce serveur a créée pour cette session, et qu'aucun autre site ne peut connaître ; un
  serveur refuse celui dont l'`Origin` n'est pas la sienne. [L-24.1-3]
- Un serveur MUST ne prendre de la requête que la plateforme et les identifiants :
  chaque nom, image et adresse qu'il montre est de lui. [L-24.1-4]
- Tant que la personne n'est pas connectée, un serveur dont la bibliothèque n'est pas
  ouverte à tous MUST répondre la même chose, quels que soient les identifiants bien
  formés qu'il a reçus. [L-24.1-5]
- Une fois qu'elle l'est, un jeu qui lui est caché (§ 5.6) MUST être montré comme un jeu
  que la bibliothèque n'a pas, dans les mêmes mots. [L-24.1-6]
- Un serveur MUST NOT accepter d'adresse où revenir, ni mener de lui-même de ces pages à
  une autre origine. [L-24.1-7]
- Aucune des deux pages ne peut être encadrée ni lue par un autre site : un serveur MUST
  envoyer `Content-Security-Policy` avec `frame-ancestors 'none'`, et aucun
  `Access-Control-Allow-Origin`. [L-24.1-8] Il SHOULD envoyer `Cache-Control: no-store` et
  `Referrer-Policy: same-origin`. [L-24.1-9] (Avec `no-referrer`, un navigateur envoie
  `Origin: null` avec les formulaires de la page elle-même, ce que refuse la règle
  ci-dessus.)
- Un bouton qui envoie ou partage SHOULD ne rien faire pendant la première demi-seconde où
  la page est visible, pour qu'un clic commencé sur une autre page ne finisse pas dessus.
  [L-24.1-10]
- Un cookie de session en `SameSite=Strict` ne vient pas avec un lien d'un autre site, ni
  après une redirection. Un serveur SHOULD le garder ainsi, et faire que la page se
  recharge une fois depuis sa propre origine, plutôt que de l'assouplir ou de demander de
  se connecter à qui l'est déjà. [L-24.1-11]

### 24.2 Partager la liste des jeux

`GET /.well-known/lantern-share?platform=switch&origin=https://games.example.org&state=…`

`origin` est celle du site, telle que l'écrit un navigateur ; `state`, 22 à 64 lettres,
chiffres, `_` et `-`, tirés au hasard par le site pour cette fois. La page dit à quel site
elle enverrait quoi, et a un seul bouton. Quand on le presse, elle envoie un seul message
(`postMessage`, le standard HTML du WHATWG) à la fenêtre qui l'a ouverte, puis se ferme :

```json
{"schema": 1, "lantern": "titles", "state": "n5Yw0Kq2Zr8Tb1Lx7cVd3f", "platform": "switch",
 "title_ids": ["0100ABCD00010000", "0100ABCD00020000"], "complete": true}
```

- Un serveur MUST ne partager qu'avec une origine d'une liste que son propriétaire peut
  lire et changer. [L-24.2-1] La liste peut être livrée avec une origine ou deux. Avec une
  autre `origin`, la page dit qu'elle ne partage pas avec elle, et n'a pas de bouton.
- Il MUST ne rien envoyer avant que la personne, connectée, presse le bouton d'une page qui
  nomme l'hôte entier d'`origin`. [L-24.2-2] Rien ne retient ce geste pour une autre fois.
- Le message MUST avoir `origin` pour cible exacte, jamais `*`, [L-24.2-3] pour qu'un
  navigateur ne le donne à aucun autre site, quel que soit celui qui a ouvert la page.
- Il MUST contenir ce qui est ci-dessus et rien d'autre : aucun nom du compte, du serveur
  ou d'un jeu, aucun jeton, version, nombre ni date. [L-24.2-4]
- `title_ids` sont les jeux de la plateforme que peut voir la personne connectée, chacun une
  fois, 50 000 au plus. Un serveur MUST omettre ceux qui lui sont cachés (§ 5.6), et ne dire
  nulle part, ni au site ni sur la page, qu'il y en avait. [L-24.2-5] `complete` ne vaut
  `false` que quand 50 000 n'ont pas suffi ; ceux envoyés sont alors les derniers ajoutés.
- La page MUST n'écouter aucun message. [L-24.2-6]
- Le lien de la fenêtre avec celle qui l'a ouverte doit durer jusqu'au geste : un serveur MUST
  NOT envoyer, sur cette page ni sur la connexion par laquelle elle passe, un
  `Cross-Origin-Opener-Policy` autre que `unsafe-none`. [L-24.2-7]

### 24.3 Le site

- Un site MUST ne prendre l'adresse d'un serveur que de la personne qui la saisit, jamais d'un
  lien, d'un paramètre ni d'un fichier. [L-24.3-1] Il garde une origine : `https`, un hôte, et
  un port s'il le faut ; il MUST refuser tout autre schéma, un utilisateur ou un mot de passe,
  un chemin, une requête et un fragment. [L-24.3-2]
- Il MUST montrer l'hôte entier à côté de ce qui l'ouvre, et ne l'ouvrir que sur un clic.
  [L-24.3-3] Un lien vers le § 24.1 porte `rel="noopener noreferrer"` ; la fenêtre du § 24.2 a
  besoin de celle qui l'a ouverte, et est la seule qui la garde.
- Il MUST ne lire un message que quand son `origin` est celle qu'il a ouverte, sa `source` la
  fenêtre que le site a ouverte, et que son `state`, sa `platform` et sa forme sont ceux
  attendus ; il laisse tomber tout autre, ne répond à aucun, et cesse d'écouter après le premier
  qu'il accepte. [L-24.3-4]
- Il MUST vérifier chaque identifiant d'après la forme de la plateforme (annexe A), et laisser
  tomber le message entier quand un seul ne l'a pas, ou quand il y en a plus de 50 000.
  [L-24.3-5]
- L'adresse et la liste MUST rester dans le navigateur, dans le stockage de l'origine du site
  lui-même : dans aucune requête, URL, journal ni mesure d'audience. [L-24.3-6] Le site MUST
  laisser la personne effacer les deux à tout moment. [L-24.3-7]
- La liste est un souvenir, pas une réponse : un site SHOULD dire de quand elle date. [L-24.3-8]
  Elle ne prouve jamais qu'un jeu est là, ni, que `complete` soit vrai ou non, qu'il manque :
  certains peuvent être cachés.

Conseils en annexe B.23. Vecteurs de test : `vectors/links.json`.

## 25. Attendre son tour (fonctionnalité `queue`, portée `library`)

Un serveur n'envoie qu'un certain nombre d'octets par seconde. Partagés entre
trop d'appareils, ils ne servent à personne : un jeu qui prend dix minutes
prend la nuit, pour tous à la fois. Un serveur MAY plutôt en servir
quelques-uns à une bonne vitesse pendant que les autres attendent dans une
**file**, et dire à chacun sa place et à peu près dans combien de temps. Cette
section dit comment il l'annonce, et comment l'attente ne coûte rien à
personne : un appareil qui attend n'a pas échoué, et commence de lui-même.

Trois mots. Une **place** est l'endroit où se tient un appareil dans la file.
Son **tour** est le moment où le serveur lui envoie des fichiers. La file est
**ouverte** tant qu'un appareil qui demande un fichier devrait attendre ; le
reste du temps il n'y en a pas, et rien de cette section ne se voit.

Quand la file s'ouvre, combien sont servis à la fois, combien de temps dure un
tour et qui passe en premier ne regardent que le serveur. Un serveur sans file
laisse `queue` hors de ses `features`, ou à 0. Une bibliothèque statique
(§ 21), un miroir et un pair (§ 19) n'en ont pas : ils MUST NOT répondre
`queued`. [L-25-1]

### 25.1 Ce qui attend, et comment c'est dit

Seuls attendent les octets du fichier d'une app ou du paquet d'un homebrew, à
l'adresse que donne son document. Un serveur MUST NOT faire attendre autre
chose dans la file : ni un `HEAD`, ni un document, ni une autorisation
(§ 19.3), ni un index de morceaux (§ 22.1), ni une sauvegarde, ni une image.
[L-25.1-1]

Un client qui sait attendre son tour le dit sur chaque requête de tels octets :

```
Lantern-Queue: ?1
```

C'est un Item de la RFC 9651, un booléen. À une requête qui le porte, un
serveur dont la file est ouverte répond, quand ce n'est pas le tour de cet
appareil :

```
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
Lantern-Pace: busy

{"schema": 1, "type": "https://lantern.boreale.dev/errors/queued",
 "title": "Waiting for its turn", "status": 503, "code": "queued",
 "detail": "You are 4th in line, about 6 minutes.", "language": "en",
 "queue": {"state": "waiting", "position": 4, "wait": 360,
           "retry": 30, "keep": 900, "passes": 2}}
```

`queue` dit où en est l'appareil :

- `state` : `waiting`, toujours ici ; le § 25.2 donne les autres.
- `position`, facultatif : sa place, 1 pour le prochain servi.
- `wait`, facultatif : dans combien de secondes environ vient son tour, 0 à
  604800.
- `retry` : dans combien de secondes le client redemande, 1 à 300 ; les
  secondes de `Retry-After`.
- `keep` : pendant combien de secondes la place est gardée à un appareil qui
  ne demande pas, 60 à 86400, et au moins le double de `retry`.
- `priority`, facultatif : `true` quand la place passe avant les autres
  (§ 25.4).
- `passes`, facultatif : combien de fois le compte peut encore le demander
  (§ 25.4), 0 à 1000.

Les règles de la réponse :

- Un serveur MUST répondre `503` `queued` avec `Retry-After` et le membre
  `queue`, [L-25.1-2] et seulement à une requête qui porte
  `Lantern-Queue: ?1`. [L-25.1-3] Ce qui serait refusé quelle que soit la file
  (`401`, `403`, `404`, une maintenance, § 4.4) MUST être refusé comme
  d'habitude, et ne prend pas de place. [L-25.1-4]
- À un client qui n'envoie pas l'en-tête, parce qu'il est plus ancien que cette
  section ou ne sait pas attendre, un serveur SHOULD envoyer les octets, aussi
  lentement qu'il le doit tant que la file est ouverte, plutôt que de les
  refuser. [L-25.1-5] Un tel appareil prend sa place comme un autre, est servi
  à pleine vitesse quand vient son tour, et ainsi n'échoue pas et ne passe
  devant personne.
- Un serveur MUST NOT couper une réponse qu'il a commencée parce que la file
  s'est ouverte ou qu'un tour a pris fin. [L-25.1-6] Il peut la ralentir
  (§ 6.7).
- `wait` MUST venir de ce que mesure le serveur, ceux qui ont la priorité
  compris, et être omis quand il ne peut pas le dire. [L-25.1-7] Il SHOULD être
  plutôt trop long que trop court. [L-25.1-8]
- `position` dit que d'autres attendent, mais jamais qui : là où peu de
  personnes partagent un serveur, son propriétaire peut préférer l'omettre, et
  `wait` avec elle. Un serveur MUST NOT en dire plus sur eux, ici ou au § 25.2.
  [L-25.1-9]

### 25.2 Où en est un appareil

`GET <base>/v1/queue` → `{"schema": 1, "state": "waiting", …}`, les mêmes
membres que ci-dessus, pour l'appareil appelant :

| `state` | Ce que cela veut dire | Membres |
|---|---|---|
| `free` | Il n'a pas de place, et un fichier demandé maintenant serait envoyé maintenant | |
| `full` | Il n'a pas de place, et un fichier demandé maintenant attendrait | `position` et `wait`, facultatifs : ceux qu'il aurait |
| `waiting` | Il a une place, et attend | comme le dit le § 25.1 ; `retry` et `keep` MUST y être [L-25.2-1] |
| `turn` | Son tour est venu : un fichier demandé maintenant est envoyé maintenant | |

`passes` peut accompagner chacun d'eux.

- La route MUST NOT prendre de place, [L-25.2-2] et demander où en est la
  sienne la garde, comme le fait demander le fichier. Un client apprend ainsi,
  avant de télécharger, combien de temps il attendrait ici, et peut comparer
  avec un autre serveur.
- `DELETE <base>/v1/queue` rend la place ou le tour, et MUST répondre `204`,
  qu'il y en ait un ou non. [L-25.2-3]
- Les réponses valent pour l'instant : un serveur MUST les envoyer avec
  `Cache-Control: no-store`. [L-25.2-4]
- Sans jeton, sur un serveur public, l'appareil est l'adresse d'où il appelle.

Avec `events`, un serveur SHOULD envoyer l'événement `turn` (§ 18.2) à un
appareil dont le tour est venu, [L-25.2-5] pour qu'il n'ait pas à demander
souvent.

### 25.3 Une file équitable

- Un appareil MUST avoir une place au plus, quoi qu'il ouvre : connexions,
  fichiers, plages, flux. [L-25.3-1] La place est celle de l'appareil, non du
  fichier : quand vient son tour, il prend ce qu'il veut.
- Demander plus souvent, pour plus de fichiers ou sur plus de connexions
  MUST NOT avancer un tour, ni faire perdre une place. [L-25.3-2]
- Un serveur SHOULD servir les comptes tour à tour, plutôt que leurs
  appareils : une place prise par la troisième console d'un compte passe après
  la première d'un autre. [L-25.3-3]
- Un serveur MUST garder la place d'un appareil dont il n'a plus de nouvelles
  pendant `keep` secondes, selon sa dernière réponse : il dort, il a perdu son
  réseau, son app a redémarré. [L-25.3-4] Un tour qui vient entre-temps va au
  suivant, et l'appareil, une fois revenu, SHOULD être servi juste après.
  [L-25.3-5]
- La file SHOULD survivre à un redémarrage du serveur et à une maintenance
  (§ 4.4), dont le temps ne compte pas dans `keep`. [L-25.3-6]
- Un serveur MAY mettre fin à un tour qui dure, pour qu'un très gros fichier ne
  bloque pas la file. L'appareil prend alors une nouvelle place : sa requête
  suivante reçoit `queued`, et il reprend plus tard à l'octet où il s'est
  arrêté. Un serveur SHOULD NOT mettre fin à un tour tant que personne
  n'attend. [L-25.3-7]
- Un serveur MAY envoyer de petits fichiers, comme des mises à jour, sans place
  dans la file.
- Un serveur qui prend un fichier à un autre, dans la file duquel il attend,
  MAY répondre `queued` à son tour, avec la `position` et le `wait` qu'on lui a
  dits : ni l'un ni l'autre ne nomme qui d'autre attend.

### 25.4 Priorité

Un serveur MAY laisser certaines places passer avant d'autres : son
propriétaire décide pour qui (un compte, une console, une fois ou toujours), et
peut laisser un compte en décider lui-même quelques fois, ce que compte
`passes`.

Il MAY de même laisser certaines places passer après les autres, par exemple
pour un compte dont se sert un autre serveur (§ 19). Ce sont des places sans
priorité, et la file ne leur dit rien de plus que leur `position`.

`PUT <base>/v1/queue/pass`, sans corps, utilise un passe pour la place de
l'appareil appelant → `200` avec le document du § 25.2, dont `priority` vaut
`true`.

- Il MUST répondre `200` et ne rien utiliser quand la place a déjà la priorité,
  [L-25.4-1] pour qu'une requête envoyée deux fois coûte un seul passe ; `409`
  `conflict` quand l'appareil n'a pas de place ou que son tour est venu, ou
  quand il ne reste pas de passe. [L-25.4-2]
- Un serveur SHOULD rendre un passe quand l'appareil s'en va avant son tour.
  [L-25.4-3]
- Les places prioritaires MUST NOT bloquer les autres : tant qu'une place sans
  priorité attend, une part des tours, un quart au moins, va à celles qui n'en
  ont pas. [L-25.4-4]
- Un serveur MUST NOT dire à un appelant qu'un autre a la priorité. [L-25.4-5]
  Les autres voient une `position` et un `wait` qui peuvent augmenter.

### 25.5 Ce que fait un client

- Un client qui envoie `Lantern-Queue: ?1` MUST NOT prendre `queued` pour un
  échec, ni le compter parmi ses tentatives, ni renoncer de lui-même parce que
  l'attente est longue. [L-25.5-1] Il montre le téléchargement comme en
  attente, avec sa place et le temps quand il les a, et laisse son utilisateur
  l'annuler.
- Tant que `retry` secondes ne sont pas passées, ou que l'événement `turn`
  n'est pas venu, il MUST NOT redemander à ce serveur les octets d'un fichier,
  sur aucune connexion ; [L-25.5-2] il demande alors une fois pour tout ce qui
  attend. [L-25.5-3] Un client qui a autre chose à lire continue : seuls les
  fichiers attendent.
- Quand son tour vient, le téléchargement SHOULD commencer, ou reprendre où il
  s'est arrêté, de lui-même. [L-25.5-4]
- Un client MUST lire comme absent un membre qui n'a pas sa forme, et un
  `queue` sans un `state` qu'il connaît. [L-25.5-5] Un `503` `queued` sans un
  `queue` qu'il sait lire est une attente comme une autre, de `Retry-After`
  secondes, 60 à défaut ; sans `keep`, le double de `retry`.
- Il SHOULD rendre sa place quand il n'en a plus besoin : le téléchargement a
  été annulé, ou est venu d'ailleurs. [L-25.5-6]
- Pendant qu'il attend, un client MAY prendre le fichier ailleurs : aux sources
  de son autorisation (§ 19.7), ou à un autre serveur qui liste le même
  `sha256` (§ 22.6), où il peut avoir une place aussi. Il MUST NOT s'appairer
  de nouveau, ni utiliser un autre compte ou une autre adresse, pour avoir une
  seconde place dans une même file. [L-25.5-7]
- Il MUST NOT utiliser un passe sans que son utilisateur l'ait demandé, pour
  cette attente. [L-25.5-8]

Conseils en annexe B.24. Vecteurs de test : `vectors/queue.json`.

## 26. Les compagnons d'un serveur (fonctionnalité `companions`, portée `library`)

Une personne peut faire tourner plusieurs serveurs : un chez elle, un dans une
maison de vacances, un dans un centre de données. Quand celui que connaît une
console s'arrête, un autre ne peut prendre le relais que si la console y a été
appairée avant. Un **compagnon** est un autre serveur qu'un serveur nomme à ses
appareils, avec une invitation pour chaque appareil qui la demande : son
utilisateur dit oui une fois, ne tape rien, et la console connaît ensuite les
deux.

C'est fait pour les serveurs d'une même personne, ou de personnes qui font
tourner les leurs ensemble : chacun est choisi, un par un. Ce texte n'a ni
annuaire de serveurs, ni moyen d'en chercher un. Un serveur MUST ne nommer un
compagnon que quand son propre propriétaire l'a ajouté, et avec l'accord de
celui du compagnon. [L-26-1] Il MUST NOT en nommer un dont il a seulement
entendu parler, par un autre serveur, par la découverte ou par un appareil.
[L-26-2]

Rien d'autre ne passe ici de l'un à l'autre. Un compagnon a sa propre
bibliothèque, ses comptes, ses jetons et ses règles ; comment deux serveurs
s'accordent sur des comptes, ou copient des fichiers, ne regarde qu'eux. Un
serveur qui lit la bibliothèque d'un autre en est le client, appairé comme tout
appareil (§ 5.2), et n'a besoin de rien de cette section.

`features.companions` est au-dessus de 0 pour un jeton lié à une clé d'appareil
(§ 5.4), d'un compte actif qui détient la portée `library`, quand le serveur a
un compagnon à lui nommer. Pour un appelant anonyme, un jeton porteur seul ou le
lecteur d'une bibliothèque statique (§ 21) il vaut 0, et un serveur MUST NOT
leur dire qu'il en a. [L-26-3]

### 26.1 La liste

`GET <base>/v1/companions` → chaque compagnon du compte appelant, 16 au plus,
dans l'ordre que conseille son serveur :

```json
{"schema": 1, "items": [
  {"uid": "0b8e4c12-7a3d-4f65-9e21-5c7d8a9b0e3f", "name": "Holiday house",
   "urls": ["https://holidays.example.org", "https://192.168.8.20:8443"],
   "spki": "4a5fd3e0c1b28796a5f4e3d2c1b0a9f8e7d6c5b4a39281706f5e4d3c2b1a0918"}]}
```

- `uid` : celui du compagnon lui-même (§ 4.2). `name` : comment l'appeler, pour
  les personnes.
- `urls` : 1 à 4 origines où il répond, dans l'ordre où les essayer : `https`,
  un hôte, un port au besoin, et rien après. Sa poignée de main y est à
  `/.well-known/lantern`.
- `spki`, facultatif : le SHA-256 de sa clé (§ 5.3), toujours quand aucune
  autorité ne garantit son certificat.

Les règles de la liste :

- Un serveur MUST lister chaque `uid` une fois, jamais le sien, [L-26.1-1] et
  seulement les compagnons où le compte a une place. [L-26.1-2]
- Il MUST donner l'`uid` et la clé que le compagnon a lui-même montrés, sur une
  connexion qu'il a vérifiée. [L-26.1-3]
- La liste MUST ne contenir ni code, ni jeton, ni autre secret, ni dire si
  l'appareil, ou quiconque, s'y est appairé. [L-26.1-4]
- Il SHOULD ne nommer une adresse d'un réseau privé qu'à un appelant d'un réseau
  privé : ailleurs, la même adresse est celle d'une autre machine. [L-26.1-5]
- Quand un compagnon déménage, un serveur SHOULD donner sa nouvelle adresse une
  fois qu'il a vérifié que le même `uid` et la même clé y répondent. [L-26.1-6]

### 26.2 L'invitation

`POST <base>/v1/companions/{uid}/invitation`, sans corps, demande une invitation
(§ 5.5) de ce compagnon, pour l'appareil appelant → `201` :

```json
{"schema": 1, "uid": "0b8e4c12-7a3d-4f65-9e21-5c7d8a9b0e3f", "code": "R7WK-3NXD-V9QH-5TMB",
 "scopes": ["library", "saves"], "rating_cap": {"age": 12}, "expires": "2026-12-25T10:30:00Z"}
```

Le compagnon la crée, et le serveur l'obtient par des moyens qui leur sont
propres, comme le § 5.7. Ce qu'elle ouvre n'est pas plus que ce qu'a déjà
l'appareil :

- Elle MUST être pour un seul appareil, et expirer en moins d'une heure.
  [L-26.2-1]
- Ses `scopes` MUST être de celles du jeton appelant, et jamais `admin`.
  [L-26.2-2]
- Quand le jeton appelant porte un plafond de classification (§ 5.6),
  l'invitation MUST porter le même, [L-26.2-3] pour que la console d'un enfant
  ne trouve pas de moyen de le contourner sur l'autre serveur.
- Un serveur MUST n'en faire une que quand un appareil la demande, pour le
  compte de cet appareil lui-même, [L-26.2-4] et en donner 10 par heure au plus
  à un appareil : au-delà, `429` `slow_down`. [L-26.2-5]
- Il MUST envoyer la réponse avec `Cache-Control: no-store`, et garder le code
  hors de ses journaux. [L-26.2-6]
- Un `uid` qui n'est pas dans la liste de l'appelant MUST donner `404`
  `not_found` ; [L-26.2-7] un compagnon qui ne répond pas, ou ne donne pas
  d'invitation pour l'instant, `503` `unavailable` avec `Retry-After`.
  [L-26.2-8]

Un jeton d'un serveur n'ouvre rien sur l'autre : révoquer un appareil ici ne le
révoque donc pas là-bas. Un serveur qui révoque un appareil, gèle son compte ou
change son plafond de classification SHOULD faire faire de même à ses
compagnons pour ce qui a été appairé par lui, ou dire à qui le fait que cela
reste à faire là-bas. [L-26.2-9]

### 26.3 Ce que fait un client

- Il MUST lire comme absent un élément sans `uid`, sans `name` ou sans adresse
  de la forme ci-dessus, ou avec un `spki` qui n'en est pas un, et garder les
  autres ; une adresse d'une autre forme est seule laissée de côté. [L-26.3-1]
- Il ne propose qu'un compagnon dont il ne connaît pas encore l'`uid`, et
  MUST NOT en proposer un que nomme un serveur qu'il ne connaît lui-même que
  comme compagnon : [L-26.3-2] les amis des amis ne sont pas le choix de
  l'utilisateur.
- Il MUST demander à son utilisateur avant de demander une invitation, avec le
  nom du compagnon, son hôte, et le nom du serveur qui le nomme. [L-26.3-3]
  Après un non, il SHOULD NOT redemander de lui-même pour cet `uid`. [L-26.3-4]
- Avant d'envoyer le code, il MUST vérifier que la connexion est avec la clé de
  `spki` ou, sans elle, que son magasin d'autorités garantit le certificat, et
  que la poignée de main y porte l'`uid` nommé. [L-26.3-5] Quand l'un d'eux
  diffère, il MUST s'arrêter là et le dire, sans moyen de continuer quand même.
  [L-26.3-6]
- Il s'appaire ensuite comme le dit le § 5.5, avec une clé neuve (§ 5.4), et
  épingle la clé de `spki` comme il le fait de celle du lien d'une invitation
  (§ 5.3).

Dès lors le compagnon est un serveur comme les autres qu'a son utilisateur, et
le § 22.6 dit comment un client se sert de plusieurs : chacun ne reçoit que ses
propres identifiants, et ses fichiers sont les mêmes quand leurs `sha256` le
sont. Deux choses de plus :

- Ce qu'un utilisateur a accepté sur un serveur (la télémétrie, § 5.10 ; les
  messages vus, § 5.9 ; la synchronisation, § 20 ; ce qu'accepte une console,
  § 23) MUST NOT être tenu pour accepté sur son compagnon. [L-26.3-7]
- Un compagnon qui quitte la liste reste sur l'appareil : le client MUST NOT
  retirer un serveur, ni ce qui en est venu, parce qu'un autre ne le nomme plus.
  [L-26.3-8]

**Un serveur qui a déménagé.** Un client qui n'atteint plus un serveur peut
trouver dans la liste de ses compagnons une autre adresse pour le même `uid`. Il
MUST ne rien envoyer de ce qui est à ce serveur (un jeton, une signature, une
autorisation) à la nouvelle adresse avant d'y avoir vérifié l'`uid` et la clé
qu'il a épinglée pour lui. [L-26.3-9] Quand il n'en a épinglé aucune, il MUST
d'abord demander à son utilisateur, en montrant le nouvel hôte. [L-26.3-10]

Conseils en annexe B.25. Vecteurs de test : `vectors/companions.json`.

## 27. Quand le serveur est absent (fonctionnalité `offline`)

Une autorisation (§ 19.3) vit quelques minutes, et seul le serveur en fait :
quand il s'arrête, ou qu'internet s'arrête, un miroir dans la pièce d'à côté
détient le jeu et ne peut pas le donner. Avec cette famille, un serveur signe
d'avance, pour un appareil qui lui est appairé, un **laissez-passer** (*permit*) :
ce que cet appareil peut lire, pour quelques jours. Un miroir ou un pair qui
détient un fichier, un **dépositaire** (*holder*) ici, le sert sur ce
laissez-passer tant que le serveur ne répond pas.

C'est un repli. Tant que le serveur répond, un client s'en tient à lui et à ses
autorisations, comme sans cette section. Rien de nouveau ne s'ouvre : un
laissez-passer ne nomme que des fichiers que son appareil aurait pu lire sur son
serveur la veille. Ce que cela coûte est dit au § 27.7 : un droit retiré pendant
qu'un dépositaire est coupé du serveur dure, chez lui, jusqu'à la fin du
laissez-passer.

Un serveur n'offre `offline` qu'avec la famille `peers`, dont la clé signe tout
ceci, et avec des comptes. `features.offline` MUST valoir 0 pour un appelant sans
jeton, ou dont aucune clé ne lie le jeton (§ 5.4). [L-27-1] Le propriétaire d'un
serveur peut désactiver la famille, et une bibliothèque statique (§ 21) n'en a
pas. La poignée de main (§ 4.2) dit, à un appelant qui l'a :

```json
"offline": {"lifetime": 604800, "peers": true}
```

`lifetime` : pendant combien de secondes vaut un laissez-passer, de 3600 à 2592000
(30 jours) ; 7 jours sont une bonne valeur par défaut. `peers` : si le propriétaire
du serveur laisse les consoles donner des fichiers sur un laissez-passer (§ 27.5),
`false` quand il est absent ; les miroirs le font dans tous les cas.

### 27.1 Un laissez-passer

`GET <base>/v1/offline`, avec la portée `library`, d'un appareil dont le jeton est
lié à une clé →

```json
{"schema": 1,
 "permit": "eyJhY2NvdW50IjoiYV83UW0y…Iq9k",
 "expires": "2026-11-06T09:30:00Z",
 "files": {"url": "<base>/v1/offline/files/91c2e07a…", "count": 5120},
 "mirrors": [{"url": "https://north.example.org/lantern", "spki": "4a5fd3e0…"}]}
```

- `permit` : `<payload>.<signature>`, écrit comme une autorisation (§ 19.3) et signé
  par la même clé, `peers.key`. La charge utile est faite des octets UTF-8 de l'objet JSON
  `{"account":"<id>","count":<files>,"exp":<Unix seconds>,"iat":<Unix seconds>,"key":"<base64 of 32 bytes>","purpose":"lantern-permit-1","root":"<hex>","uid":"<server's uid>"}`,
  avec ces clés dans cet ordre et sans espace.
- `iat` et `exp` : quand il a été fait, et quand il finit, ce que `expires` répète
  pour les personnes. `key` : la clé publique de l'appareil (§ 5.4). `uid` : celui du
  serveur (§ 4.2). `count` et `root` : la liste des fichiers (§ 27.2).
- `account` : 8 à 64 caractères de base64url, les mêmes pour les appareils d'un
  compte, pour qu'une console puisse ne donner qu'à son propre compte. Il ne dit
  rien d'autre.
- `mirrors`, facultatif : au plus 8 miroirs qui acceptent les laissez-passer, dans
  l'ordre où les essayer. `url` est la base du miroir : un fichier est à
  `<url>/v1/blobs/sha256/{hex}`. `spki` est celui du § 19.7.

Les règles du serveur :

- Il MUST ne lister dans un laissez-passer que les fichiers qu'il servirait à
  l'appareil à cet instant : de ses portées et de sa plateforme (§ 4.3), dans son
  plafond de classification (§ 5.6). [L-27.1-1]
- Il MUST lier le laissez-passer à la clé de l'appareil appelant, [L-27.1-2] et
  répondre `403` `forbidden` à un appareil qui n'en a pas.
- `exp` MUST être au plus `offline.lifetime` secondes après `iat`. [L-27.1-3]
- `account` MUST être tiré au hasard ou fait avec un secret du serveur, [L-27.1-4]
  et MUST NOT être le nom du compte ni un identifiant que montre un autre document
  de ce texte. [L-27.1-7]
- Il MUST ne nommer comme miroir qu'un miroir qui demande une autorisation ou un
  laissez-passer, par une adresse `https`, sans rien qui y nomme l'appelant.
  [L-27.1-5] Ce miroir peut être un autre serveur du même propriétaire, comme un
  compagnon (§ 26), qui accepte ces laissez-passer comme tout miroir (§ 27.4). Le
  § 19.7 dit quand nommer une adresse privée (`L-19.7-4`).

La réponse est celle d'un instant et d'un appareil : un serveur MUST l'envoyer avec
`Cache-Control: no-store`. [L-27.1-6]

### 27.2 La liste des fichiers

`GET <base>/v1/offline/files/{root}`, avec la même portée → la liste que représente
un laissez-passer :

```json
{"schema": 1, "files": ["0a41…", "3a7bd3e2…", "f0c7…"]}
```

`files` contient le SHA-256 de chaque fichier, celui d'une app (§ 6.1) ou du paquet
d'un homebrew (§ 8.2), chacun une fois, dans l'ordre croissant ; 100 000 au plus. Un
laissez-passer ne la porte pas : il porte `root`, la racine d'un arbre de Merkle sur
la liste, construit comme la RFC 9162 § 2.1.1 construit le sien, avec SHA-256. Les
feuilles sont les fichiers dans leur ordre.

- L'empreinte d'une feuille est le SHA-256 d'un octet `00` et des 32 octets du
  SHA-256 du fichier.
- L'empreinte d'un nœud est le SHA-256 d'un octet `01`, de l'empreinte à sa gauche
  et de l'empreinte à sa droite.
- Un arbre de n feuilles, n au-dessus de 1, a à sa gauche l'arbre des k premières, k
  étant la plus grande puissance de deux inférieure à n, et à sa droite l'arbre des
  autres.
- La racine d'une liste vide est le SHA-256 de rien.

`count` est le nombre de feuilles. L'appareil peut alors prouver par quelques
empreintes qu'un fichier est dans la liste, sans montrer les autres : 13 empreintes,
416 octets, pour 5 000 fichiers.

- Un serveur MUST répondre avec la liste dont la racine est `{root}` quand c'est celle
  qu'aurait un laissez-passer fait maintenant pour cet appareil, et `404` sinon.
  [L-27.2-1] La liste ne change qu'avec la bibliothèque : un client qui a celle de
  `root` n'a pas à la relire.
- Un client MUST vérifier que la liste a le `count` et la `root` du laissez-passer
  avant de la garder, [L-27.2-2] et demande un nouveau laissez-passer, une fois, quand
  la liste répond `404` ou diffère : la bibliothèque a changé entre les deux.

### 27.3 Ce qui a été retiré

Un laissez-passer ne peut pas être rappelé. Le serveur dit à la place lesquels ne
comptent plus, dans une liste que chaque dépositaire lit à chaque passage.

`GET <base>/v1/offline/withdrawn`, avec la portée `library` →

```json
{"schema": 1, "purpose": "lantern-withdrawn-1", "uid": "6f1c2a8e-…",
 "iat": 1793345400,
 "keys": [["Zp3pS0eHqf…", 1793345100]],
 "files": [["5f0e9c1d…", 1793340000]],
 "signature": "<base64 of 64 bytes>"}
```

- `keys` : des appareils, chacun par l'empreinte de sa clé (le `keyid` du § 5.4) et
  un instant. Un laissez-passer de cette clé dont l'`iat` est cet instant ou avant
  n'ouvre rien.
- `files` : des fichiers, chacun par son SHA-256 et un instant. Un laissez-passer dont
  l'`iat` est cet instant ou avant n'ouvre pas ce fichier.
- Chaque liste est triée par sa première valeur, qu'elle ne contient qu'une fois, et a
  50 000 entrées au plus. `iat` : quand la liste a changé pour la dernière fois, en
  secondes Unix.
- `signature` : la signature Ed25519, par la clé `peers.key`, du document sans
  `signature`, en JSON canonique (§ 2.3).

Les règles du serveur :

- Il MUST ajouter un appareil à `keys`, avant de répondre à une autre requête de cette
  section, quand l'appareil est révoqué, que son compte est gelé ou supprimé, ou qu'un
  fichier que liste un de ses laissez-passer lui est désormais refusé : masqué,
  au-dessus de son plafond, sorti de la bibliothèque. [L-27.3-1] Il MAY se servir à la
  place de `files` pour un fichier qu'il ne sert plus à personne.
- Il MUST garder une entrée jusqu'à ce qu'ait expiré chaque laissez-passer auquel elle
  met fin, [L-27.3-2] y compris à travers un redémarrage, et MAY alors la retirer.
- Un laissez-passer qu'il fait pour un appareil après en avoir retiré d'autres MUST
  avoir un `iat` postérieur aux instants qui y sont donnés pour cette clé et pour les
  fichiers qu'il liste. [L-27.3-3]
- `iat` MUST croître chaque fois que le document change. [L-27.3-4]

Un fichier absent un moment, sur un disque débranché, n'a pas à être retiré. `files`
dit à qui la lit quels fichiers ont quitté une bibliothèque, par leur seul SHA-256 ;
`keys` ne dit rien de qui avait l'appareil.

### 27.4 Demander à un dépositaire

Un dépositaire a la route d'un pair (§ 19.4), `GET <holder base>/v1/blobs/sha256/{hex}`,
et y répond pour un laissez-passer comme pour une autorisation. La requête porte quatre
choses et pas de `Lantern-Grant` :

```http
GET /lantern/v1/blobs/sha256/3a7bd3e2… HTTP/1.1
Host: north.example.org
Lantern-Permit: eyJhY2NvdW50IjoiYV83UW0y…Iq9k
Lantern-Proof: 1203;path=:<base64 of the hashes>:
Lantern-Holder: 4a5fd3e0…
Signature-Input: lantern=("@method" "@target-uri" "lantern-permit" "lantern-proof" "lantern-holder");created=1793345400;nonce="tQ0Vb3Yt7sXx2c1mZ8kq4A";keyid="Zp3pS0eHqf…";alg="ed25519"
Signature: lantern=:<base64 of the 64 bytes>:
```

- `Lantern-Permit` : le laissez-passer.
- `Lantern-Proof` : un Item de la RFC 9651, la place du fichier dans la liste, à partir
  de 0, en Integer. Son paramètre `path`, une Byte Sequence, est le chemin d'audit de la
  RFC 9162 § 2.1.3 : les empreintes qui mènent de la feuille à la racine, 32 octets
  chacune, la plus proche de la feuille d'abord. Avec un seul fichier dans la liste, il
  est vide.
- `Lantern-Holder` : pour qui est la requête : l'empreinte du certificat que montre le
  dépositaire sur cette connexion (§ 5.3), 64 chiffres hexadécimaux en minuscules, ou
  `none` en HTTP en clair sur loopback.
- La signature est celle du § 5.4, par la clé de l'appareil, avec ces cinq composants
  dans cet ordre, les mêmes paramètres et la même étiquette.

Un dépositaire vérifie une preuve comme le dit la RFC 9162 § 2.1.3.2. À partir de la
place `f`, du `count` du laissez-passer moins un `s`, et de l'empreinte de la feuille
`r`, il prend chaque empreinte `p` du chemin :

1. quand `s` vaut 0, la preuve est fausse ;
2. quand `f` est impair ou égal à `s`, `r` devient le nœud de `p` et `r`, puis, tant que
   `f` est pair et différent de 0, `f` et `s` sont divisés par deux ; sinon `r` devient
   le nœud de `r` et `p` ;
3. `f` et `s` sont divisés par deux, arrondis vers le bas.

À la fin, `s` vaut 0 et `r` est la `root` du laissez-passer. Une place qui n'est pas
inférieure à `count` est fausse d'emblée.

**Ce que fait un dépositaire.** Avant de servir un fichier sur un laissez-passer, un
dépositaire :

- MUST vérifier que le laissez-passer est de la forme ci-dessus, de 1 Kio au plus, et se
  vérifie avec la `peers.key` du serveur dont il nomme l'`uid`, son propre serveur, dont
  il a lu la poignée de main sur une connexion qu'il a authentifiée ; [L-27.4-1]
- MUST vérifier que l'`exp` n'est pas passé, selon le plus tardif de sa propre horloge et
  du dernier instant que ce serveur lui a donné : la `Date` d'une réponse, ou l'`iat`
  d'une déclaration vérifiée ; [L-27.4-2]
- MUST vérifier la signature comme le dit le § 5.4, son `keyid` étant celui de la `key`
  du laissez-passer, son `created` à 300 secondes au plus de l'instant de la `Date` du
  dépositaire, son nonce n'ayant pas été vu depuis 600 secondes ; [L-27.4-3]
- MUST vérifier que la preuve mène du fichier du chemin à la `root` du laissez-passer ;
  [L-27.4-4]
- MUST vérifier que `Lantern-Holder` est l'empreinte de son propre certificat ;
  [L-27.4-11] un miroir dont un autre programme détient le certificat, ou le change, MAY
  vérifier à la place que l'hôte de `@target-uri` est son propre nom. Un dépositaire qui
  reçoit une requête ne peut donc pas se la faire servir par un second, quel que soit le
  `Host` qu'il envoie ;
- MUST avoir demandé à son serveur ce qui a été retiré (§ 27.3) dans les 60 dernières
  secondes, et s'en tenir à la réponse. [L-27.4-5] Quand le serveur ne répond pas en 10
  secondes, ou répond `5xx`, le dépositaire s'en tient à la dernière liste qu'il a, et
  redemande une minute plus tard au plus tôt. Quand le serveur le refuse (`401`, `403`,
  `404`), ou quand il n'a jamais eu de liste, il ne sert rien sur un laissez-passer.

Un laissez-passer retiré ne vaut donc plus rien, en une minute, chez un dépositaire qui
joint le serveur ; et celui dont se sert un client parce que sa propre ligne est coupée
vaut encore chez un dépositaire dont la ligne ne l'est pas.

- Un dépositaire MUST vérifier la signature d'une liste de ce qui a été retiré, et son
  `uid`, et garder celle qu'il a quand l'`iat` de l'autre est plus ancien. [L-27.4-6]
- Il MUST garder à travers un redémarrage la dernière liste, la clé de son serveur et le
  dernier instant que le serveur a donné. [L-27.4-7] Un miroir qui démarre pendant une
  panne de courant ne servirait sinon personne, ou servirait qui il ne doit pas.
- Il MUST répondre `403` `forbidden` quand une de ces vérifications échoue, qu'il détienne
  le fichier ou non, [L-27.4-8] sans `WWW-Authenticate` ; et `404` `not_found`, une fois
  toutes passées, pour un fichier qu'il ne détient pas. Qui n'a pas le droit de lire un
  fichier n'apprend donc jamais qu'il est là.
- Il sert le fichier comme le dit le § 6.6, en HTTPS seulement : il MUST NOT accepter un
  laissez-passer en HTTP en clair, sauf sur loopback, pour des essais. [L-27.4-9] Les
  autres règles d'un pair (§ 19.4) et d'un miroir (§ 19.7) valent : fichiers entiers,
  limites, aucune redirection.

Un dépositaire qui a installé un paquet et gardé ce qui entoure ses contenus peut remettre
ensemble les mêmes octets : il détient le fichier quand chaque morceau de l'index du
fichier (§ 22.1) ressort avec son SHA-256. Il MUST vérifier ainsi chaque morceau qu'il
refait avant d'en envoyer quoi que ce soit. [L-27.4-10]

**L'index, de n'importe qui.** Un dépositaire MAY aussi servir l'index de morceaux d'un
fichier, à `<holder base>/v1/chunks/sha256/{hex}`, `{hex}` étant le SHA-256 du fichier, sur
le même laissez-passer et la même preuve, ou sur l'autorisation du fichier ; `404` quand il
n'en a pas. Le client a la taille et le SHA-256 de l'index dans l'app ou le paquet qu'il a
gardé, et le vérifie comme le demande le § 22.3 (`L-22.3-1`) : qui le donne n'est pas cru
sur parole.

### 27.5 Les consoles proches

Un pair (§ 19.4) est aussi un dépositaire, quand son serveur le permet (`offline.peers`) et
que son utilisateur le veut. Le § 19.6 fait demander par un client à son utilisateur ce
qu'il en est d'un pair inconnu, ce que ne peut pas faire un téléchargement qui continue
seul. Le serveur signe donc, d'avance, une **carte** (*card*) pour chaque console qui
partage : la parole du serveur que ce certificat est celui d'un de ses appareils.

`PUT <base>/v1/offline/card`, avec la portée `library`, de la console qui partage :

```json
{"schema": 1, "peer": "0d9b7c52-…", "spki": "77ab01c4…"}
```

→ `200` avec `{"schema": 1, "card": "<payload>.<signature>", "expires": "…"}`. `peer` est
l'`uid` du pair lui-même (§ 19.5) et `spki` l'empreinte de son certificat (§ 5.3). La carte
est écrite et signée comme un laissez-passer, sa charge utile étant
`{"exp":<Unix seconds>,"iat":<Unix seconds>,"peer":"<peer's uid>","purpose":"lantern-card-1","spki":"<hex>","uid":"<server's uid>"}`.

- Un serveur MUST répondre `403` `forbidden` quand `offline.peers` n'est pas `true`,
  [L-27.5-1] et `409` `conflict` quand une carte encore valable nomme ce `peer` pour un
  autre appareil. [L-27.5-2] L'`exp` d'une carte est borné comme celui d'un laissez-passer.
- `DELETE <base>/v1/offline/card` dit au serveur que la console ne partage plus, et MUST
  répondre `204`, avec ou sans carte. [L-27.5-3]
- Un serveur MUST NOT dire à un autre appareil qui partage. [L-27.5-4]

Un pair donne sa carte lui-même, à qui se connecte :
`GET <peer base>/v1/offline/cards/{uid}`, `{uid}` étant celui du serveur →
`{"schema": 1, "card": "…"}`, ou `404`. Elle ne nomme personne. Sa réponse de découverte
(§ 19.5) ne change pas, et ne dit ni quels fichiers il détient ni qu'il a une carte.

- Un pair MUST demander à son utilisateur avant de servir sur des laissez-passer,
  [L-27.5-5] et SHOULD le laisser choisir entre les appareils de son propre compte, par
  `account`, et tous ceux du serveur ; les premiers quand il n'a rien dit de plus.
  [L-27.5-6] Il prend la valeur de son propre compte dans son propre laissez-passer, et
  répond `403` aux autres.
- Il MUST cesser de servir sur des laissez-passer dès que son serveur dit
  qu'`offline.peers` n'est pas `true`, ou lui refuse une carte. [L-27.5-9]
- Il SHOULD garder à travers un redémarrage sa carte, son `uid` et son certificat, avec ce
  que tout dépositaire garde (§ 27.4). [L-27.5-10] La carte nomme les deux autres : une
  console qui perd l'un d'eux pendant une panne de courant n'a plus personne pour s'en
  porter garant, et aucun client ne lui envoie de laissez-passer avant le retour de son
  serveur.
- Un client qui cherche un pair à qui envoyer un laissez-passer MUST n'en prendre qu'un qui
  parle HTTPS et dont la carte, lue sur la connexion qu'il utilise ensuite, se vérifie avec
  la `peers.key` de son serveur, nomme ce serveur et l'`uid` du pair, n'a pas passé son
  `exp`, et a le `spki` du certificat que montre cette connexion. [L-27.5-7] Le serveur
  **s'en porte garant** : le client ne demande rien à son utilisateur, ne garde aucune
  épingle et n'en change aucune (§ 19.6).
- Sans une telle carte, un client MUST NOT envoyer de laissez-passer à un pair, ni demander
  à son utilisateur de l'accepter. [L-27.5-8]

### 27.6 Ce que fait un client

**Tant que le serveur répond**, un client qui veut pouvoir continuer sans lui demande un
laissez-passer une fois par jour au plus et, quand la `root` a changé, lit la liste. Il
garde, pour chaque serveur et chaque profil de la console :

- le laissez-passer, sa liste, et les miroirs venus avec ;
- `peers.key` et l'`uid` du serveur, lus sur la connexion à laquelle il se fie ;
- le catalogue, avec les `size`, `sha256` et `chunks` de chaque fichier (§ 22.1).

**Quand il ne répond plus**, le client va aux miroirs dans leur ordre, puis aux pairs de son
réseau dont le serveur se porte garant.

- Un client MUST demander d'abord à son serveur, et n'utiliser un laissez-passer que quand
  le serveur est injoignable, ne donne rien pendant 10 secondes, ou répond un `5xx` autre
  que `queued` (§ 25). [L-27.6-1] Il revient au serveur dès que celui-ci répond.
- Quand le serveur répond `401`, ou `403` `account_frozen`, un client MUST effacer le
  laissez-passer et sa liste. [L-27.6-2] Il les efface aussi quand son utilisateur se
  déconnecte ou retire le serveur.
- Il MUST vérifier la connexion à un miroir avant d'envoyer le laissez-passer, comme pour
  une autorisation (`L-19.7-6`), ne suivre aucune redirection, et n'envoyer de son
  utilisateur, de son appareil ou de son serveur rien d'autre que les en-têtes du § 27.4
  (`L-19.7-7`). [L-27.6-3]
- Il MUST vérifier la taille et le SHA-256 de ce qu'on lui donne, ou chacun de ses
  morceaux, d'après le document que lui a donné son serveur, comme toujours (§ 19.1,
  § 22.5), [L-27.6-4] et MUST NOT croire un dépositaire sur un fichier, une version ou une
  taille. [L-27.6-7]
- Il MUST signer l'empreinte du certificat que montre cette connexion même, [L-27.6-8]
  jamais celle qu'a donnée un document ou une réponse de découverte ; un client qui ne peut
  pas voir le certificat, dans un navigateur, signe le `spki` du miroir (§ 27.1), ou `none`.
- Après un `403` dont la `Date` est à plus de 300 secondes de l'instant de sa signature, il
  SHOULD signer une fois de plus avec l'heure du dépositaire, comme au § 5.4 : sans
  internet, l'horloge d'une console dérive, et personne ne la remet à l'heure. [L-27.6-5]
  Après un autre `403`, il passe au dépositaire suivant.
- Il MUST NOT montrer un fichier comme disponible parce qu'un laissez-passer le liste : il
  se peut que personne à proximité ne le détienne. [L-27.6-6]

Ce qui a besoin du serveur l'attend : l'appairage, un jeu ajouté depuis, les sauvegardes, les
messages, les demandes.

### 27.7 Ce qu'on perd tant que le serveur est absent

C'est le prix de la famille, qu'un serveur SHOULD dire à son propriétaire là où il règle
`lifetime` : [L-27.7-1]

| Retiré | Chez un dépositaire qui joint le serveur | Chez un autre |
|---|---|---|
| Avant le dernier passage du dépositaire | refusé | refusé |
| Après : un appareil révoqué ou volé, un compte gelé | refusé en une minute | servi de ce qu'il pouvait déjà lire, jusqu'à la fin de son laissez-passer |
| Après : un plafond de classification abaissé, un jeu masqué ou retiré | refusé en une minute | de même |

- `lifetime` est le plus longtemps que puisse durer un droit retiré. Plus court, il le ferme
  plus tôt, et couvre des pannes plus courtes.
- Un dépositaire dont l'horloge retarde accepte un laissez-passer d'autant plus longtemps, à
  compter du dernier instant que lui a donné son serveur ; jamais moins longtemps que ne le
  dit le laissez-passer.
- Qui détient l'appareil et sa clé lit ce que liste son laissez-passer. Copié sans la clé, un
  laissez-passer n'ouvre rien.
- Un dépositaire peut garder ce qu'on lui demande, comme un miroir (§ 19.7). Un
  laissez-passer lui en apprend plus qu'une autorisation : que le même appareil, et le même
  compte, ont demandé ce fichier-ci et celui-là, mais pas de qui il s'agit, et jamais le
  reste de la liste.
- Rien de tout cela ne reprend un jeu déjà téléchargé.

Conseils en annexe B.26. Vecteurs de test : `vectors/offline.json`.

## 28. Les appareils d'un même compte ensemble (fonctionnalité `groups`, portée `groups`)

Plusieurs appareils d'un même compte peuvent agir comme un seul : les consoles
d'un foyer qui partagent le temps de jeu d'une journée, par exemple. Chacun
tient les autres informés de ce qu'il sait. Cette famille est la boîte aux
lettres entre eux : un appareil y laisse des documents pour les autres et prend
les leurs. Le serveur garde le dernier de chacun, scellé avec une clé qu'il n'a
jamais, et n'en lit aucun. C'est un autre chemin vers le même but que le broker
d'un foyer, et une app peut employer les deux à la fois.

Un **groupe** est ce que les appareils d'un même compte gardent ici pour un
homebrew, nommé par son identifiant (§ 8.1). Le serveur n'a pas besoin d'avoir
ce homebrew dans sa bibliothèque. Il ne connaît aucune liste de membres : quels
appareils une app compte ensemble, c'est ce que disent les documents, et ce que
son utilisateur y a confirmé.

C'est un service (§ 5.12) : désactivé tant que son propriétaire ne l'a pas
activé, puis facultatif ou proposé, jamais exigé.

| Route | Rôle |
|---|---|
| `POST <base>/v1/groups/{homebrew}` | Un échange : envoie ce qui a changé, prend ce que les autres ont envoyé. |
| `DELETE <base>/v1/groups/{homebrew}/devices/current` | Efface ce que l'appareil appelant y garde → `204`, même quand il n'y avait rien. |
| `DELETE <base>/v1/groups/{homebrew}` | Efface ce que tous les appareils du compte y gardent → `204`. |

- Un serveur MUST garder cette famille à 0 tant que son propriétaire ne l'a pas
  activée. [L-28-1] Elle est au-dessus de 0 pour le jeton d'un compte actif qui
  détient la portée `groups`, lié à une clé d'appareil (§ 5.4). Un serveur
  MUST NOT la proposer à un jeton au porteur seul, ni sans la famille
  `encrypted_saves`, dont la clé des sauvegardes scelle les documents. [L-28-2]
- Un client MUST NOT y envoyer quoi que ce soit avant un acte de son
  utilisateur, pour ce serveur (`L-5.12-3`). [L-28-3] Là où il le demande, il
  MUST dire ce que le serveur apprend : quels appareils participent, quand
  chacun passe, donc les heures où quelqu'un joue, et la taille de ce qu'ils
  laissent. [L-28-4]
- **Fermé aux nouveaux.** Avec `limits.groups_new` à `false`, un serveur MUST
  répondre `403` `forbidden` au document d'un appareil qui n'en garde aucun pour
  ce homebrew, et continuer avec les autres. [L-28-5] Absent, il vaut `true`.
- Les routes de la famille ne prennent pas de plateforme : un groupe peut en
  couvrir plusieurs.

**L'échange.**

```http
POST /api/lantern/v1/groups/org.example.frostline
```

```json
{"schema": 1, "since": "g_81",
 "documents": [{"name": "presence", "seq": 1799000120, "sealed": "TFROR1JQMDEL…"}]}
```

répond `200` :

```json
{"schema": 1, "since": "g_84",
 "devices": [
   {"device_id": "d_4kP9", "current": true,
    "documents": [{"name": "presence", "seq": 1799000120}]},
   {"device_id": "d_9xQ2", "current": false, "seen": "2026-12-22T19:30:00Z",
    "documents": [{"name": "presence", "seq": 1799000101, "sealed": "TFROR1JQMDEL…"}]}]}
```

- `documents`, dans la requête, en contient de 0 à 16 ; chacun remplace celui que
  le serveur garde pour cet appareil, ce homebrew et ce `name`. `name` est
  `[a-z][a-z0-9_]{0,31}` ; `seq`, un entier de 1 à 2^53−1 ; `sealed`, le base64
  des octets scellés (ci-dessous).
- `since` est ce qu'une réponse précédente a donné ; un client l'omet pour tout
  lire. Un serveur qui ne le connaît plus donne tout, sans erreur.
- `devices` liste d'abord l'appareil appelant, `current` à `true`, même quand il
  ne garde rien, puis chaque autre appareil du compte qui garde quelque chose
  pour ce homebrew, que quelque chose ait changé ou non. `documents`, pour
  l'appareil appelant, nomme ce que le serveur garde de lui, avec chaque `seq`
  et sans `sealed` ; pour un autre, ceux enregistrés depuis `since`, entiers.
  `seen`, son dernier passage, à la minute près, est la parole du serveur : il ne
  prouve rien.

Les règles du serveur :

- Il MUST garder, pour chaque compte, homebrew, appareil et nom, le dernier
  document qu'il a pris, tel qu'envoyé, et aucun plus ancien. [L-28-6]
- Un document dont le `seq` n'est pas au-dessus de celui qui est gardé MUST être
  ignoré, non refusé : une requête renvoyée après une réponse perdue ne change
  rien. [L-28-7]
- Il MUST lister les appareils du compte de l'appelant, et ceux d'aucun autre
  compte, administrateurs compris : ils n'ont pas de route ici. [L-28-8]
- Il MUST répondre `400` `bad_request` à un document dont le `sealed` fait moins
  de 56 octets ou ne commence pas par `LTNGRP01`, ou à un nom, un `seq` ou un
  membre d'une autre forme, et ne rien garder de la requête. [L-28-9] Il MUST
  répondre `413` `too_large` à un document scellé de plus de 16 384 octets, à
  celui qui donnerait à un appareil plus de 16 noms pour un homebrew, ou plus de
  8 homebrews. [L-28-10]
- Il SHOULD prendre un échange toutes les 10 secondes d'un appareil avant de
  répondre `429`. [L-28-11]
- Il MUST effacer ce que garde un appareil quand l'appareil se déconnecte ou que
  son accès est révoqué, ce que garde un compte quand le compte est supprimé, et
  tout quand son propriétaire désactive la famille. [L-28-12] Il MUST NOT
  effacer un document pour son âge avant 30 jours sans passage de son appareil.
  [L-28-13]
- Il garde les documents d'un appareil suspendu (§ 5.11) et lui répond `403`,
  comme partout. Rien de tout cela n'est dans l'activité du compte (§ 5.8), et
  aucun événement n'en parle.

**La clé de groupe.** Les documents sont scellés avec une clé tirée de la clé des
sauvegardes du § 9.4, que l'utilisateur porte d'un appareil à l'autre par sa
phrase de récupération : la **clé de groupe** est 32 octets de HKDF-SHA-256 (RFC
5869), sel vide, info `lantern-group-e2e-1 wrap ` suivie de l'identifiant du
homebrew, en ASCII (l'info finit par une espace, puis l'identifiant).
L'identifiant de clé est celui du § 9.4. Une app dont l'échange est fait par un
autre processus que celui que voit son utilisateur, comme un processus en
arrière-plan, ne donne à ce processus que la clé de groupe et l'identifiant de
clé.

- Un client MUST NOT envoyer la clé de groupe à un serveur ni à un pair,
  [L-28-14] ni donner la clé des sauvegardes ou sa phrase à un processus qui ne
  fait qu'échanger. [L-28-15]

**Un document scellé, `lantern-group-e2e-1`.**

| Octets | Contenu |
|---|---|
| 0–7 | `LTNGRP01`, en ASCII |
| 8–15 | les 8 octets de l'identifiant de clé |
| 16–39 | le nonce : 24 octets aléatoires |
| 40– | le texte clair scellé par la clé de groupe avec XChaCha20-Poly1305 (§ 9.4), puis son étiquette de 16 octets |

Les données additionnelles sont les octets 0–39, puis, en ASCII, l'identifiant du
homebrew, le `device_id` de l'appareil qui envoie, le `name` et le `seq` en
décimal, chacun sauf le dernier suivi d'un saut de ligne. Un serveur ne peut
donc pas donner un document pour celui d'un autre appareil, d'un autre nom, d'un
autre homebrew ou d'un autre tour.

Le texte clair est un objet JSON :

```json
{"schema": 1, "member": "5a0c3e11", "doc": {"schema": 1, "…": "…"}}
```

- `member` est le nom que l'app elle-même donne à l'appareil, de 1 à 32 de
  `[0-9a-z_-]`, le même quel que soit le canal qui porte ses documents. Il est
  scellé : le serveur ne le lit jamais.
- `doc` est le document de l'app, avec son propre `schema`, ou `null` quand l'app
  l'a retiré. Ce que contient un nom est l'affaire de l'app.
- Le document nommé `presence` est celui du présent texte : à la place de `doc`,
  il a `every`, les secondes jusqu'au prochain échange de l'émetteur, de 30 à
  900.

Les règles :

- Un client MUST faire un nouveau nonce, d'une source aléatoire sûre, à chaque
  scellement. [L-28-16] Il MUST NOT mettre un mot de passe, un code PIN, un jeton
  ou une clé dans un document. [L-28-17]
- Un client MUST écarter un document qui ne s'ouvre pas, ou dont l'identifiant de
  clé n'est pas celui de sa clé, et n'en rien prendre. [L-28-18] Pour un autre
  identifiant de clé, il SHOULD demander à son utilisateur la phrase de
  récupération de l'appareil qui l'a envoyé. [L-28-19]
- Il MUST lire `schema` comme le dit le § 3.2 : un texte clair ou un `doc` plus
  récent est comme absent, sans erreur, et il n'écrit jamais par-dessus.
  [L-28-20] Il saute un nom qu'il ne connaît pas.

**Les tours, et ce qu'un serveur pourrait rejouer.** Un serveur ne peut ni
fabriquer ni changer un document, mais il peut en retenir un, ou en redonner un
vieux.

- Le `seq` d'un appareil pour un nom MUST être au-dessus de tous ceux qu'il a
  envoyés pour ce nom, et au moins égal à l'heure Unix de son horloge en
  secondes. [L-28-21] Un appareil qui a perdu sa trace repart ainsi au-dessus de
  ce qu'il avait envoyé. Celui dont la propre entrée montre un `seq` plus haut
  que celui qu'il connaît envoie au-dessus de celui-là.
- Un client MUST garder, pour chaque membre et chaque nom, le plus haut `seq`
  qu'il a pris, d'un redémarrage à l'autre, et ne rien prendre en dessous.
  [L-28-22] Il les oublie quand son utilisateur retire ce membre.
- Un client MUST envoyer une nouvelle `presence` à chaque échange, [L-28-23] et
  ne juger qu'à sa `presence` si un membre est là. Un membre est **absent** tant
  que sa `presence` n'a pas pris un `seq` plus haut que celui qu'un échange
  antérieur du lecteur a donné, depuis le dernier démarrage du lecteur, et
  redevient absent dès qu'aucun plus haut n'est venu pendant trois fois son
  `every`, et au moins 180 secondes, à l'horloge du lecteur. [L-28-24] Ce que
  donne un premier échange ne dit rien : cela peut être de n'importe quel âge,
  une console éteinte depuis des heures ou une vieille copie redonnée. `seen` et
  la réponse du serveur n'en disent rien non plus.
- Un client MUST renvoyer, avec un `seq` plus haut, un de ses documents qu'une
  réponse ne liste pas au `seq` envoyé en dernier : un serveur peut l'avoir
  perdu ou effacé. [L-28-40]
- Une app MUST NOT faire qu'un membre absent vaille plus pour l'utilisateur
  qu'un membre présent : ce qu'elle ne peut pas savoir, elle le compte du côté
  sûr. [L-28-25]

**Qui est un membre.** Qui détient la clé des sauvegardes et un accès au compte
peut sceller un document et se nommer comme il veut.

- Un client MUST n'appliquer rien d'un membre que son utilisateur n'a pas
  confirmé, sauf ce qui demande cette confirmation ; [L-28-26] il ne prend aucun
  document qui porte son propre `member`. [L-28-27]
- Le `device_id` sous lequel un client prend pour la première fois le document
  d'un membre confirmé est celui de ce membre. Il MUST NOT prendre ceux de ce
  membre d'un autre avant que son utilisateur ait confirmé le membre de nouveau.
  [L-28-28] Il SHOULD alors dire que l'appareil a changé. [L-28-39]
- Un membre qui manque à `devices` n'a rien envoyé : un client MUST NOT retirer
  un membre pour cela, ni effacer ce qu'il sait. [L-28-29]

Retirer un appareil du groupe de l'app empêche les autres de le compter, pas de
lire : il détient toujours la clé des sauvegardes. Révoquer son accès sur le
serveur (§ 5) fait les deux, pour la suite.

**Deux canaux.** Une app qui échange aussi ces documents par un autre chemin,
comme le broker d'un foyer, a une seule vue de chaque membre.

- Un client MUST compter chaque membre une seule fois, par `member`, et ne
  jamais additionner ce que deux canaux disent de lui. [L-28-30] Il prend la
  plus récente de deux copies d'après ce que dit le document lui-même, jamais
  d'après le canal ; d'un compte qui ne fait que croître sur une période, comme
  les minutes jouées dans une journée, il MUST garder le plus grand qu'il a pris
  pour cette période. [L-28-31] Un membre n'est absent que lorsqu'il est absent
  sur tous les canaux. [L-28-32]

**Quand le serveur ne répond pas, ou dit non.** Ne pas joindre le serveur et
s'entendre dire d'arrêter sont deux choses.

- Le serveur **retire** le service à un appareil par un `403` `forbidden` ou
  `account_frozen`, un `401` `unauthorized`, ou une poignée de main, prise avec
  ce jeton, qui a `features.groups` à 0 ; mais pas par le `403` de
  `limits.groups_new`, pour un appareil qui n'a jamais participé. Un client MUST
  alors cesser d'appliquer ce qu'il sait par ce seul canal, et le dire.
  [L-28-33]
- Tout le reste (pas de réseau, une connexion TLS qui échoue, `429`, `5xx`, une
  maintenance, un `401` `signature_expired` ou un autre code de signature) est
  un serveur hors d'atteinte : un client MUST NOT le prendre pour un retrait.
  [L-28-34] Ses membres deviennent absents, comme ci-dessus.

**Ce que fait un client.**

- Tant que ce qu'il partage est en cours d'usage, comme un jeu à l'écran, il
  SHOULD échanger toutes les 60 secondes ; sinon toutes les 300 secondes ; et
  aussitôt quand l'usage commence et quand l'appareil se réveille. [L-28-35] Il
  SHOULD NOT échanger plus souvent que toutes les 30 secondes sinon. [L-28-36]
- Il MUST NOT allumer un réseau pour un échange. [L-28-37]
- Il MUST laisser son utilisateur désactiver le service (`L-5.12-4`), derrière
  ce qui garde ce qu'il change, et effacer alors ce que l'appareil garde là, ou
  dire qu'il n'a pas pu. [L-28-38]

**Ce que le serveur voit encore.** Le compte, quels appareils participent, quel
homebrew, quand chacun passe et à quelle fréquence, donc quand quelqu'un joue,
l'identifiant de clé, les noms et les tailles des documents. Pas ce qu'ils
contiennent : aucune minute, aucune limite, aucun nom de personne ni de jeu. Il
peut retenir un document ou en donner un vieux : les règles ci-dessus bornent ce
que cela change à ce que fait un lien perdu.

Vecteurs de test : `vectors/groups.json`.

## Annexe A — Profils de plateforme

Un profil dit, pour une plateforme, ce que le cœur laisse ouvert. Il donne :

- la forme de `title_id` et d'`app_id`, avec une expression régulière ;
- les `type` d'app, et comment est dérivé `version_code` ;
- les `format` de paquet ;
- pour les codes de triche : le format de fichier, la forme de `build_id`
  et l'endroit où le client place un lot ;
- pour les sauvegardes : les types, les emplacements (slots) quand un titre
  en a plusieurs, et ce que contient l'archive, à quelle racine ;
- pour les homebrews : les formats de paquet et l'endroit où va un fichier
  unique, le `system_id` quand il y en a un, les architectures (`arch`,
  § 8.2) quand il y en a plusieurs, les racines où un client peut écrire
  sans demander, celles qui exigent le consentement de l'utilisateur, les
  zones pour le `data_root` d'un portage (§ 8.6), et les clés de
  `requires.min`.

Les chemins s'écrivent comme le dit le § 8.2 ; le profil dit comment ils
correspondent à l'appareil. Le profil de la Switch est complet. Ceux de la
3DS, de la Vita, de la PS4, d'Android et de Linux sont des brouillons, **à
relire par quelqu'un qui connaît la plateforme** : ce qui est marqué « (à
vérifier) » n'est pas arrêté. Celui du navigateur, `web`, ne lui donne
rien à installer (annexe A.7). Les autres plateformes sont ouvertes : pas
encore de profil (annexe A.8).

### A.1 Nintendo Switch (`switch`)

- **Identifiants.** `title_id` : l'identifiant du jeu de base, 16 chiffres
  hexadécimaux en majuscules (`^[0-9A-F]{16}$`), ses 13 bits de poids
  faible à zéro. `app_id` : l'identifiant propre du paquet, de la même
  forme : le `title_id` pour le jeu de base, le `title_id` plus `800`
  (hexadécimal) pour sa mise à jour, et un identifiant propre au-dessus
  pour un contenu additionnel. Une Switch 2 Edition (ci-dessous) est la
  seule exception.
- **Switch 2 Editions.** Une édition est un jeu de la première Switch avec son
  pack d'amélioration, et reste ce jeu : son `title_id` est celui du jeu de la
  première Switch (`0100…`). Le pack actif, le programme tourne sous un
  identifiant propre : celui de ce jeu, le premier octet `01` changé en `04`,
  plus l'index du contenu additionnel du pack. Un paquet qui le contient donne
  cet identifiant, comme `04004D300C5AE001` pour le jeu `01004D300C5AE000`.
  - Un identifiant de cette forme commence par `04` et ses 13 bits de poids
    faible valent de 1 à `7FF` (hexadécimal). Un serveur DOIT donner à une app
    dont l'`app_id` a cette forme le `title_id` obtenu en changeant le premier
    octet en `01` et en mettant à zéro les 13 bits de poids faible. [L-A.1-6]
    Une telle app est un jeu `base` ; `04` à la place de `01` seul (13 bits à
    zéro) n'est pas de cette forme : un jeu fait pour la Switch 2 a un tel
    identifiant, et c'est son `title_id`.
  - Les mises à jour et contenus additionnels du jeu gardent les identifiants
    qu'ils ont sur la première Switch ; le pack lui-même, quand c'est un paquet
    à part, est l'un de ses contenus additionnels.
  - `schema` reste à 1 et `title_id` garde sa forme : un client d'un brouillon
    antérieur liste une telle app comme une autre. Le schéma d'une app est élargi,
    pour le seul `app_id` d'une app `base` : un serveur d'un brouillon antérieur
    la refuse. Vecteurs : `vectors/switch-ids.json`.
- **Types** : `base`, `update`, `dlc`. Une mise à jour est un paquet à part.
- **Versions.** `version_code` : la version entière du titre, telle que le
  système la lit (`196608` pour `v196608`) ; `version_name` : la version
  d'affichage des données de contrôle du jeu (`1.3.0`).
- **Formats** : `nsp`, `nsz`, `xci`, `xcz`, `nup`. Les extensions des paquets
  compressés (`nsz`, `xcz`) que la plupart des installeurs ne savent pas lire
  ne sont pas des formats à part : une app les dit par `requires`
  (ci-dessous), si bien que les formats installables restent ces quatre-là.
  `nup` est le cinquième, un paquet qu'on dépose, qu'on n'installe pas
  (ci-dessous).
- **Version du système** (`min_system`, § 6.1). Les numéros sont ceux du
  système lui-même, `18.1.0`. Un paquet énonce le plus ancien système sur
  lequel il tourne dans le `RequiredSystemVersion` de ses métadonnées de
  contenu (`cnmt.xml`), un entier de 32 bits : la version majeure aux bits 26 à
  31, la mineure aux bits 20 à 25, la micro aux bits 16 à 19, et dans les 16
  bits de poids faible un cran de publication qui ne fait pas partie de la
  version (`1209008128` est `18.1.0` ; un nombre inférieur à 65536, comme `0`,
  ne demande rien). Un serveur qui le lit donne `exact: true`. Quand il ne peut
  lire que la génération de la clé que nomme le ticket du paquet, il peut donner
  le premier système qui connaît cette génération, avec `exact: false`. Un
  client lit la version de l'appareil auprès du système, et l'affiche sous la
  même forme.
- **Consoles** (`consoles`, § 6.1, § 8.2) : `switch1`, la première Switch, tous
  ses modèles, et `switch2`, la Nintendo Switch 2. Les identifiants et les
  formats sont les mêmes sur les deux.
  - Une app l'énonce dans l'en-tête de ses métadonnées de contenu (`cnmt`), dont
    l'octet 0xD est la plateforme depuis le système 17.0.0 : à 1, le serveur
    donne `["switch2"]`. À 0, il ne donne rien : un paquet plus ancien y laisse
    aussi 0, et une Switch 2 fait tourner la plupart des jeux de la première, si
    bien que `["switch1"]` avertirait pour rien.
  - Un `.nro` ou un `.ovl` l'énonce dans un enregistrement après son en-tête
    `MOD0`, dont le décalage est le mot petit-boutiste à 0x04 du fichier. À
    0x1C octets après `MOD0` viennent des enregistrements de 12 octets : ceux de
    libnx (`LNY0`, `LNY1`, `LNY2`), puis, dans un programme fait avec libounce,
    `OUN0` et un mot petit-boutiste : 1 donne `["switch1"]`, 2 `["switch2"]`. Le
    tout tient dans les 4 premiers Kio. Un programme sans cet enregistrement, ou
    avec un autre nombre, n'énonce rien : libnx n'en écrit aucun, les premières
    versions de libounce non plus.
  - Un programme Switch 2 ne tourne jamais sur une `switch1` : un client peut le
    refuser là. Un homebrew `switch1` sur une `switch2` n'est pas connu pour
    échouer : un client avertit, et laisse le choix.
- **Télémétrie** (§ 5.10). `model` est `switch` (le premier modèle et sa
  révision ultérieure de la même façon), `switch-lite`, `switch-oled` ou
  `switch-2` ; un lecteur affiche tel quel un nom qu'il ne connaît pas.
  `custom.name` est `atmosphere`. `version` est celle du micrologiciel,
  `23.0.1`, sans ce qu'un système modifié ajoute à son texte. Dans `transfers`,
  `bars` est ce que donne le système, de 0 à 3 ; `wired` est la prise de la station
  d'accueil ou un adaptateur réseau ; `internal` est la mémoire de la console
  elle-même, `card` la carte microSD.
- **Empreintes des contenus** (§ 22.5). Un contenu (`.nca`) est vérifié par son
  SHA-256, une fois décompressé quand le paquet le contient en NCZ : les métadonnées
  de contenu le donnent pour chaque contenu qu'elles listent, et le leur commence par les
  32 chiffres hexadécimaux de leur nom de fichier. Un `nup`, qui est posé, est toujours
  vérifié en entier (`L-A.1-3`).
- **Jetons `requires`** (§ 6.1). Un paquet peut être stocké d'une façon que
  la console ne lit qu'avec de l'aide ; les jetons disent ce qu'il faut :

  | Jeton | L'appareil doit fournir |
  |---|---|
  | `fs-compression` | Le paquet est stocké avec la couche de compression propre au micrologiciel (un `nsp` simple dont le programme est compressé ainsi, signé hors des outils du fabricant de la plateforme) : micrologiciel 12.0.0 ou plus récent. La mise à jour est en général fusionnée dans le paquet (`includes`), et les mises à jour officielles de la plateforme ne doivent pas être installées par-dessus. |
  | `sigpatch` | Un système qui exécute des paquets dont les signatures n'ont pas été faites par les outils du fabricant de la plateforme, c'est-à-dire dont les contrôles de signature sont modifiés. |
  | `ncz-sparse` | Un `nsz` ou `xcz` qui contient des fichiers NCZ à décalages de compteur, pour un jeu de base stocké en fichier creux. |
  | `ncz-lz4` | Un `nsz` ou `xcz` qui contient des fichiers NCZ dont les blocs LZ4 de la plateforme restent décompressés. |
  | `sd-launcher` | Un lanceur que l'utilisateur a mis sur la console et qui lance des paquets depuis la carte SD : le paquet y est déposé, jamais installé. Un client ne peut pas le vérifier : l'utilisateur dit qu'il en a un, dans ses réglages. |

  Un client qui ne connaît pas un jeton n'installe pas l'app (§ 6.1). Un
  paquet simple, et un `nsz` ou `xcz` standard, n'ont pas de `requires`.
- **Paquets déposés (`nup`).** Un `nup` est un fichier unique qui contient un
  jeu, avec les mises à jour et contenus additionnels fusionnés dedans, pour
  qu'un lanceur le lance depuis la carte SD. Ses identifiants sont ceux du jeu
  qu'il contient, et un seul `title_id` sert à un jeu fait pour les deux
  consoles. L'installeur de la console ne le voit jamais, et un client qui ne
  connaît pas le format l'ignore déjà (`L-6.1-3`). Un serveur MUST donner à
  chaque app de format `nup` le jeton `sd-launcher`. [L-A.1-1] Là où le même jeu
  est aussi proposé en `nsp`, l'annexe B.15 préfère alors le `nsp`, qui a moins
  de `requires`. Le serveur donne en `includes` (§ 6.1) la base, les mises à
  jour et les contenus additionnels que contient le fichier, pour qu'un client
  ne propose pas la mise à jour de la plateforme par-dessus. Un `nup` qui ne
  contient qu'une mise à jour est une app de type `update`.
- **Déposer un `nup`.** Un client qui propose un `nup` le dépose et ne
  l'installe jamais : il tient sa propre liste des paquets qu'il a déposés et la
  donne comme installée à `/v1/apps/missing` (§ 6.3), sans lire la console, et
  retirer un jeu enlève ses fichiers, jamais les sauvegardes du lanceur. Il
  MUST :
  - écrire le fichier uniquement sous
    `/Games/<name> [<app_id>][v<version_code>].nup`, `<name>` étant le titre
    sans `/`, `\`, `:`, `"`, `*`, `?`, `<`, `>`, `|` ni caractères de contrôle
    (ceux qu'interdisent le § 8.2 et les systèmes de fichiers FAT), les espaces
    et les points de ses extrémités retirés, et coupé pour que le nom entier
    reste sous 255 octets (`game` quand il ne reste rien), et jamais ailleurs
    sans le consentement de l'utilisateur (`L-8.3-4`) ; [L-A.1-2]
  - écrire dans un fichier temporaire de la même carte, nommé avec le suffixe
    `.part`, vérifier le SHA-256 du fichier entier, et seulement ensuite le
    renommer, pour qu'un téléchargement interrompu ne laisse rien qu'un lanceur
    prenne pour un paquet complet ; [L-A.1-3]
  - sur une carte en FAT32, qui ne contient aucun fichier de 4 Gio ou plus,
    écrire des parties de 4 294 967 295 octets au plus, dans l'ordre, sous la
    forme que lit le lanceur de l'utilisateur, aucune n'étant lue par tous :
    soit des fichiers nommés `….nup.001`, `….nup.002` et ainsi de suite, dans
    le même dossier, soit un dossier nommé `….nup` qui contient `00`, `01` et
    ainsi de suite, ce dossier prenant alors le suffixe `.part` (`L-A.1-3`) ;
    le `sha256` reste celui du fichier entier, vérifié à mesure que les parties
    sont écrites ; [L-A.1-4]
  - ne remplacer le fichier d'un `version_code` plus ancien du même `app_id`
    qu'une fois le nouveau complet et vérifié ; [L-A.1-5]
- **Déposer un paquet pour un lanceur.** Un client qui ne peut pas installer de
  paquets sur l'appareil où il tourne (une console dont le système ne lui donne
  aucun installeur) MAY à la place déposer un jeu de la première Switch pour un
  lanceur que l'utilisateur a mis sur la console, qui le lance depuis la carte
  SD. Le choix du lanceur, et ce qu'il demande d'autre, regardent
  l'utilisateur : le client n'installe rien et ne change rien au paquet. Il
  MUST ne déposer ainsi qu'une app de format `nsp`, `nsz`, `xci` ou `xcz` sans
  `requires` (rien ne dit qu'un lanceur lit un tel paquet), dont l'`app_id`
  commence par `01` et dont le `consoles`, quand il est donné, liste
  `switch1`. [L-A.1-7] Il tient sa propre liste de ce qu'il a déposé, comme
  pour un `nup` : il la donne comme installée à `/v1/apps/missing` (§ 6.3),
  avec les formats qu'il dépose parmi `formats`, et retirer un jeu enlève les
  fichiers qu'il a écrits, jamais les sauvegardes ni rien de ce que le lanceur
  a créé.

  Un tel client MUST :
  - n'y écrire qu'une fois que son utilisateur a choisi, ou accepté, le dossier
    que lit le lanceur, et directement dans ce dossier, pas dans des
    sous-dossiers, que certains lanceurs ne lisent pas (un dossier de parties
    mis à part) ; [L-A.1-8]
  - nommer le fichier `<name> [<app_id>][v<version_code>].<format>`, `<name>`
    étant le titre du jeu de base, pour ses mises à jour et ses contenus
    additionnels aussi, pour qu'un lanceur les trouve ensemble, nettoyé comme
    celui d'un `nup` (`L-A.1-2`) et coupé pour qu'aucun nom écrit, suffixe
    `.part` compris, ne dépasse 255 octets (`game` quand il ne reste rien) ;
    [L-A.1-9]
  - écrire dans un fichier temporaire de la même carte, nommé avec le suffixe
    `.part`, vérifier le SHA-256 du fichier entier, et seulement ensuite le
    renommer ; [L-A.1-10]
  - sur une carte en FAT32, écrire un paquet de plus de 4 294 967 295 octets
    en parties, sous l'une des deux formes de `L-A.1-4`, celle que lit le
    lanceur : des fichiers nommés `<name>….<format>.001`, `.002` et ainsi de
    suite, ou un dossier de ce nom qui contient `00`, `01` et ainsi de suite ;
    tant que le SHA-256 du fichier entier n'est pas vérifié, ce qui est écrit
    garde le suffixe `.part` (chaque fichier de la première forme, le dossier
    de la seconde) ; [L-A.1-11]
  - ne remplacer ce qu'il a déposé pour un `version_code` plus ancien du même
    `app_id` qu'une fois le nouveau complet et vérifié. [L-A.1-12]

  Un client qui sait qu'aucun lanceur de la console ne lit le format d'un
  paquet SHOULD le dire avant le téléchargement. [L-A.1-13] Vecteurs de test :
  `vectors/launcher-placement.json`.
- **Chemins** : `/` est la racine de la carte SD.
- **Codes de triche.** Le format texte d'Atmosphère. `build_id` :
  hexadécimal en majuscules, 1 à 64 chiffres ; Atmosphère nomme ses
  fichiers avec les 16 premiers, ceux de l'identifiant de build de
  l'exécutable principal. Le client écrit un lot dans
  `/atmosphere/contents/<title_id>/cheats/<build_id>.txt`, jamais dans
  `toggles.txt`, le fichier où Atmosphère retient quels codes sont actifs.
- **Sauvegardes.** Types `account` (la sauvegarde d'un utilisateur ;
  `profile` est le pseudonyme de l'utilisateur), `device`, `bcat`, `cache`,
  et `other` pour le reste (sauvegardes temporaires, StreamPlay et système).
  Pas d'emplacements. Le zip contient les fichiers du système de fichiers
  de la sauvegarde tels qu'ils y sont, à la racine de l'archive.
- **Homebrews.** Formats `nro` (un fichier unique, à
  `/switch/<id>/<id>.nro` : le menu homebrew prend le `.nro` d'un dossier
  qui porte le nom du dossier, ou le seul qu'il contient), `ovl` (une
  superposition, un fichier unique dans `/switch/.overlays/`, sous son
  propre nom de fichier, qu'attendent certains chargeurs) et `zip` ; une
  archive place au plus un `.nro` dans un dossier, ou un `.nro` du nom du
  dossier. Pas de `system_id`. Une seule architecture, donc pas d'`arch`.
  Racines sans consentement : `/switch/<id>/` et `/config/<id>/` (une
  convention des homebrews, pas une règle du système). Racines qui exigent
  un consentement : `/atmosphere/`, qui contient les sysmodules
  (`/atmosphere/contents/<program id>/`, avec `exefs.nsp`,
  `flags/boot2.flag` et `toolbox.json`), les fichiers LayeredFS et
  `exefs_patches` ; et `/switch/.overlays/`, qui contient les
  superpositions (des fichiers `.ovl`, qui exigent nx-ovlloader :
  `requires.homebrew`). Rien d'autre. Zones pour le `data_root` d'un
  portage : `/switch/` et `/config/`. Clés de `requires.min` : `firmware`
  (la version du système, `18.0.0`) et `atmosphere` (`1.7.0`).
- **Lire un `.nro`.** Un serveur lit son nom et son auteur dans les données
  de contrôle (NACP) de sa section de ressources ; depuis le système
  21.0.0, son bloc de titres peut être compressé en Deflate
  (`TitlesDataFormat` 1). La version du NACP n'est que du texte : `build`
  vient du `homebrew.json` de l'auteur, jamais du NACP.

### A.2 New Nintendo 3DS (`3ds`), brouillon

À relire par quelqu'un qui connaît la plateforme.

- **Identifiants.** `title_id` : 16 chiffres hexadécimaux en majuscules,
  l'identifiant du jeu, qui commence par `00040000` (celui d'une démo par
  `00040002`) : `^0004000[02][0-9A-F]{8}$`. `app_id` : l'identifiant propre
  du paquet, le `title_id` pour le jeu ; celui d'une mise à jour commence
  par `0004000E`, celui d'un contenu additionnel par `0004008C`, avec les
  mêmes 8 derniers chiffres que celui du jeu
  (`^0004(0000|0002|000E|008C)[0-9A-F]{8}$`).
- **Types** : `base`, `update`, `dlc`. Une mise à jour est un paquet à part.
- **Versions.** `version_code` : la version du titre sur 16 bits des
  métadonnées du titre ; `version_name` : ses 6 bits de poids fort, ses 6
  bits suivants et ses 4 bits de poids faible, comme version majeure,
  mineure et corrective (`2069` donne `2.1.5`).
- **Formats** : `cia` seulement. Les copies de cartouches (`3ds`, `cci`) ne
  sont jamais installées.
- **Chemins** : `/` est la racine de la carte SD.
- **Codes de triche.** Des codes Gateshark au format texte de Luma3DS, un
  fichier par jeu, à `/cheats/<title_id>.txt`. Pas de `build_id`. Rosalina
  préfère `/luma/titles/<title_id>/cheats.txt` : quand ce fichier existe,
  le client avertit l'utilisateur que c'est lui, et non le nouveau lot, qui
  est utilisé.
- **Sauvegardes.** Les données de sauvegarde du jeu en `device` (la 3DS n'a
  qu'un utilisateur) ; ses données supplémentaires en `other`, dans une
  archive à part, son `slot` étant l'identifiant des données
  supplémentaires (à vérifier). Ce que contient le zip et à quelle racine
  (à vérifier).
- **Homebrews.** Formats `3dsx` (un fichier unique, à
  `/3ds/<id>/<id>.3dsx`) et `zip` ; un `cia` est installé par le système
  comme un titre, qui l'installe sans demander : le client demande
  toujours d'abord à l'utilisateur, et son `system_id` est l'identifiant de
  titre. Un serveur MAY lire le nom et l'auteur d'un `3dsx` dans son SMDH,
  qui n'a pas de version : `build` vient de l'auteur. Une seule
  architecture, donc pas d'`arch`. Racines sans consentement :
  `/3ds/<id>/`. Racines qui exigent un consentement : `/luma/` (greffons,
  correctifs des titres, sysmodules), `/boot.firm`, `/boot.3dsx` et
  `/gm9/`. Zones pour le `data_root` d'un portage : `/3ds/`. Clés de
  `requires.min` : `firmware` (la version du système sans sa région,
  `11.17.0`) et `luma`.

### A.3 PlayStation Vita (`vita`), brouillon

À relire par quelqu'un qui connaît la plateforme.

- **Identifiants.** `title_id` : neuf lettres majuscules et chiffres
  (`^[A-Z0-9]{9}$`) ; celui d'un jeu compte quatre lettres et cinq chiffres
  (`PCSE00000`). `app_id` : le `title_id` pour le jeu et sa mise à jour ;
  l'identifiant de contenu d'un contenu additionnel
  (`^[A-Z]{2}[0-9]{4}-[A-Z0-9]{9}_[0-9]{2}-[A-Z0-9]{16}$`).
- **Types** : `base` (`CATEGORY` `gd` dans son `param.sfo`), `update`
  (`gp`), `dlc` (`ac`).
- **Versions.** `version_code` : `APP_VER` `XX.YY` sous la forme
  `XX`×100+`YY` (`01.03` donne `103`) ; `version_name` : `APP_VER`.
- **Formats** : `vpk`, et `pkg` seulement avec sa licence.
- **Chemins** : `/ux0/`, `/ur0/` et `/uma0/` sont les stockages `ux0:`,
  `ur0:` et `uma0:`.
- **Codes de triche.** Les fichiers `.psv` de VitaCheat, à
  `/ux0/vitacheat/db/<title_id>.psv` ; pas de `build_id` (à vérifier :
  VitaCheat est fermé).
- **Sauvegardes.** Les données de sauvegarde du jeu en `device` ; le zip
  contient le dossier déchiffré `ux0:user/00/savedata/<title_id>/`, avec
  son `sce_sys/`, à la racine de l'archive.
- **Homebrews.** Format `vpk`, décompressé et promu par le client, qui
  demande d'abord à l'utilisateur : pas de `path`, et l'application
  arrive dans `ux0:app/<title_id>/`. `system_id` : cet identifiant de
  titre. Une seule architecture, donc pas d'`arch`. Racines sans
  consentement : `/ux0/data/<id>/`. Racines qui exigent un consentement :
  `/ux0/tai/`, `/ur0/tai/` et le `config.txt` des greffons qu'ils
  contiennent (à vérifier : lequel l'emporte). Zones pour le `data_root`
  d'un portage : `/ux0/data/`.

### A.4 PlayStation 4 (`ps4`), brouillon

À relire par quelqu'un qui connaît la plateforme.

- **Identifiants.** `title_id` : quatre lettres majuscules et cinq chiffres
  (`^[A-Z]{4}[0-9]{5}$`, `CUSA00000`). `app_id` : le `title_id` pour le jeu
  et sa mise à jour ; l'identifiant de contenu d'un contenu additionnel
  (`^[A-Z]{2}[0-9]{4}-[A-Z]{4}[0-9]{5}_[0-9]{2}-[A-Z0-9]{16}$`).
- **Types** : `base`, `update`, `dlc`.
- **Versions.** `version_code` : `APP_VER` `XX.YY` sous la forme
  `XX`×100+`YY` ; `version_name` : `APP_VER`.
- **Formats** : `pkg`.
- **Chemins** : `/` est la racine du système telle que la voient les
  homebrews ; `/data/` est `/user/data/`.
- **Codes de triche.** Les formats de GoldHEN, `json`, `shn` et `mc4`, à
  `/data/GoldHEN/cheats/<format>/<title_id>_<build_id>.<format>`, un format
  par titre et par version. `build_id` : l'`APP_VER` du jeu (`01.03`),
  avec `_<process>` quand un lot vise un autre processus que celui du jeu.
- **Sauvegardes.** `account`, une sauvegarde par dossier de sauvegarde, son
  `slot` étant le nom du dossier (à vérifier : comment ils sont rangés sur
  le disque).
- **Homebrews.** Format `pkg`, installé par le service de paquets du
  système, qui n'affiche rien : le client demande d'abord à l'utilisateur
  (à vérifier). Pas de `path`. `system_id` : son identifiant de titre. Une
  seule architecture, donc pas d'`arch`. Racines sans consentement :
  `/data/<id>/`. Racines qui exigent un consentement : `/data/GoldHEN/`.
  Zones pour le `data_root` d'un portage : `/data/`. Clés de
  `requires.min` : `firmware` et `goldhen`.

### A.5 Android (`android`), brouillon

À relire par quelqu'un qui connaît la plateforme.

- **Identifiants.** `title_id` : le nom de paquet de l'application
  (`^[a-zA-Z][a-zA-Z0-9_]*(\.[a-zA-Z][a-zA-Z0-9_]*)+$`) ; `app_id` : le
  même.
- **Types** : `base` seulement : un paquet plus récent du même `app_id`
  remplace l'ancien, et c'est la mise à jour que cherche le § 6.3. Le
  système n'a pas de contenus additionnels, et cette version n'a pas de
  fichiers d'extension (OBB).
- **Versions.** `version_code` : le `versionCode` du paquet ;
  `version_name` : son `versionName`.
- **Formats** : `apk`, et `apks` (paquets fractionnés, installés en une
  seule session).
- **Codes de triche** : aucun.
- **Sauvegardes** : pas de profil (les données d'une application lui
  appartiennent).
- **Homebrews.** Formats `apk` et `apks`, installés par l'installateur du
  système : pas de `path`. L'installateur demande à l'utilisateur, sauf si
  le client est l'installateur attitré de l'application et que les
  conditions de `setRequireUserAction` sont remplies. `system_id` : le nom
  de paquet. `signer_sha256` (§ 8.2) : le SHA-256 du certificat de
  signature, qu'une mise à jour doit partager. `arch`, d'après les ABI
  d'Android : `arm64-v8a` est `aarch64`, `armeabi-v7a` est `armhf`, `x86`
  est `x86` et `x86_64` est `x86_64` ; un paquet sans `arch` contient
  toutes les ABI dont il a besoin. Zones pour le `data_root` d'un portage :
  un dossier que l'utilisateur choisit pour lui (à vérifier). Clés de
  `requires.min` : `sdk` (le niveau d'API minimal, `26`). Android 14 et 15
  refusent un paquet dont le `targetSdkVersion` est inférieur à 23 et 24.

### A.6 Linux (`linux`), brouillon

À relire par quelqu'un qui connaît la plateforme.

Une seule plateforme pour tous les systèmes Linux, ordinateur ou console
portable, quelle que soit leur distribution : ce qui les distingue
(architecture, bibliothèque C, graphisme, mémoire, écran) est dit par
`arch` (§ 8.2) et `requires` (§ 8.7), pas par un nom de plateforme.

- **Identifiants.** Linux n'a pas d'identifiant propre pour les logiciels
  installés : pas de `system_id`. Cette version ne sert que des homebrews :
  un serveur MAY servir des apps selon les règles du cœur, comme sur une
  plateforme ouverte (§ 4.3), et un client n'en installe aucune.
- **Chemins.** `/` est le dossier que le client a choisi pour les
  homebrews, et montré à l'utilisateur : sur une console portable, son
  dossier de portages tel que l'utilise PortMaster (à vérifier : il diffère
  selon les distributions, par exemple `/roms/ports/`) ; sur un ordinateur,
  `$XDG_DATA_HOME` (`~/.local/share/`), si bien que le dossier propre d'un
  homebrew est `$XDG_DATA_HOME/<id>/`. Un client n'écrit rien hors de ce
  dossier.
- **Homebrews.** Format `zip`, une archive avec un manifeste (§ 8.2) ; pas
  de fichier unique. Un fichier est rendu exécutable (mode `0755`, sinon
  `0644`) quand l'entrée de l'archive qui le concerne a le bit d'exécution
  de son propriétaire (les attributs externes du zip) ; le client ne pose
  jamais d'autre bit (setuid, setgid, sticky), et refuse un paquet dont
  l'archive contient un lien à un chemin du manifeste. Racines sans
  consentement : `/<id>/`. Racines qui exigent un consentement : le reste
  de `/`, comme un script de lancement à côté des dossiers de portages, ou
  le dossier d'un portage du nom que lui donne PortMaster ; un client
  refuse un chemin que contient le manifeste d'un autre homebrew installé.
  `arch` : `aarch64`, `armhf`, `x86`, `x86_64` et `riscv64`. Zones pour le
  `data_root` d'un portage : `/`, le dossier du client (le dossier de
  données d'un portage, comme `/<id>/data/`, s'y trouve). Clés de
  `requires.min` : `glibc`, `ram_mb` et `screen` ; les interfaces
  graphiques vont dans `requires.gpu` (§ 8.7 ; à vérifier : comment un
  client les apprend, par exemple d'EGL et du chargeur de Vulkan).
- **Codes de triche** : aucun dans cette version.
- **Sauvegardes** : aucune dans cette version (pas de sauvegardes système).
- **PortMaster.** La plupart des portages pour consoles portables sous
  Linux suivent l'empaquetage de [PortMaster](https://portmaster.games/) :
  un script de lancement dans le dossier des portages, les fichiers du
  portage dans un dossier à côté, et les données du jeu fournies par
  l'utilisateur. Un portage Lantern de ce genre garde cette organisation (le
  script et le dossier exigent un consentement, ci-dessus) et dit dans
  `requires_data` (§ 8.6) ce que fournit l'utilisateur. PortMaster nomme
  ses architectures `aarch64`, `armhf` et `x86_64`, comme Lantern, si bien
  que la liste d'un portage se reprend telle quelle (à vérifier).

### A.7 Web (`web`)

Un client dans un navigateur web : une page, ou une application installée
depuis une page, qui lit une bibliothèque dans le navigateur. Il n'installe
rien : ce qu'il télécharge, il le remet à son utilisateur, pour qu'il le
copie sur la carte d'une console, par exemple. Ses règles découlent de ce
qu'un navigateur permet et interdit ; le côté serveur en est le § 2.5.

- **Identifiants, types, formats, codes de triche, sauvegardes,
  homebrews** : aucun dans cette version. Un serveur MUST NOT lister une
  app, un titre, un homebrew, un lot de codes de triche ou une sauvegarde
  de la plateforme `web`, ni `web` parmi les `platforms` de sa poignée de
  main : un navigateur n'a rien à installer. [L-A.7-1] Un client dans un
  navigateur affiche la bibliothèque d'une autre plateforme, qu'il nomme
  par `?platform=`.
- **En-têtes.** Le navigateur écrit lui-même `User-Agent` (§ 2, `L-2-5`),
  et `Lantern-Platform` demanderait une requête préliminaire avant chaque
  lecture (§ 2.5) : un client dans un navigateur nomme la plateforme qu'il
  affiche par `?platform=` à la place (§ 4.3, `L-4.3-5`).
- **Transport.** Un client dans un navigateur MUST être servi en HTTPS (ou
  en HTTP en clair depuis le bouclage, pour les tests), et ne lire les
  serveurs, miroirs et pairs qu'en HTTPS, sauf un serveur sur le bouclage.
  [L-A.7-2] Une page en HTTPS ne peut pas lire de HTTP en clair (contenu
  mixte) : un miroir ou un pair en HTTP en clair (§ 19) est laissé de côté,
  et le fichier pris auprès du serveur. Il en va de même d'une source avec un
  `spki` (§ 19.7), qu'une page ne peut pas vérifier, et d'une source qui ne répond
  pas à la requête préliminaire que demande `Lantern-Grant` (§ 2.5).
- **Pas d'épinglage.** Une page ne voit pas la clé du serveur qu'elle
  atteint : elle ne peut ni l'épingler (§ 5.3) ni afficher son empreinte à
  l'appairage. Un client dans un navigateur MUST n'atteindre qu'un serveur
  dont le navigateur accepte le certificat par son magasin d'autorités,
  sans jamais demander à son utilisateur d'accepter un certificat contre
  lequel le navigateur le met en garde. [L-A.7-3] Un serveur à la maison
  est alors lu par un navigateur avec le certificat d'une autorité
  publique, pour un domaine de son propriétaire, ou d'une autorité que son
  utilisateur a installée sur cet appareil ; un serveur au certificat
  auto-signé n'est pas fait pour les clients dans un navigateur.
- **Clés d'appareil.** Un client dans un navigateur MUST s'appairer avec
  une clé d'appareil (§ 5.4), créée par WebCrypto (Ed25519) comme non
  extractible, et la garder, avec son jeton, dans l'IndexedDB de sa propre
  origine seulement : jamais dans un cookie, dans `localStorage`, dans une
  URL, ni là où un script peut lire les octets d'une clé. [L-A.7-4] Il
  envoie son jeton dans `Authorization` seulement, signé (§ 5.4).
- **Événements.** `EventSource` n'envoie pas d'`Authorization` : un client
  dans un navigateur lit le flux (§ 18.1) avec `fetch`, ou fait de
  l'interrogation longue (§ 18.3).
- **Bibliothèques statiques.** Un hébergeur web comme GitHub Pages ne
  répond à aucune requête préliminaire. Un client dans un navigateur MUST
  lire une bibliothèque statique avec des requêtes qu'un navigateur envoie
  sans requête préliminaire : `GET` ou `HEAD`, sans autre en-tête que ceux
  que le navigateur pose lui-même, `Accept`, `Accept-Language` et une seule
  `Range`. [L-A.7-5] L'hébergeur envoie
  `Access-Control-Allow-Origin: *` (§ 21.3).
- **Téléchargements.** Un client dans un navigateur MUST vérifier ce qu'il
  télécharge (sa taille et son SHA-256, § 6.6 ; chaque morceau, § 22.3)
  avant de le remettre à son utilisateur, et ne rien remettre qui échoue à
  cette vérification. [L-A.7-6]

### A.8 Plateformes ouvertes

Ouvertes : pas encore de profil. `ios`, `windows` et `macos`, ainsi que
les noms de boutiques d'Atlas (`steam`, `gog`, `xbox`), n'en ont pas ; le
§ 4.3 dit ce que font sur elles un serveur et un client.

## Annexe B — Recommandations aux clients

Non normatif : des conseils tirés de ce que rencontrent consoles et
téléphones à l'usage. Un client qui les suit est plus agréable pour ses
utilisateurs et pour les serveurs qu'il lit.

### B.1 Délais

- Connexion : 10 secondes, 3 sur le réseau local ; la poignée de main TLS
  dans le même délai.
- Une requête JSON : 30 secondes sans un octet, 60 en tout.
- Un fichier : pas de limite au total, mais 60 secondes sans un octet, puis
  reprise (B.4).
- Interroger un appairage : comme le dit `interval`, jusqu'à `expires` ;
  après un `429`, attendre aussi longtemps que le dit son `Retry-After`,
  puis de nouveau `interval` (§ 5.2).

### B.2 Nouvelles tentatives

- Ne retenter que ce qui peut l'être : `GET`, `HEAD`, `PUT` et `DELETE` ;
  les `POST` qui ne font que lire (`apps/missing`, `homebrew/updates`) ; le
  `PATCH` d'un envoi après un `HEAD` qui dit où reprendre. Ne jamais
  retenter un autre `POST` à l'aveugle : une demande envoyée deux fois fait
  deux demandes.
- Retenter après une connexion perdue, `408`, `429`, `500`, `502`, `503` et
  `504` ; jamais après un autre `4xx`.
- Espacer exponentiellement, avec une gigue complète : avant la tentative
  *n*, attendre un temps aléatoire entre 0 et min(60, 2^*n*) secondes ;
  abandonner après 5 tentatives, et le dire.
- `Retry-After` est un plancher : attendre au moins ce temps, quoi que dise
  l'espacement.
- Attendre parce que le serveur le demande n'est pas un échec : un `429`, ou un
  `503` avec `Retry-After`, sur un fichier ne compte pas parmi les 5 tentatives.
  Montrer le téléchargement comme attendant son tour, non comme échoué, laisser
  l'utilisateur l'annuler, et redemander quand le temps est écoulé.
- Une maintenance (§ 4.4) est une attente de ce genre, pour tout à la fois : voir B.21.
  Une file (§ 25) en est une autre, pour les fichiers : voir B.24.
- Après `401` `signature_expired`, signer de nouveau une fois avec la `Date`
  du serveur (§ 5.4) ; après tout autre `401`, demander à l'utilisateur de
  s'appairer de nouveau plutôt que de retenter.

### B.3 Hors ligne, depuis le cache

- Garder la dernière poignée de main, les pages lues, les titres et leurs
  images, chacun avec son `ETag` ; revalider avec `If-None-Match` une fois
  en ligne.
- Sans serveur, afficher la bibliothèque en cache, marquée hors ligne avec
  son âge ; ce qui exige le serveur (un téléchargement, une sauvegarde)
  attend et le dit.
- Un document en cache d'un `schema` plus récent est absent, comme sur le
  réseau (§ 3.2).
- Rien n'est installé depuis le cache sans que son SHA-256 soit vérifié.

### B.4 Des téléchargements qui survivent à la veille

- Écrire dans un fichier partiel, et garder à côté son URL, son `ETag` et
  le `sha256` de l'app ; calculer l'empreinte à mesure que les octets
  arrivent, en gardant l'état du calcul, ou recalculer celle du fichier
  partiel à la reprise.
- Après une mise en veille ou une connexion perdue, reprendre avec
  `Range: bytes=<have>-` et `If-Range: <ETag>`. Un `206` continue ; un `200`
  signifie que le fichier a changé : recommencer. Un `404` ou un `410`
  signifie que son identifiant a expiré : relire l'app et comparer son
  `sha256`.
- Sur une console, empêcher la mise en veille pendant le téléchargement si
  le système le permet, et dire qu'un téléchargement se met en pause avec
  la console.
- L'envoi d'une sauvegarde reprend de la même façon, à partir de
  l'`Upload-Offset` de `HEAD` (§ 9.3).
- Un fichier reconstitué à partir de morceaux (§ 22.3) reprend par les
  morceaux déjà vérifiés : garder, à côté du fichier partiel, lesquels des
  morceaux de l'index il contient.

### B.5 Plusieurs serveurs

- Un fichier, c'est son SHA-256 : deux apps du même `sha256` sont le même
  paquet, quel que soit le serveur qui les liste. L'afficher une fois, avec
  ses serveurs ; le prendre sur le plus rapide (le réseau local d'abord),
  et le vérifier de la même façon.
- Les titres se fusionnent par `platform` et `title_id` ; les homebrews par
  `platform` et `id`, le `build` le plus élevé d'abord. La clé épinglée
  d'un homebrew est celle de l'identifiant, quel que soit le serveur : un
  serveur ne peut pas apporter une autre clé (§ 8.4).
- Un serveur en maintenance (§ 4.4) est passé, non retiré : ce qu'un autre liste sous le
  même `sha256` vient de là, et seul ce qu'il est seul à avoir l'attend.
- Chaque serveur garde son propre jeton, sa clé, son épinglage et son
  plafond de classification ; un plafond fixé par un serveur ne dit rien
  d'un autre.
- Quand un téléchargement s'arrête, retenter le même serveur si la coupure est
  courte, puis un autre qui liste le même `sha256` (§ 22.6), puis un autre paquet de la
  même version, qui est un autre fichier et recommence du début. Quitter un serveur qui
  ne donne rien pendant 10 secondes ; celui qui demande d'attendre moins de 30 secondes
  vaut l'attente. L'utilisateur n'apprend un échec que quand il n'en reste aucun.
- Deux serveurs à la fois ne vont plus vite que quand le serveur est le maillon le plus
  lent : une console en Wi-Fi ne gagne rien à un second serveur à la maison. Commencer
  par un seul ; ajouter le second pour un gros fichier (100 Mo ou plus) quand le
  téléchargement attend le réseau, et ne le garder que si l'ensemble va au moins un
  cinquième plus vite. Donner à chacun des morceaux au rythme où il les envoie, et
  redemander au plus rapide un morceau qui retient la suite.
- Dans le détail d'un téléchargement, nommer les serveurs et ce que chacun a donné. Cela
  reste sur l'appareil.

### B.6 Erreurs et empreintes

- Afficher le `title` et le `detail` d'une erreur (§ 12), bornés, sans
  caractères de contrôle, avec le nom du serveur ; le statut et le `code`
  en petit, pour un rapport ; jamais le JSON brut.
- Afficher une empreinte en police à chasse fixe, par groupes de 4, assez
  grande pour être comparée d'un bout à l'autre d'une pièce. À l'appairage,
  le code, l'empreinte et le QR code côte à côte (§ 5.2, § 5.3).
- Une clé qui change est une alarme, pas une erreur : dire que la clé du
  serveur a changé, afficher les deux empreintes, et ne s'appairer de
  nouveau que si l'utilisateur le demande.

### B.7 Les données d'un portage, avant le lancement

- Vérifier les fichiers du § 8.6 avant chaque lancement ; garder leurs
  empreintes par taille et date de modification, pour qu'un lancement ne
  demande pas de recalcul sauf si un fichier a changé.
- Afficher chaque fichier manquant ou inconnu avec son `hint` ; quand un
  groupe (`one_of`) offre plusieurs possibilités, les afficher toutes.
- Vérifier de nouveau dès que l'utilisateur dit avoir copié les fichiers.

### B.8 Le budget d'un démarrage à froid

Le premier démarrage d'un client sur un serveur auquel il s'est appairé,
avant son premier écran, demande au plus :

| Requête | Contenu |
|---|---|
| 1 | `GET <base>/v1/` (§ 4.2) |
| 2 | La première page de la bibliothèque, `page_size=50` (§ 6.2), ou des homebrews |
| 3 | Les titres des apps à l'écran, en une fois (`GET <base>/v1/titles?ids=`, § 7.2) |

soit 3 requêtes, et au plus 256 Kio de JSON tels qu'ils circulent
(compressés quand le serveur compresse, § 2.1). Les images viennent après,
à la demande, mises en cache par leur contenu. La suite de conformité
mesure ces trois requêtes sur un serveur et avertit quand elles dépassent
256 Kio.

### B.9 Horloges

L'horloge d'une console est souvent fausse. Calculer le décalage par
rapport à la `Date` du serveur à partir de la réponse de la poignée de
main, et signer avec (§ 5.4) ; afficher les heures dans le fuseau propre
de l'appareil.

### B.10 Les événements en arrière-plan

- **Le homebrew d'une console.** Pendant que son utilisateur joue, un
  homebrew en arrière-plan garde un flux (§ 18.1) vers son serveur, et
  affiche une petite notification quand une demande qu'il a faite est
  satisfaite, qu'un message est arrivé ou qu'une sauvegarde est venue d'une
  autre console. Quand la
  console se met en veille, le flux meurt : au réveil, le homebrew demande
  une fois `changes?since=<the last id>&wait=0`, qui donne ce qui s'est
  passé pendant son sommeil, puis rouvre son flux avec `Last-Event-ID`. Un
  homebrew qui ne peut pas garder une socket en arrière-plan fait plutôt de
  l'interrogation longue avec un `wait` d'une minute environ.
- **Une intégration domotique** (boreale-ha, pour Home Assistant). Elle
  s'appaire comme un appareil, par un QR code affiché dans sa
  configuration, avec les portées de ce qu'elle montre : `library` pour un
  capteur des nouveaux jeux, `requests` pour l'état des demandes d'un
  foyer, `admin` pour lever une notification quand une console attend une
  approbation (l'événement `pairing`, avec son code et son empreinte, que
  l'administrateur compare avant d'approuver), et `messages` pour le nombre de
  messages non lus et un événement à chaque nouveau (l'événement `message`,
  § 18.2 : celui qui a un `id`, `from` `server`), dont elle lit le texte sur
  `/v1/messages` seulement si son utilisateur veut qu'il soit affiché. Elle
  garde un flux,
  transforme chaque événement en un événement à elle, marque le serveur
  indisponible sur `shutdown` et revient après son `retry`.
- Toutes deux gardent le dernier `id` lu, pour que rien ne soit manqué d'un
  redémarrage à l'autre, et ne relisent la bibliothèque qu'après un `410`.

### B.11 Partager sur le réseau local

- N'activer le partage que quand l'utilisateur le demande, dire ce qu'il
  fait (« les autres consoles de ce réseau pourront télécharger les jeux
  que détient cette console, une fois que votre serveur les y autorise »),
  et afficher combien de téléchargements il a servis.
- Avant de lire un fichier sur un pair, demander une autorisation au
  serveur ; demander d'abord `HEAD` aux pairs, prendre le fichier sur l'un
  d'eux, continuer de lire le fichier sur le serveur quand le pair est plus
  lent ou échoue, et le vérifier en entier avant de le garder.
- Une sauvegarde ne passe jamais par un pair, chiffrée ou non.

### B.12 Synchronisation et clés de sauvegarde

- Demander le consentement une fois par profil, en termes simples :
  « Garder vos souhaits sur Living room shelf, pour que vos autres consoles
  les voient ? » et, séparément, « Partager aussi ce que cette console a
  installé ? ».
- Lire `GET <base>/v1/sync/{collection}?since=` au démarrage et à chaque
  événement `sync` ; écrire chaque changement au moment où il se produit,
  avec son `updated`.
- Quand une console crée une clé de sauvegarde, afficher sa phrase une
  fois, demander à l'utilisateur de la noter, et proposer de l'afficher de
  nouveau plus tard ; ne jamais la laisser dans une capture d'écran que le
  système prend de lui-même, là où le système permet à un homebrew de le
  signaler.

### B.13 Mises à jour différentielles

- Garder le paquet de chaque app et de chaque homebrew installés, là où
  l'appareil a la place, ou le dernier téléchargé : c'est la graine de la
  prochaine mise à jour (§ 22.3). Une console qui partage des fichiers sur
  le réseau local (§ 19.4) les garde de toute façon.
- Découper une graine une fois par `size` de découpeur et garder la liste
  de ses morceaux, par le SHA-256 de la graine, plutôt que de la redécouper
  à chaque mise à jour.
- Demander les morceaux à lire en quelques plages : réunir les voisins, et
  ceux qui ne sont séparés que de quelques kilo-octets, ce qui coûte moins
  qu'une requête de plus.
- Montrer ce que télécharge une mise à jour, et ce qu'elle épargne
  (« 12 Mo sur 1,4 Go »), et comparer l'espace libre à la `size` du
  fichier : le fichier est reconstitué à côté de l'ancien avant de le
  remplacer.

### B.14 Clients dans un navigateur

- Garder la clé et le jeton dans IndexedDB, sous l'`uid` du serveur ; un
  utilisateur qui efface les données du site s'appaire de nouveau.
- Lire le flux d'événements avec `fetch` et un lecteur de flux, ou faire
  de l'interrogation longue : `EventSource` ne peut porter ni
  `Authorization` ni signature.
- Ne remettre un téléchargement à l'utilisateur qu'une fois vérifié
  (annexe A.7) : le hacher à mesure qu'il arrive (WebCrypto n'a pas de
  SHA-256 en flux : une petite bibliothèque s'en charge), puis proposer de
  l'enregistrer.
- Une page servie par le serveur lui-même (sa propre origine) n'a besoin
  d'aucun CORS ; une page servie ailleurs a besoin que le propriétaire du
  serveur autorise son origine (§ 2.5) : le dire, avec cette origine, quand
  une requête préliminaire échoue.

### B.15 Variantes et paquets qu'un appareil ne peut pas utiliser

- Envoyer `formats` et `satisfies` à `/v1/apps/missing` (§ 6.3) avec ce que
  l'appareil lit et fournit réellement, pour que le serveur ne liste pas ce
  qui ne peut pas s'installer. Pour un listage (§ 6.2), garder toute la
  réponse : un utilisateur qui ne peut pas installer un jeu peut quand même
  vouloir savoir qu'il existe.
- Parmi les variantes d'un même `app_id` et `version_code` (§ 6.1),
  préférer celle dont le `consoles` liste celle de l'appareil, puis celle sans
  `consoles` ; parmi celles-là, celle qui a le moins de `requires`, puis la
  plus petite `size` : un paquet simple plutôt qu'un paquet qui demande un système modifié, un
  petit fichier plutôt qu'un gros.
- Montrer un paquet que l'appareil ne peut pas installer comme indisponible,
  et dire ce qui lui manque (le format, ou le jeton) ; ne jamais l'installer
  pour voir. Un paquet que le client dépose pour un lanceur (Annexe A.1)
  n'est pas indisponible.
- Un jeu qui arrive avec sa mise à jour dedans (`includes`) est à jour pour
  ces versions-là : ne pas proposer la mise à jour officielle par-dessus,
  elle remplacerait ce que le paquet a fusionné.

### B.16 Messages

- Lire la première page à l'ouverture de l'écran, et à chaque événement
  `message` ; ne suivre `next` que jusqu'au premier identifiant déjà connu,
  puisque les messages plus anciens ne changent pas, hormis `read`, `chosen` et
  `targets`. Relire depuis le début quand `total` ne tombe pas juste : les
  messages sont effacés avec l'âge.
- Garder un brouillon avec son `client_id`, sur l'appareil, jusqu'à ce que le
  serveur réponde : un envoi coupé par la veille ou par le réseau est alors
  renvoyé sans être écrit deux fois. Un nouveau texte est un nouveau
  `client_id`.
- Compter les octets restants à mesure que l'utilisateur tape, d'après
  `limits.message_size` : une lettre de nombreuses écritures en prend de deux à
  quatre.
- Marquer comme lu ce qui a été à l'écran, pas ce qui a été téléchargé.
- Là où la fonctionnalité est à 0 et où les `scopes` du compte (§ 5.8)
  contiennent `messages`, l'appareil a été appairé avant : proposer de
  s'appairer de nouveau. Là où elles ne la contiennent pas, le propriétaire du
  serveur ne l'a pas donnée.
- Dire combien de temps les messages sont gardés (`limits.message_days`), et que
  retirer un message ne le cache qu'à ce compte.
- Proposer, serveur par serveur : autoriser ou non, le plus qu'il puisse montrer
  (liste, avis, bandeau, affiche), si un `important` passe devant le reste, et une
  heure de la journée pour un seul bandeau qui rassemble ce qui est arrivé.
  Mettre « Montrer moins de ce serveur » sur chaque bandeau et affiche. Ces
  choix restent sur l'appareil : le serveur ne les apprend pas. Commencer au
  bandeau.
- Fermer une affiche avec le bouton qui revient en arrière, et ignorer celui
  qui était déjà enfoncé à son ouverture. La marquer comme lue une fois montrée :
  elle ne revient pas sur un autre appareil.
- Formuler les boutons dans la langue de l'utilisateur et avec le nom du jeu :
  « Obtenir Frostline Tales ». Sur une console, montrer un lien en QR code avec
  son hôte en dessous.
- Lire une image quand le message est listé plutôt qu'à son ouverture, pour que
  sa lecture en dise moins sur ce qui a été vu ; et la garder par son SHA-256.
- Une application d'administration écrit d'abord le texte, en entier : les
  clients plus anciens ne montrent que lui. « Appuyez sur le bouton ci-dessous »
  ne leur dit rien.
- `vectors/messages.json` donne, cas par cas, ce qu'il faut montrer d'un message.

### B.17 Les sauvegardes propres d'une app

- Pour qu'une partie se restaure seule (§ 9.5), donner à chaque partie ses propres
  entrées entières, compresser chaque entrée plutôt que le tout, et mettre un
  index là où on le trouve depuis l'en-tête ou la fin, avec le SHA-256 de chaque
  entrée.
- Quand le serveur demande ce que contient une sauvegarde, s'en tenir à une case
  sous l'interrupteur : « Laisser Living room shelf voir les sortes de données
  qu'elle contient : activité, réglages, profils. Pas leur contenu. »
- Dire en un écran ce qui part, où et qui peut le lire : « Une copie de votre
  historique de jeu, chiffrée sur cette console, sur Living room shelf. Le
  serveur ne peut pas la lire. Sans votre phrase de récupération, personne ne le
  peut. » Puis un seul interrupteur, éteint.
- Les apps d'un même auteur peuvent partager une clé de sauvegarde sur un
  appareil, là où le système le leur permet : une phrase par personne, pas une
  par app.
- Chiffrer une fois, en mémoire ou dans un fichier, et garder ces octets jusqu'à
  ce que le serveur réponde : renvoyés tels quels, ils ne sont pas une seconde
  sauvegarde.
- Grouper la liste par `device_id` et montrer le nom de chaque console, les plus
  récentes en premier, avec la date trouvée à l'intérieur une fois la sauvegarde
  ouverte.
- Proposer *Sauvegarder maintenant*, *Restaurer*, et *Arrêter et effacer du
  serveur*, qui efface les sauvegardes de ce homebrew un appareil à la fois ou
  tous ensemble, et dit lesquels.
- Là où `limits.app_backups_new` vaut `false`, garder *Restaurer* et *Effacer*,
  retirer *Sauvegarder maintenant*, et dire pourquoi en une ligne.
- Là où la fonctionnalité est à 0 et où les `scopes` du compte (§ 5.8)
  contiennent `app_backups`, l'appareil a été appairé avant : proposer de
  s'appairer de nouveau. Là où elles ne la contiennent pas, le propriétaire du
  serveur ne l'a pas activée, ou pas pour ce compte : ne rien montrer, ou cela
  seul.

### B.18 Demander la télémétrie

- Demander sur un seul écran, une fois l'appareil appairé : « Living room shelf
  propose », puis une ligne pour chaque chose : les informations de cette console
  (système, jeux, homebrews, temps joué par semaine) ; à quelle vitesse vont ses
  téléchargements depuis ce serveur et ce qui les ralentit (Wi-Fi ou câble, signal,
  carte) ; vous écrire d'après elles,
  et d'après vos téléchargements ; l'historique de cette console et combien de
  temps il est gardé ; compter ses jeux dans les listes que voit chaque
  utilisateur du serveur (classements) ; et, là où le serveur a
  `limits.message_views` (§ 5.9), lui dire lesquels de ses messages vous avez
  vus. En dessous : « Les personnes qui font tourner ce serveur le voient, avec
  le nom de cette console. Rien n'est encore parti. »
- Pour les classements, dire le nombre en mots. À 5 : « Un jeu n'est dans une
  liste que quand au moins 5 comptes y jouent, l'ont ou l'ont téléchargé.
  Personne ne voit qui, ni combien. » À 1 ou 2 : « Peu de comptes suffisent pour
  qu'un jeu soit dans une liste : les autres utilisateurs peuvent deviner que
  c'est vous. » Quand il baisse, montrer de nouveau cette ligne, seule. Quand
  son utilisateur arrête : « Vos jeux quittent les listes au prochain comptage,
  dans la semaine. »
- Trois boutons de même taille : *Tout activer*, *Choisir*, *Non merci*. Dans
  *Choisir*, chaque ligne commence à « Non », sauf celles que le serveur propose,
  qui commencent à « Oui » sous les mots « Proposé par ce serveur », et celles
  qu'il exige, verrouillées sous « Exigé par ce serveur ». Fermer l'écran vaut
  « plus tard » : le montrer encore une fois, puis le laisser dans les réglages.
- Là où le serveur exige quelque chose, montrer l'écran avant le code, et nommer
  le troisième bouton d'après ce qu'il fait : *Refuser et ne pas me connecter*.
  Dire sous les lignes exigées : « Ce serveur n'accepte que les consoles qui
  partagent ceci. Refuser n'envoie rien. » Là où l'app ne lit rien d'une section
  exigée, le dire sur sa ligne au lieu de la demander.
- Avant d'arrêter un choix exigé : « Ce serveur l'exige. L'arrêter efface ce que
  le serveur détient, et cette app n'utilisera plus ce serveur. » Quand le
  serveur exige quelque chose de plus, le nommer seul, avec la date à partir de
  laquelle il y tient les consoles, et proposer *Accepter*, *Plus tard* et
  *Me déconnecter*.
- Ignorer un bouton déjà enfoncé à l'ouverture de l'écran.
- Là où un contrôle parental protège l'application, mettre l'écran derrière son
  code PIN.
- Quand le serveur ajoute quelque chose, montrer de nouveau l'écran avec cela
  seul.
- Garder avec l'accord ce que disait l'écran : les sections et les usages connus
  alors, ceux acceptés, les jours d'historique, le nombre de comptes des
  classements, et le `consent` tiré.
- Un document est relu depuis `GET`, pas d'après ce que l'application enverrait
  maintenant : l'écran « Ce que ce serveur détient » montre ce qu'il détient.
- Là où la fonctionnalité est à 0 et où les `scopes` du jeton (§ 4.2) n'ont pas
  `account`, l'appareil a peut-être été appairé avant que son client ne le
  demande : proposer de s'appairer de nouveau. Là où elles l'ont, le serveur ne
  propose pas la télémétrie : ne rien montrer.
- Hors ligne, garder l'arrêt et l'envoyer en premier à la prochaine connexion, et
  le dire : « Ce sera effacé quand le serveur sera joint. »

### B.19 Prendre des fichiers sur des miroirs

- Avec la famille `peers`, demander l'autorisation d'un fichier juste avant son
  téléchargement, et de nouveau une minute avant qu'elle expire si le téléchargement
  continue. Sans `sources` dans la réponse, continuer avec le serveur : il n'y a rien à
  dire.
- Lire d'abord l'index, quand le fichier en a un, puis les plages de ses morceaux ;
  8 Mio à la fois ou plus gardent bas le nombre de requêtes. Deux sources à la fois au
  plus.
- Quitter une source qui ne donne rien pendant 10 secondes, ou qui reste 10 secondes
  sous la moitié du débit qu'elle avait ; essayer la suivante, puis le serveur.
- Ne mesurer que pour un gros fichier (100 Mo ou plus), avec un morceau ou 4 Mio de
  chacune des premières sources, et garder ce qu'on a appris d'un miroir pour les autres
  fichiers de la même heure. Pour un petit fichier, la première source suffit.
- Ne rien dire à l'utilisateur d'un miroir qui échoue tant que le fichier vient encore
  d'ailleurs ; dans les détails d'un téléchargement, dire d'où il vient. Quand toutes les
  sources et le serveur ont échoué, dire ce qu'a répondu le serveur.
- Un miroir dont les octets échouent à leur vérification mérite une ligne dans le
  journal, avec son adresse et le numéro du morceau, et jamais l'autorisation.

### B.20 Dire ce qui ralentit un téléchargement

- Mesurer où passe le temps : attendre des octets, travailler dessus (déchiffrer,
  décompresser, vérifier), les écrire. Une lecture par plages entend ce que dit le
  serveur à chaque réponse ; une seule longue réponse, à son début seulement.
- Ne dire quelque chose qu'avec de quoi l'appuyer : 200 Mo, une minute, et une seule
  cause pendant 70 % du temps, comme au § 5.10. Sinon ne rien dire.
- Une cause, une chose à faire :

  | Ce qu'on voit | Quoi dire |
  |---|---|
  | `network`, 0 ou 1 barre | Le signal est faible : rapprochez la console de la box. |
  | `network`, un bon signal | C'est la vitesse habituelle en Wi-Fi. Un câble peut aller plus vite. |
  | `network`, par câble, près de 11 Mo/s | L'adaptateur ou le câble semble limité à 100 Mb/s. |
  | `storage`, vers une carte | La carte écrit lentement : installez dans la mémoire de la console, ou essayez une autre carte. |
  | `processing` | La console décompresse : il n'y a rien à régler. |
  | `limited` | Votre serveur limite la vitesse, jusqu'à 23 h quand `for` le dit ; avec `on`, pour votre compte ou pour cette console. |
  | `busy` | Beaucoup de téléchargements sont en cours en ce moment. |
  | `cold` | Votre serveur va chercher ce jeu : son prochain téléchargement sera plus rapide. |

- Compter le temps de `for` à partir de l'arrivée de la réponse, et oublier un mot
  quand une réponse ultérieure n'en a pas, ou en a un autre.
- Garder la cause dans les détails du téléchargement. Ne donner un avis que quand la
  même cause revient sur plusieurs téléchargements, rarement, avec un moyen de
  l'arrêter.
- Ne jamais dire ce que la console ne peut pas savoir, comme la bande de son Wi-Fi.

### B.21 Un serveur en maintenance

- Prévue : une ligne discrète là où le serveur est montré, avec ses heures dans le fuseau de
  l'appareil, comme « Maintenance ce soir, de 22 h à 23 h 30 ». Un avis au plus une fois pour
  chaque `start`. Avant un téléchargement qui ne finira pas à temps, dire qu'il sera mis en
  pause.
- En cours : la bibliothèque gardée, marquée « En maintenance, de retour vers 23 h 30 », le
  `text` du serveur en dessous, et un bouton pour réessayer tout de suite. Sans `end`, pas
  d'heure : « Bientôt de retour ». Passé l'heure annoncée d'abord : « Cela prend plus de temps
  que prévu ».
- Un téléchargement qui attend dit « En attente de la fin de la maintenance », et garde sa
  place dans la file et son fichier partiel. Avec `peers` dans `open`, ou avec un autre serveur
  qui liste le même `sha256`, il continue de là.
- Une sauvegarde ou un message qui n'a pas pu être envoyé reste sur l'appareil et part
  ensuite, si son utilisateur le veut encore.
- Une seule requête quand `retry` est passé, la poignée de main, quoi qui attende. Sortir de
  veille ne l'avance pas. Ensuite les téléchargements, l'un après l'autre comme d'habitude, et
  les changements de la bibliothèque (§ 6.4) plutôt que la bibliothèque entière.
- Quand elle est finie, ne le dire que là où l'utilisateur l'attendait.
- Comparer les heures avec l'horloge du serveur (B.9).

### B.22 Jeux laissés à une console

- Regarder une fois à l'ouverture de l'app, une fois après un réveil, et à chaque événement
  `pickup` ; sans flux, avec les changements de la bibliothèque. Jamais de boucle à part.
- Mettre ce qui a été laissé en premier sur l'écran d'accueil : « Le téléphone de Lea vous a
  laissé Frostline Tales », avec *Ajouter à la file* et *Non merci*. Dire `seen` quand il a été
  à l'écran, pas quand il a été lu sur le serveur.
- Garder les réponses qui n'ont pas pu partir, et les envoyer ensuite, dans l'ordre. Un `409`
  ou un `404` veut dire que le serveur a avancé : relire, et laisser tomber la sienne.
- Un jeu déjà installé est `installed` tout de suite, sans question.
- Du côté de l'envoi : « Switch du salon le trouvera la prochaine fois que l'app y sera ouverte.
  Vue hier, à 18 h 03. » Ensuite, montrer l'état en mots, et *Annuler* tant qu'il est ouvert.
- Nommer chaque refus par ce que la personne peut faire : l'activer sur cette console, attendre,
  ou rien. Pour `title`, dire que le serveur n'a pas le jeu, et rien de plus.

### B.23 Un site qui mène à des serveurs

- Demander l'adresse une fois, et accepter `shelf.example.org` tel que saisi : ajouter
  `https://`, puis montrer ce qui a été gardé. En garder plusieurs, et laisser la personne
  choisir.
- Ouvrir la fenêtre du § 24.2 dans le clic lui-même, sinon le navigateur la bloque. Renoncer
  quand elle est fermée sans message : la personne a changé d'avis, ce qui n'est pas une erreur.
- Dire « Sur votre serveur, au 24 décembre » et jamais « disponible ». Proposer d'actualiser et
  d'effacer, côte à côte. Les navigateurs effacent d'eux-mêmes ce stockage : Safari après sept
  jours sans visite.
- Un serveur à la maison peut avoir un certificat contre lequel le navigateur met en garde, ou
  ne répondre que sur le réseau de la maison : le dire à côté du lien, et ne jamais dire à la
  personne de passer outre un avertissement.

### B.24 Attendre son tour

- Dire la place et le temps ensemble : « 4e dans la file, environ 6 minutes ». Arrondir le
  temps vers le haut, à la minute, puis à cinq minutes au-delà de vingt. Sans `wait`, dire
  la place seule ; sans `position`, « En attente de son tour ».
- Entre deux réponses, laisser le temps descendre, et s'arrêter à « moins d'une minute ».
  Quand une réponse donne plus qu'avant, le montrer sans remarque : c'est une estimation.
- Dire une fois qu'il n'y a rien à faire : le téléchargement commence de lui-même, et la
  console peut faire autre chose entre-temps. Pas de bouton pour réessayer, qui ne
  changerait rien.
- Demander par `GET <base>/v1/queue` plutôt que pour le fichier tant qu'il reste plusieurs
  minutes. Avec un flux ouvert (§ 18), l'événement `turn` prévient plus tôt.
- Après une veille ou un redémarrage, demander aussitôt : la place est gardée `keep`
  secondes. Quand la place a reculé, dire que la console est restée absente trop longtemps.
- Quand un tour a pris fin avant le fichier, dire « En pause pour laisser leur tour aux
  autres », avec la nouvelle place et ce qui est déjà là.
- Plusieurs téléchargements d'un même serveur ont une seule place : la montrer une fois,
  au-dessus d'eux.
- Avec plusieurs serveurs qui listent le fichier, demander d'abord à chacun
  `GET <base>/v1/queue` et commencer par celui qui est `free`. Quand tous sont pleins,
  attendre au plus court `wait`, et regarder les autres toutes les quelques minutes. Rendre
  la place une fois le fichier venu d'ailleurs.
- Proposer un passe là où il aide : `passes` au-dessus de 0, et plus de quelques minutes à
  attendre. Dire combien il en reste, et demander avant d'en utiliser un.

### B.25 Les compagnons d'un serveur

- Lire la liste à l'ouverture de l'app, une fois par jour au plus, avec `If-None-Match`, et
  pendant que tout va bien : le jour où le serveur s'arrête, c'est trop tard.
- Demander en une phrase, avec ce à quoi cela sert : « Ajouter aussi Maison de vacances
  (holidays.example.org) ? Étagère du salon la nomme. Vos jeux continuent depuis elle quand
  celle-ci est arrêtée. » Deux boutons, et un endroit dans les réglages où retrouver les
  compagnons refusés.
- Demander l'invitation une fois que l'utilisateur a dit oui, pas avant, et s'en servir
  aussitôt. Quand elle a expiré, en demander une autre, sans nouvelle question.
- Sur le compagnon, choisir les portées dont se sert le client, comme pour tout appairage.
  La télémétrie, la synchronisation et le reste y sont demandés quand ils servent, pas tous
  à la fois.
- Quand les deux serveurs listent un jeu, le montrer une fois, et dire dans les détails d'où
  il vient.
- Quand un serveur ne répond pas, essayer ses autres adresses, puis en demander une nouvelle
  à ses compagnons, une fois par démarrage et une fois par heure au plus.
- Quand une console est perdue, dire à son utilisateur qu'elle est à révoquer sur chaque
  serveur.

### B.26 Continuer sans le serveur

- Demander le laissez-passer en arrière-plan, à la première visite du jour, et n'en rien
  dire. Écrire ensemble le laissez-passer, sa liste et le catalogue, pour qu'une coupure de
  courant laisse les trois anciens ou les trois nouveaux.
- Dire ce qui se passe, une fois et calmement : « Bridge injoignable. Le téléchargement
  continue, depuis le miroir du salon. » Dire quand ce qui est montré a été mis à jour pour la
  dernière fois.
- Quand personne à proximité n'a le jeu, le dire, et dire ce qui aiderait : ouvrir l'app sur
  une autre console qui l'a, et l'y laisser à l'écran. Un téléchargement qui attend le serveur
  n'est pas un échec.
- Une fois par minute au plus, réessayer le serveur ; quand il répond, finir le morceau en
  cours, puis continuer là.
- Prendre un fichier sur un miroir plutôt que sur une console : il est toujours allumé, et une
  console en Wi-Fi fait passer chaque octet deux fois dans l'air.
- Là où s'active le partage, dire ce qu'il fait : « Les consoles de votre compte peuvent
  prendre des jeux sur celle-ci quand le serveur ne répond pas », et proposer dessous le choix
  plus large. S'arrêter quand la batterie est faible, et pendant qu'un jeu tourne.
- Quand le laissez-passer finit dans moins d'un jour et que le serveur est toujours absent,
  dire jusqu'à quand les téléchargements continuent.
- Sur le serveur, montrer au propriétaire, à côté du réglage, combien de temps peut durer un
  droit retiré, et quand chaque miroir a demandé pour la dernière fois ce qui a été retiré.

### B.27 Pendant qu'un appareil s'appaire

- Montrer le code, l'empreinte et le QR code immobiles, et ne jamais les cacher
  derrière ce qui bouge : une animation dit que la console attend, pas quoi
  taper.
- Dire l'état en mots en dessous : « En attente de la saisie de ce code sur la
  page du serveur », puis, à `seen`, « Code saisi. Approuvez cette console sur la
  page du serveur », puis « Connecté ». Un anneau ou une barre qui se vide montre
  le temps restant, avec les minutes et les secondes à côté ; sous une minute, le
  dire aussi en mots.
- Compter le temps avec une horloge qui ne saute pas (le temps depuis le
  démarrage, pas la date), et reprendre l'`expires` du serveur à chaque `202` qui
  en a un.
- À la fin, arrêter l'animation : « Ce code a expiré » ou « Refusé sur le
  serveur », avec un seul bouton, *Nouveau code*. Ne demander aucun nouveau code
  sans cet appui : une console laissée sur cet écran en demanderait toute la
  nuit.
- Là où la plateforme laisse l'écran s'assombrir, le garder allumé tant qu'un
  code est affiché.
- Respecter le réglage système qui réduit les animations : le temps restant est
  alors un simple nombre.
- La page d'un serveur montre le même temps restant pour le code qu'on lui a
  donné, et, une fois approuvé, si la console a retiré son accès.

### B.28 Sauvegardes entre consoles

- Avant d'écrire dans une console, gardez une copie de sa sauvegarde sur la
  carte et relisez-la ; n'écrivez rien si cela échoue. Laissez une marque
  jusqu'à ce que la sauvegarde écrite ait été vérifiée fichier par fichier
  contre l'archive, et reproposez la copie si la marque est encore là au
  démarrage suivant.
- Ne copiez ni n'écrivez une sauvegarde pendant que son jeu tourne.
- N'envoyez rien quand le `content_sha256` est celui de la base.
- Chiffrez ce qui va d'une console à l'autre (§ 9.4), et laissez `profile` et
  `note` de côté : le nom est dans le bloc scellé.
- Demandez avant d'écrire une sauvegarde de `kind` `device` sur une autre
  console que la sienne, en disant que tous les profils la partagent ; n'y
  écrivez jamais une sauvegarde `bcat`.
- Avertissez avant d'écrire un jeu connu pour le faire payer (bannissement en
  ligne, ou sauvegarde liée à sa console), et avant d'écrire une sauvegarde
  d'une version du jeu plus récente que celle installée (`L-9.1-2`).
- Sur une console dont le client n'a jamais vu la sauvegarde, montrez le choix
  de `L-9.6-9` plutôt que la seule sauvegarde la plus récente.

### B.29 Services

- Montrer ensemble les services d'un serveur, sur sa page : une ligne chacun,
  parmi ceux que l'app propose et que le serveur a, disant activé, désactivé,
  proposé par ce serveur ou exigé. Chaque ligne ouvre ce que demande ce service
  et ses réglages.
- Ne montrer aucune ligne pour un service que le serveur ne propose pas.
- La même page porte les interrupteurs des autres familles (§ 5.12), une ligne
  pour chacune que l'app a et que le serveur propose, active tant que
  l'utilisateur n'a pas dit autrement. Une ligne pour les jeux n'apparaît que là
  où il y a une bibliothèque.
- Sur un serveur sans bibliothèque, la page dit ce que le serveur propose. Ne
  rien dire des jeux qu'il n'a pas.

### B.30 Le temps de jeu d'un foyer

Ce qu'une app qui partage le temps de jeu d'une journée entre consoles par le
§ 28 doit prévoir en plus :

- Échanger les mêmes documents que par ses autres canaux, pour que seul le
  transport diffère, et les fusionner par l'identifiant de la console.
- Un réglage du temps de jeu, changé sur n'importe quelle console du groupe, est
  celui de tout le groupe. Un code parental est propre à chaque console et ne la
  quitte jamais.
- Une console injoignable garde une réserve de jeu, 15 minutes sauf si le parent
  en règle une autre : les autres la mettent de côté pour elle, et elle ne joue
  pas plus que cela au-delà de ce qu'elle savait en dernier.
- Une console à qui le service est retiré revient à la limite entière de la
  journée et dit pourquoi à l'écran : un foyer peut alors la jouer plus d'une
  fois, ce qu'une réserve n'empêcherait pas, et tiendrait un enfant au réglage
  d'un adulte.

## Annexe C — La route vers la 1.0

Non normatif : ce dont ce texte a besoin avant sa version 1.0, quand
`/v1/` et le `schema` 1 cesseront de changer de forme, et où en est chaque
critère à ce brouillon, le 0.12.

| | Critère | Où il en est au 0.12 |
|---|---|---|
| 1 | **Deux serveurs et deux clients indépendants** atteignent `Lantern Core` avec la suite de conformité, chacun écrit à partir de ce texte par des personnes qui n'ont pas écrit les autres, et chaque paire d'entre eux fonctionne ensemble : appairage, listage, téléchargement, ce qui manque. | Ouvert. Un serveur passe la suite, le serveur de référence de ce dépôt ; les bibliothèques de lantern-sdk sont écrites par les auteurs de ce texte et ne comptent pas. Le registre du site liste qui passe la suite. |
| 2 | **Un cœur sans question ouverte** : chaque section du § 2 au § 14, et le § 17, sans partie marquée « à vérifier », et aucun ticket étiqueté comme question à leur sujet encore ouvert. | Rempli. Le 0.6 a tranché ce que le cœur laissait ouvert, et le 0.7 ce que les navigateurs lui demandent (§ 2.5) et la forme canonique des nombres (§ 2.3) ; leurs Modifications listent chaque point. Aucune de ces sections n'est marquée « à vérifier », et la liste ci-dessous ne contient aucune question à leur sujet. Il le reste tant qu'aucun ticket étiqueté comme question à leur sujet n'est ouvert. |
| 3 | **Des profils relus pour deux plateformes au moins**, par des personnes qui les connaissent et qui ne sont pas les auteurs de ce texte : celui de la Switch et un autre, leurs identifiants, formats, chemins et racines essayés sur de vrais appareils. | Ouvert. Le profil de la Switch est complet, pas encore relu de l'extérieur ; les brouillons (A.2 à A.6) gardent leurs « (à vérifier) ». |
| 4 | **Une relecture extérieure** de ce qui détient des clés : les requêtes signées (§ 5.4), les sauvegardes chiffrées (§ 9.4, § 9.5), les autorisations et les pairs (§ 19), par quelqu'un qui ne les a pas écrits. | Ouvert. |
| 5 | **Un texte publié et attesté** : chaque version publiée avec ses fichiers, leurs sommes et une attestation de provenance de build (§ 3.6). | Rempli à partir du 0.6 : le workflow de publication est en place ; ses étiquettes, `spec-v0.6` et `spec-v0.7`, reviennent au mainteneur. |

Ensuite, à la 1.0 :

- Les familles au-delà du cœur (§ 7 à § 11, § 18 à § 24) peuvent rester au
  `schema` 1 et continuer de grandir après la 1.0, par ajouts seulement
  (§ 3.5).
- La règle des brouillons (§ 3.5) prend fin : un changement de forme fait
  monter le `schema` d'un document, et l'ancien reste servi tant que des
  clients le lisent.

**Questions ouvertes.** Ce qui reste à décider, et que lit le passage à la
1.0 : le critère 2 tient tant que la première liste est vide.

- Sur le cœur (§ 2 à § 14, § 17) : aucune.
- Ailleurs : chaque « (à vérifier) » des profils en brouillon (annexe A.2
  à A.6), que seule une personne qui connaît la plateforme peut trancher.

Les clients dans un navigateur (§ 2.5, annexe A.7) et les mises à jour par
différences (§ 22), sur la liste jusqu'au 0.6, sont tranchés par le 0.7.

**Où en est chaque partie.** Ce n'est pas une promesse : l'état du texte à ce brouillon.

| Partie | État au 0.12 |
|---|---|
| § 2 à § 14, et § 17 : le cœur | Tranché : aucune partie marquée « à vérifier » (critère 2). |
| § 5.4, § 9.4, § 9.5 et § 19 : les requêtes signées, les sauvegardes chiffrées, les autorisations et les pairs | Tranché dans ce texte, et encore à faire relire par quelqu'un qui ne les a pas écrits (critère 4). |
| § 7 à § 11 et § 18 à § 24 : les familles au-delà du cœur | Tranché dans leur forme ; elles pourront encore grandir par ajouts après la 1.0 (§ 3.5). |
| Annexe A : le profil de la Switch | Complet. |
| Annexe A.2 à A.6 : les profils des autres brouillons | En brouillon, chacun avec ses « (à vérifier) », à trancher par quelqu'un qui connaît la plateforme. |
| Annexe A.7 : le navigateur | Tranché par le 0.7. |

## Annexe D — Guide de lecture, glossaire et liste de contrôle

Non normatif : une aide pour lire ce texte, sans exigence propre. Quand elle et une section diffèrent, la section l'emporte.

### D.1 Par où commencer

Le texte est long, et un client ou un serveur n'a pas besoin de tout. Le tableau dit quoi lire d'abord selon le travail en cours, puis ce que ce travail peut ajouter.

| Vous écrivez | À lire d'abord | Ensuite, selon le travail |
|---|---|---|
| Un client d'une bibliothèque statique (un hébergeur web, une clé USB) | § 2, § 3, § 4.2, § 4.3, § 6.1, § 6.2, § 6.6, § 21 ; l'annexe A pour la plateforme | § 7 (titres), § 8 (homebrews), § 22 (mises à jour par leurs différences) |
| Un client d'un serveur à comptes | la même chose, puis § 4.1, § 5, § 12, § 13, § 14 | l'annexe B ; les familles qu'il utilise, § 7 à § 11 |
| Un installeur de homebrews | § 8, avec les chemins et les racines de l'annexe A | § 8.4 (signatures), § 8.6 (portages de jeux), § 22 |
| Des sauvegardes | § 9 | § 9.4 (chiffrement sur l'appareil et sa clé) |
| Une app qui parle de sa console à un serveur | § 5.8, § 5.10, annexe B.18 | § 5.9 (ce que le serveur écrit ensuite) |
| Une app qui garde ses propres données sur un serveur | § 9.4, § 9.5, annexe B.17 | § 5.2 (sa portée, à l'appairage) |
| Une app ou une page qui envoie un jeu à une console | § 23, annexe B.22 | § 18 (événements), § 5.8 (les appareils) |
| Un site web qui mène à des serveurs | § 24, annexe B.23 | L'annexe A pour les identifiants |
| Un client qui tourne en arrière-plan (domotique, homebrew d'une console pendant que son utilisateur joue) | § 18, § 6.4, annexe B.10 | § 20 (synchro) |
| Un serveur | § 2 à § 6, § 12 à § 14, § 17 | § 15 et § 16 ; puis chaque famille qu'il offre |
| Un miroir ou un pair | § 19 | § 6.6 (fichiers et plages), § 22.4 et § 22.5 (vérifier un fichier à mesure qu'il arrive) |
| Une bibliothèque en simples fichiers | § 21 | § 22 (les index de blocs que contient une bibliothèque statique) |

### D.2 Glossaire

Chaque mot est celui du texte ; la section qui le suit le définit.

- **Compte** (*account*) : à qui appartient un jeton, avec son nom, son état (`anonymous`, `active` ou `frozen`) et ses portées (§ 4.2, § 5).
- **Activité** : ce qu'un serveur retient de ce qu'ont fait les appareils d'un compte, pour que ce compte le lise et l'efface (§ 5.8).
- **Sauvegarde d'appli** (*app backup*) : ce qu'un homebrew garde de son utilisateur sur un serveur, toujours chiffré sur l'appareil (§ 9.5).
- **Appli** (*app*) : un jeu, une mise à jour ou un contenu additionnel d'une plateforme qu'une bibliothèque liste : son identifiant de titre, son identifiant d'appli, son type, sa version, sa taille, son format, son `sha256` et son fichier (§ 6.1).
- **Base** : le chemin sous lequel un serveur sert ses routes, donné en `base` dans son handshake (§ 2).
- **Jeton porteur seul** (*bearer-only*) : un jeton qu'aucune clé d'appareil ne lie, si bien que quiconque le détient peut s'en servir (§ 5.4).
- **Carte** (*card*) : la parole signée d'un serveur, qu'un certificat est celui d'une console qui partage, avec laquelle un client s'en sert sans demander (§ 27.5).
- **Bloc** (*chunk*) : une partie d'un fichier, découpée par une règle qui ne dépend que des octets, si bien que deux versions d'un fichier partagent les blocs qui n'ont pas changé (§ 22).
- **Compagnon** (*companion*) : un autre serveur qu'un serveur nomme à ses propres appareils, les deux propriétaires en étant d'accord, avec une invitation pour chaque appareil qui la demande (§ 26).
- **Console**, dans `consoles` : l'une des machines que nomme un profil au sein d'une plateforme, comme `switch1` et `switch2` (§ 6.1, annexe A.1).
- **Fonction** (*feature*, aussi **famille**) : un groupe de routes qu'un serveur déclare dans `features`, avec le `schema` qu'il écrit, ou `0` quand il ne l'offre pas à cet appelant (§ 4.2).
- **Autorisation** (*grant*) : une courte déclaration, signée par le serveur, qui permet à un pair ou à une source de servir un fichier à un client sans interroger le serveur (§ 19.3).
- **Handshake** : le document à `/.well-known/lantern` et à `<base>/v1/` qui dit ce qu'est un serveur, ce qu'il offre et ses limites (§ 4.2).
- **Dépositaire** (*holder*) : un miroir ou un pair qui détient un fichier et le sert sur un laissez-passer (§ 27).
- **Homebrew** : un programme ou un portage de jeu avec un manifeste qui dit où va chacun de ses fichiers (§ 8).
- **Index** (de blocs) : le document qui liste les blocs d'un fichier, chacun par sa taille et son SHA-256 (§ 22.1).
- **Invitation** : un code ou un lien fait par un admin, avec lequel un appareil s'apparie sans que personne se connecte (§ 5.5).
- **File** (*line*) : les appareils qui attendent qu'un serveur leur envoie des fichiers, chacun avec sa place, jusqu'à son tour (§ 25).
- **Maintenance** : un temps, prévu ou non, pendant lequel un serveur répond `503` et dit jusqu'à quand (§ 4.4).
- **Message** : un texte brut entre un compte et les administrateurs du serveur, ou d'eux à tout le monde (§ 5.9).
- **Vue** (*view*) : le fait que le texte entier d'un message a été à l'écran d'un compte, dit au serveur seulement par qui l'a accepté (§ 5.9).
- **Miroir** : une autre adresse qui sert les mêmes octets d'un fichier (§ 19.2).
- **Allure** (*pace*) : ce qu'un serveur dit de lui-même quand c'est lui qui ralentit un fichier : `limited`, `busy` ou `cold` (§ 6.7).
- **Passe** (*pass*) : ce qu'utilise un compte pour qu'une place passe avant les autres (§ 25.4).
- **Pair** (*peer*) : une console appariée qui sert, sur son réseau, les fichiers de son serveur qu'elle détient (§ 19.4).
- **Laissez-passer** (*permit*) : ce qu'un serveur signe d'avance pour un appareil, avec quoi sa clé lit les fichiers auxquels il a droit, pendant quelques jours, quand le serveur est absent (§ 27.1).
- **Épinglage** (*pinning*) : garder le SHA-256 entier de la clé d'un serveur pour son `uid` et refuser toute autre (§ 5.3).
- **Plateforme** et **profil** : la plateforme sur laquelle tourne une appli, et la partie de l'annexe A qui dit ce qui change pour elle : identifiants, formats, chemins et racines (§ 4.3).
- **Retrait** (*pickup*) : un jeu laissé à une console, qui le trouve à son prochain passage et décide (§ 23).
- **Portée** (*scope*) : ce qu'un jeton laisse faire à son appareil : `library`, `saves`, `cheats`, `cheats.write`, `requests`, `admin`, `sync.read`, `sync.write`, `account`, `messages`, `app_backups`, `pickups` (§ 4.2).
- **Classement** (*ranking*) : une section dont l'ordre vient de ce que jouent, ont ou téléchargent les comptes qui l'ont accepté (§ 5.10, § 6.5).
- **Clé de sauvegarde** (*save key*) : 32 octets aléatoires que détiennent les appareils d'un utilisateur et qu'aucun serveur ne voit, qui ouvrent ses sauvegardes chiffrées ; écrite, c'est la phrase de récupération (§ 9.4).
- **Schéma** (*schema*) : l'entier de chaque document qui dit sa forme, qu'un lecteur qui ne la connaît pas laisse de côté (§ 3.2).
- **Source** : un miroir qui demande une autorisation, que le serveur nomme avec elle (§ 19.7).
- **Source locale** (*seed*) : des octets d'une version plus ancienne qu'un client détient et dont il prend des blocs pour reconstituer un fichier plus récent (§ 22.3).
- **Bibliothèque statique** : une bibliothèque servie en fichiers qui ne changent que quand on les réécrit (§ 21).
- **Télémétrie** : ce qu'une console dit d'elle-même à un serveur, pour que le serveur le lise, une fois que son utilisateur a accepté (§ 5.10).
- **Demandes du serveur** (`asks`) : ce que le propriétaire d'un serveur propose à chaque appareil ou exige de lui, dit dans la poignée de main avant tout jeton ; un appareil qui refuse ce qui est exigé ne s'appaire pas (§ 5.10).
- **Jeton** (*token*) : le secret qu'un appareil détient pour un serveur, que l'utilisateur peut révoquer depuis le serveur (§ 5.1).
- **`uid`** : l'UUID qui identifie un serveur et ne change jamais (§ 4.2).

### D.3 Liste de contrôle : ce qui protège qui

Une aide à la lecture du § 15 et du § 16, tirée des exigences qui portent le poids. Chaque ligne nomme l'exigence ; la section en donne les mots exacts.

**Un client :**

- vérifie le certificat ou la clé qu'il a épinglée, et ne parle en HTTP simple que sur la boucle locale (`L-2-1`, `L-2-2`) ;
- montre l'empreinte courte de la clé à l'appairage, épingle le SHA-256 entier et échoue devant une autre clé (`L-5.3-1`, `L-5.3-3`, `L-5.3-4`) ;
- signe chaque requête qui porte un jeton lié, et n'envoie jamais sa clé privée (`L-5.4-3`, `L-5.4-4`) ;
- se déconnecte en le demandant au serveur, puis efface son jeton et sa clé quelle que soit la réponse (`L-5.8-8`) ;
- vérifie l'icône d'un serveur avant de la décoder, et ne la montre jamais comme une vérification (`L-4.2-15`, `L-4.2-16`) ;
- vérifie le SHA-256 d'un téléchargement, et pour un fichier reconstitué à partir de blocs, chaque bloc puis l'ensemble (`L-6.6-5`, `L-22.3-2`) ;
- n'installe une app que s'il connaît son `format` et chaque jeton de `requires` et peut les satisfaire, et jamais une mise à jour qu'une app installée inclut déjà (`L-6.1-3`, `L-6.1-4`, `L-6.1-5`) ;
- avertit avant de télécharger un paquet dont le `min_system` dépasse la version du système de l'appareil, et ne le refuse que quand `exact` vaut true (`L-6.1-8`, `L-6.1-9`) ;
- dit avant le téléchargement qu'un paquet est fait pour une autre console, et s'en tient à ce qu'énonce le fichier (`L-6.1-14`, `L-6.1-15`) ;
- affiche un message en texte brut, n'y ouvre rien de lui-même et ne fait rien à cause de lui (`L-5.9-21` à `L-5.9-23`) ;
- ne laisse agir le bouton d'un message que quand on le presse, ne télécharge jamais sur cette seule pression, et montre l'hôte entier d'un lien (`L-5.9-40`, `L-5.9-41`, `L-5.9-44`) ;
- décide lui-même de ce qu'un message montre, et jamais par-dessus un jeu (`L-5.9-29` à `L-5.9-32`) ;
- dit quand un message a été choisi par la télémétrie et mène à son arrêt, et ne dit lesquels il a montrés qu'une fois que son utilisateur a accepté (`L-5.9-50`, `L-5.9-54` à `L-5.9-56`) ;
- dépose un `nup` sous `/Games/`, par un fichier `.part`, en parties de moins de 4 Gio sur FAT32 sous la forme que lit le lanceur, et ne remplace une version plus ancienne qu'une fois la nouvelle vérifiée (`L-A.1-2` à `L-A.1-5`) ;
- ne dépose un paquet pour un lanceur que s'il n'a aucun `requires`, et seulement dans un dossier que son utilisateur a accepté (`L-A.1-7`, `L-A.1-8`) ;
- traite un miroir ou un pair comme non fiable et ne lui envoie aucun identifiant (`L-19.1-1`, `L-19.1-2`) ;
- n'utilise un laissez-passer que quand son serveur ne répond pas, ne l'envoie que sur une connexion qu'il a vérifiée ou à un pair dont son serveur se porte garant, et l'efface quand le serveur le refuse (`L-27.5-7`, `L-27.5-8`, `L-27.6-1` à `L-27.6-4`) ;
- n'envoie une autorisation qu'à une source dont il a vérifié le certificat, n'en suit aucune redirection, et quitte celle qui a menti (`L-19.7-6` à `L-19.7-9`) ;
- n'installe un fichier à mesure qu'il arrive que d'après l'index du serveur, chaque bloc vérifié d'abord, puis le fichier entier ou chaque contenu installé (`L-22.5-1` à `L-22.5-4`) ;
- ne prend un fichier à plusieurs serveurs que quand son SHA-256 et sa taille sont les mêmes, chaque morceau vérifié par un seul index (`L-22.6-1`, `L-22.6-2`, `L-22.6-4`) ;
- n'envoie à chaque serveur que ses propres identifiants, et ne parle jamais de l'un à l'autre (`L-22.6-10` à `L-22.6-12`) ;
- vérifie la signature d'un homebrew et épingle la clé de son auteur (`L-8.4-2`, `L-8.4-3`) ;
- n'envoie jamais la clé des sauvegardes à un serveur ou à un pair, et refuse une phrase mal saisie (`L-9.4-2`, `L-9.4-7`) ;
- n'envoie la sauvegarde d'une app qu'au serveur qu'a choisi son utilisateur, et montre la phrase avant la première (`L-9.5-2`, `L-9.5-12`, `L-9.5-16`) ;
- demande à son utilisateur avant de synchroniser quoi que ce soit (`L-20.1-1`) ;
- n'envoie aucune télémétrie avant que son utilisateur en ait accepté chaque partie, sur un écran où refuser est aussi facile, et redemande pour ce qui est ajouté (`L-5.10-6` à `L-5.10-10`) ;
- dit qui voit les classements et de combien de comptes un jeu a besoin, et redemande quand ce nombre baisse (`L-5.10-47`, `L-5.10-50`, `L-5.10-58`) ;
- n'y met ni nom, ni identifiant du matériel, ni jour ni heure (`L-5.10-18`, `L-5.10-19`) ;
- ne parle à un serveur que des téléchargements qu'il a faits depuis lui, en nombres et en débits arrondis (`L-5.10-59` à `L-5.10-62`) ;
- demande avant de prendre un jeu qu'on lui a laissé, sauf si son utilisateur en a choisi autrement sur cette console, et le soumet à chaque vérification (`L-23.1-1`, `L-23.1-2`, `L-23.4-2` à `L-23.4-4`) ;
- n'ajoute le compagnon d'un serveur qu'une fois que son utilisateur a dit oui, en vérifie la clé et l'`uid` avant que l'invitation parte, et tient l'adresse d'un serveur qui a déménagé à la clé qu'il a épinglée (`L-26.3-3`, `L-26.3-5`, `L-26.3-9`) ;
- borne tout ce qu'il lit (`L-13-1`).

**Un serveur :**

- offre les clés d'appareil, vérifie chaque signature dans l'ordre que donne le texte et garde les nonces vus (`L-5.4-1`, `L-5.4-6`, `L-5.4-9`) ;
- refuse les clés d'ordre faible, à l'appairage et dans une signature (`L-5.4-12`, `L-8.4-5`) ;
- laisse un code d'appairage expirer en dix minutes, limite les essais, et n'approuve jamais par l'appareil qui s'apparie (`L-5.2-6`, `L-5.2-8`, `L-5.2-2`) ;
- refuse une invitation inconnue, expirée, révoquée ou épuisée, compte ses appareils et limite les essais (`L-5.5-1`, `L-5.5-2`, `L-5.5-3`) ;
- montre à un compte ses seuls appareils et sa seule activité, et oublie l'activité à temps (`L-5.8-3`, `L-5.8-12`, `L-5.8-13`) ;
- donne une conversation à son compte et aux seuls administrateurs, limite ce qu'écrit un compte, et efface les messages à temps (`L-5.9-5`, `L-5.9-13`, `L-5.9-19`) ;
- ne garde quels messages ont été vus que pour qui l'a accepté, et l'efface quand il arrête (`L-5.9-57` à `L-5.9-59`) ;
- n'utilise la télémétrie que comme son utilisateur l'a acceptée, efface immédiatement ce qu'il arrête, et ne le reprend jamais d'une console endormie (`L-5.10-22`, `L-5.10-28` à `L-5.10-31`) ;
- ne compte dans un classement que ceux qui ont accepté ce nombre de comptes, ne le donne qu'à des comptes, et ne dit jamais qui ni combien (`L-5.10-49`, `L-5.10-52`, `L-5.10-53`, `L-5.10-55`) ;
- ne donne une autorisation que pour un fichier que l'appelant peut lire, pour quinze minutes au plus (`L-19.3-1`, `L-19.3-2`) ;
- ne signe un laissez-passer que pour des fichiers que l'appareil peut lire, lié à sa clé, pour trente jours au plus, et dit aussitôt ce qu'il retire (`L-27.1-1` à `L-27.1-3`, `L-27.3-1`, `L-27.3-2`) ;
- ne dit une limite posée sur un compte qu'à ce compte (`L-6.7-3`) ;
- ne nomme comme source qu'un miroir qui détient le fichier et demande une autorisation, et continue de servir lui-même le fichier (`L-19.7-2`, `L-19.7-3`) ;
- garde les octets d'une sauvegarde chiffrée tels qu'envoyés (`L-9.4-4`, `L-9.5-8`) ;
- ne propose les sauvegardes d'apps qu'une fois que son propriétaire les a activées, et en refuse une en clair (`L-9.5-1`, `L-9.5-5`) ;
- ne laisse un jeu qu'aux consoles du compte de l'appelant, et n'accepte un état que de cette console (`L-23-2`, `L-23.3-3`) ;
- ne change rien quand un lien est ouvert, ne dit rien avant une connexion, et ne partage sa liste que sur un geste, avec une origine que permet son propriétaire, sans un mot sur ce qui est caché (`L-24.1-2`, `L-24.1-5`, `L-24.2-1` à `L-24.2-5`) ;
- ne nomme un compagnon que quand les deux propriétaires en sont d'accord, à ses seuls appareils appairés, et ne donne aucune invitation qui ouvre plus que ce qu'a l'appareil (`L-26-1`, `L-26-3`, `L-26.2-1` à `L-26.2-3`).

**Un site web** ne prend l'adresse d'un serveur que de la personne, ne lit la liste que de la fenêtre et de l'origine qu'il a ouvertes, et garde les deux dans le navigateur (`L-24.3-1`, `L-24.3-4`, `L-24.3-6`).

**Un pair** ne sert qu'avec une autorisation qui se vérifie, que des fichiers qu'il détient en entier, et qu'aux adresses de ses propres réseaux (`L-19.4-1`, `L-19.4-2`, `L-19.4-3`) ; sur un lien entre deux appareils, en HTTPS seulement (`L-19.8-1`).

**Un miroir nommé dans `sources`** ne sert qu'avec une autorisation qui se vérifie, que des fichiers qu'il détient en entier, ne redirige nulle part, et garde peu de chose de qui a lu quoi (`L-19.7-13`, `L-19.7-14`, `L-19.7-16`, `L-19.7-17`).

**Un dépositaire**, miroir ou pair qui accepte les laissez-passer, vérifie le laissez-passer, sa fin, la signature, la preuve et ce qu'a retiré son serveur avant chaque réponse, dit la même chose à qui n'a pas le droit de lire, et n'en accepte aucun en HTTP en clair, ni aucune requête faite pour un autre dépositaire (`L-27.4-1` à `L-27.4-5`, `L-27.4-8`, `L-27.4-9`, `L-27.4-11`).

## Annexe E — Références

Non normatif : les documents sur lesquels ce texte s'appuie, et pour quoi. Les exigences sont dans les sections ; là où une RFC est nommée, son texte vaut tel qu'il est écrit, pour ce que la section en prend.

### E.1 Documents sur lesquels le texte s'appuie

| Document | Utilisé pour |
|---|---|
| RFC 2119, RFC 8174 | Les mots clés (avant le § 1). |
| RFC 3629 | UTF-8, l'encodage de tout document (§ 2). |
| RFC 8259, RFC 7493, RFC 8785 | JSON ; I-JSON, le profil que garde tout document ; la forme canonique que prennent les textes signés (§ 2.3, § 8.4). |
| RFC 3339, RFC 3986, RFC 4648 | Les instants, les URI, base64 et base64url (§ 2.3). |
| RFC 3927 | Les adresses IPv4 de lien local, celles d'un lien entre deux appareils (§ 19.8). |
| RFC 9110, RFC 9111, RFC 9113 | La sémantique de HTTP, sa mise en cache, et HTTP/2 (§ 2, § 14). |
| RFC 8446, RFC 9325, RFC 8996 | TLS 1.3, bien employer TLS 1.2 et 1.3, et le retrait de TLS 1.0 et 1.1 (§ 2). |
| RFC 9114, RFC 6797 | HTTP/3 (§ 2), et `Strict-Transport-Security` (§ 2). |
| RFC 9562 | Les UUID : la forme de `uid` (§ 4.2). |
| RFC 8246 | `immutable` dans `Cache-Control` (§ 14). |
| RFC 8615 | Les URI bien connues `/.well-known/lantern` (§ 4.2), `/.well-known/lantern-title` et `/.well-known/lantern-share` (§ 24). |
| RFC 6585 | `429 Too Many Requests` (§ 12). |
| RFC 8288, RFC 8594, RFC 9745 | `Link`, `Sunset` et `Deprecation` (§ 3.4). |
| RFC 7932, RFC 8878 | Les codages de contenu Brotli et Zstandard (§ 2.1). |
| RFC 9421, RFC 9530, RFC 9651 | Les signatures de messages HTTP, `Content-Digest` et `Repr-Digest`, et les Structured Field Values dans lesquelles elles sont écrites (§ 5.4, § 6.6). |
| RFC 9457 | `application/problem+json` (§ 12). |
| RFC 9162 | L'arbre de Merkle sur les fichiers d'un laissez-passer, et ses chemins d'audit (§ 27.2, § 27.4) : la construction seule, pas Certificate Transparency. |
| RFC 8032, RFC 5869, RFC 8439 | Ed25519, HKDF et ChaCha20-Poly1305 (§ 5.4, § 9.4). |
| RFC 6762, RFC 6763 | Le DNS multicast et DNS-SD (§ 4.1). |
| RFC 1918, RFC 6598, RFC 4193 | Les plages d'adresses privées, partagées et locales uniques d'un réseau local (§ 2.6). |

### E.2 Travaux voisins, dont le texte ne dépend pas

- La RFC 9449, OAuth 2.0 Demonstrating Proof of Possession (DPoP), lie un jeton à une clé que le client détient, comme le fait le § 5.4. La liaison de Lantern utilise à la place les signatures de messages HTTP, qui couvrent aussi l'empreinte du corps de la requête, et ne demande aucun serveur d'autorisation : un serveur de bibliothèque sur un réseau local n'en a pas.
- La RFC 6750 et la RFC 8628, les jetons porteurs et l'autorisation d'appareil, sont ce dont part le § 5 : le jeton est porteur seul jusqu'à ce qu'un appareil le lie à sa clé, et l'appairage fonctionne comme le flux d'appareil.

### E.3 Noms enregistrés

Aucun. Les suffixes d'URI bien connue `lantern` (§ 4.2), `lantern-title` et `lantern-share` (§ 24) et les en-têtes de requête et de réponse `Lantern-*` (§ 2, § 8, § 9) sont propres à Lantern, ne figurent dans aucun registre de l'IANA, et aucun enregistrement n'est demandé : un nom qu'une autre partie aurait pris serait découvert par la poignée de main (§ 4.2), que tout client lit en premier.

## Modifications {#changes}

- 0.1 (2026-10-30) : premier brouillon.
- 0.1 (2026-10-30), d'après la suite de conformité : des identifiants
  erronés donnent aussi 401 sur la poignée de main, de même qu'un jeton
  inconnu ; une famille à 0 répond 404, 401 ou 403 ; `sort` vaut `name` par
  défaut et `release` va du plus récent au plus ancien ; un `page_size`
  au-delà de la limite y est ramené ; des codes pour 405 et 416.
- 0.1 (2026-10-30) : un curseur ou un jeton `since` expiré donne 410, un
  que le serveur n'a jamais donné 400 (ou 410 s'il ne sait pas faire la
  différence) ; un 416 porte `Content-Range: bytes */<size>` ; une
  défaillance du serveur répond 500 avec le code `internal`.
- 0.2 (2026-10-30) : un protocole à part entière, sans rien garder pour les
  protocoles utilisés avant lui ; toujours `/v1/` et le `schema` 1, en tant
  que brouillon.
  - Découverte (§ 4.1) : des datagrammes propres à Lantern sur UDP 47115,
    une annonce DNS-SD `_lantern._tcp`, et la découverte comme simple
    indication. Le datagramme et le port d'Ownfoil disparaissent.
  - Authentification (§ 5) : des jetons porteurs seulement, par appareil,
    hachés par le serveur, révocables, éventuellement à durée limitée ;
    l'authentification HTTP Basic disparaît. L'appairage est exigé d'un
    serveur privé, approuvé du côté du serveur seulement, avec des codes
    d'un alphabet sans ambiguïté (au moins 40 bits) qui expirent en
    10 minutes et sont limités en débit (429 `slow_down`). `pairing` est
    proposé à chaque appelant, anonyme compris.
  - Transport (§ 2, § 5.3) : HTTPS partout, HTTP en clair sur le bouclage
    seulement ; une clé auto-signée est épinglée à l'appairage, après que
    l'utilisateur a comparé son empreinte SPKI sur la console et sur le
    serveur.
  - Intégrité (§ 6.1, § 6.6) : `sha256` est exigé sur chaque app,
    `Repr-Digest` sur chaque réponse de fichier, et un client vérifie
    toujours un téléchargement avant de l'installer.
- 0.3 (2026-10-30) : toutes les plateformes sur lesquelles tourne Aurore,
  et quatre familles ; toujours `/v1/` et le `schema` 1, en tant que
  brouillon. Les fichiers deviennent le § 6.6, et les sections à partir de
  la 7 sont renumérotées : les erreurs sont au § 12.
  - Plateformes (§ 4.3, annexe A) : un cœur qui ne connaît aucune
    plateforme, et un profil par plateforme. Chaque app, titre, homebrew,
    sauvegarde et lot de codes de triche porte `platform` ; la poignée de
    main liste `platforms` ; un client nomme la sienne avec
    `Lantern-Platform` (ou `?platform=`), et le serveur ne répond que pour
    elle. Les noms de plateformes d'Atlas, et `3ds`, `vita`, `ps4`,
    `android`, `ios`, `windows`, `macos`, `linux` et `web`. Profils :
    celui de la Switch complet ; ceux de la 3DS, de la Vita, de la PS4,
    d'Android et de Linux (une seule plateforme pour les ordinateurs comme
    pour les consoles portables) en brouillon ; les autres ouverts, où un
    client n'installe rien.
  - Apps (§ 6.1) : `title_id` et `app_id` sont des chaînes opaques de la
    forme du profil, `type` et `format` viennent de ses listes, et
    `version` et `display_version` deviennent `version_code` et
    `version_name`. Ce qui manque (§ 6.3) exige une plateforme.
  - Titres (§ 7) : `titles` remplace `media`, avec le développeur, des
    genres d'une liste fixe et des étiquettes, les joueurs sur un appareil
    et en ligne, des classifications par âge par organisme, un résumé et
    une description localisés, des images et une vidéo externe, et
    `updated` ; plusieurs titres en une requête, et leurs changements.
  - Homebrews (§ 8) : une nouvelle famille : des entrées avec un
    identifiant stable en DNS inversé, un `kind` et un `build` à comparer,
    des paquets d'un seul fichier ou un zip avec un manifeste, par
    architecture là où une plateforme en a plusieurs, les règles que suit
    un client pour les installer et les désinstaller, une signature ed25519
    facultative dont la clé est épinglée par identifiant, et les mises à
    jour de ce qui est installé ; les dépendances envers d'autres
    homebrews, et l'identifiant propre à la plateforme de ce qui est
    installé, qu'un client ne laisse jamais deux entrées partager. Les
    portages de jeux nomment leur jeu original, leur moteur et leur dossier
    de données, et les fichiers que l'utilisateur fournit à partir de sa
    propre copie, qu'un serveur ne sert jamais. Les mods sont hors du
    champ. Les rayons viennent de `kind` et de `genres` (la liste des
    titres), avec des `tags` libres, et le listage filtre par `kind` et
    `genre`. Exigences (§ 8.7) qu'un client vérifie avant de proposer un
    paquet : `requires.min` (`glibc`, `ram_mb`, `screen`, et les clés du
    profil) et `requires.gpu` ; une qu'il ne sait pas lire donne un
    avertissement, une qui échoue un refus. Les architectures gagnent
    `riscv64` ; une qu'un lecteur ne connaît pas n'est jamais la sienne.
  - Sauvegardes (§ 9) : des envois reprenables par morceaux ;
    `Content-Digest` exigé sur une sauvegarde envoyée en une requête, et
    vérifié (422 `digest_mismatch`) ; le `kind`, le `slot`, le
    `game_version_code`, le `profile` et la `platform` d'une sauvegarde ;
    les `limits` de la poignée de main donnent les tailles et le nombre de
    sauvegardes conservées.
  - Codes de triche (§ 10) : plusieurs lots par build, chacun avec son
    identifiant, sa source, sa date de mise à jour et son SHA-256, lus par
    identifiant ; les écrire exige `cheats.write`.
  - Les demandes (§ 11) portent `platform`.
- 0.4 (2026-10-30) : l'accès et la qualité du texte ; toujours `/v1/` et le
  `schema` 1, en tant que brouillon. Chaque route et chaque champ de la 0.3
  restent, avec les ajouts ci-dessous ; le § 5 devient « Authentification
  et accès ».
  - Identifiants d'exigence (§ 3.5) : chaque MUST et chaque SHOULD a son
    identifiant, `L-<section>-<n>`, que nomment les contrôles de la suite.
    Les règles que la suite de la 0.3 imposait déjà sous forme de simples
    affirmations sont désormais écrites comme des exigences (MUST), sans
    changer de sens ; un client n'envoie son jeton et ses signatures qu'à
    l'origine du serveur (§ 2).
  - Clés d'appareil et requêtes signées (§ 5.4, fonctionnalité
    `signatures`) : une clé Ed25519 créée à l'appairage, `key` dans la
    demande d'appairage ; les requêtes d'un jeton lié signées selon la
    RFC 9421 (`@method`, `@target-uri`, `authorization`,
    `content-digest` ; `created`, `nonce`, `keyid`, `alg`) dans une
    tolérance de 300 secondes, les nonces conservés contre le rejeu ;
    l'interrogation d'un appairage avec clé signée ; de nouveaux codes
    `signature_required`, `signature_invalid`, `signature_expired`,
    `signature_replayed` (401) et `key_required` (400). Les jetons sans
    clé sont porteurs seuls, ce qu'un serveur MAY refuser. La poignée de
    main ajoute `auth`, `account.bound` et `features.signatures`.
  - Appairage (§ 5.2) : `verify_complete`, pour un QR code que dessine un
    client, le code et l'empreinte toujours affichés à côté ; le document
    du jeton ajoute `bound` et `rating_cap`.
  - Invitations (§ 5.5), plafonds de classification (§ 5.6, avec un tableau
    des âges par système de classification) et une API d'administration
    (§ 5.7, fonctionnalité et portée `admin`) : comptes, appareils,
    appairages en attente, invitations ; 409 pour un compte qui existe, 410
    pour une invitation qui n'existe pas.
  - `Accept-Language` (§ 2.2) choisit la langue des erreurs et du `motd` de
    la poignée de main ; un problème et la poignée de main portent
    `language`.
  - Compression (§ 2.1) : `zstd` ou `br`, et `gzip`, recommandés sur le
    JSON, jamais sur les fichiers ; une note sur HTTP/2.
  - `Deprecation` et `Sunset` (§ 3.4) ; comment le texte évolue (§ 3.5).
  - `atlas` sur les apps, les titres et les homebrews (§ 6.1) ;
    `installed_size` sur les apps et les paquets, et un client qui décide
    de ce qui tient (§ 6.3) ; `ratings` sur les homebrews (§ 8.1).
  - `DELETE <base>/v1/requests/{id}` (§ 11).
  - Un correctif de sécurité de la vérification Ed25519 (§ 8.4, § 5.4) : un
    vérificateur refuse une clé ou un R d'ordre faible et les encodages non
    canoniques, avant l'équation, qui seule acceptait une contrefaçon (une
    clé et un R d'ordre faible, S = 0) pour environ un message sur 8 ; un
    serveur refuse une clé d'appareil d'ordre faible à l'appairage. Le
    serveur de référence et le client de référence de la suite acceptaient
    de telles contrefaçons jusqu'à la 0.4 ;
    `vectors/ed25519-refused.json` contient les cas.
  - Un serveur refuse un document au-delà des limites sans défaillir
    (§ 13).
  - Un modèle de menaces (§ 16) ; des niveaux de conformité, le nom et le
    badge (§ 17) ; des vecteurs de test (`vectors/`) ; des recommandations
    aux clients (annexe B).
- 0.5 (2026-10-30) : ce qui se passe pendant que personne ne demande rien,
  des fichiers partagés sur le réseau local, la synchronisation, les
  sauvegardes chiffrées et les bibliothèques statiques ; toujours `/v1/` et
  le `schema` 1, en tant que brouillon. Chaque route et chaque champ de la
  0.4 restent, avec les ajouts ci-dessous ; quatre familles facultatives
  sont nouvelles, chacune déclarée dans `features` : `events`, `peers`,
  `sync` et `encrypted_saves`.
  - Événements (§ 18) : des Server-Sent Events à `<base>/v1/events`, dont
    les identifiants sont des jetons de `changes`, pour que
    `Last-Event-ID` reprenne là où le ferait `changes?since=` ; les
    événements `library`, `request`, `pairing`, `save`, `sync` et
    `shutdown`, chacun envoyé seulement aux appelants qui pourraient lire
    ce dont il parle ; des battements de cœur, `retry`, une limite de flux
    par jeton ; l'interrogation longue avec `changes?wait=`, dont le
    document gagne `events`. Les `limits` de la poignée de main ajoutent
    `heartbeat`, `event_streams` et `wait`.
  - Miroirs et pairs (§ 19) : `mirrors` sur les apps et les paquets ; des
    autorisations, signées par une clé propre au serveur (`peers` dans la
    poignée de main), avec lesquelles une console appairée partage les
    fichiers qu'elle détient, par leur SHA-256, à
    `/v1/blobs/sha256/{hex}` ; des pairs trouvés par la découverte
    (`"peers": true`, une réponse `lantern` `peer`) ou par DNS-SD. Un
    client vérifie ce que donne un miroir ou un pair comme ce que donne son
    serveur ; HTTP en clair est permis pour eux sur un réseau privé
    seulement (§ 2).
  - Synchronisation (§ 20) : les souhaits et ce que chaque console a
    installé, conservés par compte avec les portées `sync.read` et
    `sync.write`, seulement avec le consentement de l'utilisateur ; une
    règle de fusion par élément selon l'heure, avec `If-Match` pour une
    écriture tout ou rien (nouveau code `412` `precondition_failed`), et la
    suppression, qu'une console en veille ne peut pas annuler
    (`generation`).
  - Sauvegardes chiffrées (§ 9.4) : `lantern-save-e2e-1`,
    XChaCha20-Poly1305 par morceaux de 64 Kio avec une clé de fichier
    enveloppée par une clé dérivée de la clé de sauvegarde de l'utilisateur
    (HKDF-SHA-256) ; la clé transportée sous forme de phrase de récupération
    dans l'alphabet de l'appairage, ou de QR code ; `encryption` sur une
    sauvegarde.
  - Bibliothèques statiques (§ 21) : les routes de lecture sous forme de
    fichiers (poignée de main, pages aux curseurs fixes, titres, homebrews,
    codes de triche, fichiers par leur SHA-256), une poignée de main avec
    `static`, et ce qu'un client calcule lui-même ; le serveur de référence
    en exporte une, et la suite en vérifie une (`--static`).
  - Supprimer un compte (§ 5.7) : `DELETE <base>/v1/admin/users/{name}`,
    confirmé par le nom, qui révoque ses appareils et efface ses données ;
    la suite supprime désormais le compte qu'elle crée.
  - Découverte (§ 4.1) : le serveur de référence s'annonce par DNS-SD, avec
    la seule bibliothèque standard.
  - Les schémas vérifient les identifiants de chaque profil, brouillons
    compris, dans chaque document qui les porte, et le `build_id` d'un lot
    de codes de triche selon le profil.
  - Un modèle de menaces pour chaque ajout (§ 16), les niveaux de
    conformité `+events`, `+peers`, `+sync`, `+encrypted_saves` et
    `Lantern Static` (§ 17), les recommandations aux clients B.10 à B.12,
    et la route vers la 1.0 (annexe C).
- 0.6 (2026-10-30) : le brouillon qui prépare le texte pour la 1.0 ;
  toujours `/v1/` et le `schema` 1, en tant que brouillon. Chaque route et
  chaque champ du 0.5 restent, avec les ajouts ci-dessous ; quatre points
  restreignent ce que peut être un document ou une requête, chacun marqué
  **(plus étroit)** : aucun serveur ni client de ce texte ne les écrivait,
  et les schémas, qui gardent le `schema` 1 (§ 3.5), les refusent
  désormais.
  - Un cœur sans question ouverte (annexe C, critère 2). Ce que les § 2 à
    § 14 et le § 17 laissaient ouvert est tranché :
    - Le JSON est de l'I-JSON (§ 2.3, `L-2.3-1`) : aucun nom de membre deux
      fois, aucun substitut isolé, aucune marque d'ordre des octets ; des
      entiers entre −(2^53 − 1) et 2^53 − 1, si bien que `size` n'est plus
      « un entier sur 64 bits » **(plus étroit)** ; un document de requête
      qui n'est pas en I-JSON donne `400`.
    - Les instants sont au format de la RFC 3339 en UTC avec `Z`, sans
      décalage **(plus étroit)**, avec une fraction de 1 à 9 chiffres que
      tout lecteur lit ; les dates en `YYYY-MM-DD` (§ 2.3, `L-2.3-2`,
      `L-2.3-3`).
    - Les empreintes hexadécimales sont partout en minuscules, et le
      SHA-256 d'un chemin d'une autre forme donne `404` (§ 2.3, `L-2.3-4`).
    - Les noms se comparent et se cherchent selon la correspondance
      canonique sans casse d'Unicode, et s'écrivent en NFC ; les
      identifiants, codes et valeurs énumérées exactement (§ 2.3,
      `L-2.3-5`, `L-2.3-6`) : `q`, qui « cherche dans les noms » (§ 6.2)
      sans dire ni comment ni dans quoi, garde les apps dont le `name` le
      contient, et les chemins d'un manifeste « identiques à la casse
      près » (§ 8.2) se comparent ainsi.
    - Rien est une page vide (`items` `[]`, `next` `null`), jamais une
      erreur ; un fichier vide a son SHA-256 et donne `416` à toute plage
      (§ 2.3, `L-2.3-7`).
    - Routes et requêtes (§ 2.4) : des chemins exactement tels qu'écrits,
      une `/` finale faisant un autre chemin, aucune redirection d'un
      serveur et aucune suivie par un client (`L-2.4-1`, `L-2.4-2`) ; un
      paramètre donné deux fois donne `400` **(plus étroit)** (`L-2.4-3`) ;
      une valeur vide vaut absence, pour que les modèles qu'écrit ce texte
      (`?platform=&type=`) fonctionnent tels quels (`L-2.4-4`) ; un
      paramètre qu'une route ne connaît pas est ignoré (`L-2.4-5`) ; `HEAD`
      sur chaque route `GET`, sauf l'interrogation d'un appairage et le
      flux d'événements (`L-2.4-6`) ; un document de requête envoyé
      autrement qu'en `application/json` donne `400` (`L-2.4-7`).
    - Listages (§ 6.2) : l'ordre de `name`, `added` et `release` (la date
      de sortie du titre, de la plus récente à la plus ancienne, celles qui
      n'en ont pas en dernier), les ex aequo départagés par `id` octet par
      octet ; `q` de 256 octets au plus ; un `page_size` qui n'est pas un
      entier positif donne `400` (`L-6.2-6`) ; `total` facultatif, exact
      quand il est donné ; `limits.page_size` de 1 à 1000 (§ 4.2).
    - Ce qui manque (§ 6.3, `L-6.3-2`) : `installed` peut être vide,
      `want` contient une ou plusieurs des valeurs `base`, `update` et
      `dlc`, toute autre valeur donnant `400` **(plus étroit)** ; un
      `app_id` inconnu est ignoré, un `app_id` listé deux fois compte pour
      sa version la plus élevée.
    - Changements (§ 6.4) : une app dont le fichier a changé est retirée,
      puis ajoutée sous son nouvel identifiant.
    - Fichiers (§ 6.6) : `If-Range` honoré (`L-6.6-6`), comme le supposait
      l'annexe B.4 ; plusieurs plages peuvent recevoir le fichier entier,
      jamais `multipart/byteranges` (`L-6.6-7`).
    - Titres à la fois (§ 7.2) : un identifiant demandé deux fois reçoit
      une seule réponse ; aucun identifiant donne `400`. Sauvegardes
      (§ 9.1) : de la plus récente à la plus ancienne par titre, l'ordre
      des titres étant celui du serveur ; une sauvegarde sans `kind` se lit
      comme `other`.
    - Plateformes (§ 4.3) : un identifiant connu sur plusieurs plateformes
      donne `400` sans plateforme, désormais avec son identifiant
      (`L-4.3-8`) ; le `Lantern-Platform` d'un client est le SHOULD du § 2
      (`L-2-7`), comme le dit désormais le § 4.3.
    - Appairage et invitations : un code saisi se lit en ignorant la casse,
      les espaces et les tirets, sur la page du serveur et dans une
      invitation (`L-5.2-14`, `L-5.5-4`) ; `interval` vaut de 1 à
      60 secondes. Découverte : « quelques fois par seconde » devient
      10 réponses par seconde au plus à une même adresse (`L-4.1-3`).
    - Mise en cache (§ 14) : un serveur qui envoie un `ETag` répond à un
      `If-None-Match` qui le contient, comparé faiblement, ou à `*`, par
      `304` avec les mêmes `ETag`, `Vary` et `Cache-Control` (`L-14-3`), et
      son étiquette change avec le document que recevrait un appelant
      (`L-14-4`).
    - Erreurs (§ 12) : un paramètre donné deux fois, un corps qui n'est pas
      en I-JSON ; la réponse à un `HEAD` n'a pas de corps.
    - Les `$id` des schémas sont leurs adresses stables,
      `https://lantern.boreale.dev/schemas/v1/<name>.json` (§ 3.2), et les
      instants, dates, entiers et `interval` d'appairage ci-dessus sont
      vérifiés par eux.
  - Demandes (§ 11) : leurs états et transitions dans un tableau, `done` et
    `declined` définitifs (`L-11-3`) ; un administrateur refuse une
    demande, avec une `reason` que lit celui qui l'a faite, ou la marque
    comme satisfaite, par `POST <base>/v1/admin/requests/{id}`, et liste
    celles de tous les comptes par `GET <base>/v1/admin/requests`
    (`L-11-4`, `L-11-5`) ; une demande gagne `updated` et `reason` ;
    l'événement `request` à chaque transition, au compte et à la portée
    `admin`, avec le `user` de la demande (`L-11-6`, § 18.2).
  - Événements (§ 18.1) : les événements qui suivent un jeton de reprise
    arrivent avant le premier battement de cœur du flux, qui dit à un
    client qu'il est à jour (`L-18.1-10`).
  - Événements (§ 18.4) : les interrogations longues qu'un jeton laisse en
    attente sont bornées par `event_streams` aussi, comptées à part de ses flux
    (`L-18.4-4`).
  - Sauvegardes chiffrées (§ 9.4) : l'archive reste identique, octet pour
    octet, à chaque passe d'un envoi, puisque le nonce d'un bloc n'est que son
    indice (`L-9.4-10`, `L-9.4-11`).

  - Miroirs (§ 19.2) : HTTP en clair sur le bouclage aussi, pour les tests,
    comme le permet le § 2.
  - Versions publiées (§ 3.6) : chaque version du texte publiée par une
    étiquette `spec-v<version>`, avec ses fichiers, un zip, leurs sommes
    SHA-256 et des attestations de provenance de build, vérifiées avec
    `gh attestation verify`.
  - Rédactionnel, sans changement d'aucun schéma : les données d'Atlas
    qu'un client peut lire (§ 6.1) ne nomment plus les prix ; Lantern ne
    porte aucune notion de prix ni de promotion.
  - Conformité (§ 17) : la suite lit chaque miroir avec
    `--fetch-mirrors`, remplit les `slots` de téléchargement d'un pair, et
    vérifie ce que tranche le 0.6 ; la route vers la 1.0 dit où en est
    chaque critère, et liste les questions encore ouvertes (annexe C).
- 0.7 (2026-10-30) : les mises à jour différentielles, les clients dans un
  navigateur, et ce que la suite ne pouvait toujours pas vérifier ;
  toujours `/v1/` et le `schema` 1, en tant que brouillon. Chaque route et
  chaque champ du 0.6 restent, avec les ajouts ci-dessous ; une famille
  facultative est nouvelle, déclarée dans `features` : `deltas`. Quatre
  points restreignent ce que peut être un serveur ou un document, chacun
  marqué **(plus étroit)**, comme l'a fait le 0.6 ; un élargit ce que peut
  faire un client, marqué **(plus large)**.
  - Mises à jour différentielles (§ 22, fonctionnalité `deltas`) : un
    fichier découpé en morceaux par `lantern-cdc-1`, un découpeur défini
    par le contenu et décrit à l'octet près (une table gear tirée de
    SHA-256, un masque, un plus petit et un plus grand morceau), de sorte
    que deux versions partagent les morceaux qui n'ont pas changé ; un
    index par fichier, en JSON canonique, chaque morceau par sa taille et
    son SHA-256, nommé par `chunks` sur une app ou un paquet (son `url`, sa
    `size` et son SHA-256) et servi à `<base>/v1/chunks/sha256/{hex}`, ou
    comme fichier d'une bibliothèque statique (§ 21.1) ; un client prend
    dans ses graines les morceaux qu'il détient et lit les autres comme des
    plages du fichier, auprès de son serveur, d'un miroir ou d'un pair,
    vérifie chaque morceau, puis le fichier entier, avant de l'installer,
    et lit le fichier entier quand quelque chose échoue (`L-22.1-1`,
    `L-22.1-2`, `L-22.3-1` à `L-22.3-4`). Ni format de correctif, ni
    travail à chaque requête : l'index est écrit une fois, un morceau est
    une plage. Limites (§ 13) : un index de 8 Mio, 100 000 morceaux,
    16 Mio par morceau. Un modèle de menaces pour elles (§ 16), le niveau
    `+deltas` (§ 17), des vecteurs (`vectors/chunks.json`) et des
    recommandations aux clients (annexe B.13).
  - Navigateurs (§ 2.5) : les réponses CORS qu'un serveur donne aux
    origines qu'autorise son propriétaire, erreurs et requêtes
    préliminaires comprises, les en-têtes de requête qu'il nomme et les
    en-têtes de réponse qu'il expose (`L-2.5-1` à `L-2.5-5`) ; aucun
    identifiant dans un cookie, jamais `Access-Control-Allow-Credentials`.
    Le profil `web` (annexe A.7) : un client dans un navigateur n'installe
    rien et est servi en HTTPS, n'atteint que les serveurs auxquels son
    navigateur fait confiance, puisqu'il ne peut pas épingler une clé,
    garde une clé WebCrypto non extractible dans IndexedDB, lit une
    bibliothèque statique avec des requêtes simples, et vérifie ce qu'il
    remet à son utilisateur (`L-A.7-2` à `L-A.7-6`). Un serveur ne sert
    rien de la plateforme `web` et ne la liste pas **(plus étroit)**
    (`L-A.7-1`) : jusqu'au 0.6, `web` était une plateforme ouverte, dont un
    serveur pouvait servir des apps. Un client dans un navigateur n'est
    tenu ni à `User-Agent`, qu'écrit son navigateur, ni à
    `Lantern-Platform` (`L-2-5`, `L-2-7`) **(plus large)**. Les plateformes
    ouvertes deviennent l'annexe A.8. Recommandations aux clients B.14. Les
    deux questions ouvertes de l'annexe C au-delà des profils sont
    tranchées.
  - JSON canonique (§ 2.3) : celui de la RFC 8785, les nombres tels que
    les écrit ECMAScript, les membres triés par unités de code UTF-16, là
    où la règle de fusion de la synchronisation disait « clés triées » sans
    dire comment, et rien des nombres **(plus étroit)** ; à `updated` égal
    et à JSON canonique égal, le serveur garde son propre élément
    (§ 20.4). Vecteurs : `vectors/canonical-json.json`, et des nombres dans
    `vectors/sync-merge.json`.
  - Appairage (§ 5.2) : un serveur compte `interval` à partir de la
    dernière interrogation à laquelle il a répondu, jamais d'une qu'il a
    refusée par `429`, et son `Retry-After` est le temps restant, pour
    qu'un client qui interroge un peu trop vite ne soit pas exclu pour de
    bon **(plus étroit)** (`L-5.2-15`).
  - Bibliothèques statiques (§ 21.3) : un client cherche la poignée de
    main d'un serveur au `/.well-known/lantern` de l'origine d'abord, puis
    `lantern.json` à l'adresse, en passant sur ce qu'il ne sait pas lire,
    et ne prend jamais une poignée de main statique au
    `/.well-known/lantern` pour la racine d'une bibliothèque (`L-21.3-3`) ;
    en HTTP, les fichiers portent `Access-Control-Allow-Origin: *`
    (`L-21.3-4`) ; les index de morceaux des fichiers (§ 21.1).
  - Envois reprenables (§ 9.3) : `HEAD` sur un envoi donne aussi
    `Lantern-Chunk-Size`, son `chunk_size`, pour qu'un client qui reprend
    après un redémarrage, et n'a gardé que l'adresse de l'envoi, envoie des
    morceaux que le serveur accepte **(plus étroit)** (`L-9.3-3`).
  - Limites (§ 13) : le `text` d'un lot de codes de triche, écrit par le
    § 10, est la seule chaîne au-delà de 4 Kio : 1 Mio, la limite propre au
    lot, comme le disait le § 10.
  - Conformité (§ 17) : `--origin` vérifie les réponses d'un serveur ou
    d'une bibliothèque statique à une page de cette origine ; la suite ne
    demande `zstd` que quand son Python sait le lire, et vérifie les images
    du serveur de référence sur sa propre origine (§ 7.1).
- 0.8 (2026-11-01) : un guide de lecture, un glossaire et une liste de
  contrôle, et l'état de chaque partie ; rien d'autre. Aucune route,
  aucun champ, aucun code ni aucune exigence ne change, et la suite, le
  serveur de référence et `openapi.yaml` ne changent que de version.
  - Annexe D (nouvelle, non normative) : par où commencer selon ce qu'on
    écrit (D.1), un glossaire (D.2) et une liste de contrôle des
    exigences qui protègent un client et un serveur, par leurs
    identifiants (D.3).
  - Annexe C : l'état de chaque partie du texte à ce brouillon.
- 0.9 (2026-11-04) : des paquets qu'un appareil ne peut peut-être pas utiliser,
  et des variantes d'un même jeu. Des ajouts seulement : `schema` reste 1.
  - `requires` sur une app (§ 6.1) : des jetons en minuscules, définis par le
    profil, pour ce que l'appareil doit fournir ; un client n'installe pas une
    app dont il ne connaît pas le `format` ou le jeton, ou qu'il ne peut pas
    satisfaire (`L-6.1-3`, `L-6.1-4`). L'annexe A.1 liste les quatre jetons de
    la Switch, et dit que les extensions NCZ de `nsz` et `xcz` sont des
    `requires`, non de nouveaux formats.
  - `includes` sur une app (§ 6.1) : des versions du même jeu que le paquet
    contient déjà ; le serveur les compte comme installées dans ce qui manque
    (`L-6.3-4`) et un client n'installe aucune mise à jour qu'une app
    installée inclut (`L-6.1-5`).
  - Variantes (§ 6.1) : des apps peuvent partager `app_id` et `version_code`
    quand elles diffèrent par `format` ou `requires` ; l'annexe B.15 dit
    comment un client peut choisir.
  - Filtre `format` sur `/v1/apps` (§ 6.2, `L-6.2-7`) ; `formats` et
    `satisfies` dans la requête de `/v1/apps/missing` (§ 6.3, `L-6.3-1`,
    `L-6.3-2`, `L-6.3-3`) : un serveur qui les reçoit écarte ce que
    l'appareil ne peut pas installer, et un serveur qui ne les reçoit pas
    donne toutes les variantes.
  - Vecteurs : `vectors/app-requires.json`. `conformance/checks_v09.py`, dans
    la suite, vérifie chaque nouvelle exigence auprès d'un serveur qui liste
    de telles apps, et nomme les règles de client qu'elle ne peut pas voir.
- 0.10 (2026-11-04) : les RFC sur lesquelles le texte s'appuie, nommées et
  listées ; rien d'autre. Aucune route, aucun champ, aucun code ni aucune
  exigence ne change, et la suite, le serveur de référence et `openapi.yaml`
  ne changent que de version.
  - Citées là où elles s'appliquent : la RFC 3629 et la RFC 8259 (§ 2), la
    RFC 8446, la RFC 9325 et la RFC 8996 pour TLS (§ 2), la RFC 8615 pour
    `/.well-known/lantern` (§ 4.2), la RFC 8288 pour `Link` (§ 3.4), la
    RFC 9651 pour les Structured Field Values des signatures (§ 5.4), la
    RFC 6585 pour `429` (§ 12) et la RFC 9111 pour la mise en cache (§ 14).
  - Annexe E (nouvelle, non normative) : les documents sur lesquels le texte
    s'appuie et pour quoi, les travaux voisins (RFC 9449) et les noms
    enregistrés.
- 0.11 (2026-11-05) : ce que les RFC demandent à un serveur et à un client,
  repris ; des ajouts seulement. L'annexe E ne dit plus qu'un enregistrement
  de `lantern` est demandé : il n'y en a aucun.
  - TLS 1.2 au moins, des deux côtés (§ 2, `L-2-9`, `L-2-10`, RFC 8996) ;
    `Strict-Transport-Security` pour un serveur que des navigateurs atteignent
    depuis internet, en recommandation (§ 2, `L-2-11`, RFC 6797) ; HTTP/3
    nommé à côté de HTTP/1.1 et de HTTP/2 (§ 2).
  - `uid` est un UUID aléatoire de version 4 ou 7, en minuscules, jamais tiré
    d'une adresse matérielle (§ 4.2, `L-4.2-9`, RFC 9562).
  - Ce qu'une adresse nomme par son SHA-256 est servi avec une longue durée de
    vie et `immutable`, en recommandation (§ 14, `L-14-5`, RFC 8246). Le
    serveur de référence le fait pour ses index de morceaux, comme il le
    faisait pour ses images.
  - Annexe E : les RFC 9114, 6797, 9562 et 8246 ; l'E.3 dit que rien n'est
    enregistré.
  - La suite vérifie les quatre règles qu'un serveur montre
    (`conformance/checks_v11.py`).
- À venir (pas encore numéroté) : se préparer au post-quantique, des ajouts
  seulement : `schema` reste à 1.
  - Transport (§ 2, `L-2-12`) : les bibliothèques TLS ne sont pas réglées de
    façon à rendre impossible un échange de clés hybride (`X25519MLKEM768`) ;
    une clé épinglée n'est pas un échange secret.
  - Signatures (§ 5.4, `L-5.4-13` à `L-5.4-16`) : un registre des valeurs
    d'`alg`, `ed25519` la seule, ouvert à un algorithme de signature
    ultérieur ; un `alg` inconnu est refusé, jamais deviné. La suite vérifie
    l'appairage.
- À venir (pas encore numéroté), pairs : un pair voit son certificat épinglé.
  Des ajouts seulement : `schema` reste à 1.
  - Un pair qui parle HTTPS annonce `spki`, le SHA-256 de la clé de son
    certificat, dans sa réponse de découverte et son enregistrement DNS-SD
    (§ 19.5, `L-19.5-3`).
  - Un client l'épingle par `uid` de pair (§ 19.6, `L-19.6-1` à `L-19.6-9`)
    et, pour un pair sans empreinte, un certificat changé, une rétrogradation ou
    un pair en HTTP en clair, le dit à son utilisateur et propose de se fier une
    fois, d'épingler ou de refuser, sans jamais se connecter en silence.
    Vecteurs : `vectors/peer-pinning.json`.
  - L'identité d'un pair en DNS-SD : l'épinglage se fait par `uid`, et
    l'enregistrement TXT n'en donnait aucun, si bien qu'un épinglage tenu pour un
    nom d'instance aurait valu pour n'importe quel pair prenant ce nom. Un pair
    qui s'annonce donne `uid` dans son enregistrement TXT (§ 19.5,
    `L-19.5-4`) ; un client tire l'`uid` de là ou d'une réponse, jamais du nom
    d'instance, de `name` ni d'une adresse (`L-19.5-5`) ; un pair sans `uid`
    n'est pas épinglé et fait l'objet d'une demande à chaque fois, sans choix
    d'épingler (`L-19.5-6`, `L-19.6-10`). Vecteurs : `vectors/peer-pinning.json`,
    `identity`.
- À venir (pas encore numéroté) : la version du système que demande un paquet.
  Des ajouts seulement : `schema` reste à 1.
  - `min_system` sur une app (§ 6.1) : `{"version", "exact"}`, un avertissement
    qui vient avant le téléchargement. C'est un champ et non un jeton
    `requires`, pour qu'un client qui le précède, qui refuse une app ayant un
    jeton qu'il ne connaît pas (`L-6.1-4`), installe quand même le jeu. Un
    serveur ne le donne jamais comme jeton et ne donne `exact: true` que pour une
    version que le paquet énonce (`L-6.1-6`, `L-6.1-7`) ; un client avertit
    quand l'appareil est en dessous, peut refuser sur `exact` seulement et jamais
    sur un plancher (`L-6.1-8`, `L-6.1-9`).
  - Annexe A.1 : d'où vient le numéro de la Switch (`RequiredSystemVersion`) et
    comment il est empaqueté. Vecteurs : `vectors/min-system.json`.
- À venir (pas encore numéroté) : un paquet qu'un lanceur lance depuis la carte
  SD, pour la Switch. Des ajouts seulement : `schema` reste à 1.
  - Le format `nup` et le jeton `requires: sd-launcher` (annexe A.1) : le paquet
    est déposé sous `/Games/`, jamais installé. Un serveur donne le jeton à
    chaque `nup` (`L-A.1-1`) ; un client ne l'écrit que là, par un fichier
    temporaire, en parties de moins de 4 Gio sur FAT32, et ne remplace une version
    plus ancienne qu'une fois la nouvelle vérifiée (`L-A.1-2` à `L-A.1-5`).
  - `includes` dit ce que contient un `nup`. Aucune nouvelle plateforme : un
    `nup` est une app `switch`, et les jeux Switch 2 utilisent les mêmes
    identifiants.
  - Vecteurs : `vectors/app-requires.json`, `vectors/nup-placement.json` (les
    noms et les parties).
- À venir (pas encore numéroté) : la suspension (§ 5.11). `schema` reste à 1.
  - `account.suspension` dans la poignée de main et dans l'API d'administration : ce qui est suspendu, pourquoi,
    jusqu'à quand.
  - Un accès suspendu peut garder ses messages, et rien d'autre (`L-5.11-8` à `L-5.11-10`) ; auparavant, toutes les
    fonctionnalités étaient à 0.
  - Un client garde sa clé d'appareil par serveur, même après s'être déconnecté, et la renvoie (`L-5.4-17`,
    `L-5.4-18`) ; `L-5.8-8` ne l'efface plus. Un serveur n'appaire aucune clé d'un appareil suspendu (`L-5.11-11`).
- À venir (pas encore numéroté) : qui fait tourner un serveur, et son propre
  compte. Des ajouts seulement : `schema` reste à 1.
  - `about` dans la poignée de main (§ 4.2, `L-4.2-11` à `L-4.2-17`) : le
    fournisseur, le texte, l'icône, le site web et la page de compte du serveur,
    lisibles sans jeton ; une icône est un petit PNG ou JPEG qu'un client vérifie
    avant de le décoder. Vecteurs : `vectors/server-icon.json`.
  - La famille `account` (§ 5.8) et sa portée : le compte et son appareil, la
    déconnexion (y compris pour l'appareil d'un compte gelé), le renommage de
    l'appareil, les appareils du compte, et son activité, gardée
    `limits.activity_days` et effacée à la demande. Niveau `+account` (§ 17).
  - Appairage (§ 5.2) : un serveur ignore les portées qu'il ne connaît pas
    (`L-5.2-16`), si bien qu'en demander une nouvelle ne casse jamais un
    appairage ; `app`, le nom et la version du client, qui n'accorde rien
    (`L-5.2-18`). Un lecteur ignore une portée qu'il ne connaît pas
    (`L-4.2-10`).
  - `app` et `last_used` dans les appareils du § 5.7, `app` dans ses
    appairages ; supprimer un compte efface son activité (`L-5.7-7`).
  - Un client plus ancien ignore tout cela. Avec un serveur plus ancien,
    `features.account` est absent : un client cache les écrans du compte, et sa
    déconnexion est locale, ce qu'il dit (`L-5.8-9`).
- À venir (pas encore numéroté) : les messages, et la console pour laquelle un
  paquet est fait. Des ajouts seulement : `schema` reste à 1.
  - La famille `messages` (§ 5.9) et sa portée : une conversation entre un compte
    et les administrateurs du serveur, et des annonces ; du texte brut, de
    `limits.message_size` octets au plus ; un `client_id` qui empêche qu'un
    message soit écrit deux fois ; ce qui est lu, le retrait, combien et combien
    de temps (`L-5.9-1` à `L-5.9-23`). `GET` et `POST /v1/admin/messages`
    (§ 5.7), l'événement `message` (§ 18.2, `L-18.2-3`), `totals.messages` et
    `totals.unread` (§ 5.8). Supprimer un compte efface ses messages
    (`L-5.7-7`). Niveau `+messages` (§ 17), conseils en annexe B.16.
  - `consoles` sur une app (§ 6.1, `L-6.1-10` à `L-6.1-15`) et sur le paquet
    d'un homebrew (§ 8.2, `L-8.2-10`) : les consoles pour lesquelles il est fait,
    données seulement quand le paquet l'énonce ; absent, on ne sait pas. Ce
    n'est pas `arch`, dont l'absence veut dire partout, et qu'une plateforme à
    une seule architecture interdit (`L-8.2-9`). L'annexe A.1 dit où les paquets
    de la Switch l'énoncent. Vecteurs : `vectors/consoles.json`.
  - `console_packages` sur un homebrew (§ 8.2, `L-8.2-11` à `L-8.2-13`) : le
    même build pour d'autres consoles. Ce n'est pas `packages`, que les clients
    qui le précèdent refusent sur la Switch.
  - Un client plus ancien ignore tout cela et installe `package` comme avant.
    Avec un serveur plus ancien, `features.messages` est absent : un client cache
    l'écran.
- À venir (pas encore numéroté) : les sauvegardes propres d'une app. Des ajouts
  seulement : `schema` reste à 1.
  - La famille `app_backups` (§ 9.5) et sa portée : ce qu'un homebrew garde de
    son utilisateur, chiffré sur l'appareil et jamais en clair, avec la clé de
    sauvegarde et la phrase de récupération du § 9.4, sous le schéma
    `lantern-app-e2e-1`, dont la clé d'enveloppe est propre au homebrew
    (`L-9.5-1` à `L-9.5-23`). À 0 tant que le propriétaire du serveur ne
    l'active pas, qui peut aussi la fermer aux nouvelles sauvegardes pendant que
    celles qu'il a sont encore lues et effacées. Vecteurs :
    `vectors/app-backups.json`.
  - `limits.app_backup_size`, `limits.app_backups_kept` et
    `limits.app_backups_new` (§ 4.2), `totals.app_backups` (§ 5.8). Supprimer un
    compte les efface (`L-5.7-7`). Niveau `+app_backups` (§ 17), conseils en
    annexe B.17.
  - `lantern-save-e2e-1` et les sauvegardes de jeux ne changent pas. Un client
    plus ancien ignore tout cela ; avec un serveur plus ancien,
    `features.app_backups` est absent : un client cache la fonction et n'envoie
    rien.
- À venir (pas encore numéroté) : la télémétrie. Des ajouts seulement : `schema`
  reste à 1.
  - La famille `telemetry` (§ 5.10) : ce qu'une console dit d'elle-même à un
    serveur, pour que le serveur le lise : son système, ses jeux, ses homebrews
    et les minutes jouées par semaine, un document par console et par app,
    remplacé à chaque fois. Le serveur dit dans la poignée de main quelles
    sections il veut et ce qu'il en fait (`telemetry`), et rien ne part avant
    qu'une personne ait accepté chacun (`L-5.10-1` à `L-5.10-42`). Ce qu'elle
    arrête est effacé, et un `consent` tiré à chaque accord empêche une console
    endormie de le remettre. `history`, un accord à part, garde ce qui a changé.
    Vecteurs : `vectors/telemetry.json`.
  - Aucune nouvelle portée : il faut `account` (§ 5.8), si bien qu'une console
    déjà appairée avec elle n'a pas à s'appairer de nouveau.
  - `limits.telemetry_size`, `limits.telemetry_days` et
    `limits.telemetry_history_days` (§ 4.2), ce dernier absent quand un
    historique n'a pas de limite ; `totals.telemetry` (§ 5.8). La déconnexion, la
    révocation d'un appareil et la suppression d'un compte (`L-5.7-7`)
    l'effacent. Niveau `+telemetry` (§ 17), conseils en annexe B.18, les mots de
    la Switch en annexe A.1.
  - Un client plus ancien ignore tout cela. Avec un serveur plus ancien,
    `features.telemetry` est absent : un client ne montre rien et n'envoie rien.
- À venir (pas encore numéroté) : la télémétrie sans aucun usage restant, une
  précision : `schema` reste à 1.
  - Une entrée dont le serveur ne fait plus aucun des usages est donnée avec
    `uses` vide, dans l'entrée et dans son document (`L-5.10-43`).
    `telemetry-entry.json` refusait cette réponse, que le § 5.10 demandait déjà ;
    il l'accepte désormais, et `telemetry.json`, ce qu'envoie un client, veut
    toujours un usage. Aucune réponse ne change : un client qui lit `uses` comme
    une liste n'a rien à faire. La suite lit une telle entrée
    (`telemetry.list`).
  - `history_days` n'a pas de borne supérieure : un serveur accepte plus de jours
    que n'en contient son calendrier. La suite en envoie autant qu'un nombre JSON
    en contient exactement (`telemetry.history`). Vecteurs : `documents` et
    `entries` de `vectors/telemetry.json`.
- À venir (pas encore numéroté) : les événements sous un plafond de
  classification, une précision : `schema` reste à 1.
  - `L-18.2-1` tenait déjà les événements d'un jeton dans les limites de son
    plafond, tandis que `L-11-6` envoyait chaque `request` au compte et à la
    portée `admin`. Le plafond l'emporte : un `request` ou un `save` d'un titre
    qu'il cache n'est pas envoyé (§ 5.6, § 11, § 18.2). Le listage du § 11 ne
    change pas. La suite le vérifie (`events.rating-cap`).
- À venir (pas encore numéroté) : des messages plus riches. Des ajouts
  seulement : `schema` reste à 1.
  - Le message d'un administrateur (§ 5.9) peut avoir un niveau `quiet`, un
    `display` (de la liste à une affiche, le client décidant), son texte en blocs
    (`rich`, dont le texte brut est `body`), une image que sert le serveur, et
    jusqu'à 3 boutons d'une liste fermée, dont une réponse (`L-5.9-24` à
    `L-5.9-47`). Chacun est annoncé dans `limits` (`message_levels`,
    `message_displays`, `message_rich`, `message_image`, `message_actions`), et
    désactivé là où il ne l'est pas. `L-5.9-11`, `L-5.9-20`, `L-5.9-22` et
    `L-5.9-23` en parlent aussi.
  - `targeted` et `targets` : un message choisi par la télémétrie le dit et mène
    à l'arrêter. L'usage `messages` (§ 5.10) en est l'accord (`L-5.9-48` à
    `L-5.9-51`).
  - Vues : `seen` dans `POST /v1/messages/read`, dont `up_to` peut alors être
    absent, seulement pour un compte qui a posé `views` avec `PATCH /v1/account`
    (§ 5.8), là où le serveur a `limits.message_views` ; arrêter les efface
    (`L-5.9-52` à `L-5.9-59`).
  - Routes : `PUT /v1/messages/{id}/answer`, `GET /v1/messages/images/{sha256}`,
    `GET /v1/admin/messages/{id}/recipients`,
    `PUT /v1/admin/messages/images/{sha256}`. `unread_quiet` à côté d'`unread`,
    et `level` dans l'événement `message` (§ 18.2). Aucune nouvelle portée.
    Conseils en annexes B.16 et B.18. Vecteurs : `vectors/messages.json`.
  - Un client plus ancien ignore tout cela, affiche `body` en entier et lit
    `quiet` comme `info`. Un serveur plus ancien n'annonce rien de tout cela :
    une application d'administration envoie alors un texte simple, et un client
    ne demande aucune vue.
- À venir (pas encore numéroté) : les classements. Des ajouts seulement :
  `schema` reste à 1.
  - L'usage `rankings` de la télémétrie (§ 5.10) : les jeux les plus joués, en
    hausse, les plus installés et les plus téléchargés parmi les comptes qui ont
    accepté, dans des listes que voit chaque compte du serveur (`L-5.10-44` à
    `L-5.10-58`). Il se suffit à lui-même, sans `view` ni `statistics`, et alors
    seuls `play` et `apps` quittent la console. `downloads` peut s'y ajouter.
  - `limits.rankings_accounts` (§ 4.2) : de combien de comptes un jeu a besoin,
    que le propriétaire du serveur choisit à partir de 1 ; `rankings_accounts`
    d'un document dit le nombre qu'on a dit à son utilisateur, et un nombre
    inférieur est redemandé.
  - `kind`, `period` et `calculated` d'une section, et son ordre (§ 6.5,
    `L-6.5-1` à `L-6.5-3`). Le niveau `+telemetry` (§ 17) les couvre. Conseils en
    annexe B.18. Vecteurs : `plans`, `documents` et `rankings` de
    `vectors/telemetry.json`.
  - Un client plus ancien ne connaît pas l'usage, si bien qu'il ne l'accepte pas
    et n'est pas compté, et montre un classement comme un rayon avec son titre.
    Un serveur plus ancien n'offre pas un tel usage : un client ne demande rien.
- À venir (pas encore numéroté) : des miroirs qui demandent une autorisation, et des
  fichiers vérifiés à mesure qu'ils arrivent. Des ajouts seulement : `schema` reste
  à 1. Un point élargit ce que peut faire un client, marqué **(plus large)**.
  - `sources` dans la réponse d'autorisation (§ 19.3, § 19.7) : les miroirs qui servent
    ce fichier à son détenteur, dans l'ordre où les essayer, chacun avec son adresse et,
    pour un certificat qu'aucune autorité ne garantit, son `spki` (`L-19.7-1` à
    `L-19.7-22`). Le client leur envoie l'autorisation et rien d'autre, ne suit aucune
    redirection, vérifie tout ce qu'ils donnent, et se rabat sur son serveur. `mirrors`
    (§ 19.2), ouvert à quiconque connaît l'adresse, ne change pas. Vecteurs :
    `vectors/sources.json`.
    L'ordre est le conseil du serveur, et `load` dit à quel point chacun est occupé : un
    client peut mesurer les trois premiers et en prendre un deux fois plus rapide
    (`L-19.7-19` à `L-19.7-22`).
    Un miroir peut ne détenir qu'une partie de la bibliothèque, qui change : un `404`
    envoie le client ailleurs, et n'est pas un mensonge.
  - `lantern-fixed-1` (§ 22.4, `L-22.4-1`) : des morceaux d'une seule taille, faits
    pendant le calcul de l'empreinte du fichier. Vecteurs : `fixed` de
    `vectors/chunks.json`.
  - **(plus large)** Un client peut installer un fichier à mesure qu'il le lit, de
    n'importe quelle source, quand il a l'index du serveur : chaque morceau vérifié avant
    qu'un seul de ses octets serve, le fichier entier avant que l'installation soit
    définitive (§ 22.5, `L-22.5-1` à `L-22.5-4` ; `L-6.6-5`, `L-19.1-1` et `L-22.3-2` en
    parlent).
  - Annexe B.2 : attendre parce que le serveur le demande n'est pas un échec.
    Annexe B.19 : prendre des fichiers sur des miroirs.
  - Un client plus ancien ignore `sources`, lit un index par `lantern-fixed-1` comme
    absent, et prend chaque fichier entier sur son serveur, qui le sert toujours. Un
    serveur plus ancien ne donne pas de `sources` : un client fait de même.
- À venir (pas encore numéroté) : dire ce qui ralentit un téléchargement. Des ajouts
  seulement : `schema` reste à 1.
  - L'en-tête `Lantern-Pace` (§ 6.7), sur la réponse d'un fichier : le serveur limite,
    est occupé, ou va chercher les octets à un endroit plus lent (`L-6.7-1` à
    `L-6.7-8`). Une limite posée sur un compte n'est dite qu'à ce compte. Un serveur qui
    laisse des pages d'autres origines le lire expose aussi l'en-tête (§ 2.5).
  - La section `transfers` de la télémétrie (§ 5.10) : par liaison et par stockage,
    combien de téléchargements, leur débit habituel et ce qui les a ralentis
    (`L-5.10-59` à `L-5.10-64`). Elle ne nomme ni jeu, ni réseau, ni jour, aucun
    historique ne la contient, et un client la demande avant de l'envoyer, comme toute
    section qui s'ajoute.
  - Conseils en annexe B.18 et B.20, les mots de la Switch en annexe A.1. Vecteurs :
    `vectors/transfers.json`.
  - Un client plus ancien ignore l'en-tête, et ne connaît ni n'envoie la section. Un
    serveur plus ancien n'envoie pas l'en-tête et ne demande pas la section : un client
    dit alors ce qu'il voit de son propre côté.
- À venir (pas encore numéroté) : la maintenance. Des ajouts seulement : `schema` reste à 1.
  - `maintenance` dans la poignée de main (§ 4.4, `L-4.4-1` à `L-4.4-18`) : prévue ou en cours,
    ses heures, quelques mots, ce qui reste ouvert et quand redemander. La poignée de main
    continue de répondre ; les autres routes donnent `503` avec le nouveau code `maintenance`,
    dont le document contient le même objet (§ 12). `unavailable` reste pour une analyse ou un
    court arrêt.
  - L'événement `maintenance` (§ 18.2, `L-18.2-4`), que reçoit chaque flux, sans les mots.
  - `retry`, tiré pour chaque réponse, étale le retour de beaucoup d'appareils. `L-4.2-1` le
    laisse hors de ce qui est le même aux deux adresses de la poignée de main.
  - Conseils en annexe B.21, B.2 et B.5. Vecteurs : `vectors/maintenance.json`.
  - Un client plus ancien ignore le champ et l'événement, et lit le code par son statut : un
    `503` avec `Retry-After`. Un serveur plus ancien ne dit rien avant de s'arrêter, et un client
    lit son `503` comme avant.
- À venir (pas encore numéroté) : un fichier chez plusieurs serveurs. Des ajouts seulement :
  `schema` reste à 1, et rien de nouveau n'est demandé à un serveur. Un point élargit ce que
  peut faire un client, marqué **(plus large)**.
  - § 22.6 (`L-22.6-1` à `L-22.6-16`) : quand un client peut prendre un même fichier à deux
    serveurs qui ne savent rien l'un de l'autre, d'après le même SHA-256, la même taille et un
    seul index ; ce qu'il fait d'un morceau faux ; que chaque serveur ne reçoit que ses propres
    identifiants et n'apprend jamais l'existence d'un autre ; que les limites de chacun valent
    pour lui seul.
  - **(plus large)** `L-22.5-3` : un client qui installe un fichier à mesure qu'il le lit peut
    finir en vérifiant chaque contenu installé contre l'empreinte que donne le paquet, au lieu
    du fichier entier, là où le profil de la plateforme dit laquelle (annexe A.1 pour la
    Switch) : il peut alors lire dans le désordre, et laisser de côté ce que l'appareil a.
  - `L-22.4-2` : des morceaux de 4 Mio pour chaque fichier découpé par `lantern-fixed-1`, pour
    que deux serveurs donnent le même index.
  - Le `--second` de la suite compare deux serveurs. Conseils en annexe B.5. Vecteurs :
    `vectors/several-servers.json`.
  - Un client plus ancien prend chaque fichier à un seul serveur, comme avant. Avec un serveur
    plus ancien, qui ne donne pas de `chunks`, un client prend le fichier à un serveur à la fois.
- À venir (pas encore numéroté) : un jeu laissé à une console, et des liens depuis un site web.
  Des ajouts seulement : `schema` reste à 1.
  - La famille `pickups` (§ 23) et sa portée : un jeu choisi sur un téléphone ou sur la page du
    serveur attend l'une des consoles du compte, ou toutes, qui le trouve à son prochain passage.
    La console demande, sauf si son utilisateur en a choisi autrement là, et dit ce qu'il est
    devenu (`L-23-1` à `L-23.4-6`). `limits.pickup_days`, `limits.pickups_per_console` et
    `limits.pickups_per_account` (§ 4.2) ; l'événement `pickup` (§ 18.2). Supprimer un compte les
    efface (`L-5.7-7`). Niveau `+pickups` (§ 17), conseils en annexe B.22. Vecteurs :
    `vectors/pickups.json`.
  - Deux pages pour un navigateur (§ 24), nommées dans `pages` de la poignée de main
    (`L-4.2-18`) : `/.well-known/lantern-title`, la page d'un jeu, qui ne change rien en étant
    ouverte, et `/.well-known/lantern-share`, par laquelle une personne envoie la liste de ses
    jeux à un site web que permet le propriétaire du serveur, par `postMessage`, sans jeton
    (`L-24.1-1` à `L-24.3-8`). Conseils en annexe B.23. Vecteurs : `vectors/links.json`.
  - Un client plus ancien ignore tout cela, et ne reçoit aucun retrait, puisqu'il n'a jamais dit
    qu'il en accepte. Avec un serveur plus ancien, `features.pickups` est absent, et les pages
    répondent `404` : un client cache la fonction, et le lien d'un site ne mène nulle part.
- À venir (pas encore numéroté) : attendre son tour. Des ajouts seulement : `schema` reste à 1.
  - La famille `queue` (§ 25), dans la portée `library` : un serveur qui ne peut pas servir tout
    le monde à une bonne vitesse fait attendre certains appareils, dit à chacun sa place et à peu
    près dans combien de temps, et lui envoie son fichier quand vient son tour (`L-25-1` à
    `L-25.5-8`). Le nouveau code `queued`, un `503` avec le membre `queue` (§ 12) ; `GET` et
    `DELETE <base>/v1/queue` ; `PUT <base>/v1/queue/pass`, par lequel un compte passe en premier
    quelques fois ; l'événement `turn` (§ 18.2).
  - Seul un client qui envoie `Lantern-Queue: ?1` reçoit `queued`. Un serveur qui laisse des pages
    d'autres origines le lire les laisse envoyer l'en-tête (§ 2.5).
  - Conseils en annexes B.24 et B.2. Vecteurs : `vectors/queue.json`.
  - Un client plus ancien n'envoie pas l'en-tête, et reçoit ses octets, plus lentement tant que la
    file est ouverte. Avec un serveur plus ancien, `features.queue` est absent, l'en-tête est
    ignoré, et personne n'attend.
- À venir (pas encore numéroté) : les compagnons d'un serveur. Des ajouts seulement : `schema`
  reste à 1.
  - La famille `companions` (§ 26), dans la portée `library` : un serveur nomme à ses appareils
    appairés les autres serveurs qu'a choisis son propriétaire, `GET <base>/v1/companions`, et
    donne à chacun qui la demande une invitation de leur part,
    `POST <base>/v1/companions/{uid}/invitation`, pour un appareil, une heure au plus, sans plus
    de portées qu'il n'en a et sous le même plafond de classification (`L-26-1` à `L-26.3-10`).
    Son utilisateur dit oui une fois ; la console a ensuite les deux, comme le dit le § 22.6.
  - Un serveur qui a déménagé est retrouvé par ses compagnons, à son `uid` et à sa clé épinglée
    (`L-26.3-9`).
  - Ni annuaire de serveurs, ni liste que n'importe qui puisse lire. Conseils en annexe B.25.
    Vecteurs : `vectors/companions.json`.
  - Un client plus ancien ignore tout cela. Avec un serveur plus ancien, `features.companions` est
    absent : un second serveur s'ajoute à la main, comme avant. Le compagnon lui-même n'a besoin de
    rien de nouveau : il donne une invitation du § 5.5.
- Suivant (pas encore numéroté) : continuer quand le serveur est absent. Des ajouts seulement : `schema`
  reste à 1.
  - La famille `offline` (§ 27), dans la portée `library` et à côté de `peers` : un serveur signe d'avance,
    pour un appareil dont une clé lie le jeton, un laissez-passer pour les fichiers qu'il peut lire, valable
    quelques jours (`L-27-1` à `L-27.7-1`). `GET <base>/v1/offline`, `/offline/files/{root}` et
    `/offline/withdrawn` ; `PUT` et `DELETE <base>/v1/offline/card` ; l'`offline` de la poignée de main.
  - Un miroir ou un pair sert un fichier sur `Lantern-Permit`, `Lantern-Proof`, `Lantern-Holder` et une
    signature de la clé de l'appareil, une fois qu'il les a vérifiés, ainsi que ce qu'a retiré le serveur. Une
    console qui partage montre une carte qu'a signée son serveur, et un client s'en sert alors sans demander à
    son utilisateur (§ 27.5, § 19.6).
  - Un index de morceaux peut venir d'un miroir ou d'un pair, vérifié comme avant (§ 27.4).
  - La clé des autorisations signe aussi tout ceci, chaque déclaration avec son propre `purpose` (`L-19.3-3`
    s'en trouve élargie).
  - Ce que vaut un droit retiré tant que le serveur est absent : § 27.7. Conseils en annexe B.26. Vecteurs :
    `vectors/offline.json`.
  - Un client plus ancien ne demande rien de tout cela. Avec un serveur plus ancien, `features.offline` est
    absent ; un miroir ou un pair plus ancien répond `403` à un laissez-passer, et n'a pas de carte.
- À venir (pas encore numéroté) : un lien entre deux appareils. Des ajouts seulement : `schema` reste à 1, et
  aucune route n'est nouvelle.
  - Deux consoles jointes par un lien radio à elles, sans routeur (§ 19.8) : un pair y sert comme ailleurs, en
    HTTPS seulement, et un client ne parle pas HTTP en clair à une adresse de `169.254.0.0/16` (`L-19.8-1`,
    `L-19.8-2`).
  - Un lien s'ouvre quand son utilisateur le demande, sur chaque appareil, jamais là où la plateforme restreint
    la communication, ne laisse entrer qu'un appareil, en dit peu par radio et se ferme tout seul (`L-19.8-3` à
    `L-19.8-6`). Une première rencontre s'y compare sur les deux écrans ; une carte n'en a pas besoin
    (`L-19.8-7`).
  - Vecteurs : `vectors/peer-links.json`.
  - Un client plus ancien n'y cherche jamais. Un pair plus ancien qui parle HTTP en clair sur un tel lien est
    refusé par un client de cette version.
- À venir (pas encore numéroté) : la parole de l'éditeur sur la console d'un homebrew. Ajouts
  seulement : `schema` reste à 1.
  - Un serveur peut donner au paquet d'un homebrew les consoles pour lesquelles son éditeur
    liste ce fichier, quand aucun programme du paquet n'en énonce (§ 8.2, `L-8.2-14`), et un
    client peut lister à part ce qui n'a aucun paquet pour sa console (`L-8.2-15`).
- À venir (pas encore numéroté) : les Switch 2 Editions, pour la Switch. `schema` reste à 1.
  - Annexe A.1 : l'identifiant de programme d'une édition (`04…001`) est un jeu `base` sous le `title_id` du jeu
    de la première Switch (`L-A.1-6`), alors qu'il se lisait comme un contenu additionnel d'un jeu qui n'existe
    pas. Vecteurs : `vectors/switch-ids.json`.
  - Le schéma d'une app est élargi : l'`app_id` d'une app `base` peut être celui d'une édition.
  - Un client plus ancien liste une telle app comme une autre.
- À venir (pas encore numéroté) : une fiche de jeu plus complète. Ajouts seulement : `schema` reste à 1.
  - Titre (§ 7.1) : `scores` (presse et joueurs, par source), `popularity`, `similar` (des titres que le serveur
    sert, `L-7.1-6`), `also_on` (autres boutiques) et `credits` (de qui viennent un texte ou une image, `L-7.1-7`,
    `L-7.1-8`). Tous facultatifs.
  - Un client plus ancien les ignore. Un serveur plus ancien n'en donne aucun.
- À venir (pas encore numéroté) : ce qu'un serveur demande à un appareil, et un appairage qui dit où il en est.
  Ajouts seulement : `schema` reste à 1, et aucune route n'est nouvelle.
  - Le `asks` de la poignée de main, pour chaque appelant (`L-4.2-19`) : les sections et les usages de télémétrie que
    le serveur propose, et ceux qu'il exige (§ 5.10, `L-5.10-65` à `L-5.10-83`). Un client interroge avant le code là
    où quelque chose est exigé, envoie `agreed` avec sa demande d'appairage, et ne demande aucun code quand son
    utilisateur refuse. Un serveur refuse un appairage sans ce qu'il exige, `403` avec le nouveau code
    `agreement_required`, et peut retenir un appareil qui n'y satisfait plus, sauf pour la poignée de main, le compte
    et la télémétrie ; `held_from` laisse aux appareils appairés avant une date le temps de satisfaire à ce qui a été
    ajouté.
  - `L-5.10-7` est élargie par là : une ligne que le serveur propose ou exige peut être montrée comme faite, quand
    elle le dit.
  - Appairage (§ 5.2) : un `202` peut dire `state` (`waiting`, `seen`) et les secondes qui restent (`L-5.2-19`) ; un
    `410` peut dire `refused` ou `expired` dans le membre `pairing` (`L-5.2-20`) ; un client montre les deux
    (`L-5.2-21`). Les appairages du § 5.7 ont `agreed`. Conseils aux annexes B.18 et B.27. Vecteurs :
    `vectors/asks.json`.
  - Un client plus ancien ignore `asks` et le corps d'un `202`, et ne peut pas s'appairer avec un serveur qui exige
    quelque chose. Un serveur plus ancien ne donne ni l'un ni l'autre : un client demande une fois appairé, et compte
    le temps depuis le premier `expires`.
- À venir (pas encore numéroté) : ce que contient la sauvegarde d'une app, quand son utilisateur le dit, et la
  restauration d'une partie. Ajouts seulement : `schema` reste à 1, et aucune route n'est nouvelle.
  - `limits.app_backup_parts` (`optional`, `proposed`, `required`) et, là où l'utilisateur a accepté, les en-têtes
    `Lantern-App-Backup-Parts` et `Lantern-App-Version`, gardés comme les `parts` et `app_version` de l'entrée
    (`L-9.5-26` à `L-9.5-37`). `L-9.5-3` les permet, et eux seuls. Absent, un serveur n'en prend rien.
  - Un client peut lire l'en-tête, quelques morceaux et le dernier par plages, et restaurer une partie (`L-9.5-24`,
    `L-9.5-25`). Le schéma `lantern-app-e2e-1` ne change pas. Vecteurs : `partial` dans `vectors/app-backups.json`.
  - Un client plus ancien n'envoie aucun des deux en-têtes, et reçoit `403` d'un serveur qui les exige. Un serveur
    plus ancien les ignore et n'en garde aucun.
- À venir (pas encore numéroté) : les sauvegardes entre consoles. Ajouts seulement : `schema` reste à 1, et aucune
  route n'est nouvelle.
  - `limits.save_lineage`, les `parents` et `sealed` d'une sauvegarde, avec les en-têtes `Lantern-Save-Parents` et
    `Lantern-Save-Sealed` ; ce qu'un serveur garde alors au-delà de la limite par titre, `limits.saves_total_size`,
    le schéma `lantern-save-seal-1`, l'empreinte de ce que contient une sauvegarde et ce qu'un client conclut
    (§ 9.6, `L-9.6-1` à `L-9.6-10`). Un client n'écrit une sauvegarde dans une console que quand la personne le
    demande. Conseils à l'annexe B.28. Vecteurs : `vectors/save-lineage.json`.
  - Le bloc scellé peut nommer la copie elle-même, `copy` et `copy_parents`, pour qu'une copie garde son identité
    d'une console ou d'un serveur à l'autre (`L-9.6-11` à `L-9.6-14`). Le `schema` du bloc reste 1, et un lecteur
    qui ne connaît pas ces champs les ignore.
  - `lantern-save-e2e-1` ne change pas. Un client plus ancien ignore tout cela, et ses sauvegardes ne sont pas des
    têtes : elles tournent comme avant, sauf la plus récente de chaque appareil. Un serveur plus ancien ignore les
    deux champs.
- 0.12 (2026-12-31) : un serveur d'un réseau local peut être joint en HTTP en clair. Ajouts seulement : `schema`
  reste à 1, et aucune route n'est nouvelle.
  - Un nouveau § 2.6 : ce qu'est une adresse du réseau local, le choix de la personne et son avertissement, aucun
    retour de lui-même au HTTP en clair, des jetons signés seulement, et le réglage du serveur, éteint par défaut.
    `L-2-2` et `L-2-3` le permettent désormais.
  - Le code d'erreur `https_required` (§ 12).
  - `vectors/server-addresses.json` ; la suite vérifie ce qu'un serveur montre du § 2.6, et le serveur de
    référence a `--plain-http-lan`.
- À venir (pas encore numéroté) : un paquet Switch placé pour un lanceur, pour
  un client qui ne sait pas installer. Aucun champ ni route nouveaux : `schema`
  reste à 1, et les serveurs n'ont rien à changer.
  - Annexe A.1 : un tel client peut placer un `nsp`, `nsz`, `xci` ou `xcz` de la
    première Switch sans `requires` dans le dossier d'un lanceur, choisi par son
    utilisateur (`L-A.1-7`, `L-A.1-8`), sous un nom qui garde ensemble un jeu,
    ses mises à jour et ses contenus additionnels (`L-A.1-9`), en passant par un
    fichier `.part`, en parties au-delà de 4 Gio en FAT32 (`L-A.1-10`,
    `L-A.1-11`) ; il remplace une version plus ancienne une fois la nouvelle
    vérifiée (`L-A.1-12`) et le dit quand aucun lanceur ne lit le format
    (`L-A.1-13`). Vecteurs : `vectors/launcher-placement.json`.
  - Les parties d'un `nup` peuvent aussi être un dossier `….nup` contenant `00`,
    `01`, et ainsi de suite, quand le lanceur de l'utilisateur lit cette forme
    et non `….nup.001` (`L-A.1-4`). Vecteurs : le même fichier, sous
    `nup_folder`.
- À venir (pas encore numéroté) : les appareils d'un même compte ensemble (§ 28, famille `groups`, portée
  `groups`, un service du § 5.12) : `POST` et `DELETE` sous `/v1/groups/{homebrew}`, des documents scellés par
  `lantern-group-e2e-1` à partir de la clé des sauvegardes, `limits.groups_new` (`L-28-1` à `L-28-39`). Ajouts
  seulement : `schema` reste à 1. Conseils à l'annexe B.30 ; menaces au § 16. Vecteurs : `vectors/groups.json`.
- À venir (pas encore numéroté) : les services. Ajouts seulement : `schema` reste à 1, et aucune route n'est
  nouvelle.
  - Un nouveau § 5.12 : ce qu'est un service (`app_backups`, `saves`, `telemetry`, `messages`), son niveau
    (désactivé, facultatif, proposé, exigé) et `asks.services` ; `agreed_services` dans la demande d'appairage ;
    `403` `agreement_required` sans un service exigé ; un appareil appairé n'est jamais retenu pour un
    (`L-5.12-1` à `L-5.12-13`). Conseils à l'annexe B.29. Vecteurs : `services` dans `vectors/asks.json`.
  - `limits.saves_new` : un serveur fermé aux nouvelles sauvegardes (`L-9.1-4`, `L-9.1-5`).
  - Un serveur peut ne proposer aucune bibliothèque (§ 6, `L-6-1` à `L-6-7`) et atteint tout de même
    `Lantern Core`.
  - Les autres familles qui ont une face sur un appareil peuvent être désactivées dans une app, comme un SHOULD
    (§ 5.12, `L-5.12-14` à `L-5.12-16`).
  - Chaque niveau et réglage d'avant garde son sens ; un serveur qui ne nomme aucun service laisse chacun
    facultatif. Un client plus ancien saute ce qui est proposé et ne s'appaire pas là où un service est exigé. Un
    serveur plus ancien ne donne ni l'un ni l'autre.

# Paiement Chariow — mise en service (v46)

Chariow est un second moyen de paiement, à côté de PayPal, pour les mêmes packs de
crédits. Le client choisit son pack, paie sur la page sécurisée de Chariow
(Mobile Money ou carte), revient sur `/credits`, et ses crédits sont ajoutés.
Chaque achat est un paiement unique : le client rachète un pack quand ses crédits sont épuisés.

## 1. Produits Chariow (déjà créés)

Boutique « AI Delphi Council » (`store_498ruezsc62a`), produits de type Licence, paiement unique :

| Pack | Produit Chariow | Prix | Crédits |
|---|---|---|---|
| Découverte | `prd_xy92zzl6` | 2 500 F CFA | 50 |
| Standard | `prd_xcw3il04` | 7 500 F CFA | 200 |
| Pro | `prd_qmkm3bwl` | 20 000 F CFA | 650 |

Ces correspondances sont la valeur par défaut du réglage `chariow`. Elles se modifient
dans Administration → Tarification → Paiement Chariow. **Le prix saisi doit être
identique au prix Chariow** : un montant payé différent n'est pas crédité (statut
« Montant incorrect », à traiter à la main avec l'octroi admin).

## 2. Clé API Chariow

Chariow → Paramètres → Clés API → Créer une clé API.
Scopes : `checkout.write` et `sales.read`. La clé (`sk_…`) n'est affichée qu'une fois.

## 3. Pulse (webhook)

Chariow → Automatisations → Pulses → Créer un pulse :

- URL : `https://aidelphicouncil.app/api/payments/chariow/pulse`
- Évènements : `Vente réussie` (`successful.sale`) ; recommandé aussi `failed.sale` et `abandoned.sale`
- Produits : tous (ou les trois packs)

Puis ouvrir le Pulse → Aperçu → **Secret de signature** (`whsec_…`).

> Déployer la v46 **avant** de créer le Pulse (ou juste après). Une livraison refusée
> est retentée 5 fois ; après le 5e échec, Chariow désactive le Pulse et il faut le réactiver.

## 4. Variables Heroku

```
heroku config:set CHARIOW_API_KEY=sk_... CHARIOW_PULSE_SECRET=whsec_... APP_BASE_URL=https://aidelphicouncil.app
```

`APP_BASE_URL` sert à l'adresse de retour après paiement (`/credits?chariow_ref=…`).
Sans `CHARIOW_API_KEY`, le bouton Chariow n'apparaît pas. Sans `CHARIOW_PULSE_SECRET`,
le webhook est refusé (503) : rien n'est crédité sans signature valide.

## 5. Déploiement

La phase `release` lance `alembic upgrade head` (migration `0003_chariow`). Le démarrage
applique aussi la même modification (idempotente). Aucune donnée existante n'est modifiée.

## 6. Vérification

1. Chariow → le Pulse → **Envoyer un pulse de test** : la réponse doit être 200
   (identifiants `test_…`, aucun crédit ajouté).
2. Faire un achat Découverte réel avec un compte de l'app.
3. Administration → Tarification → Paiements Chariow récents : la ligne passe à « Crédité ».
   Si elle reste « En attente », le bouton **Vérifier** interroge Chariow et crédite si la vente est payée.

## Fonctionnement et sécurité

- `POST /api/payments/chariow/checkout` crée une ligne `chariow_checkouts` (référence
  interne), puis appelle `POST https://api.chariow.com/v1/checkout` avec le produit du pack,
  l'e-mail du compte, le nom et le téléphone saisis, `redirect_url` et
  `custom_metadata = {user_id, pack_id, checkout_ref}`.
- Le Pulse est accepté seulement si `x-chariow-signature` = `sha256=` + HMAC-SHA256 du corps
  brut avec le secret `whsec_…` (comparaison à temps constant).
- Crédit côté serveur : produit = produit du pack, montant = prix configuré (devise XOF).
- Une vente n'est créditée qu'une fois : index unique `credit_transactions.chariow_sale_id`
  + verrou de ligne. Le Pulse et la page de retour peuvent arriver dans n'importe quel ordre.
- Achat fait directement sur la boutique Chariow (hors app) : crédité si l'e-mail de
  l'acheteur correspond à un compte existant.
- Les transactions Chariow ont le type `purchase` (statistiques admin inchangées) avec
  `provider = "chariow"` dans l'historique.

## Points d'API

| Méthode | Chemin | Accès |
|---|---|---|
| POST | `/api/payments/chariow/checkout` | utilisateur connecté |
| GET | `/api/payments/chariow/checkouts/{ref}` | propriétaire |
| POST | `/api/payments/chariow/pulse` | Chariow (signé) |
| GET | `/api/payments/chariow/admin/checkouts` | admin |
| POST | `/api/payments/chariow/admin/checkouts/{ref}/reconcile` | admin |

`GET /api/payments/config` contient en plus `chariow: {enabled, currency, default_country_code}`
et `GET /api/payments/packs` ajoute `chariow_price` / `chariow_currency` à chaque pack.

## Tests locaux

```
uvicorn backend.tests.chariow_mock:app --port 8199
CHARIOW_API_KEY=sk_test_local CHARIOW_PULSE_SECRET=whsec_testsecret123 \
CHARIOW_API_BASE=http://localhost:8199/v1 DEV_AUTH=1 uvicorn backend.main:app --port 8102
REACT_APP_BACKEND_URL=http://localhost:8102 CHARIOW_MOCK_URL=http://localhost:8199 \
PYTHONPATH=backend pytest backend/tests/test_chariow.py
```

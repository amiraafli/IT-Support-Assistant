# IT Support Assistant

Portail de support informatique : l'utilisateur décrit un incident et reçoit une réponse
fondée sur **16 335 tickets déjà résolus** (RAG SentenceTransformer + ChromaDB),
rédigée par un agent **PydanticAI** et servie via le protocole **AG-UI** à une interface
**Next.js + CopilotKit**.

```
Navigateur (CopilotKit)
   │
Next.js  /api/copilotkit  ── CopilotRuntime + HttpAgent
   │  protocole AG-UI (SSE)
FastAPI  POST /  ── AGUIAdapter (PydanticAI)
   │
Agent PydanticAI ── LLM local (Ollama)
   ├─ 1. reformulation de la demande en requête anglaise
   ├─ 2. recherche vectorielle : SentenceTransformer + ChromaDB (code des notebooks)
   └─ 3. rédaction de la réponse à partir des incidents similaires
```

## Contenu du dépôt

| Dossier | Rôle |
|---|---|
| `notebooks/` | Nettoyage des données (01), embeddings + ChromaDB (02), premier RAG (03) |
| `data/` | Jeux de tickets (la base `chroma_db/` n'est pas versionnée, voir plus bas) |
| `backend/` | Agent PydanticAI + serveur FastAPI AG-UI |
| `frontend/` | Interface Next.js + CopilotKit |

## Prérequis

- Python 3.12
- Node.js 20 ou plus récent
- [Ollama](https://ollama.com) avec le modèle `llama3.2` : `ollama pull llama3.2`

## Installation et lancement

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # Linux/macOS : source .venv/bin/activate
pip install -r requirements.txt
Copy-Item .env.example .env          # Linux/macOS : cp .env.example .env
```

Générer la base vectorielle (une seule fois, ~10 min sur CPU), sauf si vous avez déjà
`data/chroma_db/` issu du notebook 02 :

```powershell
python -m scripts.build_index
```

Vérifier puis lancer :

```powershell
python -m scripts.test_retriever     # doit retrouver les tickets VPN 12619, 5985, 10265...
python -m scripts.test_agent "Je n'arrive pas à me connecter au VPN"
uvicorn app.main:app --reload --port 8000
```

Contrôle : http://localhost:8000/health

### 2. Frontend

```powershell
cd frontend
npm install
Copy-Item .env.example .env.local
npm run dev
```

Ouvrir http://localhost:3000

## Configuration (`backend/.env`)

| Variable | Défaut | Rôle |
|---|---|---|
| `LLM_MODEL` | `llama3.2` | Modèle Ollama (`qwen3` : meilleures réponses, plus lent sur CPU) |
| `TOP_K` | `3` | Nombre d'incidents similaires fournis au LLM |
| `MIN_SIMILARITY` | `0.35` | Seuil de similarité cosinus |
| `MAX_SOLUTION_CHARS` | `400` | Longueur max d'une solution envoyée au LLM |
| `MAX_ANSWER_TOKENS` | `300` | Longueur max d'une réponse |
| `OLLAMA_KEEP_ALIVE` | `30m` | Durée de maintien du modèle en mémoire |

## Performances

Sur un portable sans GPU (i7 13e gén., `llama3.2`) : premier texte affiché en 7 à 13 s,
réponse complète en 14 à 20 s. Mesure : `python -m scripts.bench` (depuis `backend/`).

Choix faits pour le CPU : un seul appel de rédaction (la recherche est faite par le code
et non par un appel d'outil du LLM), contexte réduit, modèle maintenu en mémoire et
préchauffé au démarrage. Le modèle d'embeddings `all-MiniLM-L6-v2` étant anglophone,
les demandes en français sont d'abord reformulées en anglais.


---

## Intégration Cloud — Azure Blob Storage

L'application intègre une architecture hybride associant
un pipeline RAG exécuté localement et un service de stockage
de fichiers dans le Cloud Microsoft Azure.

### Fonctionnalités

- Ajout de pièces jointes depuis l'interface utilisateur.
- Stockage des fichiers dans Azure Blob Storage.
- Formats acceptés : PNG, JPG, JPEG, PDF, TXT et LOG.
- Taille maximale : 10 Mo par fichier.
- Génération d'identifiants uniques (UUID).
- Validation des fichiers et gestion des erreurs.
- Authentification sécurisée sans clé secrète dans le code.

### Technologies utilisées

- Microsoft Azure Blob Storage
- Microsoft Entra ID
- IAM / RBAC
- Azure CLI
- Azure Storage Blob SDK
- Azure Identity
- FastAPI
- Next.js

### Configuration Azure

- Groupe de ressources : rg-it-support
- Compte de stockage : itsupportesgi2026
- Conteneur privé : incident-attachments
- Région : Belgium Central
- Performance : Standard
- Redondance : LRS
- Niveau d'accès : Hot

### Authentification

Installer Azure CLI puis se connecter avec un compte
Microsoft autorisé :

```bash
az login
```

Chaque membre de l'équipe doit disposer du rôle
Storage Blob Data Contributor sur le conteneur Azure.

Les dépendances Python nécessaires sont disponibles
dans backend/requirements.txt.

### Tests

Depuis le dossier backend, avec l'environnement
virtuel activé :

```bash
python -m scripts.test_azure
python -m scripts.test_attachment
```

Les tests permettent de vérifier la connexion à Azure,
l'envoi de fichiers et le fonctionnement de l'endpoint
POST /attachments.

### Résultats

- Connexion Python à Azure : validée.
- Envoi de fichiers via FastAPI : HTTP 201.
- Envoi de fichiers depuis Next.js : validé.
- Présence effective des fichiers dans Azure : vérifiée.
- Fonctionnement du pipeline RAG : préservé.

Les pièces jointes sont stockées dans le Cloud.
Leur analyse automatique par le RAG constitue une
perspective d'évolution du projet.

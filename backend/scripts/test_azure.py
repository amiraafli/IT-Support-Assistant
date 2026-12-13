
from azure.identity import AzureCliCredential
from azure.storage.blob import BlobServiceClient

ACCOUNT_URL = "https://itsupportesgi2026.blob.core.windows.net"
CONTAINER_NAME = "incident-attachments"

# Authentification via Azure CLI
credential = AzureCliCredential()

# Connexion au compte de stockage
blob_service_client = BlobServiceClient(
    account_url=ACCOUNT_URL,
    credential=credential
)

# Connexion au conteneur
container_client = blob_service_client.get_container_client(
    CONTAINER_NAME
)

# Contenu fictif pour le test
content = "Test Azure Blob Storage - Projet IT Support Assistant"

# Envoi du fichier vers Azure
container_client.upload_blob(
    name="test_azure.txt",
    data=content.encode("utf-8"),
    overwrite=True
)

print("SUCCESS : fichier envoye sur Azure Blob Storage")

# Vérification des fichiers stockés
print("\nFichiers disponibles dans le conteneur :")

for blob in container_client.list_blobs():
    print("-", blob.name)


import logging
import os
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, UploadFile, File, HTTPException
from azure.identity import AzureCliCredential
from azure.storage.blob import BlobServiceClient
from azure.core.exceptions import AzureError

router = APIRouter()
logger = logging.getLogger(__name__)

ACCOUNT_URL = os.getenv(
    "AZURE_STORAGE_ACCOUNT_URL",
    "https://itsupportesgi2026.blob.core.windows.net"
)

CONTAINER_NAME = os.getenv(
    "AZURE_STORAGE_CONTAINER",
    "incident-attachments"
)

ALLOWED_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".pdf", ".txt", ".log"
}

MAX_FILE_SIZE = 10 * 1024 * 1024


@router.post("/attachments", status_code=201)
def upload_attachment(file: UploadFile = File(...)):

    filename = Path(file.filename or "").name
    extension = Path(filename).suffix.lower()

    # Verification du format
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Format de fichier non autorise"
        )

    # Verification de la taille
    content = file.file.read(MAX_FILE_SIZE + 1)

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Fichier trop volumineux (10 Mo maximum)"
        )

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Le fichier est vide"
        )

    # Generation d'un identifiant unique
    blob_name = f"incidents/{uuid4()}{extension}"

    try:
        # Authentification securisee via Azure CLI
        credential = AzureCliCredential()

        blob_service_client = BlobServiceClient(
            account_url=ACCOUNT_URL,
            credential=credential
        )

        blob_client = blob_service_client.get_blob_client(
            container=CONTAINER_NAME,
            blob=blob_name
        )

        # Envoi du fichier dans le Cloud
        blob_client.upload_blob(
            content,
            overwrite=False
        )

        return {
            "status": "success",
            "message": "Fichier stocke sur Azure Blob Storage",
            "filename": filename,
            "blob_name": blob_name,
            "container": CONTAINER_NAME,
            "size": len(content)
        }

    except AzureError:
        logger.exception("Erreur de stockage Azure")
        raise HTTPException(
            status_code=502,
            detail="Erreur lors du stockage sur Azure"
        )
